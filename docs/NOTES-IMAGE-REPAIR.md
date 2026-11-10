# A.2.1 — Handwritten Notes image recognition reliability

## Latest authorized retry — exhausted, manual review required

The user explicitly authorized the one remaining targeted attempt for `note-dfb41143b2a94037a835cc0231397cef`. The existing durable task reused the cached original extraction and completed first repair. Only repair slot 2 was issued; it completed normally in approximately 54 seconds, without truncation.

The model returned B000033 and B000034 as corrected blocks, but simultaneously listed both in unresolved_ids. This contradictory response was rejected in full. The two-attempt budget is exhausted: the note remains failed with current revision 0, no published source revision and no approval. The source image and every previously saved attempt artifact matched their pre-retry hashes. No third call, coordinate clamping, dropped unresolved flag, automatic approval or Knowledge ingestion was performed.

The model's reliability issue remains open; a further automatic retry is not the next step. Use manual source review/correction with the original image and retained extraction. Any manual save or subsequent approval requires a deliberate user action. A.2 remains in Hypercare. Roadmap reviewed: no status change is needed; the localization/owner-acceptance gate already remains open.


## Active follow-up — adapter 0.3.2

The newly reported failed note exposed a real model-contract failure: the model repeated two invalid boxes, added unrequested IDs and reported the same IDs as both corrected and unresolved. Version 0.3.1 correctly rejected the response but stopped before using its remaining slot.

The follow-up separates regional repair instructions from full-page transcription. Each request schema now restricts IDs, list sizes and source hash to the exact requested targets. Machine-readable response errors identify duplicate/overlapping, unrequested and missing IDs. A malformed response is rejected in full, then its exact errors accompany the remaining bounded attempt. Identical invalid responses stop; no third attempt, coordinate clamping, content dropping or identity guessing is allowed.

Completed legacy requests are reused only when their source, regions, original validation errors, preserved IDs and attempt number match the current target. Their saved input, raw response, metadata and original error remain unchanged; additional diagnostics are versioned separately. Explicit retry can therefore reuse the original extraction and first completed repair, using only the remaining slot. Failed historical jobs are never automatically requeued.

All 213 Linux offline regression tests passed. A separate real-model synthetic probe exposed an unresolved quality limitation: the model returned an in-bounds box that did not cover the known visible text (maximum normalized center error 0.22375). Structural validity does not prove image grounding. This release improves the repair contract and bounded recovery; it does not establish reliable localization. Human source review remains mandatory, and A.2 stays in Hypercare.

The two runtime modules are deployed and the worker is healthy. All 79 Audio revisions and 17 Notes revisions, Notes job/task/approval rows, both failed-note artifact directories and unrelated runtime files were unchanged. No historical retry, approval or ingestion ran. One synthetic model probe ran only in isolated staging using synthetic content and the shared resource slot.

Latest private runtime backup: `/home/um870-server/ai-platform/backups/notes-a211-followup-20261106-102108-13126498`. For an explicitly requested code-only rollback to adapter 0.3.1, use `python3 ~/ai-platform/staging/deploy_notes_a211_followup.py --apply --rollback /home/um870-server/ai-platform/backups/notes-a211-followup-20261106-102108-13126498`. The same idle/hash safeguards apply. Never restore the accompanying database snapshots for routine code rollback. The earlier deployment/backup record below remains historical.


Deployed and active after explicit user authorization. Live model/owner acceptance remains pending. A.2 remains in Hypercare.

## Recognition and review

An initial extraction is strictly validated. Each per-region diagnostic records its source image hash, zero-based region index, source region ID, original coordinates, error code and violated constraint. A failed page and every model response remain private in the existing task work directory. No content is clamped, discarded or synthesized to pass validation.

For uniquely identified invalid regions, the adapter reinspects the same hash-verified oriented image derived from the cached original. The request contains exact validation errors, failed regions, and IDs of the preserved regions. It asks for a regional repair envelope, not another complete transcription. Source text remains untrusted data. A response must account for every requested ID exactly once as a correction or explicitly unresolved. Unknown, duplicate or missing IDs, wrong source hashes and model-supplied review flags are rejected. Ambiguous initial IDs and page/relation structure failures require manual review rather than guessed identity repair.

The initial extraction plus at most two targeted model calls is the hard limit for the durable task. A correction changes only targeted regions. Every remaining region, source ID, relation and page field is preserved; newly valid regions are preserved during a second repair. The entire merged page is revalidated with the canonical validator before publishing an unapproved draft. Identical invalid output stops early. Unresolved, malformed, rejected or exhausted repairs produce the existing recoverable failure/manual transcription workflow.

## Queue, restart and diagnostics

The durable Notes queue, shared heavy-processing slot, installed local model checks and existing memory admission remain in place. Waiting work stays queued without loading a model. The Notes page, shared dashboard and Traffic Control show extraction, repair attempt/region count, validation, resource/slot waits, and manual review. Failed Notes have a review link in Traffic Control; no automatic historical retry is introduced.

