# Operations for the reference installation

These commands assume [INSTALL.md](INSTALL.md): checkout `~/smartinis`, service `smartinis`, proxy container `smartinis-proxy`, private data `~/smartinis-data`. Original MINISFORUM users have different names/paths; use [PoC operations](POC-OPERATIONS.md) instead.

## Restart and reboot

Wait for active jobs/uploads to finish before restarting. Restart recovery requeues interrupted jobs from archived audio, rather than continuing at the exact segment/chunk.

```bash
sudo systemctl restart smartinis
curl --retry 5 --retry-connrefused --retry-delay 1 --fail http://127.0.0.1:8765/health
journalctl -u smartinis -n 60 --no-pager
```

After a server reboot, reconnect using your normal address and check:

```bash
systemctl is-active smartinis
sudo docker ps --format 'table {{.Names}}	{{.Status}}'
curl --fail http://127.0.0.1:8765/health
curl --fail http://127.0.0.1:8088/meeting-proxy-health
curl --fail http://127.0.0.1:8088/api/version
curl --fail http://127.0.0.1:11434/api/tags
```

The worker is enabled by the install guide and proxy uses `unless-stopped`. WebUI and Ollama startup behavior belongs to their prerequisite installation. Inspect those services/policies rather than recreating containers or pulling updated images. If using Tailscale, check `sudo tailscale serve status`; otherwise inspect your HTTPS entry point.

## Recover a failed writer

```bash
cd ~/smartinis
set -a
. ./worker.env
set +a
"$HOME/smartinis/.venv/bin/python" recover_meeting_job.py YOUR_JOB_ID
```

Run once while other processing is idle, keeping SSH connected. It requires a failed job with transcript/analysis files and reuses checked results without repeating transcription. The original job becomes completed only after publication. For an interrupted chat use `status JOB_ID`; do not resubmit merely to retrieve a result. Failed uploads/ASR require separate diagnosis and a new submission after the cause is fixed.

## Backup

Wait for processing/uploads to finish, stop the worker and take a coherent backup of the entire private data directory, including SQLite sidecars. For the generic path:

```bash
mkdir -p ~/smartinis-backups
chmod 700 ~/smartinis-backups
sudo systemctl stop smartinis
recap_backup="recap-$(date +%Y%m%d-%H%M%S).tar.gz"
(umask 077; tar -czf "$HOME/smartinis-backups/$recap_backup" -C "$HOME" smartinis-data)
sudo systemctl start smartinis
```

If backup fails, restart the service and fix the problem; do not trust an incomplete file. Copy verified backups to separate protected storage. Also privately back up worker.env, service/proxy settings, image references and the WebUI data volume (accounts/chats/functions/Valves). Locate its real mounts rather than guessing names. Git holds source, not runtime data or secrets.

Test restores into a separate scratch directory. Stop services before restoring live databases, preserve the current data as rollback, restore private permissions/ownership and verify all health endpoints. Exact WebUI restore steps depend on its prerequisite deployment.

## Typical issues

- Missing Python path: use the absolute venv path and correct checkout directory.
- Missing API key: load worker.env in each new CLI session; never paste it in chat.
- Upload card absent: check Pipe enabled, PUBLIC_ORIGIN, user settings, Rich UI compatibility and HTTPS route.
- Worker unreachable: verify host-vs-bridge networking; loopback is namespace-specific.
- Source validation rejects report: retain files, inspect model audit, recover rather than disabling checks.
- Disk growth: no automatic retention is implemented; plan protected backups and deliberate cleanup.

When troubleshooting, don't share raw request/response logs, capability URLs or meeting text publicly. Use redacted synthetic reproductions.

## Knowledge ingestion and monitoring

Use [ingestion operations](../ingestion/README.md) and [monitoring operations](../monitoring/README.md)
for their independent user services, locks, state backup and rollback. The audio
worker uses a system service; ingestion/monitoring use `systemctl --user` under
the account that installed them. Restarting the audio service does not run ingestion.
The dashboard only records wrapper runs; direct legacy importer calls bypass it.
Before shutdown, wait for audio and ingestion work. After startup inspect both
system and user services and verify the timer; a completed recap alone does not
prove successful indexing or Telegram delivery.
## Stage 0.7 System Control

Open **Traffic Control** with an Open WebUI administrator account. The System
Control panel shows configured or effective mode, maintenance state, the shared
heavy slot, and a sampled resource view. Standard accounts keep their existing
owner-scoped queue view. The panel updates every ten seconds while the page is
visible and offers a manual refresh.

Select an operating mode and apply it, or use **Drain heavy work** to hold new
heavy claims while current work finishes. Watch the slot and the drain status.
**Resume heavy work** clears the hold and retains the configured mode and resource
floors. Intake and reads remain available. When preparing to power off, still
check active uploads and use the host's normal shutdown commands.

## Stage 0.6 drain and shutdown

Run the lifecycle CLI on the Linux host as the archive owner:

```bash
python3 worker_lifecycle.py --root "$HOME/ai-platform/meetings" drain --timeout 120
python3 worker_lifecycle.py --root "$HOME/ai-platform/meetings" status
python3 worker_lifecycle.py --root "$HOME/ai-platform/meetings" resume
```

Drain persists a maintenance hold for new heavy work while the service continues
serving intake and reads. It waits for the shared heavy slot and leaves the hold
in place on timeout (exit 75). A successful drain indicates only that the heavy
slot is idle. Stop starting uploads and wait for uploads in progress before
restarting or powering off. Resume clears the hold and restores the configured
policy, including any resource limits or automatic protection. The hold survives
a worker or host restart until the operator explicitly resumes.

