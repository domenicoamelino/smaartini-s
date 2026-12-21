#!/usr/bin/env bash
set -euo pipefail
bundle=$(cd -- "$(dirname -- "$0")" && pwd)
target="$HOME/ai-platform/ingestion"
if [[ -e "$target" ]]; then
    echo "Target already exists: $target. No files were overwritten."
    exit 1
fi
cd "$bundle"
helpers="$bundle"
if [[ ! -f "$helpers/operating_policy.py" ]]; then
    helpers=$(cd -- "$bundle/.." && pwd)
fi
PYTHONPATH="$helpers${PYTHONPATH:+:$PYTHONPATH}" python3 -m unittest -v test_ingestion
umask 077
for name in heavy_gate.py operating_policy.py resource_monitor.py knowledge_lifecycle.py text_store.py text_ingestion.py notes_document.py notes_ingestion.py; do
    test -f "$helpers/$name" || { echo "Missing helper $name. Use the complete source checkout."; exit 1; }
done
mkdir -p "$target"
for name in ingest_meetings.py README.md VALIDATION.txt meeting-ingestion.service meeting-ingestion.timer; do
    install -m 600 "$bundle/$name" "$target/$name"
done
for name in heavy_gate.py operating_policy.py resource_monitor.py knowledge_lifecycle.py text_store.py text_ingestion.py notes_document.py notes_ingestion.py; do
    install -m 600 "$helpers/$name" "$target/$name"
done
echo "Installed new ingestion tool in $target"
echo 'No existing service was changed and nightly scheduling is not enabled.'
echo "Next: python3 $target/ingest_meetings.py configure"
