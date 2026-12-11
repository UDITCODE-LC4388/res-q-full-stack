"""IBM Quantum Runtime V2 backend for T4 real-hardware shadow validation."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

import numpy as np
from dotenv import load_dotenv
from qiskit.quantum_info import SparsePauliOp
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager

from resqfraud.quantum.circuit import build_qiskit_circuit
from resqfraud.quantum.sim_numpy import NumpyStatevectorSimulator


def _pauli_observables(n_qubits: int) -> list[SparsePauliOp]:
    obs = []
    for q in range(n_qubits):
        for p in ("X", "Y", "Z"):
            label = ["I"] * n_qubits
            label[n_qubits - 1 - q] = p
            obs.append(SparsePauliOp("".join(label)))
    return obs


def run_ibm_calibration_pilot(
    n_circuits: int = 10,
    shots: int = 1024,
    edges_path: str | Path = "artifacts/edges.json",
    out_path: str | Path = "artifacts/ibm_hardware_run.json",
) -> dict[str, Any]:
    """Run a 10-circuit calibration pilot on IBM Quantum Open Plan hardware (EstimatorV2)."""
    load_dotenv()
    token = os.getenv("IBM_QUANTUM_TOKEN")
    crn = os.getenv("IBM_QUANTUM_CRN")
    if not token or not crn:
        raise RuntimeError("Missing IBM_QUANTUM_TOKEN or IBM_QUANTUM_CRN in environment/.env")

    from qiskit_ibm_runtime import EstimatorV2 as Estimator
    from qiskit_ibm_runtime import QiskitRuntimeService

    service = QiskitRuntimeService(channel="ibm_quantum_platform", token=token, instance=crn)
    backend = service.least_busy(operational=True, simulator=False, min_num_qubits=8)

    edges_raw = json.loads(Path(edges_path).read_text()).get("edges", []) if Path(edges_path).exists() else [(i, (i + 1) % 8) for i in range(8)]
    edges = [(int(u), int(v)) for u, v in edges_raw if u < 8 and v < 8]

    rng = np.random.default_rng(42)
    Z_sample = rng.uniform(0.1, np.pi - 0.1, size=(n_circuits, 8))

    # Exact simulator reference
    sim = NumpyStatevectorSimulator(n_qubits=8, edges=edges, layers=2)
    sim_exp = sim.expectations(Z_sample)

    # Transpile circuits & map observables for target QPU ISA
    pm = generate_preset_pass_manager(optimization_level=2, backend=backend)
    obs_logical = _pauli_observables(8)

    pubs = []
    isa_depths = []
    for i in range(n_circuits):
        qc = build_qiskit_circuit(Z_sample[i], edges=edges, layers=2)
        isa_qc = pm.run(qc)
        isa_depths.append(int(isa_qc.depth()))
        isa_obs = [op.apply_layout(isa_qc.layout) for op in obs_logical]
        pubs.append((isa_qc, isa_obs))

    estimator = Estimator(mode=backend)
    estimator.options.default_shots = shots

    t0 = time.perf_counter()
    job = estimator.run(pubs)
    job_id = job.job_id()
    print(f"[IBM QPU] Submitted job {job_id} on {backend.name} ({n_circuits} circuits, {shots} shots)...", flush=True)
    result = job.result()
    wall_s = time.perf_counter() - t0

    hw_exp = np.array([res.data.evs for res in result], dtype=np.float64)
    mae = float(np.mean(np.abs(hw_exp - sim_exp)))
    corr = float(np.corrcoef(hw_exp.reshape(-1), sim_exp.reshape(-1))[0, 1])

    record = {
        "backend_name": str(backend.name),
        "num_qubits_device": int(backend.num_qubits),
        "job_id": str(job_id),
        "status": "DONE",
        "n_circuits": int(n_circuits),
        "shots": int(shots),
        "isa_depth_mean": float(np.mean(isa_depths)),
        "wall_clock_s": float(wall_s),
        "mae_vs_exact_simulator": mae,
        "pearson_r_vs_exact_simulator": corr,
        "hw_expectations_sample": np.round(hw_exp[:3], 4).tolist(),
        "sim_expectations_sample": np.round(sim_exp[:3], 4).tolist(),
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps(record, indent=2), encoding="utf-8")
    return record
