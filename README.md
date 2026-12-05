# TapeGuard for X Layer

Read-only verification for TapeOut circuits and DeWEB sites on X Layer (chain 196).

TapeGuard answers three questions without wallets, private keys, transactions, or OKB spend:

1. **Resolve** a TapeOut name such as `6.2.272.tape` to its processor, ERC-6551 container, holder, and payment/open state.
2. **Verify** a circuit's published netlist against the live processor by replaying inputs through a local NAND simulation and comparing every output with `processor.eval`.
3. **Audit** a DeWEB site at a pinned block: read the `SiteRegistry` manifest, fetch each file through TapeKit `read`, and check the SHA-256 declared onchain against the bytes returned.

It also ships a small **policy-circuit demo**: OrderGuard circuit `3` is a 3-input majority gate, used here as an "allow only if at least two of three checks pass" policy oracle. The demo is read-only; it does not deploy a Safe guard or move funds.

## Quickstart

Requires Python 3.10+. No third-party packages.

```bash
python3 -m tapeguard --host 127.0.0.1 --port 8000
# open http://127.0.0.1:8000
```

CLI:

```bash
python3 -m tapeguard.cli health
python3 -m tapeguard.cli resolve 6.2.272.tape
python3 -m tapeguard.cli circuit --processor 0x57F319CF056F72F48cF1dbb670F2A3DB007Aa355 --id 3 --rows 8
python3 -m tapeguard.cli policy --preset majority-3 --signals 1,1,0
python3 -m tapeguard.cli audit 6.2.272.tape --files 20
```

Tests:

```bash
python3 -m unittest discover -s tests -v
TAPEGUARD_LIVE=1 python3 -m unittest tests.test_live_xlayer -v   # real read-only X Layer calls
```

## What it uses on X Layer

- Processor factory `0x1f09DAeFA827f02CBb40967cc91b259763760761`
- ERC-6551 container opener `0x536adD8F30f03b69f6fbF29d425A816A0dC50106`
- DeWEB `SiteRegistry` proxy `0xd6EFb7adCc9c83dC4924Ad56f6a8E4e969b9ADB6`
- Domain/payment binding proxy `0x68809Fd2fb343aA57D0aeB7f33Defe477c9666f9`
- OrderGuard processor `0x57F319CF056F72F48cF1dbb670F2A3DB007Aa355`, circuit `3`
- DeWEB name `6.2.272.tape` / `tape://6.2.272.tape`

RPC reads require exact agreement between at least two independent operators before a result is trusted.

## Honest scope

- Read-only: `eth_call`, `eth_getStorageAt`, and `eth_blockNumber` only.
- No private keys, wallet connections, transactions, deployments, or third-party submissions.
- X Layer only (area code `2`). Other TapeOut areas are rejected.
- Local simulation supports combinational NAND netlists. Netlists containing latch/REF gates are rejected rather than approximated.
- DeWEB audit verifies declared SHA-256 hashes and registry implementation slots; it does not prove offchain intent.

## Hackathon entry

Demo video (100s): [`demo/tapeguard-demo.mp4`](demo/tapeguard-demo.mp4).

See [`docs/SUBMISSION.md`](docs/SUBMISSION.md) for the ready-to-submit draft and [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the design notes.
