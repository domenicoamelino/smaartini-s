import asyncio
import hmac
import json
import unittest
from unittest.mock import patch
import openwebui_coding_pipe as client


class CodingTests(unittest.TestCase):
    def setUp(self):
        self.pipe = client.Pipe()
        self.owner = dict(id="OWNER_UUID", role="admin")
        self.body = dict(messages=[dict(role="user", content="status")])

    @patch.object(client.http.client, "HTTPConnection")
    def test_denials(self, http):
        for user in [None, dict(id="other", role="admin"), dict(id="OWNER_UUID", role="user")]:
            self.assertIn("denied", self.pipe._request(self.body, user))
        http.assert_not_called()

    @patch.object(client.http.client, "HTTPConnection")
    def test_signature(self, http):
        conn = http.return_value
        response = conn.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"reply":"ok"}'
        with patch.object(client.Path, "read_bytes", side_effect=FileNotFoundError):
            self.assertIn("unavailable", self.pipe._request(self.body, self.owner))
            conn.request.assert_not_called()
        with patch.object(client.Path, "read_bytes", return_value=bytes(32)):
            self.assertEqual(self.pipe._request(self.body, self.owner), "ok")
        method, path, raw, headers = conn.request.call_args.args
        self.assertEqual((method, path), ("POST", "/proposal"))
        self.assertEqual(json.loads(raw)[2], "status")
        self.assertEqual(headers["X-Signature"], hmac.digest(bytes(32), raw, "sha256").hex())

    def test_question(self):
        async def collect():
            stream = await self.pipe.pipe(dict(self.body, stream=True), self.owner)
            return [chunk async for chunk in stream]
        replies = ["[Review team for trial](https://example.invalid/action/demo)",
                   "**Question** [Answer this question](https://example.invalid/inbox)"]
        with patch.object(self.pipe, "_request", side_effect=replies) as request, patch.object(asyncio, "sleep"):
            chunks = asyncio.run(collect())
        self.assertIn("Answer this question", chunks[-1])
        self.assertTrue(request.call_args.args[0]["messages"][0]["content"].startswith("watch "))
