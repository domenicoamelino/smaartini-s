"""Cross-platform controller. Only the Linux target runs services."""
import argparse
import os
from pathlib import Path
import re
import shlex
import shutil
import socket
import subprocess
import sys
import time
import json
import http.client

ROOT = Path(__file__).resolve().parents[1]
NAME = "smaartini-s"
SOURCE = "https://github.com/domenicoamelino/"+NAME+".git"
HOME = Path.home()
SYSTEM = ["systemctl","--user"]


def run(*cmd):
    print("+",shlex.join(str(v) for v in cmd),flush=True)
    subprocess.run(list(map(str,cmd)),check=True,cwd=ROOT)


def need(*names):
    missing=[name for name in names if not shutil.which(name)]
    if missing:
        raise SystemExit("Missing on target: "+", ".join(missing))


def free(*ports):
    for port in ports:
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1",port))
            except OSError:
                raise SystemExit(f"Port {port} unavailable. Keep existing services intact.")


def health(port,path):
    for _ in range(90 if port==8080 else 20):
        conn=http.client.HTTPConnection("127.0.0.1",port,timeout=3)
        try:
            conn.request("GET",path)
            response=conn.getresponse()
            body=response.read(32768)
            if response.status==200:
                return body
        except (OSError,http.client.HTTPException):
            pass
        finally:
            conn.close()
        time.sleep(2)
    raise SystemExit(f"Health check failed on loopback port {port}")


def remote(host,args):
    if not re.fullmatch(r"(?:[a-zA-Z0-9_][\w.-]*@)?[a-zA-Z0-9][a-zA-Z0-9.-]*",host):
        raise SystemExit("Use a verified SSH alias or user@hostname")
    cmd=["ssh","-o","StrictHostKeyChecking=yes"]
    if args==["clone"]:
        run(*cmd,host,shlex.join(["git","clone","--",SOURCE,NAME]))
        return
    if args[0]=="chat":
        cmd.append("-t")
    run(*cmd,host,"cd "+NAME+" && "+shlex.join(["python3","-B","tools/launch.py",*args]))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ssh",metavar="USER@HOST")
    parser.add_argument("action",choices=["clone",*ACTIONS])
    parser.add_argument("values",nargs="*")
    a=parser.parse_args()
    if a.ssh:
        return remote(a.ssh,[a.action,*a.values])
    if a.action=="clone":
        raise SystemExit("Clone is remote only. Run other commands from your local clone.")
    if sys.platform!="linux" or os.getuid()==0:
        raise SystemExit("Use a non-root Linux service account, or --ssh USER@HOST")
    if len(a.values)!=ACTIONS[a.action]:
        raise SystemExit(f"{a.action} expects {ACTIONS[a.action]} argument(s)")
    os.umask(0o077)
    execute(a.action,*a.values)


ACTIONS=dict(check=0,install=1,stage=1,start=0,status=0,webui=1,proxy=1)
UNIT=HOME/".config/systemd/user/smartinis-worker.service"
STATE=HOME/".local/share/smartinis"
ENV=STATE/"worker.env"


def settings(model,key):
    if not re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_./:-]{0,127}",model):
        raise SystemExit("Use an Ollama model tag")
    return "\n".join(["MEETING_API_KEY="+key,"MEETING_ROOT="+str(STATE/"data"),
        "MEETING_BIND=127.0.0.1","MEETING_PORT=8765","SMARTINIS_TEXT_ENABLED=1",
        "WHISPER_MODEL=turbo","WHISPER_THREADS=4","REPORT_MODEL="+model,
        "REVIEW_MODEL="+model,"REPORT_LANGUAGE=English","REPORT_TIMEOUT=1200",""])


def service():
    if any(not re.fullmatch('/[a-zA-Z0-9_./-]+',str(p)) for p in (ROOT,STATE)):
        raise SystemExit("Use simple absolute Linux paths without spaces")
    return f"""[Unit]
Description=SMARTINI private worker
After=network.target
[Service]
WorkingDirectory={ROOT}
EnvironmentFile={ENV}
ExecStart={STATE}/venv/bin/python -B {ROOT}/meeting_worker.py
Restart=on-failure
RestartSec=10
UMask=0077
[Install]
WantedBy=default.target
"""


