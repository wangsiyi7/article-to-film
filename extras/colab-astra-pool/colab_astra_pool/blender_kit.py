"""Headless Blender 4.2 LTS & Detached GPU Render Supervisor Payloads for Colab Runtimes.

Solves two critical mismatches between GPT-6.3 Astra and Google Colab:
1. Cold Colab VMs lack Blender 4.x and default Cycles to CPU in headless mode; our
   bootstrapper installs/caches Blender 4.2 LTS and enforces Cycles OPTIX -> CUDA GPU
   rendering (disabling CPU tile stealing) or EEVEE Next headless EGL.
2. Colab's `execute_code` drops SSE streams around 300-600 seconds; our detached
   supervisor launches rendering in a background session (`start_new_session=True`)
   and writes atomic frame-level progress JSON to `/content/jobs/<job_id>/status.json`.
"""

from __future__ import annotations

import json
from typing import Optional


BLENDER_VERSION = "4.2.4"
BLENDER_TARBALL_URL = (
    f"https://download.blender.org/release/Blender4.2/blender-{BLENDER_VERSION}-linux-x64.tar.xz"
)


def build_blender_bootstrap_code(cache_dir: str = "/content/.colab_pool_cache") -> str:
    """Idempotent Python snippet executed on Colab to install/verify Blender 4.2 LTS + ffmpeg."""
    return f"""
import os, subprocess, shutil, pathlib

cache_root = pathlib.Path({cache_dir!r})
cache_root.mkdir(parents=True, exist_ok=True)
blender_dir = cache_root / "blender-{BLENDER_VERSION}-linux-x64"
blender_bin = blender_dir / "blender"

if not blender_bin.exists():
    tar_path = cache_root / "blender.tar.xz"
    subprocess.run(
        ["apt-get", "update", "-qq"],
        check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    subprocess.run(
        ["apt-get", "install", "-y", "-qq", "libxi6", "libxxf86vm1", "libxfixes3",
         "libxrender1", "libgl1", "libegl1", "libxkbcommon0", "libsm6", "ffmpeg", "xz-utils"],
        check=True
    )
    subprocess.run(
        ["curl", "-fL", "--retry", "3", "-o", str(tar_path), {BLENDER_TARBALL_URL!r}],
        check=True
    )
    subprocess.run(["tar", "-xf", str(tar_path), "-C", str(cache_root)], check=True)
    tar_path.unlink(missing_ok=True)

ver = subprocess.check_output([str(blender_bin), "--version"], text=True).splitlines()[0]
print(json.dumps({{"blender_bin": str(blender_bin), "version": ver}}) if "json" in dir() else ver)
""".strip()


def build_blender_gpu_hook_script(
    engine: str = "CYCLES",
    samples: int = 128,
    res_x: int = 1920,
    res_y: int = 1080,
    fps: int = 24,
    use_denoising: bool = True,
) -> str:
    """Injected into `blender -b ... -P gpu_hook.py` after scene/script load to lock GPU settings."""
    return f"""
import bpy

scene = bpy.context.scene
scene.render.engine = {engine!r}
scene.render.resolution_x = {int(res_x)}
scene.render.resolution_y = {int(res_y)}
scene.render.resolution_percentage = 100
scene.render.fps = {int(fps)}
scene.render.image_settings.file_format = 'PNG'

gpu_backend_selected = "CPU_FALLBACK"

if scene.render.engine == 'CYCLES':
    scene.cycles.samples = {int(samples)}
    scene.cycles.use_denoising = {bool(use_denoising)!r}
    prefs = bpy.context.preferences
    cprefs = prefs.addons['cycles'].preferences

    # Prefer hardware RT cores (OPTIX on L4 / G4 / T4), gracefully fall back to CUDA
    for backend in ('OPTIX', 'CUDA'):
        try:
            cprefs.compute_device_type = backend
            cprefs.get_devices()
            gpu_devices = [d for d in cprefs.devices if d.type != 'CPU']
            if gpu_devices:
                for d in cprefs.devices:
                    # Disable CPU device so slow CPU threads do not bottleneck final GPU tiles
                    d.use = (d.type != 'CPU')
                scene.cycles.device = 'GPU'
                gpu_backend_selected = f"{{backend}}:{{','.join(d.name for d in gpu_devices)}}"
                break
        except Exception as exc:
            continue

print(f"[ASTRA_POOL_GPU_HOOK] engine={{scene.render.engine}} backend={{gpu_backend_selected}} res={res_x}x{res_y} samples={samples}", flush=True)
""".strip()


