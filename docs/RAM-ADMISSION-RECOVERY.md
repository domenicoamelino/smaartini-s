# Recovering from a RAM wait or stuck queue on MINISFORUM

Start in Traffic Control. Note the waiting job, its queue reason, the displayed
RAM floor and measurement, the processing slot, and the current operating mode.
In Open WebUI, cancel a stalled response from the chat if the stop control is
available. In SMARTINI’s, use **Cancel waiting job** only if you intend to cancel
that queued attempt. Its source is retained.

## Check what is holding up the work

Run these checks over SSH. They are read-only and use the Linux utilities already
used for host troubleshooting.

```bash
archive="$HOME/ai-platform/meetings"
worker="$HOME/ai-platform/transcription/meeting-worker-2.3"
lock="$archive/.smartinis-heavy.lock"

free -h
vmstat 5 4
ollama ps
python3 "$worker/operating_policy.py" --root "$archive" status
python3 "$worker/worker_lifecycle.py" --root "$archive" status
stat -c '%F %a %U:%G device=%d inode=%i %n' "$lock"
lslocks -o PID,COMMAND,TYPE,MODE,PATH
systemctl list-units --all --type=service --no-pager
systemctl list-timers --all --no-pager
```

In `vmstat`, use the interval rows after the first row. The `si` and `so`
columns show current swap activity. Allocated swap by itself can persist after
pressure passes. The host's available memory can be higher than the effective RAM
available to a service with its own limit. Compare both before changing a floor.

| What you see | What to do |
|---|---|
| RAM is below the floor and an active workload is progressing | Let it finish. Leave SMARTINI’s job queued and retry Open WebUI when RAM recovers. |
| The slot has a holder and the job has stopped making progress | Verify the holder and service logs before intervening. A quiet stage can still be active. |
| The slot is free and the queue is waiting | Check drain, mode, worker health, and workload-specific RAM requirements. Repeated higher-priority arrivals or a floor the host cannot sustain can also keep work waiting. |
| Swap-out continues or the host becomes unresponsive | Pause new SMARTINI’s heavy work, stop the identified workload gracefully, and check memory and intake again. |

If needed, inspect the identified PID or unit. Replace the examples with the PID
and exact unit name found on the host. Use the same `systemctl --user` and
`journalctl --user` variants if the relevant service runs under the user manager.

```bash
ps -o pid,ppid,stat,etime,%cpu,rss,cmd -p PID
systemctl status UNIT --no-pager
systemctl show UNIT -p MainPID -p MemoryCurrent -p MemoryMax -p ControlGroup
journalctl -u UNIT --since '20 minutes ago' --no-pager
```

## Intervene in this order

1. **Pause new SMARTINI’s heavy claims.** Prefer **System Control → Drain**.
   The command below is the SSH equivalent. Record whether the system was
   already drained so you can restore its prior state.

   ```bash
   python3 "$worker/worker_lifecycle.py" --root "$archive" drain --timeout 60
   ```

   If it times out, the drain stays requested. It pauses new SMARTINI’s heavy
   claims while the current holder finishes. Open WebUI uses its own admission
   path, so coordinate with anyone using chat during the incident.
2. **Cancel or stop the identified workload gracefully.** Use its application
   cancellation first. If an Ollama model is idle and you have confirmed it is
   safe to unload, use `ollama stop MODEL` with the exact name from `ollama ps`.
   Check `ollama ps` again. For a confirmed stuck SMARTINI’s service, an
   administrator can stop that exact unit with `sudo systemctl stop UNIT` and
   inspect its journal before starting it again. A worker-unit stop can
   temporarily affect intake if the unit also serves the dashboard or intake API.
   A shared Ollama restart affects all callers and is a last resort after
   checking for active work and coordinating the interruption.
3. **Verify recovery before resuming.** Confirm the slot is free in Traffic
   Control or by completing the drain check, swap-out has stopped, and
   available RAM meets the applicable floor. Check worker health and intake.
   If you initiated the drain, click **Resume** or remove it with the command
   below. Recheck the operating mode and watch one queued job or one chat
   request progress before returning to normal use.

   ```bash
   python3 "$worker/worker_lifecycle.py" --root "$archive" resume
   ```

Keep the lock file and queue records in place. Linux locks the inode, so deleting
or replacing `.smartinis-heavy.lock` can let two processes hold different inodes
at the same path. A process holding a lock releases it when its relevant file
descriptors close. After an interruption, inspect the durable job state and logs
before retrying a job that may already have published output.

For recurring waits, capture the floor, effective RAM, swap rates, affected
workload, holder PID or unit, and journal timestamps. Use that evidence to tune
the floor or reschedule the competing workload. The Linux tools above suffice
for manual recovery. An extra monitor can alert on a sustained wait, while
cancellation and service restarts remain operator decisions.