def execute(action,*values):
    shared=HOME/'ai-platform'
    # Our own optional ingestion installer creates this one directory.
    ingestion_only=(shared.is_dir() and not shared.is_symlink() and
                    {p.name for p in shared.iterdir()}=={'ingestion'} and
                    not (shared/'ingestion').is_symlink() and
                    (shared/'ingestion/ingest_meetings.py').is_file() and
                    UNIT.is_file() and UNIT.read_text()==service() and ENV.is_file())
    if action in ('webui','proxy','install','stage','start') and shared.exists() and not ingestion_only:
        raise SystemExit('Shared host detected. Use a fresh Linux target.')
    if action in ("webui","proxy"):
        ui=action=="webui"
        image=values[0]
        repo="ghcr.io/open-webui/open-webui" if ui else "nginx"
        if not re.fullmatch(re.escape(repo)+r"@sha256:[0-9a-f]{64}",image):
            raise SystemExit("Pass a reviewed immutable digest for "+repo)
        free(8080 if ui else 8088)
        args=["docker","run","-d","--restart","unless-stopped","--network","host","--name","smartinis-"+action]
        if ui:
            args+=["-e","HOST=127.0.0.1","-e","PORT=8080","-e","WEBUI_AUTH=True",
                   "-e","OLLAMA_BASE_URL=http://127.0.0.1:11434","-v","smartinis-webui-data:/app/backend/data"]
        else:
            args+=["-v",str(ROOT/"deploy/nginx.conf")+":/etc/nginx/conf.d/default.conf:ro"]
        if ui and os.environ.get("SMARTINIS_OFFLINE")=="1":
            args+=["-e","OFFLINE_MODE=true","-e","HF_HUB_OFFLINE=1",
                   "-e","RAG_EMBEDDING_MODEL_AUTO_UPDATE=false","-e","WHISPER_MODEL_AUTO_UPDATE=false"]
        run(*args,image)
        health(8080 if ui else 8088,"/health" if ui else "/meeting-proxy-health")
        return
    if action in ("check","install","stage"):
        need("systemctl","ffmpeg")
        if action!="stage":
            need("ollama")
        run(*SYSTEM,"show","--property=Version")
        if action!="stage":
            run("ollama","list")
        run(sys.executable,"-c","import ensurepip,venv,sqlite3")
        if action=="check":
            return
        import secrets
        config=settings(values[0],secrets.token_hex(32))
        unit=service()
        free(8765)
        if any(f.exists() or f.is_symlink() for f in (UNIT,STATE,HOME/"ai-platform",ROOT/"worker.env")):
            raise SystemExit("Existing state, unit or shared installation. Use a fresh account.")
        if action=="install":
            run("ollama","show",values[0])
        else:
            print("Worker-only staging. No inference readiness check. Use check before model jobs.")
        STATE.mkdir(mode=0o700,parents=True)
        run(sys.executable,"-m","venv",STATE/"venv")
        run(STATE/"venv/bin/python","-m","pip","install","-r","requirements-asr.txt")
        run(STATE/"venv/bin/python","-c","import av,faster_whisper")
        UNIT.parent.mkdir(parents=True,exist_ok=True)
        for path,data in ((ENV,config),(UNIT,unit)):
            with path.open("x") as stream:
                stream.write(data)
        print("Installed, stopped. Review",UNIT)
        return
    if action=="start":
        if UNIT.read_text()!=service():
            raise SystemExit("Unexpected unit. Inspect it manually.")
        run(*SYSTEM,"daemon-reload")
        run(*SYSTEM,"enable","--now",UNIT.name)
    run(*SYSTEM,"is-active",UNIT.name)
    result=json.loads(health(8765,"/health"))
    if not result.get("ok") or not result.get("worker_alive") or not result.get("text_enabled"):
        raise SystemExit("Check worker logs, audio and text must be enabled")
    print("Worker health OK, audio and text enabled")


if __name__=="__main__":
    main()
