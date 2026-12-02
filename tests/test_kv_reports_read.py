#!/usr/bin/env python3
# tools/kv_reports_read.py pages through the KV key list and reads each value
# over the REST API with the bearer token, with the HTTP layer mocked.
#
#     python3 tests/test_kv_reports_read.py
import _path  # puts tools/ on sys.path
import io
import json
import unittest
from unittest import mock

import kv_reports_read as m


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class ReadAll(unittest.TestCase):
    def test_pages_and_values(self):
        seen = []

        def fake(req, timeout=0):
            seen.append((req.full_url, req.get_header("Authorization")))
            u = req.full_url
            if "/keys?" in u and "cursor=" not in u:
                b = {"success": True, "result": [{"name": "r:2026-12-01:a"}],
                     "result_info": {"cursor": "c1"}}
            elif "/keys?" in u:
                b = {"success": True, "result": [{"name": "r:2026-12-02:b"}],
                     "result_info": {"cursor": ""}}
                assert "cursor=c1" in u
            else:
                return Resp(b'{"note":"x"}')
            return Resp(json.dumps(b).encode())

        with mock.patch.object(m.urllib.request, "urlopen", fake):
            out = m.read_all("TOK", "ACCT")
        self.assertEqual(out["keys"], ["r:2026-12-01:a", "r:2026-12-02:b"])
        self.assertEqual(out["values"]["r:2026-12-02:b"], '{"note":"x"}')
        self.assertTrue(all(a == "Bearer TOK" for _, a in seen))
        self.assertIn("/accounts/ACCT/storage/kv/namespaces/" + m.NAMESPACE, seen[0][0])
        self.assertIn("values/r%3A2026-12-01%3Aa", seen[2][0])
        self.assertIn("prefix=r%3A", seen[0][0])

    def test_refused_list(self):
        with mock.patch.object(m.urllib.request, "urlopen",
                               lambda r, timeout=0: Resp(b'{"success":false,"errors":[1]}')):
            with self.assertRaises(RuntimeError):
                m.read_all("T", "A")


if __name__ == "__main__":
    unittest.main()
