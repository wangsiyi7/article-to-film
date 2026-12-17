"""High-Level Colab Compute Unit Pool & Render Orchestrator for GPT-6.3 Astra."""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .blender_kit import (
    BLENDER_VERSION,
    build_blender_bootstrap_code,
    build_blender_gpu_hook_script,
    build_detached_blender_launcher_code,
    build_detached_video_launcher_code,
)
from .client import ColabBackendProtocol, ColabUpstreamError, MockColabBackend
from .ledger import (
    WORKLOAD_ROUTING_TABLE,
    ComputeUnitLedger,
    WorkerLease,
    estimate_cu_rate,
)


class ColabRenderPool:
    """Manages pooled Colab GPU runtimes, 1,000-CU budget safety, and headless rendering."""

    def __init__(
        self,
        backend: Optional[ColabBackendProtocol] = None,
        ledger: Optional[ComputeUnitLedger] = None,
        workspace_output_dir: Optional[Path] = None,
    ) -> None:
        self.is_mock = True
        self.backend = backend or MockColabBackend()
        self.ledger = ledger or ComputeUnitLedger()
        self.workspace_output_dir = Path(
            workspace_output_dir or os.environ.get("COLAB_LOCAL_RENDER_DIR", Path.cwd() / "renders")
        )
        self.workspace_output_dir.mkdir(parents=True, exist_ok=True)

    def reap_stale_workers(self) -> List[Dict[str, Any]]:
        """Auto-teardown any workers exceeding their idle lease TTL or max_cu_budget."""
        reaped: List[Dict[str, Any]] = []
        for worker, reason in self.ledger.find_expired_or_overbudget_workers():
            try:
                self.backend.delete_runtime(worker.runtime_name)
            except Exception:
                pass
            burned = self.ledger.settle_and_release_worker(worker.worker_id)
            reaped.append(
                {
                    "worker_id": worker.worker_id,
                    "runtime_name": worker.runtime_name,
                    "accelerator": worker.accelerator,
                    "reason": reason,
                    "settled_cu": burned,
                }
            )
        return reaped

    def pool_status(self, sync_cli_balance: bool = False) -> Dict[str, Any]:
        reaped = self.reap_stale_workers()
        cli_sync = None
        budget = self.ledger.compute_budget_snapshot()
        active_workers = [asdict(w) for w in self.ledger.list_active_workers()]
        return {
            "mode": "MOCK_SIMULATION" if self.is_mock else "LIVE_COLAB_API",
            "budget": budget,
            "cli_calibration": cli_sync,
            "active_workers": active_workers,
            "auto_reaped_workers": reaped,
            "routing_recommendations": {
                "blender_preview": "T4 (~1.10 CU/h) — fast single-frame lookdev check for GPT-6.3 Astra",
                "blender_final": "L4 (~1.75 CU/h, Ada 3rd-gen RT Cores + NVENC) — optimal Cycles OptiX & MP4 ROI",
                "ai_video_dit": "A100 (~6.15 CU/h) / H100 (~18.05 CU/h) — Tensor Core DiT video synthesis",
            },
        }

    def acquire_worker(
        self,
        workload: str = "blender_final",
        preferred_accelerator: Optional[str] = None,
        max_cu_budget: float = 15.0,
        idle_ttl_sec: int = 1800,
        reuse_warm: bool = True,
    ) -> Dict[str, Any]:
        """Acquires or reuses a Colab GPU worker along the workload-optimal hardware chain."""
        self.reap_stale_workers()

        if preferred_accelerator:
            acc = preferred_accelerator.upper()
            variant = "VARIANT_CPU" if acc in ("CPU", "NONE") else (
                "VARIANT_TPU" if acc.startswith("V5") or acc.startswith("V6") else "VARIANT_GPU"
            )
            candidates: List[Tuple[str, str, str]] = [(variant, "NONE" if variant == "VARIANT_CPU" else acc, "SHAPE_STANDARD")]
        else:
            candidates = list(WORKLOAD_ROUTING_TABLE.get(workload, WORKLOAD_ROUTING_TABLE["blender_final"]))

        # 1. Warm pool reuse: match ONLY the primary optimal tier up front so a warm T4 preview
        #    worker never downgrades a full 1080p L4 production render.
        if reuse_warm and candidates:
            primary_acc = candidates[0][1]
            warm = self.ledger.find_reusable_worker([primary_acc])
            if warm:
                ok, msg = self.ledger.check_budget_admission(max_cu_budget, warm.cu_rate_per_hour)
                if not ok:
                    raise RuntimeError(msg)
                new_session = self.backend.create_session(warm.runtime_name)
                self.ledger.update_worker_state(
                    warm.worker_id,
                    status="IDLE",
                    extend_lease_sec=idle_ttl_sec,
                    session_name=new_session,
                )
                updated = self.ledger.get_worker(warm.worker_id)
                return {
                    "reused_warm_runtime": True,
                    "worker": asdict(updated) if updated else asdict(warm),
                    "budget": self.ledger.compute_budget_snapshot(),
                }

        # 2. Query account spec eligibility and attempt provisioning along the fallback chain
        try:
            remote_specs = self.backend.list_runtime_specs()
            eligible_set = {
                (
                    s.get("variant", "VARIANT_GPU"),
                    s.get("accelerator", "NONE"),
                    s.get("shape", "SHAPE_STANDARD"),
                )
                for s in remote_specs
                if s.get("eligible", True)
            }
        except Exception:
            eligible_set = set()

        errors: List[str] = []
        for variant, accelerator, shape in candidates:
            # Before provisioning a fallback tier, check if a warm fallback worker already exists
            if reuse_warm:
                warm_fb = self.ledger.find_reusable_worker([accelerator])
                if warm_fb:
                    ok, msg = self.ledger.check_budget_admission(max_cu_budget, warm_fb.cu_rate_per_hour)
                    if not ok:
                        raise RuntimeError(msg)
                    new_session = self.backend.create_session(warm_fb.runtime_name)
                    self.ledger.update_worker_state(
                        warm_fb.worker_id,
                        status="IDLE",
                        extend_lease_sec=idle_ttl_sec,
                        session_name=new_session,
                    )
                    updated = self.ledger.get_worker(warm_fb.worker_id)
                    return {
                        "reused_warm_runtime": True,
                        "worker": asdict(updated) if updated else asdict(warm_fb),
                        "budget": self.ledger.compute_budget_snapshot(),
                    }

            if eligible_set and (variant, accelerator, shape) not in eligible_set:
                errors.append(f"{accelerator} ({shape}) not eligible on current Colab tier")
                continue

            rate = estimate_cu_rate(variant, accelerator, shape)
            ok, msg = self.ledger.check_budget_admission(max_cu_budget, rate)
            if not ok:
                raise RuntimeError(msg)

            try:
                rt = self.backend.create_runtime(variant, accelerator, shape)
                rt_name = rt["name"]
                sess_name = self.backend.create_session(rt_name)
                now = time.time()
                worker = WorkerLease(
                    worker_id=f"w-{accelerator.lower()}-{uuid.uuid4().hex[:6]}",
                    runtime_name=rt_name,
                    session_name=sess_name,
                    variant=variant,
                    accelerator=accelerator,
                    shape=shape,
                    cu_rate_per_hour=rate,
                    workload=workload,
                    created_at=now,
                    last_active_at=now,
                    lease_expires_at=now + int(idle_ttl_sec),
                    max_cu_budget=float(max_cu_budget),
                    blender_bootstrapped=False,
                    status="IDLE",
                )
                self.ledger.register_worker(worker)
                return {
                    "reused_warm_runtime": False,
                    "worker": asdict(worker),
                    "budget": self.ledger.compute_budget_snapshot(),
                }
            except ColabUpstreamError as exc:
                errors.append(f"{accelerator}: {exc}")
                if exc.code in ("FAILED_PRECONDITION", "RESOURCE_EXHAUSTED"):
                    continue
                raise

        raise RuntimeError(f"Unable to provision any Colab runtime for workload='{workload}'. Attempts: {errors}")

    def _ensure_blender_ready(self, worker: WorkerLease) -> str:
        blender_bin = f"/content/.colab_pool_cache/blender-{BLENDER_VERSION}-linux-x64/blender"
        if worker.blender_bootstrapped:
            return blender_bin
        res = self.backend.execute_code(worker.session_name, build_blender_bootstrap_code())
        if res.get("executionError"):
            raise RuntimeError(f"Blender bootstrap failed on {worker.worker_id}: {res['executionError']}")
        self.ledger.update_worker_state(worker.worker_id, blender_bootstrapped=True)
        return blender_bin

    def submit_blender_job(
        self,
        *,
        worker_id: Optional[str] = None,
        bpy_code: Optional[str] = None,
        bpy_script_path: Optional[str] = None,
        blend_file_path: Optional[str] = None,
        engine: str = "CYCLES",
        samples: int = 64,
        res_x: int = 1280,
        res_y: int = 720,
        frame_start: int = 1,
        frame_end: int = 1,
        fps: int = 24,
        output_format: str = "PNG",
        max_cu_budget: float = 10.0,
    ) -> Dict[str, Any]:
        """Uploads scene/bpy code out-of-band and launches a detached GPU Blender render job."""
        if not (bpy_code or bpy_script_path or blend_file_path):
            raise ValueError("Provide at least one of `bpy_code`, `bpy_script_path`, or `blend_file_path`.")

        if worker_id:
            worker = self.ledger.get_worker(worker_id)
            if not worker or worker.status == "RELEASED":
                raise ValueError(f"Active worker '{worker_id}' not found.")
        else:
            is_preview = (frame_start == frame_end and samples <= 64 and output_format.upper() == "PNG")
            acquired = self.acquire_worker(
                workload="blender_preview" if is_preview else "blender_final",
                max_cu_budget=max_cu_budget,
            )
            worker = self.ledger.get_worker(acquired["worker"]["worker_id"])
            assert worker is not None

        blender_bin = self._ensure_blender_ready(worker)
        job_id = f"bld-{uuid.uuid4().hex[:8]}"
        remote_job_dir = f"/content/jobs/{job_id}"

        remote_blend: Optional[str] = None
        if blend_file_path:
            lp = Path(blend_file_path).expanduser().resolve()
            if not lp.exists():
                raise FileNotFoundError(f"Local .blend file not found: {lp}")
            remote_blend = f"{remote_job_dir}/{lp.name}"
            self.backend.upload_file(worker.runtime_name, lp, remote_blend)

        remote_user_bpy: Optional[str] = None
        if bpy_script_path:
            sp = Path(bpy_script_path).expanduser().resolve()
            if not sp.exists():
                raise FileNotFoundError(f"Local bpy script not found: {sp}")
            remote_user_bpy = f"{remote_job_dir}/scene_builder.py"
            self.backend.upload_file(worker.runtime_name, sp, remote_user_bpy)
        elif bpy_code:
            remote_user_bpy = f"{remote_job_dir}/scene_builder.py"
            self.backend.write_remote_text(worker.runtime_name, bpy_code, remote_user_bpy)

        remote_gpu_hook = f"{remote_job_dir}/gpu_hook.py"
        hook_code = build_blender_gpu_hook_script(
            engine=engine.upper(),
            samples=samples,
            res_x=res_x,
            res_y=res_y,
            fps=fps,
        )
        self.backend.write_remote_text(worker.runtime_name, hook_code, remote_gpu_hook)

        launcher_code = build_detached_blender_launcher_code(
            job_id=job_id,
            remote_job_dir=remote_job_dir,
            blender_bin=blender_bin,
            blend_file=remote_blend,
            user_bpy_script=remote_user_bpy,
            gpu_hook_script=remote_gpu_hook,
            frame_start=frame_start,
            frame_end=frame_end,
            output_format=output_format.upper(),
            fps=fps,
        )
        launch_res = self.backend.execute_code(worker.session_name, launcher_code)
        self.ledger.update_worker_state(worker.worker_id, status="BUSY", extend_lease_sec=3600)

        local_job_out = self.workspace_output_dir / job_id
        expected_remote_out = (
            f"{remote_job_dir}/output.mp4"
            if output_format.upper() == "MP4"
            else f"{remote_job_dir}/frames/frame_{frame_end:06d}.png"
        )
        self.ledger.register_job(
            job_id=job_id,
            worker_id=worker.worker_id,
            job_type="BLENDER_RENDER",
            remote_job_dir=remote_job_dir,
            remote_output_path=expected_remote_out,
            local_output_dir=str(local_job_out),
            meta={
                "engine": engine.upper(),
                "samples": samples,
                "resolution": f"{res_x}x{res_y}",
                "frames": f"{frame_start}-{frame_end}",
                "output_format": output_format.upper(),
                "accelerator": worker.accelerator,
            },
        )
        return {
            "job_id": job_id,
            "worker_id": worker.worker_id,
            "accelerator": worker.accelerator,
            "cu_rate_per_hour": worker.cu_rate_per_hour,
            "state": "RUNNING",
            "launch_stdout": (launch_res.get("stdout") or "").strip(),
            "next_action": f"Call `poll_job` with job_id='{job_id}' to monitor progress and auto-download artifacts.",
        }

    def submit_video_job(
        self,
        *,
        python_code: Optional[str] = None,
        script_path: Optional[str] = None,
        asset_paths: Optional[List[str]] = None,
        output_filename: str = "output.mp4",
        workload: str = "ai_video_dit",
        worker_id: Optional[str] = None,
        max_cu_budget: float = 20.0,
    ) -> Dict[str, Any]:
        """Submits an AI video synthesis (DiT/PyTorch) or procedural MoviePy/FFmpeg job."""
        if not (python_code or script_path):
            raise ValueError("Provide either `python_code` or `script_path`.")

        if worker_id:
            worker = self.ledger.get_worker(worker_id)
            if not worker or worker.status == "RELEASED":
                raise ValueError(f"Active worker '{worker_id}' not found.")
        else:
            acquired = self.acquire_worker(workload=workload, max_cu_budget=max_cu_budget)
            worker = self.ledger.get_worker(acquired["worker"]["worker_id"])
            assert worker is not None

        job_id = f"vid-{uuid.uuid4().hex[:8]}"
        remote_job_dir = f"/content/jobs/{job_id}"
        remote_script = f"{remote_job_dir}/video_task.py"

        if script_path:
            sp = Path(script_path).expanduser().resolve()
            self.backend.upload_file(worker.runtime_name, sp, remote_script)
        elif python_code:
            self.backend.write_remote_text(worker.runtime_name, python_code, remote_script)

        for ap in asset_paths or []:
            lp = Path(ap).expanduser().resolve()
            if lp.exists():
                self.backend.upload_file(worker.runtime_name, lp, f"{remote_job_dir}/assets/{lp.name}")

        expected_remote_out = f"{remote_job_dir}/{output_filename}"
        launcher = build_detached_video_launcher_code(
            job_id=job_id,
            remote_job_dir=remote_job_dir,
            script_path=remote_script,
            expected_output_path=expected_remote_out,
        )
        launch_res = self.backend.execute_code(worker.session_name, launcher)
        self.ledger.update_worker_state(worker.worker_id, status="BUSY", extend_lease_sec=3600)

        local_job_out = self.workspace_output_dir / job_id
        self.ledger.register_job(
            job_id=job_id,
            worker_id=worker.worker_id,
            job_type="VIDEO_SYNTHESIS",
            remote_job_dir=remote_job_dir,
            remote_output_path=expected_remote_out,
            local_output_dir=str(local_job_out),
            meta={"workload": workload, "accelerator": worker.accelerator},
        )
        return {
            "job_id": job_id,
            "worker_id": worker.worker_id,
            "accelerator": worker.accelerator,
            "cu_rate_per_hour": worker.cu_rate_per_hour,
            "state": "RUNNING",
            "launch_stdout": (launch_res.get("stdout") or "").strip(),
        }

    def poll_job(self, job_id: str, auto_download: bool = True) -> Dict[str, Any]:
        """Reads remote atomic `status.json` and pulls finished PNG/MP4 back to Codex workspace."""
        job = self.ledger.get_job(job_id)
        if not job:
            raise ValueError(f"Unknown job_id: {job_id}")
        worker = self.ledger.get_worker(str(job["worker_id"]))
        if not worker:
            raise RuntimeError(f"Worker {job['worker_id']} for job {job_id} no longer exists.")

        status_file = f"{job['remote_job_dir']}/status.json"
        probe_code = (
            "import json, pathlib\n"
            "# __READ_STATUS__\n"
            f"STATUS_PATH={status_file!r}\n"
            "p = pathlib.Path(STATUS_PATH)\n"
            "print(p.read_text(encoding='utf-8') if p.exists() else json.dumps({'state': 'STARTING'}))\n"
        )
        res = self.backend.execute_code(worker.session_name, probe_code)
        raw_out = (res.get("stdout") or "{}").strip().splitlines()[-1]
        try:
            remote_status = json.loads(raw_out)
        except json.JSONDecodeError:
            remote_status = {"state": "UNKNOWN", "raw_probe": raw_out}

        state = remote_status.get("state", "RUNNING")
        self.ledger.update_job_state(job_id, state)

        local_artifacts: List[str] = []
        if state == "SUCCEEDED":
            self.ledger.update_worker_state(worker.worker_id, status="IDLE")
            if auto_download:
                local_dir = Path(str(job["local_output_dir"]))
                remote_art = remote_status.get("artifact_path") or str(job["remote_output_path"])
                dest = local_dir / Path(remote_art).name
                self.backend.download_file(worker.runtime_name, remote_art, dest)
                local_artifacts.append(str(dest))

                preview_art = remote_status.get("preview_frame_path")
                if preview_art and preview_art != remote_art:
                    p_dest = local_dir / f"preview_{Path(preview_art).name}"
                    try:
                        self.backend.download_file(worker.runtime_name, preview_art, p_dest)
                        local_artifacts.append(str(p_dest))
                    except Exception:
                        pass
        elif state == "FAILED":
            self.ledger.update_worker_state(worker.worker_id, status="IDLE")

        elapsed_worker_hr = max(0.0, (time.time() - worker.created_at) / 3600.0)
        return {
            "job_id": job_id,
            "worker_id": worker.worker_id,
            "accelerator": worker.accelerator,
            "state": state,
            "remote_status": remote_status,
            "local_artifacts": local_artifacts,
            "worker_elapsed_cu": round(elapsed_worker_hr * worker.cu_rate_per_hour, 4),
            "budget": self.ledger.compute_budget_snapshot(),
        }

    def shard_blender_animation(
        self,
        *,
        frame_start: int,
        frame_end: int,
        shard_count: int = 2,
        bpy_code: Optional[str] = None,
        bpy_script_path: Optional[str] = None,
        blend_file_path: Optional[str] = None,
        engine: str = "CYCLES",
        samples: int = 128,
        res_x: int = 1920,
        res_y: int = 1080,
        fps: int = 24,
        total_cu_budget: float = 24.0,
    ) -> Dict[str, Any]:
        """Splits a heavy multi-frame Blender animation across N parallel pooled L4 workers."""
        total_frames = frame_end - frame_start + 1
        if total_frames < 2 or shard_count < 1:
            raise ValueError("Animation sharding requires >=2 frames and shard_count >= 1.")
        shard_count = min(shard_count, total_frames, 4)
        per_worker_budget = round(total_cu_budget / shard_count, 2)

        snap = self.ledger.compute_budget_snapshot()
        if total_cu_budget > snap["spendable_cu"]:
            raise RuntimeError(
                f"Cannot shard across {shard_count} GPUs: total_cu_budget={total_cu_budget} CU "
                f"exceeds spendable_cu={snap['spendable_cu']} CU."
            )

        chunk_size = (total_frames + shard_count - 1) // shard_count
        shards: List[Dict[str, Any]] = []
        cur = frame_start
        for idx in range(shard_count):
            if cur > frame_end:
                break
            end_f = min(frame_end, cur + chunk_size - 1)
            acq = self.acquire_worker(
                workload="blender_final",
                max_cu_budget=per_worker_budget,
                reuse_warm=(idx == 0),
            )
            wid = acq["worker"]["worker_id"]
            sub = self.submit_blender_job(
                worker_id=wid,
                bpy_code=bpy_code,
                bpy_script_path=bpy_script_path,
                blend_file_path=blend_file_path,
                engine=engine,
                samples=samples,
                res_x=res_x,
                res_y=res_y,
                frame_start=cur,
                frame_end=end_f,
                fps=fps,
                output_format="MP4",
                max_cu_budget=per_worker_budget,
            )
            shards.append(
                {
                    "shard_index": idx,
                    "frame_range": [cur, end_f],
                    "job_id": sub["job_id"],
                    "worker_id": wid,
                    "accelerator": sub["accelerator"],
                }
            )
            cur = end_f + 1

        return {
            "sharded": True,
            "shard_count": len(shards),
            "shards": shards,
            "budget": self.ledger.compute_budget_snapshot(),
            "stitch_hint": "Poll each shard's `job_id` via `poll_job`, concatenate downloaded MP4 segments with `ffmpeg -f concat`, then call `release_worker(teardown_all=True)`.",
        }

    def release_worker(
        self,
        worker_id: Optional[str] = None,
        teardown: bool = True,
        teardown_all: bool = False,
    ) -> Dict[str, Any]:
        """Closes sessions or tears down Colab VMs immediately to stop Compute Unit drain."""
        targets: List[WorkerLease] = []
        if teardown_all:
            targets = self.ledger.list_active_workers()
        elif worker_id:
            w = self.ledger.get_worker(worker_id)
            if w and w.status != "RELEASED":
                targets = [w]
        else:
            raise ValueError("Provide `worker_id` or set `teardown_all=True`.")

        released_summary: List[Dict[str, Any]] = []
        for w in targets:
            if teardown:
                try:
                    self.backend.delete_runtime(w.runtime_name)
                except Exception:
                    pass
                burned = self.ledger.settle_and_release_worker(w.worker_id)
                released_summary.append(
                    {
                        "worker_id": w.worker_id,
                        "runtime_name": w.runtime_name,
                        "action": "DELETED_RUNTIME",
                        "settled_cu": burned,
                    }
                )
            else:
                try:
                    self.backend.delete_session(w.session_name)
                    fresh_sess = self.backend.create_session(w.runtime_name)
                except Exception:
                    fresh_sess = w.session_name
                self.ledger.update_worker_state(w.worker_id, status="IDLE", session_name=fresh_sess)
                released_summary.append(
                    {
                        "worker_id": w.worker_id,
                        "runtime_name": w.runtime_name,
                        "action": "KEPT_WARM_IN_POOL",
                        "lease_expires_at": w.lease_expires_at,
                    }
                )

        return {
            "released": released_summary,
            "budget": self.ledger.compute_budget_snapshot(),
        }
