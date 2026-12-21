// Public planning metadata. Edit the JSON object; keep IDs stable.
// Steps express order only, never calendar dates, durations or effort.
window.SMARTINI_ROADMAP = {
  "schemaVersion": 2,
  "phases": [
    {
      "id": "p1",
      "title": "01 / Foundation · Delivered"
    },
    {
      "id": "p2",
      "title": "02 / Product Validation & Showcase · Provisional"
    },
    {
      "id": "p3",
      "title": "03 / Groceries-list product · Intentionally undefined"
    },
    {
      "id": "p4",
      "title": "04 / Agent horizons · TBD"
    }
  ],
  "tasks": [
    {
      "id": "chat",
      "phase": "p1",
      "title": "Local chat",
      "description": "Delivered local chat foundation.",
      "status": "delivered",
      "dependsOn": [],
      "milestone": false,
      "step": null
    },
    {
      "id": "audio",
      "phase": "p1",
      "title": "Audio 2.7.1",
      "description": "Delivered reviewed audio transcription and recap workflow.",
      "status": "delivered",
      "dependsOn": [],
      "milestone": false,
      "step": null
    },
    {
      "id": "notes",
      "phase": "p1",
      "title": "Notes 0.3.0",
      "description": "Delivered Notes review/approval foundation; A.2 remains in Hypercare. The active replacement extraction pipeline uses dedicated OCR measurements plus coordinate-free Qwen 9B transcription and source-referenced Markdown recaps for printed, handwritten and mixed pages. Existing immutable revisions, source/final approvals and approved-only ingestion are preserved. Isolated regression checks and sample Markdown generation passed; runtime activation is verified and owner testing is pending. Full-page handwriting and complex-layout accuracy remain open acceptance gates.",
      "status": "delivered",
      "dependsOn": [],
      "milestone": false,
      "step": null
    },
    {
      "id": "text",
      "phase": "p1",
      "title": "Text 0.1.0",
      "description": "Delivered direct Text entry workflow.",
      "status": "delivered",
      "dependsOn": [],
      "milestone": false,
      "step": null
    },
    {
      "id": "dashboard",
      "phase": "p1",
      "title": "Shared dashboard",
      "description": "Delivered shared Audio, Notes and Text dashboard. The Audio review workspace includes a shortcut to edit the meeting title through the existing draft save flow. Deployed assets and worker health are verified. An authenticated title save has yet to be verified live.",
      "status": "delivered",
      "dependsOn": [],
      "milestone": false,
      "step": null
    },
    {
      "id": "approvals",
      "phase": "p1",
      "title": "Human approvals",
      "description": "Delivered review and separate approval gates before Knowledge.",
      "status": "delivered",
      "dependsOn": [],
      "milestone": false,
      "step": null
    },
    {
      "id": "ingestion",
      "phase": "p1",
      "title": "Nightly ingestion",
      "description": "Delivered nightly ingestion of approved knowledge.",
      "status": "delivered",
      "dependsOn": [],
      "milestone": false,
      "step": null
    },
    {
      "id": "telegram",
      "phase": "p1",
      "title": "Telegram",
      "description": "Delivered readiness and ingestion notifications.",
      "status": "delivered",
      "dependsOn": [],
      "milestone": false,
      "step": null
    },
    {
      "id": "traffic",
      "phase": "p1",
      "title": "Traffic Control",
      "description": "Delivered queue monitoring and waiting-job cancellation.",
      "status": "delivered",
      "dependsOn": [],
      "milestone": false,
      "step": null
    },
    {
      "id": "recovery",
      "phase": "p1",
      "title": "Recovery foundation",
      "description": "Delivered workflow recovery and archive/state restore drill. Full-platform recovery is not yet certified.",
      "status": "delivered",
      "dependsOn": [],
      "milestone": false,
      "step": null
    },
    {
      "id": "population",
      "phase": "p2",
      "title": "Knowledge population",
      "description": "Populate representative Audio, Notes and Text privately. Public examples must be synthetic.",
      "status": "provisional",
      "dependsOn": [
        "ingestion",
        "approvals"
      ],
      "milestone": false,
      "step": 0
    },
    {
      "id": "lifecycle",
      "phase": "p2",
      "title": "Indexed revision / retract / restore",
      "description": "Validate indexed revisions, withdrawal and explicit restoration across sources. Existing lifecycle capabilities are the baseline.",
      "status": "provisional",
      "dependsOn": [
        "population"
      ],
      "milestone": false,
      "step": 1
    },
    {
      "id": "rag",
      "phase": "p2",
      "title": "Cross-source RAG & absent answers",
      "description": "Evaluate grounded cross-source answers, citations, conflicts and clear absent or insufficient-evidence answers.",
      "status": "provisional",
      "dependsOn": [
        "lifecycle"
      ],
      "milestone": false,
      "step": 2
    },
    {
      "id": "aging",
      "phase": "p2",
      "title": "Knowledge aging & temporal truth",
      "description": "Validate supersession, dated facts, historical queries and stale knowledge handling.",
      "status": "provisional",
      "dependsOn": [
        "rag"
      ],
      "milestone": false,
      "step": 3
    },
    {
      "id": "retrieval",
      "phase": "p2",
      "title": "Retrieval / Obsidian decision",
      "description": "Compare retrieval quality and the role of Obsidian. Record an evidence-backed architecture decision.",
      "status": "provisional",
      "dependsOn": [
        "aging"
      ],
      "milestone": false,
      "step": 4
    },
    {
      "id": "ssd",
      "phase": "p2",
      "title": "SSD capacity planning",
      "description": "Measure growth and headroom privately; decide capacity and retention needs.",
      "status": "provisional",
      "dependsOn": [
        "recovery"
      ],
      "milestone": false,
      "step": 0
    },
    {
      "id": "backup",
      "phase": "p2",
      "title": "Backup & full-platform recovery",
      "description": "Extend the archive/state drill to verified full-platform restore, including configuration and dependencies. Keep backups private.",
      "status": "provisional",
      "dependsOn": [
        "ssd",
        "recovery"
      ],
      "milestone": false,
      "step": 1
    },
    {
      "id": "security",
      "phase": "p2",
      "title": "Security & reliability",
      "description": "Review access boundaries, dependency risks, failures, rollback and reliability. Cloud CI uses synthetic fixtures only.",
      "status": "provisional",
      "dependsOn": [
        "backup",
        "lifecycle"
      ],
      "milestone": false,
      "step": 3
    },
    {
      "id": "cicd",
      "phase": "p2",
      "title": "CI/CD in GitHub Actions",
      "description": "CI/CD configuration is running on GitHub: pinned GitHub Actions for repository-wide fatal lint, synthetic offline tests, security and secrets scans, source-only package and public Pages builds. Pages delivery requires manual confirmation and environment gates. The initial hosted test run exposed a missing Pillow test dependency; CI now installs the existing pinned image dependency before the synthetic suites. A successful hosted rerun and branch/environment protections remain to be verified. No private server access, meeting data, runtime credentials or backups.",
      "status": "provisional",
      "dependsOn": [
        "recovery"
      ],
      "milestone": false,
      "step": 0
    },
    {
      "id": "appearance",
      "phase": "p2",
      "title": "SMARTINI’s appearance",
      "description": "Midnight/Forest skins, persisted browser choice, existing sidebar/welcome logos and exact greeting deployed for Open WebUI 0.12.3. Live HTML injection, asset hashes/MIME types, dashboard reachability and worker health verified. Authenticated desktop logos, Midnight palette, Appearance selector and exact greeting verified after a hard refresh. Logo backing panels removed with a light monochrome treatment on dark themes; already-open tabs may need a hard refresh. Original proxy retained for rollback; WebUI and worker were not restarted. Full authenticated Audio/Notes/Text, chat, accessibility and workflow regression checks remain outstanding.",
      "status": "provisional",
      "dependsOn": [
        "chat"
      ],
      "milestone": false,
      "step": 2
    },
    {
      "id": "showcase",
      "phase": "p2",
      "title": "Public demo / video / docs",
      "description": "Create a synthetic interactive showcase, video and documentation. This roadmap is the first static artifact; full demo/video remain future work. Review every public asset.",
      "status": "provisional",
      "dependsOn": [
        "retrieval",
        "security",
        "cicd",
        "appearance"
      ],
      "milestone": false,
      "step": 5
    },
    {
      "id": "release",
      "phase": "p2",
      "title": "Final release checkpoint",
      "description": "Manual go/no-go review of retrieval evidence, recovery, capacity, security, CI gates and showcase. Optional LoRA is not a release dependency.",
      "status": "provisional",
      "dependsOn": [
        "showcase",
        "backup",
        "ssd",
        "aging",
        "security"
      ],
      "milestone": true,
      "step": 6
    },
    {
      "id": "lora",
      "phase": "p2",
      "title": "Optional LoRA feasibility",
      "description": "Optional feasibility only: establish value, compute cost and privacy constraints. Training and cloud data transfer are not approved.",
      "status": "optional",
      "dependsOn": [
        "retrieval"
      ],
      "milestone": false,
      "step": 4
    },
    {
      "id": "groceries",
      "phase": "p3",
      "title": "Groceries-list product",
      "description": "Intentionally undefined. Scope and validation criteria await a future product decision.",
      "status": "tbd",
      "dependsOn": [
        "release"
      ],
      "milestone": false,
      "step": null
    },
    {
      "id": "web",
      "phase": "p4",
      "title": "Project A.3 · Web research agent",
      "description": "Optional Web Check presets deployed for three local models. Browser checks verified cancellation, a cited follow-up and privacy refusal. A narrow fallback for grammatical article collisions passed isolated and live checks with query approval preserved. A synthetic address was absent from recorded external requests. Broader false positives, citation formatting and source quality remain open. General public and private research promoted to production with guarded backup and rollback. Starter cards and an in-chat help guide explain public web, approved Knowledge and Auto/Hybrid modes; work is a web-mode alias. General subjects and extra public research from approved notes are supported. Ambiguous queries pause for owner approval of exact wording, separately from Knowledge ingestion. Durable progress and resource waits retained; existing Functions and workflow versions preserved. Date reconciliation, tutorial accuracy and authenticated popup acceptance remain documented limitations, not completed validation.",
      "status": "provisional",
      "dependsOn": [
        "chat",
        "approvals"
      ],
      "milestone": false,
      "step": 2
    },
    {
      "id": "coding",
      "phase": "p4",
      "title": "Coding agent",
      "description": "SMARTINI and OpenCode share conversational planning with separate drafts and owner review. Isolated routing verified with simulated inference. Reference deployment verified for draft generation, explanation, progress and pending questions. Execution-first planning and optional review feedback deployed on the reference installation. A linked trial reached the Developer. A supervised fallback passed browser acceptance. Autonomous delivery remains open. Standalone web checks report desktop and mobile results in chat. Decision summaries link chat to per-agent evidence, blockers and workflow handoffs. Historical reconstruction and isolated browser checks passed. Team summaries distinguish measured edits, empty attempts and incomplete verification. Bounded recovery passed isolated checks with simulated editor responses. Coding results and monitor links group approved attempts under one request with separate owner confirmations. Isolated history replay and browser checks passed. The coding client clarifies owner decisions and separates streamed updates. Matching manager support for web source inspection and internal technical questions passed isolated replay. Live integration remains pending. Optional coding client supports natural language requests, per-chat clarification drafts, editable repository-aware plans with version and snapshot checks, live workflow progress, completion summaries and optional test suggestions and owner-reviewed proposals. Requires a separate Local Coding Desk manager, owner verification and isolated workspaces. Validate signed proposals, question delivery and denial on a fresh host before adoption. Linux deployment and terminal access have scripted entry points. A clean Linux guest passed worker startup, sign-in, protected dashboard data and approved text export. Model jobs, Knowledge indexing and integrated coding checks remain open on a fresh host.",
      "status": "tbd",
      "dependsOn": [
        "groceries"
      ],
      "milestone": false,
      "step": null
    },
    {
      "id": "assistant",
      "phase": "p4",
      "title": "Personal assistant",
      "description": "Future horizon. Scope TBD. Dependencies are provisional sequencing assumptions.",
      "status": "tbd",
      "dependsOn": [
        "web",
        "coding"
      ],
      "milestone": false,
      "step": null
    },
    {
      "id": "resource-monitor",
      "phase": "p2",
      "title": "Stage 0.2 · Read-only resource monitoring",
      "description": "A read-only operator command reports hardware capacity, pressure and model residency. Both memory profiles and missing telemetry are covered by fixtures. A one-off host check verified native capacity readings. Deployment and acceptance are pending.",
      "status": "provisional",
      "dependsOn": [
        "traffic"
      ],
      "milestone": false,
      "step": 0
    },
    {
      "id": "heavy-dispatch",
      "phase": "p2",
      "title": "Stage 0.3 · Heavy-work claims",
      "description": "The meeting worker shares the heavy slot with or without Notes. Synthetic checks cover resource deferral and interrupted SQLite claim recovery. Live activation passed a synthetic upload-to-draft-recap run. The optional RAM floor remains unset.",
      "status": "provisional",
      "dependsOn": [
        "resource-monitor"
      ],
      "milestone": false,
      "step": 1
    },
    {
      "id": "recap-queue-recovery",
      "phase": "p2",
      "title": "Stage 0.4 · Durable recap recovery",
      "description": "Live SQLite tracking covers recap attempts and resource deferrals. Isolated crash recovery reused a saved result. A production smoke job published one draft and notification and cleared its temporary checkpoint.",
      "status": "provisional",
      "dependsOn": [
        "heavy-dispatch"
      ],
      "milestone": false,
      "step": 2
    },
    {
      "id": "operating-policies",
      "phase": "p2",
      "title": "Stage 0.5 · Operating policies",
      "description": "Live archive-wide rules govern new heavy claims while intake remains available. Normal mode and durable recap publication were verified in production. Mode switching and resource protection passed isolated host checks.",
      "status": "provisional",
      "dependsOn": [
        "recap-queue-recovery"
      ],
      "milestone": false,
      "step": 3
    },
    {
      "id": "worker-lifecycle",
      "phase": "p2",
      "title": "Stage 0.6 · Graceful drain and shutdown",
      "description": "Live maintenance holds pause new heavy claims while intake remains available. The production smoke job stayed queued during the hold and completed after resume. Full-host reboot validation remains open.",
      "status": "provisional",
      "dependsOn": [
        "operating-policies"
      ],
      "milestone": false,
      "step": 4
    },
    {
      "id": "system-control",
      "phase": "p2",
      "title": "Stage 0.7 · System Control dashboard",
      "description": "Live Traffic Control shows host and worker status and supports administrator-only mode, drain and resume controls. A signed-in production administrator verified the panel and live readings.",
      "status": "provisional",
      "dependsOn": [
        "worker-lifecycle"
      ],
      "milestone": false,
      "step": 5
    },
    {
      "id": "phase-zero-release",
      "phase": "p2",
      "title": "Stage 0.8 · Validation and release",
      "description": "Verify deployed components, reproducible dashboard assets, recovery fixtures and release packages. Full offline checks passed on the target host. Hosted CI and remaining operational validation are pending.",
      "status": "provisional",
      "dependsOn": [
        "system-control"
      ],
      "milestone": true,
      "step": 6
    },
    {
      "id": "shared-ram-admission",
      "phase": "p2",
      "title": "Shared RAM admission",
      "description": "Check effective RAM before starting heavy work and show RAM waits on the Audio and Notes screens and surface both apps’ admission decisions in Traffic Control. Validate the Open WebUI inference route and recovery in staging before the coding-engine benchmark.",
      "status": "provisional",
      "dependsOn": ["phase-zero-release"],
      "milestone": false,
      "step": 6
    },
    {
      "id": "audio-recap-detail",
      "phase": "p2",
      "title": "Audio recap detail and regeneration",
      "description": "Short, Medium and Long drafts from the full confirmed Audio transcript, repeat regeneration and optional private instructions are deployed. Coverage checks, cached recovery, immutable approvals and withdrawal safeguards verified through regression and real-model evaluations. Large coverage-validation failures recover through bounded, strictly validated topic groups with cached retry. RAM-aware admission prefers the full context, retains detail budgets and pauses/resumes cached work safely. Paused attempts do not block other ready work. Medium and Long recap structure checks replace unfinished sections with their validated source notes, retaining complete sections. Escaped Markdown block breaks are normalized before validation. Bounded recovery remains available when this repair cannot be validated. Meeting Intelligence adds opt-in global topic reconciliation, transcript verification, explanatory thematic recap notes with a separate prose evidence check and owner-approved vocabulary. The Acronyms tab supports editing and approval with a private JSON view of the SQLite vocabulary. The dashboard header opens a reviewer-wide, searchable acronym library that detects terms in indexed Audio transcripts. An isolated transcript benchmark completed. Factual and classification errors require further review before enablement. Meeting-type recap formatting, optional speaker identification with playable audio excerpts and graceful stops for running Audio and recap work are live. Recap model selection is live for transcript confirmation and regeneration. An isolated synthetic model comparison supports Gemma 4 12B as the default, with Qwen 3.5 9B for Short and Gemma 4 26B for dense transcripts. Broader benchmark validation remains pending. The Markdown documentation companion is built in CI and awaits public rollout. Owner acceptance remains pending.",
      "status": "provisional",
      "dependsOn": [
        "audio",
        "traffic",
        "approvals"
      ],
      "milestone": false,
      "step": 0
    }
  ],
  "steps": [
    "Populate",
    "Validate",
    "Evaluate",
    "Refine",
    "Decide",
    "Showcase",
    "Release",
    "Future"
  ]
};
