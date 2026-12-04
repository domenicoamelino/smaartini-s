#!/usr/bin/env bash
set -euo pipefail
if [[ $# -ne 3 ]]; then
    echo "Usage: $0 ORIGINAL_TRANSCRIPT BASELINE_TRANSCRIPT BASELINE_RECAP" >&2
    exit 2
fi
inputs=()
for input in "$@"; do inputs+=("$(realpath -- "$input")"); done
umask 077
cd -- "$(dirname -- "$0")"
base="$PWD"
cp -- "${inputs[0]}" "$base/original-transcript.json"
cp -- "${inputs[1]}" "$base/baseline-transcript.json"
cp -- "${inputs[2]}" "$base/baseline-recap.md"
sha256sum original-transcript.json baseline-transcript.json baseline-recap.md > input-sha256.txt
mkdir -p "$base/ollama-home"
if curl -sS --max-time 1 http://127.0.0.1:11439/api/version >/dev/null 2>&1; then
    echo 'Benchmark port already in use' >&2
    exit 1
fi
python3 - <<'PY'
import json, urllib.request
with urllib.request.urlopen('http://127.0.0.1:11434/api/ps', timeout=4) as response:
    if json.load(response)['models']:
        raise SystemExit('Live Ollama has a loaded model. Benchmark postponed.')
PY
env HOME="$base/ollama-home" OLLAMA_HOST=127.0.0.1:11439 \
    OLLAMA_MODELS=/usr/share/ollama/.ollama/models OLLAMA_VULKAN=1 \
    OLLAMA_IGPU_ENABLE=1 OLLAMA_FLASH_ATTENTION=1 OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 \
    OLLAMA_NO_CLOUD=1 /usr/local/bin/ollama serve > ollama.log 2>&1 &
daemon=$!
sample=''
cleanup() {
    if [[ -n "$sample" ]]; then kill "$sample" 2>/dev/null || true; fi
    kill "$daemon" 2>/dev/null || true
    wait "$daemon" 2>/dev/null || true
}
trap cleanup EXIT
for i in {1..20}; do
    if curl -fsS http://127.0.0.1:11439/api/version > version.json 2>/dev/null; then break; fi
    sleep 1
done
curl -fsS http://127.0.0.1:11439/api/version
python3 -u - "$daemon" > resources.tsv <<'PY' &
import os, sys, time
from pathlib import Path
pid = int(sys.argv[1])
print('epoch\tavailable_kib\tswap_free_kib\tdaemon_and_runner_rss_kib\tdaemon_and_runner_cpu_ticks\tgpu_vram_bytes\tgpu_gtt_bytes')
def stats(p):
    stat=Path(f'/proc/{p}/stat').read_text().rsplit(')',1)[1].split()
    rss=int(stat[21])*os.sysconf('SC_PAGE_SIZE')//1024
    return rss,int(stat[11])+int(stat[12])
def gpu(kind):
    path=Path(f'/sys/class/drm/card0/device/mem_info_{kind}_used')
    return path.read_text().strip() if path.exists() else ''
while Path(f'/proc/{pid}').exists():
    mem={line.split(':')[0]:line.split()[1] for line in Path('/proc/meminfo').read_text().splitlines()}
    try:
        children={child for task in Path(f'/proc/{pid}/task').glob('*/children')
                  for child in task.read_text().split()}
        pairs=[stats(p) for p in [pid,*children]]
        print(int(time.time()),mem['MemAvailable'],mem['SwapFree'],sum(x[0] for x in pairs),
              sum(x[1] for x in pairs),gpu('vram'),gpu('gtt'),sep='\t')
    except (OSError,ValueError):
        pass
    time.sleep(2)
PY
sample=$!
/usr/bin/time -v -o python-time.txt python3 -B meeting_intelligence.py \
  --owner benchmark --vocabulary "$base/benchmark-vocabulary.sqlite3" \
  recap "$base/original-transcript.json" "$base/run" --url http://127.0.0.1:11439
