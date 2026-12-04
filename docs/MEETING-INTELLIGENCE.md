# Meeting Intelligence

The opt-in recap pipeline starts with the existing reviewed transcript. It leaves audio transcription, diarization, transcript review and approval, and indexing rules in the existing worker. With SMARTINIS_MEETING_INTELLIGENCE=1, new Medium and Long requests use Meeting Intelligence. Short requests and previously queued jobs use their existing pipeline. A generated recap remains a draft pending the existing explicit approval.

1. Extract atomic findings from bounded transcript chunks. Each finding cites an exact excerpt of an included source block. Excluded speech stays out.
2. Reconcile all candidate IDs in one global topic inventory. Record candidate duplicates, later corrections and unresolved contradictions for independent review. Reject incomplete or duplicate ID assignment. Large inventories and invalid direct reconciliation use global topic anchors with bounded assignment. Unassigned findings retain their original topic.
3. Recheck each finding against the cited transcript text and relevant peers. Reclassify proposals and decisions, require source wording for action owners and deadlines, and keep disputed and superseded claims visibly qualified. Transcript verification checks support from the reviewed text, whose recognition errors may still require human review.
4. Write explanatory notes under thematic headings. A bounded writing pass connects verified findings to relevant transcript background. An independent evidence pass checks the expanded prose and retains the verified-claims version if the prose fails review. Working files include extraction, stage cache, reconciliation, verification, timing and the rendered draft.

The worker stores vocabulary in meeting-vocabulary.sqlite3 under its archive root. The CLI uses the reviewer’s owner ID and supports inspection, manual suggestions and explicit approval. The acronym scan can add a pending expansion when the transcript itself supplies it. It can also suggest a repeated one-letter acronym variant if exactly one approved term matches. Only an approved mapping is included as a spelling hint in subsequent matching recap requests. The transcript and quoted evidence keep their reviewed wording.

The **Acronyms** link in the dashboard header opens your searchable vocabulary across meetings. Detected terms come from the transcript revisions currently indexed in Knowledge for your Audio meetings. Newly indexed meetings are included when the page loads. Withdrawn meetings stop contributing detected terms. Saved corrections stay in your vocabulary.

The meeting dashboard has an **Acronyms** tab. Select a detected term, enter the preferred wording and choose **Save suggestion**. Use **Edit** to change a saved suggestion and **Approve correction** to make it eligible for future recaps. The editor uses the signed-in reviewer’s vocabulary. Saving or approving also updates the meeting folder’s editable vocabulary-review.json, which reflects detected acronyms and current SQLite values. SQLite is the source of truth. Earlier generated runs retain their own vocabulary snapshots.

~~~sh
python meeting_intelligence.py --vocabulary /path/to/meeting-vocabulary.sqlite3 --owner REVIEWER vocabulary
python meeting_intelligence.py --vocabulary /path/to/meeting-vocabulary.sqlite3 --owner REVIEWER suggest "ASR wording" "Preferred term"
python meeting_intelligence.py --vocabulary /path/to/meeting-vocabulary.sqlite3 --owner REVIEWER approve "ASR wording" "Preferred term"
python meeting_intelligence.py --vocabulary /path/to/test.sqlite3 --owner benchmark recap /path/to/transcript.json /path/to/output --url http://127.0.0.1:11439
~~~

For an isolated benchmark on MINISFORUM, run the staging script with a private copy of the code and pass the original transcript, baseline transcript and baseline recap paths in that order. It reads the selected transcript and saved recap into staging, uses a separate loopback Ollama daemon and writes output and host telemetry under staging. Both daemons share physical hardware. Run when the live model is idle. Host GPU and memory readings include any other activity on the device.
