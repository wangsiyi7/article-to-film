"""End-to-End Verification Suite for Colab 1,000-CU Render Pool & Codex MCP Server."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from colab_astra_pool.client import MockColabBackend
from colab_astra_pool.ledger import ComputeUnitLedger
from colab_astra_pool.pool import ColabRenderPool


SAMPLE_ASTRA_BPY_SCRIPT = """
import bpy
bpy.ops.mesh.primitive_monkey_add(size=2.0, location=(0, 0, 1))
bpy.ops.object.shade_smooth()
"""


class ColabAstraPoolMVPTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="astra_pool_test_")
        self.tmp_path = Path(self.tmp.name)
        self.ledger = ComputeUnitLedger(
            db_path=self.tmp_path / "ledger.db",
            initial_cu=1000.0,
            reserve_floor_cu=80.0,
        )
        self.backend = MockColabBackend(sandbox_root=self.tmp_path / "mock_vms")
        self.pool = ColabRenderPool(
            backend=self.backend,
            ledger=self.ledger,
            workspace_output_dir=self.tmp_path / "renders",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_workload_microarchitecture_routing_and_warm_reuse(self) -> None:
        acq_blender = self.pool.acquire_worker(workload="blender_final", max_cu_budget=10.0)
        self.assertFalse(acq_blender["reused_warm_runtime"])
        self.assertEqual(acq_blender["worker"]["accelerator"], "L4")
        self.assertAlmostEqual(acq_blender["worker"]["cu_rate_per_hour"], 1.75)

        wid = acq_blender["worker"]["worker_id"]
        self.pool.release_worker(worker_id=wid, teardown=False)
        reused = self.pool.acquire_worker(workload="blender_final", max_cu_budget=10.0, reuse_warm=True)
        self.assertTrue(reused["reused_warm_runtime"])
        self.assertEqual(reused["worker"]["worker_id"], wid)

        acq_dit = self.pool.acquire_worker(workload="ai_video_dit", max_cu_budget=25.0, reuse_warm=False)
        self.assertEqual(acq_dit["worker"]["accelerator"], "A100")

    def test_budget_circuit_breaker_protects_reserve_floor(self) -> None:
        with self.assertRaises(RuntimeError) as ctx:
            self.pool.acquire_worker(workload="ai_video_dit", max_cu_budget=950.0)
        self.assertIn("Budget circuit breaker triggered", str(ctx.exception))

    def test_two_stage_astra_blender_closed_loop_and_teardown(self) -> None:
        # Stage A: single-frame PNG preview -> auto-routes to T4 (~1.10 CU/h)
        sub_preview = self.pool.submit_blender_job(
            bpy_code=SAMPLE_ASTRA_BPY_SCRIPT,
            samples=32,
            res_x=960,
            res_y=540,
            frame_start=1,
            frame_end=1,
            output_format="PNG",
        )
        self.assertEqual(sub_preview["accelerator"], "T4")
        polled_preview = self.pool.poll_job(sub_preview["job_id"])
        self.assertEqual(polled_preview["state"], "SUCCEEDED")
        self.assertEqual(len(polled_preview["local_artifacts"]), 1)
        self.assertTrue(polled_preview["local_artifacts"][0].endswith(".png"))
        self.assertTrue(Path(polled_preview["local_artifacts"][0]).exists())

        # Stage B: multi-runtime sharded MP4 animation across 2 L4 GPUs
        sharded = self.pool.shard_blender_animation(
            frame_start=1,
            frame_end=48,
            shard_count=2,
            bpy_code=SAMPLE_ASTRA_BPY_SCRIPT,
            samples=128,
            total_cu_budget=20.0,
        )
        self.assertEqual(sharded["shard_count"], 2)
        for shard in sharded["shards"]:
            self.assertEqual(shard["accelerator"], "L4")
            p = self.pool.poll_job(shard["job_id"])
            self.assertEqual(p["state"], "SUCCEEDED")
            self.assertTrue(any(a.endswith(".mp4") for a in p["local_artifacts"]))

        # Final Teardown settles CU ledger and leaves zero zombie runtimes
        rel = self.pool.release_worker(teardown_all=True)
        self.assertEqual(rel["budget"]["active_worker_count"], 0)
        self.assertGreater(rel["budget"]["settled_burned_cu"], 0.0)
        self.assertEqual(len(self.backend.list_runtimes()), 0)

    def test_codex_mcp_stdio_jsonrpc_handshake_and_tool_execution(self) -> None:
        env = dict(
            os.environ,
            COLAB_POOL_MOCK="1",
            COLAB_POOL_HOME=str(self.tmp_path / "mcp_home"),
            COLAB_LOCAL_RENDER_DIR=str(self.tmp_path / "mcp_renders"),
            COLAB_INITIAL_CU="1000.0",
        )
        proc = subprocess.Popen(
            [sys.executable, str(ROOT_DIR / "colab_pool_mcp.py")],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
        assert proc.stdin and proc.stdout and proc.stderr

        def rpc(req: dict) -> dict:
            proc.stdin.write(json.dumps(req) + "\n")
            proc.stdin.flush()
            line = proc.stdout.readline()
            return json.loads(line)

        try:
            init_resp = rpc(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {"protocolVersion": "2025-06-18", "capabilities": {}},
                }
            )
            self.assertEqual(init_resp["result"]["serverInfo"]["name"], "colab-astra-render-pool")

            tools_resp = rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            tool_names = {t["name"] for t in tools_resp["result"]["tools"]}
            self.assertEqual(
                tool_names,
                {
                    "pool_status",
                    "acquire_worker",
                    "submit_blender_job",
                    "submit_video_job",
                    "poll_job",
                    "shard_blender_animation",
                    "release_worker",
                },
            )

            job_resp = rpc(
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "submit_blender_job",
                        "arguments": {
                            "bpy_code": SAMPLE_ASTRA_BPY_SCRIPT,
                            "output_format": "MP4",
                            "frame_start": 1,
                            "frame_end": 12,
                        },
                    },
                }
            )
            self.assertFalse(job_resp["result"]["isError"])
            job_id = job_resp["result"]["structuredContent"]["job_id"]

            poll_resp = rpc(
                {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {"name": "poll_job", "arguments": {"job_id": job_id}},
                }
            )
            sc = poll_resp["result"]["structuredContent"]
            self.assertEqual(sc["state"], "SUCCEEDED")
            self.assertTrue(Path(sc["local_artifacts"][0]).exists())

            rel_resp = rpc(
                {
                    "jsonrpc": "2.0",
                    "id": 5,
                    "method": "tools/call",
                    "params": {"name": "release_worker", "arguments": {"teardown_all": True}},
                }
            )
            self.assertEqual(rel_resp["result"]["structuredContent"]["budget"]["active_worker_count"], 0)
        finally:
            proc.stdin.close()
            proc.stdout.close()
            proc.stderr.close()
            proc.wait(timeout=10)


if __name__ == "__main__":
    unittest.main()
