"""Read-only JSON-RPC client for X Layer with operator-diverse agreement.

TapeGuard never sends transactions. For state-changing safety it also never
asks for, reads, prints, or commits private keys.
"""

from __future__ import annotations

import json
import random
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError


class RPCError(RuntimeError):
    pass


class InsufficientAgreement(RPCError):
    pass


@dataclass(frozen=True)
class Endpoint:
    url: str
    operator: str


# Operators are labelled from TapeKit's public X Layer configuration. OKX's own
# host and the thirdweb frontend are treated conservatively: thirdweb is counted
# with OKX because TapeKit's measurements found identical upstream behaviour,
# while dRPC is the independent second operator.
DEFAULT_ENDPOINTS = (
    Endpoint("https://rpc.xlayer.tech", "okx"),
    Endpoint("https://xlayerrpc.okx.com", "okx"),
    Endpoint("https://196.rpc.thirdweb.com", "okx"),
    Endpoint("https://xlayer.drpc.org", "drpc"),
)


class XLayerRPC:
    def __init__(self, endpoints: tuple[Endpoint, ...] | list[Endpoint] = DEFAULT_ENDPOINTS, timeout: float = 20.0):
        self.endpoints = tuple(endpoints)
        self.timeout = timeout

    def _post(self, endpoint: Endpoint, method: str, params: list[Any]) -> Any:
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        request = urllib.request.Request(
            endpoint.url,
            data=body,
            headers={"content-type": "application/json", "user-agent": "tapeguard-xlayer/0.1"},
        )
        deadline = time.monotonic() + self.timeout
        payload = None
        for attempt in range(4):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise RPCError(f"{endpoint.url}: request timed out")
            try:
                with urllib.request.urlopen(request, timeout=remaining) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                break
            except HTTPError as exc:
                if exc.code in (408, 425, 429, 500, 502, 503, 504) and attempt < 3:
                    delay = 0.5 * (2 ** attempt) + random.random() * 0.25
                    if time.monotonic() + delay < deadline:
                        time.sleep(delay)
                        continue
                raise
            except (URLError, TimeoutError):
                if attempt < 3:
                    delay = 0.5 * (2 ** attempt) + random.random() * 0.25
                    if time.monotonic() + delay < deadline:
                        time.sleep(delay)
                        continue
                raise
        if payload is None:
            raise RPCError(f"{endpoint.url}: no response")
        if "error" in payload:
            raise RPCError(f"{endpoint.url}: {payload['error']}")
        if "result" not in payload:
            raise RPCError(f"{endpoint.url}: missing result")
        return payload["result"]

    def _agree(self, method: str, params_for: Any) -> str:
        """Run one read against every endpoint and require exact agreement."""
        successes: dict[str, list[Endpoint]] = {}
        errors: list[str] = []
        with ThreadPoolExecutor(max_workers=len(self.endpoints)) as pool:
            futures = {
                pool.submit(self._post, endpoint, method, params_for(endpoint)): endpoint
                for endpoint in self.endpoints
            }
            for future in as_completed(futures):
                endpoint = futures[future]
                try:
                    result = future.result()
                except Exception as exc:  # node errors may be skipped; disagreement may not
                    errors.append(str(exc))
                    continue
                if not isinstance(result, str) or not result.startswith("0x"):
                    errors.append(f"{endpoint.url}: bad result")
                    continue
                successes.setdefault(result.lower(), []).append(endpoint)
        if not successes:
            raise RPCError("all X Layer RPC endpoints failed: " + "; ".join(errors[:3]))
        if len(successes) > 1:
            raise InsufficientAgreement("X Layer RPC endpoints disagreed")
        result, endpoints = next(iter(successes.items()))
        operators = {endpoint.operator for endpoint in endpoints}
        if len(operators) < 2:
            raise InsufficientAgreement(f"only one independent RPC operator answered ({sorted(operators)})")
        return result

    def eth_call(self, to: str, data: str, block: str | int = "latest") -> str:
        return self._agree("eth_call", lambda endpoint: [{"to": to, "data": data}, block])

    def eth_get_storage_at(self, address: str, slot: str, block: str | int = "latest") -> str:
        return self._agree("eth_getStorageAt", lambda endpoint: [address, slot, block])

    def eth_block_number(self) -> int:
        # Health/status only: use the first responsive endpoint, clearly not a
        # consensus read. Consensus reads go through eth_call().
        errors = []
        for endpoint in self.endpoints:
            try:
                result = self._post(endpoint, "eth_blockNumber", [])
                return int(result, 16)
            except Exception as exc:
                errors.append(str(exc))
        raise RPCError("all X Layer RPC endpoints failed: " + "; ".join(errors[:3]))
