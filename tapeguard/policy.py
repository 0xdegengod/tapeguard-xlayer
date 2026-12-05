"""Policy-circuit presets for TapeGuard's Safe-guard adapter."""

from __future__ import annotations

from typing import Any

from .netlist import majority_bits
from .rpc import XLayerRPC
from .tapeout import policy_check

POLICY_PRESETS = {
    "majority-3": {
        "description": "Allow when at least two of three independent policy checks pass.",
        "input_labels": ["ui_hash_known", "within_limit", "destination_allowed"],
        "reference_processor": "0x57F319CF056F72F48cF1dbb670F2A3DB007Aa355",
        "reference_circuit_id": 3,
    }
}


def evaluate_preset(
    reader: XLayerRPC,
    preset: str,
    signals: list[bool] | tuple[bool, ...],
    processor: str | None = None,
    circuit_id: int | None = None,
    block: str | int = "latest",
) -> dict[str, Any]:
    config = POLICY_PRESETS[preset]
    reference_processor = config.get("reference_processor")
    reference_circuit_id = config.get("reference_circuit_id")
    processor = processor or reference_processor
    circuit_id = int(circuit_id if circuit_id is not None else reference_circuit_id)
    if reference_processor is not None and reference_circuit_id is not None:
        if circuit_id != int(reference_circuit_id):
            raise ValueError(f"preset {preset} requires circuit #{reference_circuit_id}")
        if str(processor).lower() != str(reference_processor).lower():
            raise ValueError(f"preset {preset} requires processor {reference_processor}")
    result = policy_check(reader, processor, circuit_id, signals, block)
    bits = [int(bit) for bit in result["signals"]]
    result.update(
        {
            "preset": preset,
            "description": config["description"],
            "input_labels": config["input_labels"],
            "reference_allow": majority_bits(bits),
        }
    )
    return result
