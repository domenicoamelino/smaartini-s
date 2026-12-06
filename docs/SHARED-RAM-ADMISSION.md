# Shared RAM admission

SMARTINI’s operating policy supplies the shared `min_available_mib` floor. The
worker defers heavy queue claims when available memory is below that floor.
Existing workload-specific limits still apply. The Open WebUI gateway applies the
same floor to inference and leaves model listing and model metadata available.
Traffic Control shows the latest recorded RAM admission state for each app with
the measurement, configured floor and time of the decision. State changes go to
service logs. Prompts, user identifiers and model names are omitted.

## Staging

1. Use a disposable archive owned by the staging service account. Set a positive
   floor using `operating_policy.py --root STAGING_ARCHIVE set normal --min-available-mib MIB`.
2. Run `openwebui_ollama_guard.py --archive STAGING_ARCHIVE --port 11435
   --ollama-port STAGING_OLLAMA_PORT` as that account. The gateway listens on
   loopback only. Use a mock Ollama upstream for threshold tests.
3. Configure the isolated Open WebUI deployment’s effective Ollama connection
   to use `http://127.0.0.1:11435` if it shares the host network. Check for stored
   alternate connections before validating the route.
4. Prove that a permitted streaming chat completes, a deferred chat shows a
   retryable error, and metadata still works. Confirm that a SMARTINI’s intake
   remains available while its heavy queue is deferred and that Traffic Control
   displays both outcomes. Restore a lower threshold and confirm recovery.

Admission uses a point-in-time measurement. Concurrent work can reduce available
memory after admission, so benchmark runtime limits and stop conditions still
apply. The gateway covers Open WebUI connections configured to use it.

Production activation requires separate approval. Record the current Ollama
connection before promotion so it can be restored if the gateway fails.

See [Recovering from a RAM wait or stuck queue](RAM-ADMISSION-RECOVERY.md)
for Linux diagnostics and manual intervention.