On SIGTERM the worker closes its listener, signals cooperative processing and
allows the processing, research and notification threads a shared 10-second
grace period. Use the reference unit's 15-second stop timeout and `KillMode=mixed`
when promoting the service settings, so the main process can coordinate children
and systemd can clear lingering processes at its deadline. After exit, startup
recovers interrupted Audio and Notes work and resumes pending recap checkpoints.
An interrupted upload returns to the choose-file state. In-flight research
requires explicit resubmission when its external outcome is uncertain.
Uncertain notification delivery remains recorded for review.

For planned maintenance, drain first. The ordinary systemd stop and OS shutdown
commands are still used for the actual service or host stop. The lifecycle CLI
does not stop services or change the ingestion timer.

## Stage 0.5 operating policies

Run the policy command as the archive owner. Use the root shared by the meeting
worker, research heavy lock and ingestion.

```bash
python3 operating_policy.py --root "$HOME/ai-platform/meetings" status
python3 operating_policy.py --root "$HOME/ai-platform/meetings" set audio
python3 operating_policy.py --root "$HOME/ai-platform/meetings" set normal
```

| Mode | New heavy work eligible |
|---|---|
| Normal | Audio transcription/diarization, recap, Notes, research and nightly ingestion |
| Audio | Audio transcription/diarization and recap, in their current order |
| Coding | Reserves the slot for the future coding workload |
| Nightly | Sequential knowledge ingestion using the existing timer or a manual invocation |
| Protection | Heavy claims pause while intake and read access continue |

Mode changes apply to the next admission check. In-flight work keeps the shared
slot until it finishes. Nightly mode distinguishes active processing from
deferred queue entries, including waiting uploads. Research's queue wait clock
pauses when policy defers it. Previously approved external-query reviews retain
their own expiry rules. The timer schedule itself stays as configured.

An absent file starts in Normal mode. An invalid policy enters Protection.
Optionally set `--min-available-mib` and `--min-free-disk-mib` to measured floors.
A configured reading below its floor, or unavailable, temporarily selects
Protection. This clears when readings recover. Changes preserve floors unless
overridden. Set a floor to `0` to disable it. Repair an invalid file by specifying
the desired mode and both limits explicitly. Temperature, runtime health, and
process-crash admission policies remain outside this initial implementation.

The policy applies to the installed application claim points and scheduled
ingestion. The coding agent and public RAG are future integration work. Direct
Ollama calls remain outside the application policy. Before using a shared mode
in production, verify that both the worker and the installed ingestion package
use the Stage 0.5 policy files.

## Stage 0.4 recap queue recovery

The existing recap queue records each claim and outcome in SQLite. A memory deferral
stores its retry time with the attempt. The review response exposes recent queue
attempts separately from generation diagnostics. After an interrupted worker starts
again, pending recap work is requeued. If a valid result had already been checkpointed,
the worker can publish it without invoking the model again. Draft publication, completion
and notification enqueue share a transaction. The draft still needs explicit user
approval before knowledge ingestion. Existing model-stage caches handle interruptions
before the final result checkpoint.

## Stage 0.3 heavy-work claims

The worker holds the archive's existing heavy lock across the queue claim and
processing. Audio, recap and Notes share this lock with scheduled ingestion and
private research when those processes use the same archive. The worker keeps
its current processing order and SQLite state. After a worker crash, normal
startup recovery can requeue an interrupted claim and reuse any supported caches.

`SMARTINIS_MIN_HEAVY_HEADROOM_MIB` is an optional additional floor for new Audio,
recap and Notes claims. With a floor configured, a low or unavailable effective
RAM reading leaves the job queued. Existing task-specific checks remain in
effect. This floor uses the worker's visible cgroup, does not reserve memory for
Ollama, and does not check independently submitted Ollama requests. Choose and
validate a floor before enabling it in the running deployment.

## Stage 0.2 resource snapshot

From the reviewed source directory on the Linux host, run the private operator command:

```bash
python3 resource_monitor.py --path "$HOME/ai-platform"
```

Use the filesystem that holds SMARTINI’s data. Add `--pid PID` for each process whose RSS you need. The command displays only the selected process IDs and memory readings. `--no-ollama` skips HTTP. Otherwise the command reads only the loopback version and residency endpoints, with `--ollama-port` available when the local port differs.

The JSON includes an observation timestamp and collection duration. Each invocation collects a fresh snapshot. Consumers retaining a snapshot should check its age before using it. Missing readings are `null`. An empty resident-model list means Ollama answered successfully and had no models loaded. CPU busy is a short host-wide sample that excludes I/O wait. Linux pressure fields contain ten-second stall percentages. GPU memory counters describe overlapping capacity on integrated graphics and are separate from calculated RAM headroom.

Effective RAM is scoped to the collector and its visible cgroup v2 ancestors. Run in the relevant Linux scope when checking a constrained collector. Headroom conservatively considers current usage against each finite ancestor limit and host available memory. It does not estimate reclaimable cgroup cache. The CPU quota and affinity are reported separately. Process RSS is a point reading and may overlap across processes.

The operator command collects data on demand. Stage 0.2 adds no background process, workload admission, queue writes or changes to Ollama residency. A smoke run uses existing model metadata only. Validate fixture coverage with `python3 -m unittest discover -s review_tests -p test_resource_monitor.py`.
