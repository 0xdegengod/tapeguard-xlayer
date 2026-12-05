# Ready-to-submit draft — X Layer TapeOut Accelerate

> Ready-to-submit draft. Do not submit until Obaro approves.

## Project name

TapeGuard for X Layer

## Track / project type

Tool / website / app that uses TapeOut circuits, processor contracts, and DeWEB onchain data on X Layer.

## Access link

- Local/demo: `python3 -m tapeguard --host 127.0.0.1 --port 8000` then open `http://127.0.0.1:8000`
- Repository: https://github.com/0xdegengod/tapeguard-xlayer
- Demo video: https://github.com/0xdegengod/tapeguard-xlayer/blob/main/demo/tapeguard-demo.mp4 (100 seconds, no voiceover)

## One-line description

TapeGuard verifies TapeOut circuit behavior and DeWEB file integrity on X Layer with read-only, multi-operator RPC checks.

## Product / service

TapeGuard is a verification console for the TapeOut ecosystem. It resolves TapeOut names to processors and ERC-6551 containers, replays circuit netlists against live `processor.eval`, audits DeWEB files against onchain SHA-256 declarations at a pinned block, and demonstrates a policy circuit as a majority-rule allow/deny oracle.

## Target users and reach

- TapeOut circuit builders who need to prove a published netlist matches live processor behavior.
- DeWEB site owners and users who want to know whether served files match the hashes committed onchain.
- Wallets, DAOs, and app teams that want a policy-circuit pattern for "allow only if at least two of three checks pass" before signing or publishing.
- Judges, auditors, and hackathon participants who need a no-spend way to inspect X Layer TapeOut state.

Reach: any X Layer user with an RPC endpoint can run the CLI or web UI; no account, wallet, or OKB is required.

## Revenue model

- Free open-source verifier for individuals and small teams.
- Hosted verification reports / CI checks for DAOs, app teams, and TapeOut builders (subscription or per-report fee).
- Enterprise audit API for DeWEB sites, processors, and policy-circuit integrations.
- Optional paid alerting when a monitored circuit netlist, DeWEB file hash, registry implementation, or payment state changes.

## Why users would pay / keep using it

- Trust: it does not ask for keys or transactions; it only reads chain state and compares independent operator responses.
- Evidence: every verdict is backed by concrete rows, hashes, block numbers, and contract addresses.
- Safety: it refuses to approximate unsupported circuits and fails closed on RPC disagreement.
- Ecosystem fit: it is built directly on TapeOut processor/netlist/eval semantics and DeWEB SiteRegistry/DomainBinding contracts.

## TapeOut / ecosystem usage

TapeGuard uses TapeOut on X Layer in three concrete ways:

1. **Processor/circuit verification** — fetches `circuitInfo`, `netlist`, and `eval` from processor `0x57F319CF056F72F48cF1dbb670F2A3DB007Aa355` (OrderGuard) and compares local simulation to live outputs. Demo circuit: `#3` (`6.2.272.tape`'s processor family), a 3-input majority circuit.
2. **DeWEB site audit** — resolves `6.2.272.tape`, derives container `0x43Eb520b45AAEDc24ED4cA3Ab29a6b384CF56956`, reads `SiteRegistry` manifests at a pinned block, fetches files via TapeKit `read`, and verifies declared SHA-256 hashes.
3. **Policy circuit demo** — evaluates OrderGuard circuit `3` as a majority policy oracle and shows local vs chain outputs for inputs such as `1,1,0`.

Onchain assets referenced:

- Processor factory: `0x1f09DAeFA827f02CBb40967cc91b259763760761`
- Container opener: `0x536adD8F30f03b69f6fbF29d425A816A0dC50106`
- SiteRegistry proxy: `0xd6EFb7adCc9c83dC4924Ad56f6a8E4e969b9ADB6`
- DomainBinding proxy: `0x68809Fd2fb343aA57D0aeB7f33Defe477c9666f9`
- OrderGuard processor: `0x57F319CF056F72F48cF1dbb670F2A3DB007Aa355`
- DeWEB site: `tape://6.2.272.tape`

## Demo video (100 seconds)

1. **Intro (0:00–0:08)** — problem, users, revenue model, and TapeOut usage on text cards.
2. **Resolve (0:15–0:32)** — enter `6.2.272.tape`; show processor, container, holder, opened/paid state.
3. **Circuit verification (0:32–0:55)** — verify OrderGuard circuit `3`; show 8/8 rows match live eval and the majority truth table.
4. **Policy demo (0:55–1:10)** — toggle three checks; show local and chain outputs agree, e.g. `1,1,0 -> allow`.
5. **DeWEB audit (1:10–1:32)** — audit `6.2.272.tape`; show pinned block, file hashes verified, registry implementation checks ok.
6. **Close (1:32–1:40)** — recap: read-only, no keys/transactions/OKB, open-source, built for TapeOut/DeWEB on X Layer.

## Judging criteria mapping

- **User value / commercial potential:** verifiable trust for TapeOut builders, DeWEB owners, and app teams; clear path to hosted reports/alerts.
- **Innovation:** combines circuit netlist replay, DeWEB hash audit, and policy-circuit evaluation in one read-only console.
- **Ecosystem integration:** directly uses TapeOut processor contracts, ERC-6551 containers, SiteRegistry, DomainBinding, and X Layer RPC on chain 196.
- **Product readiness / UX:** browser UI plus CLI, deterministic JSON output, explicit failure modes, no dependencies.
- **Demo video:** 100-second recording committed at `demo/tapeguard-demo.mp4`; covers problem, features, users, model, and TapeOut usage.

## Submission notes

- No new circuit was taped out for this entry; the project is a tool/site that verifies existing TapeOut/DeWEB deployments and uses onchain data, which the rules allow.
- No transactions, deployments, KYC, or spending are required to run the demo.
- Rules check: the live page does not require a real person's voice in the demo video; this entry uses a 100-second screen demo with text cards.
