"""Offline Colab job simulation."""
from __future__ import annotations

import base64
import json
import re
import shutil
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol

class ColabUpstreamError(RuntimeError):
    def __init__(self, message: str, *, reattachable: bool = False, code: str = "UNKNOWN") -> None:
        super().__init__(message)
        self.reattachable = reattachable
        self.code = code


class ColabBackendProtocol(Protocol):
    def get_subscription(self) -> Dict[str, Any]: ...
    def list_runtime_specs(self) -> List[Dict[str, Any]]: ...
    def list_runtimes(self) -> List[Dict[str, Any]]: ...
    def create_runtime(self, variant: str, accelerator: str, shape: str) -> Dict[str, Any]: ...
    def get_runtime(self, runtime_name: str) -> Dict[str, Any]: ...
    def delete_runtime(self, runtime_name: str) -> Dict[str, Any]: ...
    def create_session(self, runtime_name: str, session_id: Optional[str] = None) -> str: ...
    def delete_session(self, session_name: str) -> None: ...
    def execute_code(self, session_name: str, code: str) -> Dict[str, Any]: ...
    def upload_file(self, runtime_name: str, local_path: Path, remote_abs_path: str) -> None: ...
    def write_remote_text(self, runtime_name: str, text: str, remote_abs_path: str) -> None: ...
    def download_file(self, runtime_name: str, remote_abs_path: str, local_path: Path) -> Path: ...


