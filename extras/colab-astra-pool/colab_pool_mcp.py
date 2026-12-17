#!/usr/bin/env python3
"""Codex Stdio MCP Server Component for the 1,000-CU Google Colab Render Pool.

Designed for OpenAI Codex CLI (`0.174.0+`) running GPT-6.3 Astra (`gpt-6.3-astra`).
Supports both newline-delimited JSON-RPC 2.0 (MCP 2025-06-18 stdio transport) and
`Content-Length` framed JSON-RPC messages, with zero third-party SDK dependencies.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import traceback
from typing import Any, Dict, Optional

from colab_astra_pool.pool import ColabRenderPool


SERVER_INFO = {
    "name": "colab-astra-render-pool",
    "version": "0.1.0",
}

MCP_TOOLS = [
    {
        "name": "pool_status",
        "description": (
            "Inspect the 1,000 Google Colab Compute Units (CU) pool ledger (remaining CU, "
            "spendable CU above safety reserve, hourly burn rate), active GPU workers, and "
            "auto-reap any expired/over-budget runtimes."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "sync_cli_balance": {
                    "type": "boolean",
                    "description": "[OFFLINE SIMULATION] If true, calibrates remaining CU from local `colab usage` CLI.",
                    "default": False,
                }
            },
        },
    },
    {
        "name": "acquire_worker",
        "description": (
            "Acquire or reuse a warm Colab GPU runtime routed by workload microarchitecture: "
            "'blender_preview' -> T4 (~1.1 CU/h), 'blender_final' -> L4 (~1.75 CU/h, Ada RT Cores + NVENC), "
            "'ai_video_dit' -> A100/H100 Tensor Cores. Enforces CU budget circuit breaker and lease TTL."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "workload": {
                    "type": "string",
                    "enum": ["blender_preview", "blender_final", "blender_heavy_vram", "ai_video_dit", "ffmpeg_encode"],
                    "default": "blender_final",
                },
                "preferred_accelerator": {
                    "type": "string",
                    "description": "[OFFLINE SIMULATION] Optional explicit override (T4, L4, G4, A100, H100, CPU).",
                },
                "max_cu_budget": {
                    "type": "number",
                    "description": "[OFFLINE SIMULATION] Hard Compute Unit cap for this worker lease.",
                    "default": 15.0,
                },
                "idle_ttl_sec": {
                    "type": "integer",
                    "description": "[OFFLINE SIMULATION] Auto-teardown TTL in seconds if left idle.",
                    "default": 1800,
                },
                "reuse_warm": {
                    "type": "boolean",
                    "description": "[OFFLINE SIMULATION] Reuse an idle warm runtime in the pool via an isolated session if available.",
                    "default": True,
                },
            },
        },
    },
    {
        "name": "submit_blender_job",
        "description": (
            "Render a Blender 4.2 LTS scene or GPT-6.3 Astra procedural `bpy` Python script on a Colab GPU. "
            "Uploads `.blend`/scripts out-of-band via Jupyter ConnectionInfo HTTP proxy (never bloating context), "
            "activates Cycles OPTIX/CUDA hardware raytracing, and runs asynchronously in a detached daemon "
            "(immune to Colab's 300s execute_code stream timeout)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "worker_id": {"type": "string", "description": "[OFFLINE SIMULATION] Optional pre-acquired worker_id."},
                "bpy_code": {"type": "string", "description": "[OFFLINE SIMULATION] Inline Blender Python (`import bpy ...`) scene builder script."},
                "bpy_script_path": {"type": "string", "description": "[OFFLINE SIMULATION] Local path to a `.py` Blender script."},
                "blend_file_path": {"type": "string", "description": "[OFFLINE SIMULATION] Optional local path to a `.blend` file."},
                "engine": {"type": "string", "enum": ["CYCLES", "BLENDER_EEVEE_NEXT"], "default": "CYCLES"},
                "samples": {"type": "integer", "default": 64},
                "res_x": {"type": "integer", "default": 1280},
                "res_y": {"type": "integer", "default": 720},
                "frame_start": {"type": "integer", "default": 1},
                "frame_end": {"type": "integer", "default": 1},
                "fps": {"type": "integer", "default": 24},
                "output_format": {"type": "string", "enum": ["PNG", "MP4"], "default": "PNG"},
                "max_cu_budget": {"type": "number", "default": 10.0},
            },
        },
    },
    {
        "name": "submit_video_job",
        "description": (
            "Run an asynchronous AI video generation (PyTorch DiT / Diffusion) or procedural video "
            "(MoviePy / FFmpeg) job on a pooled Colab GPU without 300s stream timeouts."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "worker_id": {"type": "string"},
                "python_code": {"type": "string", "description": "[OFFLINE SIMULATION] Python script writing final video to `os.environ['ASTRA_OUTPUT_PATH']`."},
                "script_path": {"type": "string", "description": "[OFFLINE SIMULATION] Local path to Python video generation script."},
                "asset_paths": {"type": "array", "items": {"type": "string"}, "description": "[OFFLINE SIMULATION] Optional local asset paths to upload."},
                "output_filename": {"type": "string", "default": "output.mp4"},
                "workload": {"type": "string", "enum": ["ai_video_dit", "ffmpeg_encode"], "default": "ai_video_dit"},
                "max_cu_budget": {"type": "number", "default": 20.0},
            },
        },
    },
    {
        "name": "poll_job",
        "description": (
            "Non-blocking progress check for a Blender or video job. When state reaches 'SUCCEEDED', "
            "automatically streams rendered `.png` preview frames or `.mp4` video back into the local "
            "Codex `./renders/<job_id>/` directory so GPT-6.3 Astra can visually inspect the output."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "job_id": {"type": "string"},
                "auto_download": {"type": "boolean", "default": True},
            },
            "required": ["job_id"],
        },
    },
    {
        "name": "shard_blender_animation",
        "description": (
            "Parallelize a multi-frame Blender animation across N pooled L4 GPU workers by frame range, "
            "enforcing an aggregate Compute Unit budget cap."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "frame_start": {"type": "integer"},
                "frame_end": {"type": "integer"},
                "shard_count": {"type": "integer", "default": 2},
                "bpy_code": {"type": "string"},
                "bpy_script_path": {"type": "string"},
                "blend_file_path": {"type": "string"},
                "engine": {"type": "string", "enum": ["CYCLES", "BLENDER_EEVEE_NEXT"], "default": "CYCLES"},
                "samples": {"type": "integer", "default": 128},
                "res_x": {"type": "integer", "default": 1920},
                "res_y": {"type": "integer", "default": 1080},
                "fps": {"type": "integer", "default": 24},
                "total_cu_budget": {"type": "number", "default": 24.0},
            },
            "required": ["frame_start", "frame_end"],
        },
    },
    {
        "name": "release_worker",
        "description": (
            "Release a worker back to the warm pool (`teardown=false`) or immediately delete the Colab "
            "runtime VM (`teardown=true` / `teardown_all=true`) to stop Compute Unit consumption and settle the ledger."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "worker_id": {"type": "string"},
                "teardown": {"type": "boolean", "default": True},
                "teardown_all": {"type": "boolean", "default": False},
            },
        },
    },
]


class MCPStdioServer:
    """Dual-framing (newline JSON-RPC & Content-Length) MCP stdio server for Codex CLI."""

    def __init__(self, pool: ColabRenderPool) -> None:
        self.pool = pool
        self._use_content_length = False

    def _dispatch_tool(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if name == "pool_status":
            return self.pool.pool_status(**args)
        if name == "acquire_worker":
            return self.pool.acquire_worker(**args)
        if name == "submit_blender_job":
            return self.pool.submit_blender_job(**args)
        if name == "submit_video_job":
            return self.pool.submit_video_job(**args)
        if name == "poll_job":
            return self.pool.poll_job(**args)
        if name == "shard_blender_animation":
            return self.pool.shard_blender_animation(**args)
        if name == "release_worker":
            return self.pool.release_worker(**args)
        raise ValueError(f"Unknown tool: {name}")

    def handle_rpc(self, msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        method = msg.get("method", "")
        msg_id = msg.get("id")
        params = msg.get("params") or {}

        # Notifications (no id) require no response
        if msg_id is None:
            return None

        if method == "initialize":
            client_proto = params.get("protocolVersion", "2025-06-18")
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": client_proto,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": SERVER_INFO,
                },
            }

        if method == "ping":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {}}

        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": MCP_TOOLS}}

        if method == "tools/call":
            tname = params.get("name", "")
            targs = params.get("arguments") or {}
            try:
                payload = self._dispatch_tool(tname, targs)
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}],
                        "structuredContent": payload,
                        "isError": False,
                    },
                }
            except Exception as exc:
                err_payload = {
                    "error": str(exc),
                    "tool": tname,
                    "trace": traceback.format_exc(limit=4),
                }
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(err_payload, ensure_ascii=False, indent=2)}],
                        "isError": True,
                    },
                }

        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    def _read_message(self) -> Optional[Dict[str, Any]]:
        while True:
            line = sys.stdin.buffer.readline()
            if not line:
                return None
            stripped = line.strip()
            if not stripped:
                continue

            if stripped.lower().startswith(b"content-length:"):
                self._use_content_length = True
                length = int(stripped.split(b":", 1)[1].strip())
                # Consume remaining headers up to blank line
                while True:
                    hdr = sys.stdin.buffer.readline()
                    if not hdr or hdr in (b"\r\n", b"\n"):
                        break
                body = sys.stdin.buffer.read(length)
                return json.loads(body.decode("utf-8"))

            # Standard MCP stdio newline-delimited JSON-RPC
            return json.loads(stripped.decode("utf-8"))

    def _write_message(self, payload: Dict[str, Any]) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if self._use_content_length:
            header = f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii")
            sys.stdout.buffer.write(header + raw)
        else:
            sys.stdout.buffer.write(raw + b"\n")
        sys.stdout.buffer.flush()

    def serve_forever(self) -> None:
        while True:
            msg = self._read_message()
            if msg is None:
                break
            resp = self.handle_rpc(msg)
            if resp is not None:
                self._write_message(resp)


def main() -> None:
    parser = argparse.ArgumentParser(description="Offline render queue simulation")
    parser.add_argument("--mock", action="store_true", help="Run against local deterministic MockColabBackend")
    parser.add_argument("--status", action="store_true", help="Print current 1000-CU pool status JSON and exit")
    parser.add_argument("--reap", action="store_true", help="Reap expired/over-budget Colab workers and exit")
    parser.add_argument("--calibrate-cu", type=float, default=None, help="Set exact remaining Compute Unit balance")
    args = parser.parse_args()

    if args.mock:
        os.environ["COLAB_POOL_MOCK"] = "1"

    pool = ColabRenderPool()
    if args.calibrate_cu is not None:
        pool.ledger.calibrate_balance(args.calibrate_cu)
        print(json.dumps(pool.pool_status(), indent=2, ensure_ascii=False))
        return

    if args.reap:
        print(json.dumps({"reaped": pool.reap_stale_workers()}, indent=2, ensure_ascii=False))
        return

    if args.status:
        print(json.dumps(pool.pool_status(sync_cli_balance=True), indent=2, ensure_ascii=False))
        return

    MCPStdioServer(pool).serve_forever()


if __name__ == "__main__":
    main()
