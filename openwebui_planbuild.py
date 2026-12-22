"""
title: SMARTINI’s Coding / Plan & Build
description: Gantt pilot · Type help or Update my Gantt project from GitHub. Review each Git action separately.
"""
import asyncio, hashlib, hmac, http.client, json, re, secrets, time
from pathlib import Path

class Pipe:
    def request(self, chat, text):
        key=Path('/app/backend/data/.coding-key').read_bytes()
        raw=json.dumps([int(time.time()),secrets.token_hex(16),chat,text]).encode()
        mac=hmac.digest(key,b'planbuild-v1\n'+raw,'sha256').hex()
        conn=http.client.HTTPConnection('127.0.0.1',14209,timeout=105)
        try:
            conn.request('POST','/pilot',raw,{'X-Signature':mac})
            response=conn.getresponse()
            if response.status!=200:return 'Pilot unavailable or access denied.'
            return json.load(response)['reply']
        finally:
            conn.close()

    async def pipe(self,body:dict,__user__:dict=None,__task__=None,__chat_id__=None):
        if __task__:return ''
        if not __user__ or __user__.get('role')!='admin' or __user__.get('id')!='OWNER_UUID':
            return 'Owner access required.'
        if not isinstance(__chat_id__,str) or not re.fullmatch('[a-zA-Z0-9_-]{8,128}',__chat_id__):
            return 'Use a saved chat for owner review.'
        last=body['messages'][-1]
        if last['role']!='user' or not isinstance(last['content'],str):return 'Send a text request directly.'
        text=last['content'].strip()
        chat=hashlib.sha256(__chat_id__.encode()).hexdigest()
        reply=await asyncio.to_thread(self.request,chat,text)
        def display(value):
            if not re.match(r'^[a-f0-9]{20} ',value):return value
            header,_,message=value.partition('\n')
            return '**Gantt sandbox / '+header[21:]+'** / [Workflow](DASHBOARD_URL#'+header[:20]+')\n\n'+message
        if not re.match(r'^[a-f0-9]{20} running\n',reply) or not body.get('stream'):
            return display(reply)
        async def watch():
            yield display(reply)+'\n\n'
            for _ in range(150):
                await asyncio.sleep(4)
                result=await asyncio.to_thread(self.request,chat,'status')
                if result[:20]!=reply[:20]:break
                if not result.startswith(reply[:20]+' running\n'):
                    yield display(result)
                    return
            yield 'Type status to check the latest result.'
        return watch()
