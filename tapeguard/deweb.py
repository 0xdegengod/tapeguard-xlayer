"""Read-only DeWEB (tape://) site manifest and file-integrity audit."""

from __future__ import annotations

import hashlib
from typing import Any

from .abi import decode_result, encode_call
from .rpc import XLayerRPC
from .tapeout import SEL, SITE_REGISTRY, DOMAIN_BINDING, call_uint, store_implementation

ZERO_SHA256 = "0x" + "0" * 64


def _pinned_block(reader: XLayerRPC) -> str:
    # Pin reads a couple of blocks back, matching TapeKit's freshness posture.
    return hex(max(0, reader.eth_block_number() - 2))


def _paths_range(reader: XLayerRPC, container: str, start: int, count: int, block: str) -> list[str]:
    data = encode_call(SEL["paths_range"], ["address", "uint256", "uint256"], [container, start, count])
    return list(decode_result(["string[]"], reader.eth_call(SITE_REGISTRY, data, block))[0])


def _file_info(reader: XLayerRPC, container: str, path: str, block: str) -> dict[str, Any]:
    data = encode_call(SEL["file_info"], ["address", "string"], [container, path])
    size, content_type, sha, updated_at, chunk_count = decode_result(
        ["uint", "string", "bytes32", "uint", "uint"], reader.eth_call(SITE_REGISTRY, data, block)
    )
    return {
        "size": int(size),
        "content_type": str(content_type),
        "sha256": str(sha).lower(),
        "updated_at": int(updated_at),
        "chunk_count": int(chunk_count),
    }


def _read_file(reader: XLayerRPC, container: str, path: str, block: str) -> bytes:
    data = encode_call(SEL["read"], ["address", "string"], [container, path])
    return bytes(decode_result(["bytes"], reader.eth_call(SITE_REGISTRY, data, block))[0])


def audit_site(
    reader: XLayerRPC,
    container: str,
    max_files: int = 20,
    max_file_bytes: int = 262_144,
    block: str | None = None,
) -> dict[str, Any]:
    container = container.lower()
    block = block or _pinned_block(reader)
    path_count = call_uint(reader, SITE_REGISTRY, SEL["path_count"], ["address"], [container], block)
    fallback = ""
    try:
        fallback = str(decode_result(["string"], reader.eth_call(SITE_REGISTRY, encode_call(SEL["fallback_path"], ["address"], [container]), block))[0])
    except Exception:
        fallback = ""
    manifest_count = min(int(path_count), 200)
    paths = _paths_range(reader, container, 0, manifest_count, block) if manifest_count else []
    stores = [store_implementation(reader, SITE_REGISTRY, block), store_implementation(reader, DOMAIN_BINDING, block)]

    files: list[dict[str, Any]] = []
    counts = {"ok": 0, "no-hash": 0, "incomplete": 0, "mismatch": 0, "missing": 0, "too-large": 0, "skipped": 0}
    for path in paths[:max_files]:
        try:
            info = _file_info(reader, container, path, block)
        except Exception as exc:
            files.append({"path": path, "status": "error", "error": str(exc)})
            counts["skipped"] += 1
            continue
        entry: dict[str, Any] = {
            "path": path,
            "size": info["size"],
            "content_type": info["content_type"],
            "declared_sha256": info["sha256"],
            "updated_at": info["updated_at"],
            "chunk_count": info["chunk_count"],
        }
        if info["chunk_count"] == 0:
            entry.update({"status": "missing", "verified": False})
            counts["missing"] += 1
        elif info["size"] > max_file_bytes:
            entry.update({"status": "too-large", "verified": False, "note": f"over {max_file_bytes} byte audit cap"})
            counts["too-large"] += 1
        else:
            try:
                data = _read_file(reader, container, path, block)
            except Exception as exc:
                entry.update({"status": "error", "verified": False, "error": str(exc)})
                counts["skipped"] += 1
            else:
                actual = "0x" + hashlib.sha256(data).hexdigest()
                complete = len(data) == info["size"]
                declared = info["sha256"]
                hashed = declared != ZERO_SHA256
                if not complete or (hashed and declared != actual):
                    status = "incomplete" if not complete else "mismatch"
                    verified = False
                elif hashed:
                    status = "ok"
                    verified = True
                else:
                    status = "no-hash"
                    verified = False
                entry.update({"status": status, "verified": verified, "actual_sha256": actual, "bytes_read": len(data)})
                counts[status] += 1
        files.append(entry)

    bad = sum(value for key, value in counts.items() if key != "ok")
    stores_ok = all(store["ok"] for store in stores)
    complete = len(paths) == int(path_count) and len(paths) <= max_files and int(path_count) <= 200
    return {
        "container": container,
        "block": int(block, 16),
        "path_count": int(path_count),
        "manifest_paths_read": len(paths),
        "manifest_truncated": int(path_count) > manifest_count,
        "fallback_path": fallback,
        "files_audited": min(len(paths), max_files),
        "files_total_paths": len(paths),
        "counts": counts,
        "verified_files": counts["ok"],
        "verdict": "verified" if counts["ok"] > 0 and bad == 0 and complete and stores_ok else "review",
        "stores": stores,
        "files": files,
    }
