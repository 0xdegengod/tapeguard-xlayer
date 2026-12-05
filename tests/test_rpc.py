import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from tapeguard.rpc import Endpoint, XLayerRPC


class _Response:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


class RpcRetryTests(unittest.TestCase):
    def test_post_retries_rate_limited_endpoint(self):
        calls = []

        def fake_urlopen(request, timeout):
            calls.append(request.full_url)
            if len(calls) < 3:
                raise HTTPError(request.full_url, 429, "Too Many Requests", {}, None)
            return _Response({"jsonrpc": "2.0", "id": 1, "result": "0x1"})

        rpc = XLayerRPC(endpoints=[Endpoint("https://example.com/rpc", "test")])
        with patch("urllib.request.urlopen", side_effect=fake_urlopen), patch("time.sleep", lambda seconds: None):
            result = rpc._post(rpc.endpoints[0], "eth_chainId", [])

        self.assertEqual(result, "0x1")
        self.assertEqual(len(calls), 3)


if __name__ == "__main__":
    unittest.main()