`regional-validation-N.json` contains structured errors. `targeted-repair-N/repair-input.json` reserves a repair slot before inference; request metadata retains the exact feedback. The adapter saves raw response, merged candidate and stage progress separately. A completed repair is reused after restart only when its original hash and exact feedback match. An interrupted reserved call fails recoverably instead of being automatically sent again, so restarts cannot reset the two-call budget. Explicit Retry on the same task reuses its completed artifacts and never resets exhausted slots. Use manual transcription after an exhausted/interrupted repair; generating a fresh task requires a deliberate user workflow. Legacy `validation-retry-1` files remain untouched and are not reused as targeted repairs.

Approval remains a separate human action bound to an immutable revision. Successful repair does not approve, ingest, restore withdrawn Knowledge or change any prior revision. Existing source approval, separate final approval, owner isolation, approved-only nightly ingestion and withdrawal controls are unchanged. Audio recap details, Research, Text, Telegram, ingestion, backups and model selection are outside this release.

## Validation

Run `python tools/check_notes.py`, `python tools/check_traffic.py`, `python tools/check_knowledge.py`, `python tools/check_review.py` and `python tools/check_roadmap.py`. `tools/check_all.py` now includes the Notes suite. Tests use synthetic sources and fake model/Knowledge services. The request transport test verifies the actual cached image bytes and exact feedback attachment without network inference. The repair suite covers boundaries, booleans/nonfinite values, duplicate/wrong/missing IDs, partial success, strict post-merge rejection, repeat failures, restart reuse and interrupted-call limits.

For private archived reproduction run `python tools/replay_notes_failure.py PRIVATE_NOTE_DIRECTORY`. It checks the cached original and derivative hashes, replays the saved 42-region failure and identical legacy coordinates, then verifies that an identical targeted response produces recoverable manual review. It never invokes a model, modifies the original task, or emits transcribed text. An archived replay does not establish that the real model will correct spatial geometry. Real image reinspection and authenticated browser acceptance remain explicit gates before marking A.2.1 delivered.

Local validation: the final Notes/Traffic Control/Knowledge withdrawal/shared dashboard run passed all 138 checks after correcting the Windows harness import path. Audio recap detail/resources and Text completed 69 checks with two existing optional dependency skips. The Research Traffic Control regression also passed. Roadmap validation, changed Python compilation and Notes/Traffic JavaScript syntax passed. On Windows the verification harness uses UTF-8 mode and garbage-collects SQLite handles before temporary fixture cleanup; the production Linux code was not changed to accommodate the harness. Authorized isolated Linux verification subsequently passed all 208 tests without skips, plus roadmap validation. Production runtime files and the historical failed note matched their pre-test hashes. No model calls or deployment occurred. Authenticated browser and live model acceptance remain pending. No live model was invoked.

## Rollback

No database migration or data restoration is needed. Before any separately authorized deployment, wait for the shared slot and Notes worker to be idle; record hashes and back up only changed runtime files. Deploy the adapter and `notes_repair.py` together with progress readers/UI. Do not deploy during a running extraction. Record the exact deployed and previous hashes and validate the staged package first.

For a local source rollback, use the recorded pre-change file backup and manifest. Restore only files whose current hash still equals the recorded A.2.1 after-hash; stop on concurrent edits. Remove new files only when their hashes also match. Preserve Git index and all unrelated changes. For an eventual runtime rollback, follow the same code-only rule after idle checks and restart the existing worker through its established operations procedure. Never restore old review databases, immutable revisions, source images, approvals, ingestion ledgers or withdrawal state as part of code rollback. Retain repair artifacts for diagnosis; do not requeue historical failed tasks. Restoring the prior adapter restores its old no-feedback retry behavior, so keep failed recognition in manual review until an approved fix is active.

## Initial runtime deployment

The seven tested runtime files are active after explicit authorization, idle/hash checks, backup and worker restart. Service health, live file fingerprints and served Notes/Traffic scripts passed verification. All 78 Audio revisions and 17 Notes revisions, Notes approvals/job/task records, the complete historical failed note and unrelated runtime files were preserved. No historical retry, approval, model call or ingestion was performed. A.2 remains in Hypercare; real-model/owner acceptance remains pending.

The health endpoint retains its existing hardcoded Notes 0.3.0 label. The active adapter source is 0.3.1; deployed file fingerprints and the restarted worker are activation evidence.

Private server backup: `/home/um870-server/ai-platform/backups/notes-a211-20261106-094032-af34d983`. It includes consistent database snapshots for disaster recovery; never restore those snapshots for routine code rollback. The staged helper is `~/ai-platform/staging/deploy_notes_a211.py`. For an explicitly requested runtime rollback after reviewing the impact, run `python3 ~/ai-platform/staging/deploy_notes_a211.py --apply --rollback /home/um870-server/ai-platform/backups/notes-a211-20261106-094032-af34d983`. It requires idle queues and matching hashes, preserves live databases/revisions/approvals/withdrawal state, and restarts the worker. Backup fingerprint verification passed; runtime rollback was not executed.
