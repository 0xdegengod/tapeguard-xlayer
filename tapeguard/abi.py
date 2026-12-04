"""Minimal ABI encoder/decoder for the TapeOut/X Layer calls TapeGuard makes.

Only the types needed by TapeKit's X Layer contracts and TapeOut processors are
supported. Returned chain data is treated as untrusted: every offset and length
is bounds-checked before use.
"""

from __future__ import annotations

import re
from typing import Any

MAX_DYNAMIC = 16 * 1024 * 1024
MAX_ARRAY = 100_000
_HEX_RE = re.compile(r"^[0-9a-fA-F]*$")


def hex_to_bytes(value: str) -> bytes:
    h = value[2:] if value.startswith(("0x", "0X")) else value
    if len(h) % 2 or not _HEX_RE.fullmatch(h):
        raise ValueError("abi: bad hex")
    return bytes.fromhex(h)


def bytes_to_hex(data: bytes) -> str:
    return "0x" + data.hex()


def _word(value: int) -> str:
    if value < 0 or value >= 1 << 256:
        raise ValueError("abi: uint out of range")
    return f"{value:064x}"


def _encode_static(kind: str, value: Any) -> str:
    if kind == "address":
        if not isinstance(value, str) or not re.fullmatch(r"0x[0-9a-fA-F]{40}", value):
            raise ValueError("abi: bad address")
        return value[2:].lower().rjust(64, "0")
    if kind in {"uint", "uint256"}:
        return _word(int(value))
    if kind == "bool":
        return _word(1 if value else 0)
    if kind == "bytes32":
        data = hex_to_bytes(str(value))
        if len(data) != 32:
            raise ValueError("abi: bytes32 length")
        return data.hex()
    raise ValueError(f"abi: unsupported type {kind}")


def encode_call(selector: str, types: list[str] | tuple[str, ...] = (), values: list[Any] | tuple[Any, ...] = ()) -> str:
    if not re.fullmatch(r"0x[0-9a-fA-F]{8}", selector):
        raise ValueError("abi: bad selector")
    if len(types) != len(values):
        raise ValueError("abi: arity")
    head = ""
    tail = ""
    head_bytes = len(types) * 32
    for kind, value in zip(types, values):
        if kind in {"string", "bytes"}:
            if kind == "string":
                data = str(value).encode("utf-8")
            elif isinstance(value, (bytes, bytearray)):
                data = bytes(value)
            else:
                data = hex_to_bytes(str(value))
            head += _word(head_bytes + len(tail) // 2)
            tail += _word(len(data)) + data.hex().ljust(((len(data) + 31) // 32) * 64, "0")
        else:
            head += _encode_static(kind, value)
    return selector + head + tail


def _u256(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 32 > len(data):
        raise ValueError("abi: out of bounds")
    return int.from_bytes(data[offset : offset + 32], "big")


def _to_offset(value: int) -> int:
    if value > 2**53 - 1:
        raise ValueError("abi: offset too large")
    return value


def _bytes_at(data: bytes, pos: int) -> bytes:
    length = _to_offset(_u256(data, pos))
    if length > MAX_DYNAMIC or pos + 32 + length > len(data):
        raise ValueError("abi: bad dynamic length")
    return data[pos + 32 : pos + 32 + length]


def _read_type(data: bytes, kind: str, offset: int) -> Any:
    if kind in {"uint", "uint256"}:
        return _u256(data, offset)
    if kind == "bool":
        value = _u256(data, offset)
        if value > 1:
            raise ValueError("abi: bad bool")
        return value == 1
    if kind == "address":
        value = _u256(data, offset)
        if value >> 160:
            raise ValueError("abi: dirty address")
        return "0x" + value.to_bytes(20, "big").hex()
    if kind == "bytes32":
        if offset + 32 > len(data):
            raise ValueError("abi: out of bounds")
        return bytes_to_hex(data[offset : offset + 32])
    if kind == "bytes":
        return _bytes_at(data, _to_offset(_u256(data, offset)))
    if kind == "string":
        return _bytes_at(data, _to_offset(_u256(data, offset))).decode("utf-8")
    if kind == "string[]":
        pos = _to_offset(_u256(data, offset))
        count = _to_offset(_u256(data, pos))
        if count > MAX_ARRAY:
            raise ValueError("abi: array too long")
        base = pos + 32
        return [
            _bytes_at(data, base + _to_offset(_u256(data, base + i * 32))).decode("utf-8")
            for i in range(count)
        ]
    raise ValueError(f"abi: unsupported output type {kind}")


def decode_result(types: list[str] | tuple[str, ...], hexdata: str) -> list[Any]:
    data = hex_to_bytes(hexdata)
    if len(data) < len(types) * 32:
        raise ValueError("abi: short return data")
    return [_read_type(data, kind, i * 32) for i, kind in enumerate(types)]


def decode_single(kind: str, hexdata: str) -> Any:
    return decode_result([kind], hexdata)[0]
