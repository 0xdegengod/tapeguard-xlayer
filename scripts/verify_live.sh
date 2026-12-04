#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

TAPEGUARD_LIVE=1 python3 -m unittest tests.test_live_xlayer -v
python3 -m tapeguard.cli health
python3 -m tapeguard.cli circuit --id 3 --rows 8 | python3 -c 'import sys,json; d=json.load(sys.stdin); assert d["verdict"] == "verified", d; print("circuit verified")'
python3 -m tapeguard.cli policy --signals 1,1,0 | python3 -c 'import sys,json; d=json.load(sys.stdin); assert d["allow"] is True, d; print("policy allow verified")'
python3 -m tapeguard.cli audit 6.2.272.tape --files 20 | python3 -c 'import sys,json; d=json.load(sys.stdin); assert d["verdict"] == "verified", d; print("deweb audit verified")'
