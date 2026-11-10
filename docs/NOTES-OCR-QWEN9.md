# Notes: PaddleOCR + Qwen 9B

Adapter 0.4.0 is deployed and active for new Notes uploads; effective OCR/9B settings, service health and served scripts were verified. A.2 remains in Hypercare.

The goal is a useful Markdown note from printed text, handwriting or mixed images. The pipeline separates measured OCR positions, visual transcription and recap generation. It no longer asks a language model to generate coordinates.

## Workflow

1. Preserve and verify the cached original and its oriented inference image, as before.
2. Run PaddleOCR 3.7.0 / PaddlePaddle 3.3.1 in a separate Python 3.12 environment. PP-OCRv5_server_det supplies text detection; latin_PP-OCRv5_mobile_rec reads Latin-script text, including the English/Dutch/Italian use case. Record all recognized text, scores and measured positions privately. No orientation/unwarping is applied in this step, so measurements refer to the exact supplied image. Invalid measurements fail rather than being clamped.
3. Qwen3.5:9b (installed Q4_K_M, pinned digest) verifies the image and OCR draft. Every OCR region is retained under its application-assigned ID or explicitly excluded with review uncertainty. Additional visible text/handwriting can be captured without a position. The model cannot output coordinates. Reading-order coverage is checked. OCR/vision disagreements and missing positions remain explicit review flags.
4. Human source review and explicit source approval remain required. Qwen 9B creates the Notes recap by selecting source IDs; the application attaches exact quotations from the reviewed source. A generated quote is no longer a model obligation. This validates traceability, not semantic truth.
5. Review/edit the Markdown recap, then separately approve that exact final revision for the existing approved-only nightly ingestion. Source and recap Markdown download buttons do not approve anything.

Audio continues using its existing model and settings. Research, Text, Telegram, ingestion scheduling and backup behavior are unchanged.

## Contracts and recovery

Legacy `smartinis-notes-page/1` keeps all existing strict geometry validation. New `smartinis-notes-page/2` accepts either a valid measured box or explicit `bbox:null` with a review uncertainty. Null means no position was measured; it never means a guessed full-page box. Existing revisions are not migrated or rewritten. Both schemas can appear in a multi-image document; IDs remain unique and source hashes remain mandatory.

The new backend is selected once per extraction task in `extract-backend.json`. Saved legacy extraction artifacts force legacy processing; changing the feature setting does not create a new OCR run or reset exhausted historical repair slots. New tasks use the selected OCR backend. Failed historical tasks remain untouched unless explicitly authorized through their existing controls. Do not reset a failed task's work directory or copy it into a fresh attempt to bypass its budget.

OCR results and completed vision responses are reused only for the same source/contract/input fingerprints. Vision transcription permits at most two bounded calls with explicit validation feedback. A reserved incomplete call is not automatically replayed after restart. Recap source-ID inference is similarly cached and never silently repeated after an interrupted reserved call. Original requests and partial output remain private. Oversized sources fail with split/manual-review instructions rather than truncation. A pipeline failure never causes automatic approval or ingestion.

OCR runs as a short-lived CPU subprocess before the vision model is loaded. It uses pinned local weights with Hugging Face offline mode during inference. The accepted worker/ASR environment is not upgraded. The shared processing lock and durable queue remain in use; Notes-specific 12 GiB available-memory admission does not raise Audio's admission threshold. Waiting work remains queued and appears in Notes and Traffic Control.

## Settings

`NOTES_EXTRACT_BACKEND=paddle-qwen`; `NOTES_MODEL=qwen3.5:9b`; `NOTES_RECAP_MODEL=qwen3.5:9b`. Both model digests are pinned to `56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90`. Context is 16,384 tokens with a 6,144-token maximum output. `NOTES_TWO_STAGE=1` remains enabled. OCR-specific Python/cache/model-directory/manifest paths are deployment-local and recorded privately in the configuration backup. No credentials or private source text belong in public roadmap metadata.

