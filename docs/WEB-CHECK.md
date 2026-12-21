# Web Check for ordinary chat

**On the shared UM870**, refresh Open WebUI and start a saved chat. Search the model picker for **Web Check**. Choose Qwen 3.5 9B, Gemma 4 12B or Gemma 4 26B. Each preset uses its existing local model. The original model entries remain unchanged. When a question needs current facts, this optional inlet filter pauses for your consent. The selected model writes the answer. The separate SMARTINI’s Research worker still uses its configured local model to plan queries, check privacy and produce sourced findings. No switch to the Research chat is required.

## Try it

1. Start a saved chat with an enabled model. Ask "Explain recursion." This should go straight to the model.
2. Ask "When was GTA VI released?" or send "/web GTA VI official release status". Look for a preview of the exact public queries. A lookup can include up to three search calls and six matching public pages. Check for private details before accepting.
3. Decline first. The turn stops without sending the queries. Send "/local explain what you know about GTA VI" for an offline answer. No standing consent is stored.
4. Ask again and approve once. Check the linked sources, timing and uncertainty in the answer. An announced date alone does not establish that a release happened.
5. In another conversation ask a normal question, then "Can you double check that on the internet?" The previous user question supplies the topic. The previous assistant answer and whole transcript are excluded from the planner. For one claim in a long answer, use "/web" followed by that claim. If a standalone topic is requested, rephrase it.
6. Switch to another enabled model and repeat. Check the selected model, job status and sources. A regenerated request with the same stored message identity and content can reuse its existing evidence. Send a new message for a fresh lookup.

## Install on a test system

1. Complete [Research setup](RESEARCH-A3.md) with a local research model, protected search service, working privacy index and an allowlisted test account. Use a disposable saved chat and synthetic questions. Back up the existing worker and Function settings privately.
2. Deploy the matching research_jobs.py through the usual worker release process. The added confirm-web mode is mandatory. An older worker rejects the mode. Do not retry with ordinary web mode.
3. As administrator, create a **Filter** in Open WebUI Functions from openwebui_web_check_filter.py. Enable it and set WORKER_URL and WORKER_API_KEY privately using the same protected worker configuration as Research. Keep the key out of chat and source control. The backend must reach the private worker.
4. In Workspace → Models, edit each trusted local chat model or create a preset for it. Attach Web Check under Filters, save and start a fresh chat. Keep global activation off. Leave native web search, URL fetchers, external tools and other browsing filters disabled. Exclude Coding, Research, meeting and ingestion functions. A remote chat provider would receive the conversation and evidence independently of search consent.
5. Run the exercises above. Inspect Traffic Control and confirm no outbound searches before approval. Test denial, an unavailable confirmation callback, another account and a missing worker. Disable the filter on the model to roll back. Check pending jobs separately. Closing a tab does not cancel approved work.

## Limits

Detection uses text patterns, primarily English. It can miss requests or offer unnecessary lookups. Use /web with a standalone topic or /local to override. The filter only handles ordinary text turns. It searches and reads bounded public sources and does not guarantee direct navigation to a supplied URL. No form submission, logins or arbitrary browser control.

Only a literal positive confirmation approves the displayed queries. Timeout, missing interactive support or an unexpected response stops the request. Hard privacy checks still apply. The private worker stores the research question and job evidence. Other models, built-in tools and the dedicated Research function retain their existing policies. A selected model may omit citations or misinterpret evidence. Check primary sources before relying on its answer.

Run python -B -m unittest discover -s research_tests -p test_web_check.py from the repository root. Tests use synthetic public responses and a temporary real job database. On the reference deployment, the Qwen preset displayed a release-date query and cancellation prevented search. Gemma 12B answered a local question about Hamlet and returned two matching source links after an approved follow-up. Gemma 26B displayed the privacy refusal. If blocked, try a short standalone topic. Never disable the privacy guard. A refusal appears as a stopped turn in Open WebUI.

[Open WebUI filter reference](https://docs.openwebui.com/reference/plugins/filter/)

## Short public questions and private terms

A term from a private index can also be an article in an ordinary question. For example, try sending the following in a Web Check chat.

    /web What is the chemical symbol for gold? Answer in one sentence.

If the private wording check rejects a copied passage and the only indexed match is the grammatical article "the", the worker can extract a short topic such as "chemical symbol for gold". The original passage stays blocked. The topic and any generated search terms still go through the privacy guard, and the proposed queries still require your explicit confirmation. Check the preview and decline if anything looks private.

This fallback is limited to short, plain English questions with a lowercase topic. It does not remove a word from your private index or grant a general exception for any subject. Additional matches, quoted text, identifiers, private context and encoded content do not qualify. Other privacy checks and the separate Research modes keep their existing behavior. When a question is blocked, rephrase it as a standalone public topic without personal details.

On the UM870, the Gemma 26B preset showed only "chemical symbol for gold" in the confirmation. The approved search returned Au. A separate synthetic address test produced generic email-validation queries. The address and its domain were absent from the recorded outbound requests. This is a targeted regression check, not a guarantee against every possible disclosure. Check generated links for stray punctuation before following them.
