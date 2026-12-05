"""TapeOut processor/circuit reads and local-vs-chain verification on X Layer."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, replace
from typing import Any

from .abi import decode_result, encode_call
from .netlist import Netlist, eval_combinational, pack_inputs, parse, sample_inputs, unpack_outputs
from .rpc import RPCError, XLayerRPC

# X Layer TapeOut factory/container/store constants (chain id 196, area code 2).
CHAIN_ID = 196
AREA_CODE = 2
PROCESSOR_FACTORY = "0x1f09DAeFA827f02CBb40967cc91b259763760761"
CONTAINER_OPENER = "0x536adD8F30f03b69f6fbF29d425A816A0dC50106"
SITE_REGISTRY = "0xd6EFb7adCc9c83dC4924Ad56f6a8E4e969b9ADB6"
DOMAIN_BINDING = "0x68809Fd2fb343aA57D0aeB7f33Defe477c9666f9"

SEL = {
    "cpu_count": "0xa94da8a7",       # cpuCount()
    "cpu_at": "0x4bc7cbbd",          # cpuAt(uint256)
    "account_of": "0x0c1905e5",      # accountOf(address,uint256)
    "is_opened": "0x8b508494",       # isOpened(address,uint256)
    "owner_of": "0x6352211e",        # ownerOf(uint256)
    "name": "0x06fdde03",            # name()
    "circuit_info": "0x084d60f1",    # circuitInfo(uint256)
    "netlist": "0x3fc4be56",         # netlist(uint256)
    "eval": "0x934d06ea",            # eval(uint256,bytes)
    "is_live": "0xd6b062cd",         # isLive(string,address)
    "is_container_live": "0xdcca979e",  # isContainerLive(address)
    "path_count": "0xb554782b",      # pathCount(address)
    "paths_range": "0xb056072c",     # pathsRange(address,uint256,uint256)
    "fallback_path": "0xa76c7713",   # fallbackPath(address)
    "file_info": "0x6c609107",       # fileInfo(address,string)
    "read": "0xccaa7afb",            # read(address,string)
}

ERC1967_IMPL_SLOT = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"
EXPECTED_IMPLEMENTATIONS = {
    SITE_REGISTRY.lower(): {"0xa85c4143d1d4a77f54b8e4ecc9e6d1418afea45f"},
    DOMAIN_BINDING.lower(): {"0x5ebf29b80789e548907c707530c3c7607c4347df"},
}

_ADDRESS_RE = re.compile(r"^0x[0-9a-fA-F]{40}$")


def _address(value: str) -> str:
    if not _ADDRESS_RE.fullmatch(value):
        raise ValueError("bad address")
    return value.lower()


def call_uint(reader: XLayerRPC, to: str, selector: str, types: list[str], values: list[Any], block: str | int = "latest") -> int:
    data = encode_call(selector, types, values)
    return int(decode_result(["uint"], reader.eth_call(to, data, block))[0])


def call_address(reader: XLayerRPC, to: str, selector: str, types: list[str], values: list[Any], block: str | int = "latest") -> str:
    data = encode_call(selector, types, values)
    return _address(decode_result(["address"], reader.eth_call(to, data, block))[0])


def call_bool(reader: XLayerRPC, to: str, selector: str, types: list[str], values: list[Any], block: str | int = "latest") -> bool:
    data = encode_call(selector, types, values)
    return bool(decode_result(["bool"], reader.eth_call(to, data, block))[0])


def call_string(reader: XLayerRPC, to: str, selector: str, types: list[str], values: list[Any], block: str | int = "latest") -> str:
    data = encode_call(selector, types, values)
    return str(decode_result(["string"], reader.eth_call(to, data, block))[0])


def call_bytes(reader: XLayerRPC, to: str, selector: str, types: list[str], values: list[Any], block: str | int = "latest") -> bytes:
    data = encode_call(selector, types, values)
    return bytes(decode_result(["bytes"], reader.eth_call(to, data, block))[0])


def canonical_name(token_id: int, cpu_index: int, area: int = AREA_CODE) -> str:
    return f"{token_id}.{area}.{cpu_index}.tape"


def parse_input(raw: str) -> dict[str, Any]:
    text = str(raw or "").strip()
    if not text:
        raise ValueError("empty input")
    text = re.sub(r"^(?:web\+)?tape://", "", text, flags=re.I)
    if not text.lower().startswith("0x"):
        text = text.split("?", 1)[0]
        if not text.startswith("#"):
            text = text.split("#", 1)[0]
    # tape://host/path and 0xaddress/path: the first segment is the host/name.
    if "/" in text:
        host, path = text.split("/", 1)
        path = "/" + path
    else:
        host, path = text, ""
    host = host.strip()
    shorthand = re.fullmatch(r"#?(\d+)@(?:(\d+)\.)?(\d+)", host)
    if shorthand:
        token_id, area, cpu = shorthand.groups()
        return {
            "kind": "name",
            "token_id": int(token_id),
            "area": int(area) if area is not None else AREA_CODE,
            "cpu_index": int(cpu),
            "path": path,
        }
    dotted = re.fullmatch(r"(\d+)(?:\.(\d+))?\.(\d+)(?:\.tape)?", host, flags=re.I)
    if dotted:
        token_id, area, cpu = dotted.groups()
        return {
            "kind": "name",
            "token_id": int(token_id),
            "area": int(area) if area is not None else AREA_CODE,
            "cpu_index": int(cpu),
            "path": path,
        }
    circuit = re.fullmatch(r"(0x[0-9a-fA-F]{40})#(\d+)", host)
    if circuit:
        return {"kind": "circuit", "processor": _address(circuit.group(1)), "token_id": int(circuit.group(2)), "path": path}
    if _ADDRESS_RE.fullmatch(host):
        return {"kind": "container", "container": _address(host), "path": path}
    raise ValueError("unsupported input; use a tape:// name, #ID@CPU, processor#ID, or container address")


@dataclass(frozen=True)
class Resolution:
    status: str
    input: str
    name: str | None = None
    token_id: int | None = None
    cpu_index: int | None = None
    processor: str | None = None
    container: str | None = None
    holder: str | None = None
    opened: bool | None = None
    paid: bool | None = None
    paid_by_name: bool | None = None
    paid_by_container: bool | None = None
    path: str = ""
    detail: str | None = None


def resolve_name(reader: XLayerRPC, token_id: int, cpu_index: int, block: str | int = "latest") -> Resolution:
    name = canonical_name(token_id, cpu_index)
    try:
        cpu_count = call_uint(reader, PROCESSOR_FACTORY, SEL["cpu_count"], [], [], block)
    except RPCError as exc:
        return Resolution("rpc-error", name, token_id=token_id, cpu_index=cpu_index, detail=str(exc))
    if cpu_index >= cpu_count:
        return Resolution("no-such-cpu", name, token_id=token_id, cpu_index=cpu_index, detail=f"cpuCount={cpu_count}")
    processor = call_address(reader, PROCESSOR_FACTORY, SEL["cpu_at"], ["uint256"], [cpu_index], block)
    container = call_address(reader, CONTAINER_OPENER, SEL["account_of"], ["address", "uint256"], [processor, token_id], block)
    try:
        holder = call_address(reader, processor, SEL["owner_of"], ["uint256"], [token_id], block)
    except RPCError as exc:
        return Resolution("no-such-token", name, token_id=token_id, cpu_index=cpu_index, processor=processor, container=container, detail=str(exc))
    opened = call_bool(reader, CONTAINER_OPENER, SEL["is_opened"], ["address", "uint256"], [processor, token_id], block)
    paid_by_name = False
    paid_by_container = False
    try:
        paid_by_name = call_bool(reader, DOMAIN_BINDING, SEL["is_live"], ["string", "address"], [name, container], block)
    except RPCError:
        paid_by_name = False
    try:
        paid_by_container = call_bool(reader, DOMAIN_BINDING, SEL["is_container_live"], ["address"], [container], block)
    except RPCError:
        paid_by_container = False
    paid = paid_by_name or paid_by_container
    status = "ok" if opened and paid else ("not-opened" if not opened else "unpaid")
    return Resolution(
        status,
        name,
        name=name,
        token_id=token_id,
        cpu_index=cpu_index,
        processor=processor,
        container=container,
        holder=holder,
        opened=opened,
        paid=paid,
        paid_by_name=paid_by_name,
        paid_by_container=paid_by_container,
    )


def resolve_input(reader: XLayerRPC, raw: str, block: str | int = "latest") -> Resolution:
    parsed = parse_input(raw)
    if parsed["kind"] == "name":
        if parsed.get("area") not in (None, AREA_CODE):
            raise ValueError("TapeGuard currently verifies X Layer (area code 2) only")
        resolution = resolve_name(reader, int(parsed["token_id"]), int(parsed["cpu_index"]), block)
        return replace(resolution, path=str(parsed.get("path") or ""))
    if parsed["kind"] == "circuit":
        processor = _address(parsed["processor"])
        token_id = int(parsed["token_id"])
        container = call_address(reader, CONTAINER_OPENER, SEL["account_of"], ["address", "uint256"], [processor, token_id], block)
        holder = call_address(reader, processor, SEL["owner_of"], ["uint256"], [token_id], block)
        opened = call_bool(reader, CONTAINER_OPENER, SEL["is_opened"], ["address", "uint256"], [processor, token_id], block)
        return Resolution(
            "ok" if opened else "not-opened",
            f"{processor}#{token_id}",
            token_id=token_id,
            processor=processor,
            container=container,
            holder=holder,
            opened=opened,
            path=str(parsed.get("path") or ""),
        )
    return Resolution("container-only", "", container=_address(parsed["container"]), path=str(parsed.get("path") or ""))


def processor_name(reader: XLayerRPC, processor: str, block: str | int = "latest") -> str:
    return call_string(reader, _address(processor), SEL["name"], [], [], block)


def circuit_info(reader: XLayerRPC, processor: str, circuit_id: int, block: str | int = "latest") -> dict[str, int]:
    values = decode_result(["uint", "uint", "uint", "uint"], reader.eth_call(_address(processor), encode_call(SEL["circuit_info"], ["uint256"], [circuit_id]), block))
    return {"n_in": int(values[0]), "n_out": int(values[1]), "n_state": int(values[2]), "gate_count": int(values[3])}


def fetch_netlist(reader: XLayerRPC, processor: str, circuit_id: int, block: str | int = "latest") -> tuple[Netlist, bytes]:
    info = circuit_info(reader, processor, circuit_id, block)
    raw = call_bytes(reader, _address(processor), SEL["netlist"], ["uint256"], [circuit_id], block)
    return parse(bytes(raw), info["n_in"], info["n_out"]), bytes(raw)


def _eval_outputs(reader: XLayerRPC, processor: str, circuit_id: int, input_bits: list[int] | tuple[int, ...], n_out: int, block: str | int = "latest") -> list[int]:
    packed = pack_inputs(input_bits)
    raw = call_bytes(reader, _address(processor), SEL["eval"], ["uint256", "bytes"], [circuit_id, packed], block)
    return unpack_outputs(bytes(raw), n_out)


def eval_circuit(reader: XLayerRPC, processor: str, circuit_id: int, input_bits: list[int] | tuple[int, ...], block: str | int = "latest") -> list[int]:
    info = circuit_info(reader, processor, circuit_id, block)
    return _eval_outputs(reader, processor, circuit_id, input_bits, int(info["n_out"]), block)


def verify_circuit(reader: XLayerRPC, processor: str, circuit_id: int, max_rows: int = 32, block: str | int = "latest") -> dict[str, Any]:
    processor = _address(processor)
    name = processor_name(reader, processor, block)
    netlist, raw_netlist = fetch_netlist(reader, processor, circuit_id, block)
    rows = sample_inputs(netlist.n_in, max_rows)
    mismatches: list[dict[str, Any]] = []
    checked = 0
    for inputs in rows:
        local = eval_combinational(netlist, inputs)
        chain = _eval_outputs(reader, processor, circuit_id, inputs, netlist.n_out, block)
        checked += 1
        if local != chain:
            mismatches.append({"inputs": inputs, "local": local, "chain": chain})
            if len(mismatches) >= 10:
                break
    exhaustive = (1 << netlist.n_in) <= max_rows
    return {
        "processor": processor,
        "processor_name": name,
        "circuit_id": circuit_id,
        "n_in": netlist.n_in,
        "n_out": netlist.n_out,
        "gate_count": len(netlist.gates),
        "netlist_bytes": len(raw_netlist),
        "netlist_sha256": "0x" + hashlib.sha256(raw_netlist).hexdigest(),
        "rows_checked": checked,
        "exhaustive": exhaustive,
        "mismatches": mismatches,
        "verdict": "verified" if not mismatches else "mismatch",
        "sample_rows": [{"inputs": inputs, "outputs": eval_combinational(netlist, inputs)} for inputs in rows[:16]],
    }


def policy_check(reader: XLayerRPC, processor: str, circuit_id: int, signals: list[bool] | tuple[bool, ...], block: str | int = "latest") -> dict[str, Any]:
    bits: list[int] = []
    for signal in signals:
        if isinstance(signal, bool):
            bits.append(1 if signal else 0)
        elif isinstance(signal, int) and signal in (0, 1):
            bits.append(signal)
        else:
            raise ValueError("policy signals must be 0 or 1")
    local = eval_combinational(fetch_netlist(reader, processor, circuit_id, block)[0], bits)
    chain = eval_circuit(reader, processor, circuit_id, bits, block)
    allow = bool(chain and all(bit == 1 for bit in chain))
    return {
        "processor": _address(processor),
        "circuit_id": circuit_id,
        "signals": bits,
        "local_outputs": local,
        "chain_outputs": chain,
        "allow": allow,
        "verdict": "allow" if allow else "deny",
    }


def store_implementation(reader: XLayerRPC, proxy: str, block: str | int = "latest") -> dict[str, Any]:
    proxy = _address(proxy)
    raw = reader.eth_get_storage_at(proxy, ERC1967_IMPL_SLOT, block)
    value = int(raw, 16)
    impl = "0x" + value.to_bytes(32, "big").hex()[-40:]
    expected = EXPECTED_IMPLEMENTATIONS.get(proxy, set())
    return {
        "proxy": proxy,
        "implementation": impl,
        "expected": sorted(expected),
        "ok": impl in expected,
    }