OCR weights and the resolved Python dependency list must remain available alongside the isolated environment while this backend is active. Never delete that environment as temporary staging cleanup. `requirements-notes-ocr.txt` belongs only in the isolated OCR environment, never the Audio environment.

## Validation and limits

The test set covers strict v1/v2 contracts, measured bounds and nonfinite values, no invented positions, low-confidence/disagreement flags, missing/unknown source IDs, additional handwriting with no OCR detection, cache/restart limits, memory waits, source approval, final approval, approved-only ingestion and withdrawal. Existing Notes, Traffic Control, Knowledge, Audio, Text and Research Traffic regressions run on Linux.

Real local-model checks use synthetic EN/NL/IT printed sentences, a public handwriting fixture and a mixed page. All final source-ID recaps reach unapproved Markdown review. Known negations and amounts are retained in the printed/mixed source checks. The earlier quotation-generating recap failed on the sparse handwriting fixture; the final source-ID design fixes that mechanical failure without claiming the reading itself is correct. Handwriting is only a single public word, and its reading is flagged uncertain. This does not establish accuracy on the owner's handwriting, full handwritten pages, complex diagrams or a broad document distribution. Human comparison with the original and owner testing remain necessary. No historical private image was used in these model checks.

The public handwriting fixture is from [Hugging Face's OCR test fixtures](https://huggingface.co/datasets/hf-internal-testing/fixtures_ocr). It is retained privately for research testing and excluded from source/release packages. Product reference documentation: [PaddleOCR](https://www.paddleocr.ai/main/en/version3.x/pipeline_usage/OCR.html), [Qwen 9B](https://ollama.com/library/qwen3.5:9b).

## Deployment and rollback

Install only at an idle shared slot with hash-checked source/configuration baselines and consistent database snapshots. Update the canonical `notes_document.py` in both the worker and the ingestion directory so new approved v2 sources remain readable. Change only the listed Notes environment keys; preserve all other configuration bytes. Restart and verify effective settings, live assets, health and preservation of revisions, approvals, withdrawal state, both failed-note archives and unrelated runtime code.

The preferred rollback disables the new backend and restores the prior Notes model/settings, while keeping the v2-compatible readers. This is necessary once users have created v2 revisions. Never restore old databases, sources, approvals or ingestion ledgers for routine code rollback, and never replace a reader with a v1-only implementation after v2 revisions exist. Retain the isolated OCR environment, weights and archived attempts. The deployment helper and exact private backup path are recorded in the release report. No commit, push or public roadmap publication is part of activation.

## Activation record

All 229 Linux regression tests passed, followed by the final focused OCR/approval/ingestion checks. Real printed, single-word handwriting-fixture and mixed-page tests reached unapproved Markdown recap review using source-ID evidence. Browser-logic checks passed for Markdown export, unapproved-draft labeling and blocking stale recap downloads while edits are unsaved. The authenticated owner/browser workflow and full-page handwriting quality still require owner acceptance.

Latest private server backup: `/home/um870-server/ai-platform/backups/notes-ocr9-20261106-124222-9756faf2`. Disable the new backend with `python3 ~/ai-platform/staging/notes-paddle-qwen9-20261106/deploy_ocr9.py --apply --disable /home/um870-server/ai-platform/backups/notes-ocr9-20261106-124222-9756faf2` only after an explicit rollback decision. This restores prior Notes settings while retaining v2-compatible readers. The settings transformation was tested on synthetic configuration; no live rollback was executed. Old A.2.1 full-file rollback helpers must not be used to replace these compatibility readers.

The server audit verified unchanged revisions, approvals, withdrawal rows, both failed-note archives, unrelated runtime code and non-Notes settings. No historical retry or final approval was performed. Source/handbook updates remain uncommitted and unpushed; public roadmap publishing was not performed.
