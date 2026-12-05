"""Command-line interface for TapeGuard. Every command is read-only."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict

from .deweb import audit_site
from .policy import POLICY_PRESETS, evaluate_preset
from .rpc import XLayerRPC
from .tapeout import CHAIN_ID, verify_circuit, resolve_input

ORDERGUARD = "0x57F319CF056F72F48cF1dbb670F2A3DB007Aa355"


def _json(obj) -> None:
    print(json.dumps(obj, indent=2, sort_keys=True, default=str))


def _signals(raw: str | None) -> list[int] | None:
    if raw is None:
        return None
    values = []
    for part in raw.split(","):
        if not part.strip():
            continue
        value = int(part)
        if value not in (0, 1):
            raise ValueError("policy signals must be 0 or 1")
        values.append(value)
    return values


def cmd_health(args) -> None:
    rpc = XLayerRPC(timeout=args.timeout)
    _json({"ok": True, "chain_id": CHAIN_ID, "block": rpc.eth_block_number(), "endpoints": len(rpc.endpoints)})


def cmd_resolve(args) -> None:
    _json(asdict(resolve_input(XLayerRPC(timeout=args.timeout), args.input)))


def cmd_circuit(args) -> None:
    _json(
        verify_circuit(
            XLayerRPC(timeout=args.timeout),
            args.processor,
            args.id,
            max_rows=args.rows,
        )
    )


def cmd_policy(args) -> None:
    _json(
        evaluate_preset(
            XLayerRPC(timeout=args.timeout),
            args.preset,
            processor=args.processor,
            circuit_id=args.id,
            signals=_signals(args.signals),
        )
    )


def cmd_audit(args) -> None:
    rpc = XLayerRPC(timeout=args.timeout)
    resolution = resolve_input(rpc, args.input)
    container = resolution.container
    if not container:
        raise SystemExit(f"no ERC-6551 container resolved for {args.input}: {resolution.status}")
    result = audit_site(rpc, container, max_files=args.files)
    result["resolution"] = asdict(resolution)
    _json(result)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tapeguard", description="Read-only TapeOut/DeWEB verification for X Layer")
    parser.add_argument("--timeout", type=float, default=25.0, help="per-RPC timeout seconds")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("health", help="check chain reachability")
    p.set_defaults(func=cmd_health)

    p = sub.add_parser("resolve", help="resolve a tape name, shorthand, processor#id or container")
    p.add_argument("input")
    p.set_defaults(func=cmd_resolve)

    p = sub.add_parser("circuit", help="verify a TapeOut circuit netlist against live processor.eval")
    p.add_argument("--processor", default=ORDERGUARD)
    p.add_argument("--id", type=int, default=3)
    p.add_argument("--rows", type=int, default=8)
    p.set_defaults(func=cmd_circuit)

    p = sub.add_parser("policy", help="evaluate the majority policy preset on-chain")
    p.add_argument("--preset", default="majority-3", choices=sorted(POLICY_PRESETS))
    p.add_argument("--processor", default=ORDERGUARD)
    p.add_argument("--id", type=int, default=3)
    p.add_argument("--signals", help="comma-separated 0/1 inputs, e.g. 1,1,0")
    p.set_defaults(func=cmd_policy)

    p = sub.add_parser("audit", help="audit a DeWEB site's file hashes at a pinned block")
    p.add_argument("input", help="tape name or container address")
    p.add_argument("--files", type=int, default=20)
    p.set_defaults(func=cmd_audit)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
