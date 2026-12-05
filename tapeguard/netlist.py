"""TAP-02-style TapeOut netlist parsing and combinational evaluation.

Format (big-endian):
  signal 0 = constant 0, signal 1 = constant 1, signals 2..1+nIn are inputs,
  then one signal per gate in order. The last nOut signals are outputs.
  NAND = 0x00 | u24 a | u24 b
  LATCH = 0x01 | u24 d
  REF = 0x02 | addr20 | u64 id | u8 nIn | u8 nOut | nIn x u24
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Iterable

MAX_LOCAL_INPUTS = 64


class NetlistError(ValueError):
    pass


@dataclass(frozen=True)
class NandGate:
    kind: str
    a: int
    b: int


@dataclass(frozen=True)
class LatchGate:
    kind: str
    d: int


@dataclass(frozen=True)
class RefGate:
    kind: str
    addr: str
    id: int
    n_in: int
    n_out: int
    inputs: tuple[int, ...]


Gate = NandGate | LatchGate | RefGate


@dataclass(frozen=True)
class Netlist:
    n_in: int
    n_out: int
    gates: tuple[Gate, ...]

    @property
    def signal_count(self) -> int:
        return 2 + self.n_in + len(self.gates)

    @property
    def outputs(self) -> tuple[int, ...]:
        start = self.signal_count - self.n_out
        return tuple(range(start, self.signal_count))


def _u24(data: bytes, offset: int) -> int:
    if offset + 3 > len(data):
        raise NetlistError("netlist: truncated u24")
    return int.from_bytes(data[offset : offset + 3], "big")


def parse(data: bytes, n_in: int, n_out: int) -> Netlist:
    if n_in < 1 or n_out < 1:
        raise NetlistError("netlist: n_in and n_out must be positive")
    gates: list[Gate] = []
    offset = 0
    while offset < len(data):
        opcode = data[offset]
        offset += 1
        if opcode == 0x00:
            if offset + 6 > len(data):
                raise NetlistError("netlist: truncated NAND")
            gates.append(NandGate("NAND", _u24(data, offset), _u24(data, offset + 3)))
            offset += 6
        elif opcode == 0x01:
            if offset + 3 > len(data):
                raise NetlistError("netlist: truncated LATCH")
            gates.append(LatchGate("LATCH", _u24(data, offset)))
            offset += 3
        elif opcode == 0x02:
            if offset + 30 > len(data):
                raise NetlistError("netlist: truncated REF")
            addr = "0x" + data[offset : offset + 20].hex()
            ref_id = int.from_bytes(data[offset + 20 : offset + 28], "big")
            in_count = data[offset + 28]
            out_count = data[offset + 29]
            offset += 30
            inputs = tuple(_u24(data, offset + i * 3) for i in range(in_count))
            offset += in_count * 3
            gates.append(RefGate("REF", addr, ref_id, in_count, out_count, inputs))
        else:
            raise NetlistError(f"netlist: unknown gate opcode 0x{opcode:02x}")
    if offset != len(data):
        raise NetlistError("netlist: trailing bytes")
    nl = Netlist(n_in, n_out, tuple(gates))
    validate(nl)
    return nl


def _put_u24(out: bytearray, value: int) -> None:
    if value < 0 or value >= 1 << 24:
        raise NetlistError("netlist: signal out of u24 range")
    out.extend(value.to_bytes(3, "big"))


def serialize(nl: Netlist) -> bytes:
    validate(nl)
    out = bytearray()
    for gate in nl.gates:
        if isinstance(gate, NandGate):
            out.append(0x00)
            _put_u24(out, gate.a)
            _put_u24(out, gate.b)
        elif isinstance(gate, LatchGate):
            out.append(0x01)
            _put_u24(out, gate.d)
        else:
            out.append(0x02)
            if not gate.addr.startswith("0x") or len(gate.addr) != 42:
                raise NetlistError("netlist: bad REF address")
            out.extend(bytes.fromhex(gate.addr[2:]))
            out.extend(int(gate.id).to_bytes(8, "big"))
            out.append(gate.n_in)
            out.append(gate.n_out)
            for signal in gate.inputs:
                _put_u24(out, signal)
    return bytes(out)


def validate(nl: Netlist) -> None:
    if nl.n_in < 1 or nl.n_out < 1:
        raise NetlistError("netlist: n_in and n_out must be positive")
    if len(nl.gates) == 0:
        raise NetlistError("netlist: empty netlist")
    if nl.n_out > len(nl.gates):
        raise NetlistError("netlist: more outputs than gates")
    first_gate_signal = 2 + nl.n_in
    for index, gate in enumerate(nl.gates):
        current = first_gate_signal + index
        refs: Iterable[int]
        if isinstance(gate, NandGate):
            refs = (gate.a, gate.b)
        elif isinstance(gate, LatchGate):
            refs = (gate.d,)
        else:
            refs = gate.inputs
        for signal in refs:
            if signal < 0 or signal >= current:
                raise NetlistError("netlist: future or out-of-range signal reference")
    if nl.outputs[0] < first_gate_signal:
        raise NetlistError("netlist: output window invalid")


def pack_inputs(bits: list[int] | tuple[int, ...]) -> bytes:
    if not bits:
        raise NetlistError("netlist: empty inputs")
    out = bytearray((len(bits) + 7) // 8)
    for index, bit in enumerate(bits):
        if bit not in (0, 1):
            raise NetlistError("netlist: input bits must be 0 or 1")
        if bit:
            out[index // 8] |= 1 << (index % 8)
    return bytes(out)


def unpack_outputs(data: bytes, n_out: int) -> list[int]:
    if len(data) * 8 < n_out:
        raise NetlistError("netlist: eval output too short")
    return [(data[index // 8] >> (index % 8)) & 1 for index in range(n_out)]


def eval_combinational(nl: Netlist, input_bits: list[int] | tuple[int, ...]) -> list[int]:
    """Evaluate one tick. LATCH/REF gates are rejected rather than approximated."""
    if len(input_bits) != nl.n_in:
        raise NetlistError("netlist: wrong input count")
    if any(isinstance(gate, (LatchGate, RefGate)) for gate in nl.gates):
        raise NetlistError("netlist: sequential/REF gates are not supported by the local evaluator")
    signals = [0, 1, *[int(bit) for bit in input_bits]]
    for gate in nl.gates:
        if isinstance(gate, NandGate):
            signals.append(1 - (signals[gate.a] & signals[gate.b]))
        elif isinstance(gate, LatchGate):  # unreachable, kept for exhaustiveness
            signals.append(signals[gate.d])
        else:  # unreachable, kept for exhaustiveness
            signals.append(0)
    return [signals[index] for index in nl.outputs]


def exhaustive_inputs(n_in: int) -> list[list[int]]:
    return [[(value >> bit) & 1 for bit in range(n_in)] for value in range(1 << n_in)]


def sample_inputs(n_in: int, max_rows: int) -> list[list[int]]:
    if n_in < 1:
        raise NetlistError("netlist: n_in must be positive")
    if n_in > MAX_LOCAL_INPUTS:
        raise NetlistError("netlist: too many inputs for local verification")
    if max_rows < 1:
        raise NetlistError("netlist: max_rows must be positive")
    total = 1 << n_in
    if total <= max_rows:
        return exhaustive_inputs(n_in)
    pool: list[int] = []
    seen: set[int] = set()
    candidates = [0, total - 1, *[(1 << bit) & (total - 1) for bit in range(n_in)]]
    for value in candidates:
        if value not in seen:
            seen.add(value)
            pool.append(value)
    rows = pool[:max_rows]
    if len(rows) < max_rows:
        # total is a power of two; an odd stride visits every residue without early cycles.
        step = max(1, (total // max_rows) | 1)
        for k in range(total):
            if len(rows) >= max_rows:
                break
            value = (k * step) & (total - 1)
            if value not in seen:
                seen.add(value)
                rows.append(value)
    return [[(row >> bit) & 1 for bit in range(n_in)] for row in sorted(rows)]


def truth_table(nl: Netlist, max_rows: int = 256) -> list[dict[str, object]]:
    rows = []
    for inputs in sample_inputs(nl.n_in, max_rows):
        rows.append({"inputs": inputs, "outputs": eval_combinational(nl, inputs)})
    return rows


def majority_bits(inputs: Iterable[int]) -> int:
    bits = [int(bit) for bit in inputs]
    return 1 if sum(bits) * 2 >= len(bits) and bits else 0
