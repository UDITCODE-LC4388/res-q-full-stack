"""Quantum simulation, circuits, kernels, and backends."""

from resqfraud.quantum.sim_numpy import (
    NumpyStatevectorSimulator,
    apply_ry,
    apply_rzz,
    pauli_expectations,
)

try:
    from resqfraud.quantum.circuit import (
        aer_expectations,
        aer_statevector,
        build_qiskit_circuit,
    )
except ImportError:  # Optional qiskit dependency omitted in lightweight serving builds
    aer_expectations = None  # type: ignore[assignment]
    aer_statevector = None  # type: ignore[assignment]
    build_qiskit_circuit = None  # type: ignore[assignment]

__all__ = [
    "NumpyStatevectorSimulator",
    "aer_expectations",
    "aer_statevector",
    "apply_ry",
    "apply_rzz",
    "build_qiskit_circuit",
    "pauli_expectations",
]
