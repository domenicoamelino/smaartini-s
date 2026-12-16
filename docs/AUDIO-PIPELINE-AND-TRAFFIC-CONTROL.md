# SMARTINI’s Audio pipeline and Traffic Control

Production reference updated 16 December 2026.

## End-to-end workflow

```mermaid
flowchart TD
    U["Upload recording in Open WebUI"] --> Q["Audio waits in Traffic Control"]
    Q --> A["Whisper Turbo transcribes and saves a checkpoint"]
    A --> D{"Speaker separation enabled?"}
    D -->|Yes| P["Pyannote proposes anonymous speaker labels"]
    D -->|No| T["Transcript ready for review"]
    P --> T
    T --> S["Optional speaker identification and transcript corrections"]
    S --> C["Confirm transcript and choose meeting type, length and model"]
    C --> R{"Recap length"}
    R -->|Short| H["Selected model writes from source notes"]
    R -->|Medium or Long| L["Selected model extracts, reconciles and verifies findings"]
    L --> W["Selected model writes and audits explanatory prose"]
    H --> V["Save recap draft"]
    W --> V
    V --> B["Review and explicitly approve a recap revision"]
    B --> K["Eligible for nightly Open WebUI Knowledge indexing"]
```

| Component | Role |
|---|---|
| Open WebUI and the meeting worker | Accept the recording and track the job independently of the browser session. |
| Whisper large-v3-turbo | Runs locally through faster-whisper on CPU using INT8. It detects spoken languages automatically and records word timestamps. |
| Pyannote Community-1 | Optionally aligns anonymous speaker labels with timed words. The transcript remains available when speaker separation fails. |
| Transcript review | Lets you download the transcript, set the meeting end, correct passages and choose a recap format, length and model. Confirming the transcript queues generation. |
| Speaker identification | Shows up to three examples per detected label. Play a clip beside its text. A saved name applies to clear turns with that label. Individual corrections take precedence. |
| Selected model in local Ollama | Writes the recap. Gemma 4 12B is the default. General, 1:1, Interview, Learning Session and Strategy Alignment guide layout and emphasis. Short and Medium/Long follow different existing generation routes. |
| Recap review and ingestion | Approval applies to a saved revision. The nightly 03:00 Europe/Amsterdam job indexes eligible revisions into Open WebUI Knowledge. |

Regenerate from a confirmed transcript to request a new recap using that transcript. Recording transcription and speaker separation are performed during audio processing.

## Stopping an operation

Open **Traffic Control** from the shared dashboard. **Waiting** shows queued work and its position. **Running** shows the current operation and its reported activity. Use **Stop** on a running Audio or Audio recap job, review what will be removed, and confirm twice. The row shows **Stopping** while the worker reaches a safe checkpoint and cleans up.

```mermaid
flowchart TD
    R["Running Audio or Audio recap"] --> S["Choose Stop"]
    S --> C1{"Confirm the consequences?"}
    C1 -->|No| R
    C1 -->|Yes| C2{"Confirm stop and cleanup?"}
    C2 -->|No| R
    C2 -->|Yes| P["Stopping"]
    P --> Q{"Last completed stage"}
    Q -->|Transcription unfinished| A["Remove uploaded audio and partial files"]
    Q -->|Completed transcript exists| B["Keep recording and transcript, discard unfinished speaker work"]
    Q -->|Recap in progress| D["Discard unfinished recap and keep previous saved versions"]
```

| When you stop | Removed | Still available |
|---|---|---|
| Initial transcription is unfinished | Uploaded recording and partial job files | A cancelled status entry in Traffic Control |
| Transcription has finished and speaker separation is running | Unfinished speaker-separation files | Recording and completed transcript for review |
| A first recap is generating | Unfinished recap and its working files | Confirmed transcript, ready for a new recap request |
| A replacement recap is generating | Unfinished replacement and its working files | Transcript, previous recap and any approved revision |

**Cancel waiting job** applies to jobs that have yet to start. It retains source files and previous revisions. Running Notes and Research jobs remain monitoring-only.

## Checkpoints and safeguards

- Stop requests are scoped to the job owner. A request accepted while an operation is running is saved so the worker can finish cleanup after a restart.
- The worker checks for cancellation during speech recognition, speaker separation and streamed recap generation. **Stopping** can remain visible until the current step reaches a checkpoint.
- Recap publication checks for a stop request before writing the next revision. The previously approved version stays eligible for Knowledge indexing.

The cancellation cases passed in development. Production verification confirmed that Traffic Control serves the updated controls, the restarted worker is healthy and the ingestion timer is active. No live job was stopped during rollout verification.
