"""1,000 Compute Units (CU) Budget Ledger, Hardware Router, and Lease Manager.

Tracks Colab Compute Unit consumption across active runtimes, enforces reserve
circuit breakers so GPT-6.3 Astra's 24-hour Persistent Mode cannot accidentally
drain all 1,000 units, and routes workloads to microarchitecturally optimal GPUs.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
from contextlib import closing
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple


# Empirical late-2026 Colab Compute Unit hourly burn rates (CU / hour).
# Rates reflect conservative late-Oct/Dec 2026 measurements so budget guards fail safe.
ACCELERATOR_CU_RATES: Dict[str, float] = {
    "CPU": 0.08,
    "CPU_HIGHMEM": 0.15,
    "T4": 1.10,          # Turing (16GB VRAM, 1st-gen RT cores) -> Lookdev / single-frame preview
    "T4_HIGHMEM": 1.28,
    "L4": 1.75,          # Ada Lovelace (24GB VRAM, 3rd-gen RT cores + AV1 NVENC) -> Best Blender Cycles/EEVEE & Video ROI
    "V5E1": 2.92,        # TPU v5e-1
    "V6E1": 4.08,        # TPU v6e-1
    "A100": 6.15,        # Ampere (40GB/80GB Tensor Core, NO hardware RT cores) -> DiT / Diffusion AI Video inference
    "A100_HIGHMEM": 8.88,
    "G4": 9.50,          # RTX PRO 6000 Blackwell (4th-gen RT cores, Pro+ tier) -> Heavy >24GB VRAM Blender scenes
    "H100": 18.05,       # Hopper (80GB Tensor Core, NO hardware RT cores) -> Ultra-heavy multi-modal / DiT video synthesis
}


# Workload-aware fallback chains:
# - Blender raytracing prioritizes RT-core GPUs (L4 / G4 / T4) and avoids wasting A100/H100 CU.
# - AI Video Diffusion / DiT prioritizes high memory-bandwidth Tensor Core GPUs (A100 / H100 / L4).
WORKLOAD_ROUTING_TABLE: Dict[str, List[Tuple[str, str, str]]] = {
    "blender_preview": [
        ("VARIANT_GPU", "T4", "SHAPE_STANDARD"),
        ("VARIANT_GPU", "L4", "SHAPE_STANDARD"),
    ],
    "blender_final": [
        ("VARIANT_GPU", "L4", "SHAPE_STANDARD"),
        ("VARIANT_GPU", "G4", "SHAPE_STANDARD"),
        ("VARIANT_GPU", "T4", "SHAPE_STANDARD"),
    ],
    "blender_heavy_vram": [
        ("VARIANT_GPU", "G4", "SHAPE_STANDARD"),
        ("VARIANT_GPU", "L4", "SHAPE_STANDARD"),
        ("VARIANT_GPU", "A100", "SHAPE_STANDARD"),
    ],
    "ai_video_dit": [
        ("VARIANT_GPU", "A100", "SHAPE_STANDARD"),
        ("VARIANT_GPU", "H100", "SHAPE_STANDARD"),
        ("VARIANT_GPU", "L4", "SHAPE_STANDARD"),
    ],
    "ffmpeg_encode": [
        ("VARIANT_GPU", "L4", "SHAPE_STANDARD"),
        ("VARIANT_GPU", "T4", "SHAPE_STANDARD"),
        ("VARIANT_CPU", "NONE", "SHAPE_STANDARD"),
    ],
}


def spec_rate_key(variant: str, accelerator: str, shape: str) -> str:
    if variant == "VARIANT_CPU" or accelerator in ("NONE", "", None):
        return "CPU_HIGHMEM" if "HIGHMEM" in shape else "CPU"
    acc = accelerator.upper()
    if "HIGHMEM" in shape and f"{acc}_HIGHMEM" in ACCELERATOR_CU_RATES:
        return f"{acc}_HIGHMEM"
    return acc if acc in ACCELERATOR_CU_RATES else "L4"


def estimate_cu_rate(variant: str, accelerator: str, shape: str) -> float:
    return ACCELERATOR_CU_RATES[spec_rate_key(variant, accelerator, shape)]


@dataclass
class WorkerLease:
    worker_id: str
    runtime_name: str
    session_name: str
    variant: str
    accelerator: str
    shape: str
    cu_rate_per_hour: float
    workload: str
    created_at: float
    last_active_at: float
    lease_expires_at: float
    max_cu_budget: float
    blender_bootstrapped: bool = False
    status: str = "IDLE"  # IDLE | BUSY | RELEASED


class ComputeUnitLedger:
    """Persistent SQLite ledger managing the 1,000 CU pool, leases, and jobs."""

    def __init__(
        self,
        db_path: Optional[Path] = None,
        initial_cu: Optional[float] = None,
        reserve_floor_cu: Optional[float] = None,
    ) -> None:
        default_dir = Path(os.environ.get("COLAB_POOL_HOME", Path.cwd() / ".simulation"))
        if db_path is None:
            default_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = Path(db_path) if db_path else default_dir / "pool_state.db"
        self.initial_cu = float(
            initial_cu if initial_cu is not None else os.environ.get("COLAB_INITIAL_CU", "1000.0")
        )
        self.reserve_floor_cu = float(
            reserve_floor_cu
            if reserve_floor_cu is not None
            else os.environ.get("COLAB_RESERVE_FLOOR_CU", "80.0")
        )
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with closing(self._connect()) as conn, conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS account_ledger (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    total_allocated_cu REAL NOT NULL,
                    settled_burned_cu REAL NOT NULL DEFAULT 0.0,
                    reserve_floor_cu REAL NOT NULL DEFAULT 80.0,
                    calibrated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS workers (
                    worker_id TEXT PRIMARY KEY,
                    runtime_name TEXT NOT NULL,
                    session_name TEXT NOT NULL,
                    variant TEXT NOT NULL,
                    accelerator TEXT NOT NULL,
                    shape TEXT NOT NULL,
                    cu_rate_per_hour REAL NOT NULL,
                    workload TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    last_active_at REAL NOT NULL,
                    lease_expires_at REAL NOT NULL,
                    max_cu_budget REAL NOT NULL,
                    blender_bootstrapped INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'IDLE',
                    released_at REAL
                );

                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    worker_id TEXT NOT NULL,
                    job_type TEXT NOT NULL,
                    remote_job_dir TEXT NOT NULL,
                    remote_output_path TEXT NOT NULL,
                    local_output_dir TEXT NOT NULL,
                    submitted_at REAL NOT NULL,
                    state TEXT NOT NULL DEFAULT 'RUNNING',
                    meta_json TEXT NOT NULL DEFAULT '{}'
                );
                """
            )
            row = conn.execute("SELECT id FROM account_ledger WHERE id = 1").fetchone()
            if not row:
                conn.execute(
                    """
                    INSERT INTO account_ledger (id, total_allocated_cu, settled_burned_cu, reserve_floor_cu, calibrated_at)
                    VALUES (1, ?, 0.0, ?, ?)
                    """,
                    (self.initial_cu, self.reserve_floor_cu, time.time()),
                )


    def calibrate_balance(self, exact_remaining_cu: float) -> None:
        """Reset ledger baseline to an exact remaining CU balance."""
        now = time.time()
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                UPDATE account_ledger
                SET total_allocated_cu = ?, settled_burned_cu = 0.0, calibrated_at = ?
                WHERE id = 1
                """,
                (float(exact_remaining_cu), now),
            )

    def list_active_workers(self) -> List[WorkerLease]:
        with closing(self._connect()) as conn, conn:
            rows = conn.execute(
                "SELECT * FROM workers WHERE status != 'RELEASED' ORDER BY created_at ASC"
            ).fetchall()
        return [self._row_to_worker(r) for r in rows]

    def get_worker(self, worker_id: str) -> Optional[WorkerLease]:
        with closing(self._connect()) as conn, conn:
            row = conn.execute("SELECT * FROM workers WHERE worker_id = ?", (worker_id,)).fetchone()
        return self._row_to_worker(row) if row else None

    def find_reusable_worker(self, eligible_accelerators: List[str]) -> Optional[WorkerLease]:
        now = time.time()
        active = self.list_active_workers()
        for acc in eligible_accelerators:
            for w in active:
                if w.status == "IDLE" and w.accelerator.upper() == acc.upper() and w.lease_expires_at > now:
                    return w
        return None

    def _row_to_worker(self, row: sqlite3.Row) -> WorkerLease:
        return WorkerLease(
            worker_id=row["worker_id"],
            runtime_name=row["runtime_name"],
            session_name=row["session_name"],
            variant=row["variant"],
            accelerator=row["accelerator"],
            shape=row["shape"],
            cu_rate_per_hour=float(row["cu_rate_per_hour"]),
            workload=row["workload"],
            created_at=float(row["created_at"]),
            last_active_at=float(row["last_active_at"]),
            lease_expires_at=float(row["lease_expires_at"]),
            max_cu_budget=float(row["max_cu_budget"]),
            blender_bootstrapped=bool(row["blender_bootstrapped"]),
            status=row["status"],
        )

    def compute_budget_snapshot(self) -> Dict[str, float]:
        now = time.time()
        with closing(self._connect()) as conn, conn:
            acct = conn.execute("SELECT * FROM account_ledger WHERE id = 1").fetchone()
            total_cu = float(acct["total_allocated_cu"])
            settled_burned = float(acct["settled_burned_cu"])
            reserve_floor = float(acct["reserve_floor_cu"])

        active_workers = self.list_active_workers()
        inflight_burned = 0.0
        aggregate_rate = 0.0
        for w in active_workers:
            elapsed_hr = max(0.0, (now - w.created_at) / 3600.0)
            inflight_burned += elapsed_hr * w.cu_rate_per_hour
            aggregate_rate += w.cu_rate_per_hour

        total_burned = settled_burned + inflight_burned
        remaining_cu = max(0.0, total_cu - total_burned)
        spendable_cu = max(0.0, remaining_cu - reserve_floor)
        return {
            "total_pool_cu": round(total_cu, 3),
            "settled_burned_cu": round(settled_burned, 4),
            "inflight_burned_cu": round(inflight_burned, 4),
            "remaining_cu": round(remaining_cu, 3),
            "reserve_floor_cu": round(reserve_floor, 3),
            "spendable_cu": round(spendable_cu, 3),
            "aggregate_burn_rate_cu_per_hr": round(aggregate_rate, 3),
            "active_worker_count": len(active_workers),
        }

    def check_budget_admission(self, requested_cu_budget: float, cu_rate_per_hour: float) -> Tuple[bool, str]:
        snap = self.compute_budget_snapshot()
        if requested_cu_budget > snap["spendable_cu"]:
            return (
                False,
                (
                    f"Budget circuit breaker triggered: requested max_cu_budget={requested_cu_budget:.2f} CU "
                    f"exceeds spendable_cu={snap['spendable_cu']:.2f} CU "
                    f"(remaining={snap['remaining_cu']:.2f} CU, reserve_floor={snap['reserve_floor_cu']:.2f} CU)."
                ),
            )
        if snap["spendable_cu"] < (cu_rate_per_hour * 0.1):  # At least 6 minutes of runway required
            return (
                False,
                f"Insufficient spendable CU ({snap['spendable_cu']:.2f}) for rate {cu_rate_per_hour:.2f} CU/hr.",
            )
        return True, "OK"

    def register_worker(self, lease: WorkerLease) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO workers (
                    worker_id, runtime_name, session_name, variant, accelerator, shape,
                    cu_rate_per_hour, workload, created_at, last_active_at, lease_expires_at,
                    max_cu_budget, blender_bootstrapped, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    lease.worker_id,
                    lease.runtime_name,
                    lease.session_name,
                    lease.variant,
                    lease.accelerator,
                    lease.shape,
                    lease.cu_rate_per_hour,
                    lease.workload,
                    lease.created_at,
                    lease.last_active_at,
                    lease.lease_expires_at,
                    lease.max_cu_budget,
                    1 if lease.blender_bootstrapped else 0,
                    lease.status,
                ),
            )

    def update_worker_state(
        self,
        worker_id: str,
        *,
        status: Optional[str] = None,
        blender_bootstrapped: Optional[bool] = None,
        extend_lease_sec: Optional[int] = None,
        session_name: Optional[str] = None,
    ) -> None:
        now = time.time()
        updates = ["last_active_at = ?"]
        params: List[object] = [now]
        if status is not None:
            updates.append("status = ?")
            params.append(status)
        if blender_bootstrapped is not None:
            updates.append("blender_bootstrapped = ?")
            params.append(1 if blender_bootstrapped else 0)
        if extend_lease_sec is not None:
            updates.append("lease_expires_at = ?")
            params.append(now + extend_lease_sec)
        if session_name is not None:
            updates.append("session_name = ?")
            params.append(session_name)
        params.append(worker_id)
        with closing(self._connect()) as conn, conn:
            conn.execute(f"UPDATE workers SET {', '.join(updates)} WHERE worker_id = ?", params)

    def settle_and_release_worker(self, worker_id: str) -> float:
        """Marks worker RELEASED and settles its elapsed CU consumption into settled_burned_cu."""
        now = time.time()
        w = self.get_worker(worker_id)
        if not w or w.status == "RELEASED":
            return 0.0
        # Ensure minimum 1-second accounting for instant mock/teardown verification
        elapsed_hr = max(1.0 / 3600.0, (now - w.created_at) / 3600.0)
        burned = elapsed_hr * w.cu_rate_per_hour
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "UPDATE workers SET status = 'RELEASED', released_at = ?, last_active_at = ? WHERE worker_id = ?",
                (now, now, worker_id),
            )
            conn.execute(
                "UPDATE account_ledger SET settled_burned_cu = settled_burned_cu + ? WHERE id = 1",
                (burned,),
            )
        return round(burned, 5)

    def find_expired_or_overbudget_workers(self) -> List[Tuple[WorkerLease, str]]:
        now = time.time()
        flagged: List[Tuple[WorkerLease, str]] = []
        for w in self.list_active_workers():
            burned = max(0.0, (now - w.created_at) / 3600.0) * w.cu_rate_per_hour
            if burned >= w.max_cu_budget:
                flagged.append((w, f"exceeded max_cu_budget ({burned:.2f} >= {w.max_cu_budget:.2f} CU)"))
            elif now >= w.lease_expires_at:
                flagged.append((w, "idle lease TTL expired"))
        return flagged

    def register_job(
        self,
        job_id: str,
        worker_id: str,
        job_type: str,
        remote_job_dir: str,
        remote_output_path: str,
        local_output_dir: str,
        meta: Optional[Dict[str, object]] = None,
    ) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO jobs (
                    job_id, worker_id, job_type, remote_job_dir, remote_output_path,
                    local_output_dir, submitted_at, state, meta_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'RUNNING', ?)
                """,
                (
                    job_id,
                    worker_id,
                    job_type,
                    remote_job_dir,
                    remote_output_path,
                    local_output_dir,
                    time.time(),
                    json.dumps(meta or {}, ensure_ascii=False),
                ),
            )

    def get_job(self, job_id: str) -> Optional[Dict[str, object]]:
        with closing(self._connect()) as conn, conn:
            row = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["meta"] = json.loads(d.pop("meta_json", "{}"))
        return d

    def update_job_state(self, job_id: str, state: str) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute("UPDATE jobs SET state = ? WHERE job_id = ?", (state, job_id))
