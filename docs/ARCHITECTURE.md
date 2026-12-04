# Architecture

TapeGuard is a small Python stdlib service with three layers:

- `tapeguard/abi.py`: minimal ABI encoder/decoder for the exact calls TapeGuard needs (`uint256`, `bool`, `address`, `bytes32`, `bytes`, `string`, `string[]`).
- `tapeguard/rpc.py`: read-only JSON-RPC client. Every `eth_call` / `eth_getStorageAt` is fanned out to four public X Layer endpoints and accepted only when at least two distinct operators return identical results.
- `tapeguard/netlist.py`: TAP-02-style netlist parser, serializer, validator, and combinational evaluator. Signal `0` is constant 0, signal `1` is constant 1, inputs start at signal `2`, and one signal is emitted per gate.
- `tapeguard/tapeout.py`: TapeOut name parsing/resolution, processor metadata, netlist fetch, live `eval` comparison, and policy-circuit evaluation.
- `tapeguard/deweb.py`: pinned-block DeWEB audit through `SiteRegistry` (`pathCount`, `pathsRange`, `fileInfo`, `read`) plus ERC-1967 implementation checks for the registry and domain-binding proxies.
- `tapeguard/web.py` + `web/`: local JSON API and browser UI.
- `tapeguard/cli.py`: terminal interface producing JSON.

## Verification model

Circuit verification fetches `netlist(circuitId)` once, samples deterministic inputs (all rows when `n_in <= 8`, otherwise an odd-stride sample), simulates locally, and compares against `eval(circuitId, packedInputs)` on the processor. Any mismatch is reported with the exact input row.

DeWEB audit pins a block two confirmations behind the tip, reads the manifest, fetches each file through `SiteRegistry.read(container, path)`, hashes the returned bytes, and compares to the onchain declared SHA-256. Missing, incomplete, oversized, or mismatched files fail the audit.

## Policy demo

OrderGuard circuit `3` has `n_in=3`, `n_out=1`, 12 gates, and implements majority: output is 1 iff at least two inputs are 1. TapeGuard maps three UI checkboxes to those inputs and shows both the local simulation result and the live chain result side by side.

## Failure handling

- RPC disagreement, missing endpoints, or malformed ABI raises `RPCError`; the API returns HTTP 502 with the message.
- Unknown tape names return structured statuses (`unopened`, `unpaid`, `not-opened`, `ok`) instead of exceptions where possible.
- Unsupported circuits (latch/REF) and unsupported areas are explicit errors, not silent approximations.
