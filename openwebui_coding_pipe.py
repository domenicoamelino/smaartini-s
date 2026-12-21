"""
title: SMARTINI’s Coding
description: Describe a feature, review the draft, then open owner review. Ask for progress or pending questions.
"""
import json, time, hmac, secrets, http.client
from pathlib import Path

class Pipe:
    async def pipe(self, body: dict, __user__: dict = None, __task__=None, __chat_id__=None):
        import asyncio, hashlib, re
        # Only use the chat identifier injected by Open WebUI, never message text.
        context = {}
        if isinstance(__chat_id__, str) and re.fullmatch(r"[a-zA-Z0-9_-]{8,128}", __chat_id__):
            context["chat"] = __chat_id__
        reply = await asyncio.to_thread(self._request, body, __user__, __task__, **context)
        for _ in range(90):
            if not re.fullmatch(r"B1_WAIT [0-9a-f]{32}", reply):
                break
            await asyncio.sleep(2)
            query = {"messages": [{"role": "user", "content": reply}]}
            reply = await asyncio.to_thread(self._request, query, __user__, None, **context)
        if reply.startswith("B1_WAIT "):
            return "Planning timed out. Check show draft before retrying. No work was approved."
        if reply.startswith("**Draft plan v"):
            reply += "\n\nThis draft stays in this chat. For progress on approved work, ask 'Is this task still ongoing?' in either interface."
        match = re.search(r"\[Review team for [\w-]+\]\(https://[^/]+/action/([\w-]+)\)", reply)
        if not match or not body.get('stream', False):
            return reply
        watch = hashlib.sha256(match[1].encode()).hexdigest()[:32]
        async def monitor():
            yield reply + "\n\nOnly the owner page can start work. Watching for progress and questions. The workflow link follows approved attempts. Type 'results' to reopen it later. You can stop this reply and type 'questions' later. Stopping delivery does not cancel approved work."
            query = {"messages": [{"role":"user","content":"watch "+watch}]}
            last = None
            for i in range(420):
                await asyncio.sleep(3 if i < 180 else 6)
                result = await asyncio.to_thread(self._request, query, __user__, None)
                if result.startswith(("LIVE ", "FINAL ")):
                    if result != last:
                        label = "**Run summary**\n\n" if result.startswith("FINAL ") else ""
                        if label and "No net file changes since approval" in result:
                            label = "**Run summary | No changes**\n\n"
                        elif label and "Verification incomplete" in result:
                            label = "**Run summary | Review needed**\n\n"
                        message = result.split(" ", 1)[1]
                        if label and "Desktop and mobile browser checks passed" in result:
                            message += "\n\nOpen Workflow and select Tester for layout and interaction checks. Review the appearance before accepting."
                        elif label and "Browser checks failed" in result:
                            message += "\n\nOpen Workflow and select Tester to inspect the failed browser check."
                        if label and "Optional design feedback recorded" in result:
                            message += "\n\nThe Architect recorded nonblocking suggestions. Check Tester and Reviewer for acceptance evidence."
                        if label and "**Decision log**" in message:
                            message += "\n\nOpen Workflow and select a stage for evidence and handoffs."
                        yield "\n\n---\n\n" + label + message
                        last = result
                    if result.startswith("FINAL "):
                        return
                    continue
                if result == "STOP":
                    yield "\n\nWatch ended. Type 'results' for recent runs."
                    return
                if result.startswith("**") and "[Answer this question]" in result:
                    yield "\n\n---\n\n" + result + (
                        "\n\nCheck the workflow decision log for the blocker. Answer the product decision in your own words. Leave implementation details "
                        "to the team. An answer alone grants no permission. Review the follow-up before it starts."
                    )
                    return
                if result != "WAIT":
                    break
            yield "\n\nDelivery ended. Type 'questions' to check the inbox."
        return monitor()

    def _request(self, body: dict, __user__: dict = None, __task__=None, chat=None):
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
            fields = [int(time.time()), secrets.token_hex(16), text]
            if chat:
                identity = json.dumps([__user__["id"], chat]).encode()
                fields.append(hmac.digest(key, b"coding-chat-v2"+identity, "sha256").hex())
            raw = json.dumps(fields).encode()
            conn.request("POST", "/proposal", raw, {"X-Signature":hmac.digest(key, raw, "sha256").hex()})
            res = conn.getresponse()
            if res.status == 200:
                return json.loads(res.read(32000))["reply"]
        except Exception:
            pass
        finally:
            conn.close()
        return "Workspace unavailable. Check status in OpenCode before retrying."