def build_detached_blender_launcher_code(
    *,
    job_id: str,
    remote_job_dir: str,
    blender_bin: str,
    blend_file: Optional[str],
    user_bpy_script: Optional[str],
    gpu_hook_script: str,
    frame_start: int,
    frame_end: int,
    output_format: str,
    fps: int = 24,
) -> str:
    """Generates Python code executed via `execute_code` that spawns a detached render daemon.

    Returns immediately (<1s) with PID and status path, completely avoiding Colab's
    300-second SSE stream timeout while rendering animations or heavy Cycles frames.
    """
    runner_script = f"""
import json, os, re, subprocess, time, pathlib

job_dir = pathlib.Path({remote_job_dir!r})
frames_dir = job_dir / "frames"
frames_dir.mkdir(parents=True, exist_ok=True)
status_path = job_dir / "status.json"
log_path = job_dir / "render.log"

frame_start = {int(frame_start)}
frame_end = {int(frame_end)}
total_frames = max(1, frame_end - frame_start + 1)
output_format = {output_format.upper()!r}
started_at = time.time()

def write_status(state, current_frame=0, extra=None):
    payload = {{
        "job_id": {job_id!r},
        "state": state,
        "frame_start": frame_start,
        "frame_end": frame_end,
        "completed_frames": current_frame,
        "total_frames": total_frames,
        "progress_pct": round(min(100.0, (current_frame / total_frames) * 100.0), 1),
        "elapsed_sec": round(time.time() - started_at, 2),
        "updated_at": time.time(),
    }}
    if extra:
        payload.update(extra)
    tmp = status_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    tmp.replace(status_path)

cmd = [{blender_bin!r}, "-b"]
if {blend_file!r}:
    cmd.append({blend_file!r})
if {user_bpy_script!r}:
    cmd.extend(["-P", {user_bpy_script!r}])
cmd.extend([
    "-P", {gpu_hook_script!r},
    "-o", str(frames_dir / "frame_######"),
    "-s", str(frame_start),
    "-e", str(frame_end),
    "-a",
])

write_status("RUNNING", 0, {{"cmd": cmd}})
completed = 0
gpu_backend = "UNKNOWN"

try:
    with open(log_path, "w", encoding="utf-8") as lf:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        for line in proc.stdout:
            lf.write(line)
            lf.flush()
            if "[ASTRA_POOL_GPU_HOOK]" in line:
                gpu_backend = line.strip()
            if "Saved:" in line:
                completed += 1
                write_status("RUNNING", completed, {{"gpu_info": gpu_backend, "last_line": line.strip()}})
        rc = proc.wait()

    if rc != 0:
        write_status("FAILED", completed, {{"return_code": rc, "gpu_info": gpu_backend}})
    else:
        rendered_pngs = sorted(frames_dir.glob("frame_*.png"))
        if not rendered_pngs:
            write_status("FAILED", 0, {{"error": "Blender exited 0 but produced no PNG frames."}})
        elif output_format == "MP4":
            mp4_out = job_dir / "output.mp4"
            ff_cmd = [
                "ffmpeg", "-y", "-framerate", str({int(fps)}),
                "-start_number", str(frame_start),
                "-i", str(frames_dir / "frame_%06d.png"),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                str(mp4_out)
            ]
            subprocess.run(ff_cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            write_status("SUCCEEDED", len(rendered_pngs), {{
                "gpu_info": gpu_backend,
                "artifact_path": str(mp4_out),
                "preview_frame_path": str(rendered_pngs[len(rendered_pngs) // 2]),
            }})
        else:
            write_status("SUCCEEDED", len(rendered_pngs), {{
                "gpu_info": gpu_backend,
                "artifact_path": str(rendered_pngs[-1]),
                "all_frames": [str(p) for p in rendered_pngs],
            }})
except Exception as exc:
    write_status("FAILED", completed, {{"error": str(exc)}})
""".strip()

    return f"""
import json, pathlib, subprocess, sys

job_dir = pathlib.Path({remote_job_dir!r})
job_dir.mkdir(parents=True, exist_ok=True)
daemon_py = job_dir / "_daemon_runner.py"
daemon_py.write_text({runner_script!r}, encoding="utf-8")

proc = subprocess.Popen(
    [sys.executable, str(daemon_py)],
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
    start_new_session=True,
)
print(json.dumps({{"job_id": {job_id!r}, "pid": proc.pid, "status_file": str(job_dir / "status.json")}}))
""".strip()


def build_detached_video_launcher_code(
    *,
    job_id: str,
    remote_job_dir: str,
    script_path: str,
    expected_output_path: str,
) -> str:
    """Spawns a detached Python / PyTorch / FFmpeg video synthesis job on Colab."""
    runner_script = f"""
import json, os, subprocess, sys, time, pathlib

job_dir = pathlib.Path({remote_job_dir!r})
status_path = job_dir / "status.json"
log_path = job_dir / "video_job.log"
started_at = time.time()

def write_status(state, pct=0.0, extra=None):
    payload = {{
        "job_id": {job_id!r},
        "state": state,
        "progress_pct": pct,
        "elapsed_sec": round(time.time() - started_at, 2),
        "updated_at": time.time(),
    }}
    if extra:
        payload.update(extra)
    tmp = status_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    tmp.replace(status_path)

write_status("RUNNING", 5.0)
env = dict(os.environ, ASTRA_JOB_DIR=str(job_dir), ASTRA_OUTPUT_PATH={expected_output_path!r})
try:
    with open(log_path, "w", encoding="utf-8") as lf:
        proc = subprocess.Popen(
            [sys.executable, {script_path!r}],
            cwd=str(job_dir),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        for line in proc.stdout:
            lf.write(line)
            lf.flush()
            if "PROGRESS:" in line:
                try:
                    pct = float(line.split("PROGRESS:", 1)[1].strip().rstrip("%"))
                    write_status("RUNNING", pct, {{"last_line": line.strip()}})
                except ValueError:
                    pass
        rc = proc.wait()

    out_p = pathlib.Path({expected_output_path!r})
    if rc == 0 and out_p.exists():
        write_status("SUCCEEDED", 100.0, {{"artifact_path": str(out_p)}})
    else:
        write_status("FAILED", 0.0, {{"return_code": rc, "missing_output": not out_p.exists()}})
except Exception as exc:
    write_status("FAILED", 0.0, {{"error": str(exc)}})
""".strip()

    return f"""
import json, pathlib, subprocess, sys

job_dir = pathlib.Path({remote_job_dir!r})
job_dir.mkdir(parents=True, exist_ok=True)
daemon_py = job_dir / "_video_daemon.py"
daemon_py.write_text({runner_script!r}, encoding="utf-8")

proc = subprocess.Popen(
    [sys.executable, str(daemon_py)],
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
    start_new_session=True,
)
print(json.dumps({{"job_id": {job_id!r}, "pid": proc.pid, "status_file": str(job_dir / "status.json")}}))
""".strip()