class MockColabBackend:
    """Deterministic local simulation backend for testing Codex + GPT-6.3 Astra workflows offline."""

    _TINY_PNG = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    )
    _TINY_MP4 = (
        b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom"
        b"\x00\x00\x00\x08freeMockAstraColabRenderMP4Payload"
    )

    def __init__(self, sandbox_root: Optional[Path] = None) -> None:
        self._tmp = None if sandbox_root else tempfile.TemporaryDirectory(prefix="mock_colab_vm_")
        self.root = Path(sandbox_root or self._tmp.name)
        self.runtimes: Dict[str, Dict[str, Any]] = {}
        self.sessions: Dict[str, str] = {}

    def get_subscription(self) -> Dict[str, Any]:
        return {"tier": "SUBSCRIPTION_TIER_PRO_PLUS"}

    def list_runtime_specs(self) -> List[Dict[str, Any]]:
        return [
            {"variant": "VARIANT_GPU", "accelerator": "T4", "shape": "SHAPE_STANDARD", "eligible": True},
            {"variant": "VARIANT_GPU", "accelerator": "L4", "shape": "SHAPE_STANDARD", "eligible": True},
            {"variant": "VARIANT_GPU", "accelerator": "A100", "shape": "SHAPE_STANDARD", "eligible": True},
            {"variant": "VARIANT_GPU", "accelerator": "G4", "shape": "SHAPE_STANDARD", "eligible": True},
            {"variant": "VARIANT_GPU", "accelerator": "H100", "shape": "SHAPE_STANDARD", "eligible": True},
            {"variant": "VARIANT_CPU", "accelerator": "NONE", "shape": "SHAPE_STANDARD", "eligible": True},
        ]

    def list_runtimes(self) -> List[Dict[str, Any]]:
        return list(self.runtimes.values())

    def create_runtime(self, variant: str, accelerator: str, shape: str) -> Dict[str, Any]:
        rt_id = f"r-mock-{accelerator.lower()}-{uuid.uuid4().hex[:6]}"
        name = f"runtimes/{rt_id}"
        vm_fs = self.root / rt_id
        (vm_fs / "content").mkdir(parents=True, exist_ok=True)
        rt = {
            "name": name,
            "runtimeSpec": {"variant": variant, "accelerator": accelerator, "shape": shape},
            "connectionInfo": {
                "url": f"https://mock-proxy.colab.google/{rt_id}",
                "token": f"mock-tok-{uuid.uuid4().hex[:10]}",
                "expireTime": "2099-01-01T00:00:00Z",
            },
            "_vm_fs": str(vm_fs),
        }
        self.runtimes[name] = rt
        return rt

    def get_runtime(self, runtime_name: str) -> Dict[str, Any]:
        if runtime_name not in self.runtimes:
            raise ColabUpstreamError(f"NOT_FOUND: {runtime_name}", code="NOT_FOUND")
        return self.runtimes[runtime_name]

    def delete_runtime(self, runtime_name: str) -> Dict[str, Any]:
        rt = self.runtimes.pop(runtime_name, None)
        if rt and "_vm_fs" in rt:
            shutil.rmtree(rt["_vm_fs"], ignore_errors=True)
        return {}

    def create_session(self, runtime_name: str, session_id: Optional[str] = None) -> str:
        if runtime_name not in self.runtimes:
            raise ColabUpstreamError(f"NOT_FOUND: {runtime_name}", code="NOT_FOUND")
        sid = session_id or f"s-{uuid.uuid4().hex[:6]}"
        sname = f"{runtime_name}/sessions/{sid}"
        self.sessions[sname] = runtime_name
        return sname

    def delete_session(self, session_name: str) -> None:
        self.sessions.pop(session_name, None)

    def _resolve_vm_path(self, runtime_name: str, remote_abs_path: str) -> Path:
        rt = self.get_runtime(runtime_name)
        base = Path(rt["_vm_fs"]).resolve()
        target = (base / remote_abs_path.lstrip("/")).resolve()
        if not target.is_relative_to(base):
            raise ValueError("Invalid simulated path")
        return target

    def write_remote_text(self, runtime_name: str, text: str, remote_abs_path: str) -> None:
        target = self._resolve_vm_path(runtime_name, remote_abs_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def upload_file(self, runtime_name: str, local_path: Path, remote_abs_path: str) -> None:
        target = self._resolve_vm_path(runtime_name, remote_abs_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(local_path, target)

    def download_file(self, runtime_name: str, remote_abs_path: str, local_path: Path) -> Path:
        src = self._resolve_vm_path(runtime_name, remote_abs_path)
        if not src.exists():
            raise ColabUpstreamError(f"Remote artifact missing: {remote_abs_path}", code="NOT_FOUND")
        local_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, local_path)
        return local_path

    def execute_code(self, session_name: str, code: str) -> Dict[str, Any]:
        runtime_name = self.sessions.get(session_name) or session_name.split("/sessions/")[0]
        rt = self.get_runtime(runtime_name)
        acc = rt["runtimeSpec"].get("accelerator", "L4")
        vm_fs = Path(rt["_vm_fs"])

        if "blender-4.2.4-linux-x64" in code and "--version" in code:
            return {
                "stdout": json.dumps(
                    {
                        "blender_bin": "/content/.colab_pool_cache/blender-4.2.4-linux-x64/blender",
                        "version": "Blender 4.2.4 LTS (Mock Headless OptiX Ready)",
                    }
                ),
                "stderr": "",
            }

        if "__READ_STATUS__" in code:
            for line in code.splitlines():
                if "STATUS_PATH=" in line:
                    rel_status = line.split("STATUS_PATH=", 1)[1].strip().strip("'\"")
                    local_status = vm_fs / rel_status.lstrip("/")
                    if local_status.exists():
                        return {"stdout": local_status.read_text(encoding="utf-8"), "stderr": ""}
            return {"stdout": json.dumps({"state": "PENDING"}), "stderr": ""}

        if "_daemon_runner.py" in code or "_video_daemon.py" in code:
            m_dir = re.search(r"job_dir\s*=\s*pathlib\.Path\(['\"]([^'\"]+)['\"]\)", code)
            m_job = re.search(r"['\"]job_id['\"]\s*:\s*['\"]([^'\"]+)['\"]", code)
            remote_job_dir = m_dir.group(1) if m_dir else "/content/jobs/mock_job"
            job_id = m_job.group(1) if m_job else "mock_job"
            local_job_dir = vm_fs / remote_job_dir.lstrip("/")
            frames_dir = local_job_dir / "frames"
            frames_dir.mkdir(parents=True, exist_ok=True)

            is_mp4 = bool(
                re.search(r"output_format\s*=\s*\\?['\"]MP4\\?['\"]", code)
                or "_video_daemon.py" in code
            )
            frame_png = frames_dir / "frame_000001.png"
            frame_png.write_bytes(self._TINY_PNG)

            status_payload: Dict[str, Any] = {
                "job_id": job_id,
                "state": "SUCCEEDED",
                "completed_frames": 1,
                "total_frames": 1,
                "progress_pct": 100.0,
                "elapsed_sec": 1.42,
                "gpu_info": f"[ASTRA_POOL_GPU_HOOK] engine=CYCLES backend=OPTIX:NVIDIA_{acc}",
            }
            if is_mp4:
                out_rel = f"{remote_job_dir}/output.mp4"
                (local_job_dir / "output.mp4").write_bytes(self._TINY_MP4)
                status_payload["artifact_path"] = out_rel
                status_payload["preview_frame_path"] = f"{remote_job_dir}/frames/frame_000001.png"
            else:
                out_rel = f"{remote_job_dir}/frames/frame_000001.png"
                status_payload["artifact_path"] = out_rel

            (local_job_dir / "status.json").write_text(
                json.dumps(status_payload, ensure_ascii=False), encoding="utf-8"
            )
            return {
                "stdout": json.dumps(
                    {"job_id": job_id, "pid": 42420, "status_file": f"{remote_job_dir}/status.json"}
                ),
                "stderr": "",
            }

        return {"stdout": "OK", "stderr": ""}
