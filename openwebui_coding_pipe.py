"""
title: SMARTINI’s Coding
description: Owner-only workspace proposals. Type help for examples.
"""
import json, time, hmac, secrets, http.client
from pathlib import Path

class Pipe:
    async def pipe(self, body: dict, __user__: dict = None, __task__=None):
        import asyncio, hashlib, re
        reply = await asyncio.to_thread(self._request, body, __user__, __task__)
        match = re.search(r"\[Review team for [\w-]+\]\(https://[^/]+/action/([\w-]+)\)", reply)
        if not match or not body.get('stream', False):
            return reply
        watch = hashlib.sha256(match[1].encode()).hexdigest()[:32]
        async def monitor():
            yield reply + "\n\nWatching for questions. You can stop this reply and type 'questions' later. Stopping delivery does not cancel approved work."
            query = {"messages": [{"role":"user","content":"watch "+watch}]}
            for i in range(240):
                await asyncio.sleep(5 if i < 60 else 10)
                result = await asyncio.to_thread(self._request, query, __user__, None)
                if result == "STOP":
                    yield "\n\nWatch ended. Type 'status' for details."
                    return
                if result.startswith("**") and "[Answer this question]" in result:
                    yield "\n\n---\n\n" + result
                    return
                if result != "WAIT":
                    break
            yield "\n\nDelivery ended. Type 'questions' to check the inbox."
        return monitor()

    def _request(self, body: dict, __user__: dict = None, __task__=None):
        if __task__:
            return ""
        if not __user__ or __user__.get("role") != "admin" or __user__.get("id") != "OWNER_UUID":
            return "Workspace access denied."
        msg = body["messages"][-1]
        if msg["role"] != "user" or not isinstance(msg["content"], str):
            return "Send a text request directly."
        text = msg["content"].strip()
        if not text or len(text)>4000:
            return "Send a request of 1–4000 characters."
        conn = http.client.HTTPConnection("127.0.0.1", 14197, timeout=15)
        try:
            key = Path("/app/backend/data/.coding-key").read_bytes()
            raw = json.dumps([int(time.time()), secrets.token_hex(16), text]).encode()
            conn.request("POST", "/proposal", raw, {"X-Signature":hmac.digest(key, raw, "sha256").hex()})
            res = conn.getresponse()
            if res.status == 200:
                return json.loads(res.read(32000))["reply"]
        except Exception:
            pass
        finally:
            conn.close()
        return "Workspace unavailable. Check status in OpenCode before retrying."

