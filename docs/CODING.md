# SMARTINI’s Coding

[Deploy SMARTINI’s](DEPLOY.md) · [Standalone terminal setup](https://domenicoamelino.github.io/local-coding-desk/docs/deploy.html)


The optional Open WebUI client sends the owner's text to [Local Coding Desk](https://github.com/domenicoamelino/local-coding-desk). That separate manager handles models, project selection, approvals, testing and execution. This function needs neither Git credentials nor Docker access.

1. Clone Local Coding Desk and open docs/start.html locally. Verify OpenCode with a disposable project first. On an existing UM870 keep its shared guard and manager. Never overlay the dedicated installer.
2. Compare openwebui_coding_pipe.py here with platform/control/smart_pipe.py there. Install one copy only. Its counterpart is platform/control/smart_bridge.py. The trusted backend must reach the host loopback listener on port 14197. A separate container loopback cannot do this directly. Stop if unavailable. Never expose the bridge publicly.
3. Replace OWNER_UUID only in a private copy outside Git with the Open WebUI owner's admin ID. Keep both identity checks. Provide the raw 32-byte ~/ai-coding/control-state/smartini.key as a read-only secret at /app/backend/data/.coding-key inside the trusted backend. Keep clocks aligned. Never paste secrets into chat or source.
4. In the administrator Functions view add the private pipe, limit access to the owner, enable it and open SMARTINI’s Coding in a new streaming chat. Send status. Verify the workspace. Check another identity is denied. A missing key must fail closed.
5. On a disposable workspace send this as one message.

    team mixed unittest: Implement double(n) in calc.py returning twice an integer. Test 0, -3 and 4 in test_calc.py. No installs or Git operations.
    Accept: calc.py double(n)

6. Review the project, proposed files and models at the private link. Only the owner confirmation authorizes execution. Follow Agent Traffic. The streaming reply watches for a question. If it ends, send questions. Use the inbox or send answer WORKFLOW_ID: your decision using the displayed ID. Review the follow-up separately.
7. Send results and inspect the diff in OpenCode. On timeout check status before retrying. Stopping delivery does not cancel approved work. Disable the function to remove chat access and inspect pending work separately.

Run python -B -m unittest discover -s tests -p test_coding_pipe.py from this checkout. These mocked checks do not prove host connectivity. Keep both templates synchronized and never distribute personalized functions.

## Ask in ordinary language

Select **SMARTINI’s Coding**. Send one complete request at a time. Try these in order.

1. Ask “Which workspace am I currently working in?” Check the active project before describing a change.
2. Ask “Could you set up a blank project named lunar-blog for me?” Read the numbered proposal. Leave the review link alone to make no changes. To proceed, inspect the target on the owner page and explicitly approve. Creating a workspace also switches the isolated editor.
3. In a project with an existing Next.js app, ask “Add a dark mode toggle to the Next.js homepage and test it.” Check the workspace, original request, runner and scope on the review page. A proposal does not verify that this project contains Next.js. The detailed implementation plan and independent review happen during the approved workflow.
4. Answer clarifying questions in the same chat.

### Read the outcome and handle questions

Keep the streaming reply open after owner confirmation. Run summary shows the outcome, available check counts, reported file count, reviewer status and elapsed time. The counts come from the last test attempt and can include existing tests from the workspace. Open Workflow for test output, changed paths and review evidence. If you closed the stream, type “results” in the same project.

Completed means the workflow passed its required checks and review. Completed with suggestions means the required work passed and an optional improvement remains in the Tester stage. Optional work does not run automatically. Request it separately if you want it.

Decision required means a missing answer prevented completion. Open the linked question, review the evidence and explain your expected behaviour. Any new work requires its own owner confirmation. Manual review means the system could not establish automatic acceptance. Paused and failed runs require attention. Passing tests alone do not turn these outcomes into success.

The Tester compares its coverage concerns with the requested behaviour and can label optional ideas separately. A narrow second check handles a single question about extending an explicit integer contract to other types or adding stress tests. It requires a supported unittest contract, passing gates and independent checks, a complete edit and an unqualified Reviewer PASS. Conflicting requirements, ambiguous questions, safety or permission decisions and failed checks remain blocking. Other cases may still need your judgement.

For an upgrade, deploy completion_policy.py with team.py, delivery.py and smart_bridge.py. Preserve the host’s existing model routing. Update the owner-only pipe and run test_completion_policy.py alongside the manager, repository and client tests. Previously blocked workflows retain their original decisions.

### From repository evidence to live progress

Start with a saved SMARTINI’s Coding chat. Ask which workspace is active. Describe the outcome, allowed files and tests. For example, in a disposable Python project ask “Add a standalone Python function triple(n) in triple.py that returns three times n. Add unittest cases in test_triple.py. Edit only these two files.”

Check Workspace evidence in the draft. The local planner gets a bounded sample of up to 18 matching source and manifest paths, extension counts, test naming conventions and selected dependency names from package.json. The manager hashes workspace contents locally to detect changes. The planning inventory sends no file bodies or package scripts to the model. The sample can miss frameworks, nested directories or files. It does not prove that dependencies are installed. The Architect performs deeper checks after authorization.

Review or revise the proposed actions. If the repository changed, use “forget draft” and request a new plan. Older drafts without a snapshot need a fresh plan. Submit the displayed version for owner review. Check the target, file scope, runner and independent checks before confirming once. Only this confirmation queues the existing workflow. It grants no Git, installation or deployment permissions.

Keep the original streaming reply open. After confirmation, SMARTINI’s polls for this run alone, every three seconds initially and every six seconds later, for up to about 33 minutes including approval time. The chat shows changed stage summaries and a Workflow link. Open that link for outputs and handoffs. Quick transitions may appear together. The usual order is OpenCode, Architect, Environment Manager, optional independent acceptance design, Developer, Tester and Reviewer.

A question links to the answer page. Review any follow-up separately. A failed, paused or review outcome is not success. Stopping the reply, refreshing the browser or reaching the watch limit ends live delivery only. Use “results” for recent workflows and “questions” for unresolved decisions. Never resubmit solely because streaming ended.

Upgrade the manager’s repository_plan.py, interactive_plan.py, smart_bridge.py and delivery.py together with the owner-only pipe. Keep the existing owner identity and signing key. Run test_project_manager.py and test_repository_plan.py on the Linux manager host and test_coding_pipe.py in the SMARTINI’s checkout. Avoid reloading the manager during a run or while approval links are outstanding.

### Review and revise an AI plan

In SMARTINI’s Coding, open a saved chat and check the active workspace. Describe one feature and the test runner or framework. For example, “Add a dark mode toggle to the Next.js homepage and test it.” The local model drafts numbered actions with reasons. It uses your request and clarifications. It uses selected repository metadata. Verify framework and file assumptions before approval.

Ask “Explain step 2” for its recorded reason or “Why do we need that dependency?” for a model explanation. Use “Remove step three” for a direct deletion, or “Use CSS variables instead” to regenerate the steps. Inspect the entire revision because the model can change other steps. Removing a step cannot remove mandatory testing, review or permission checks. If an edit conflicts with the original goal, use “forget draft” and restate it.

Ask “Show me the revised plan”. Check the project, runner, goal and action list. Say “I approve the plan v2” with the displayed version to guard against a stale reply. “I approve the plan” selects the latest revision. This consumes the draft and requests an owner link. A plain “yes” does neither.

Open Review team within five minutes. Check the original goal and numbered actions, which form the team request. Reasons are explanatory only. The owner page checks the workspace and displays the actual permissions and validation limits. Only use Confirm once if everything is correct. Otherwise leave the link unconfirmed and start a fresh draft. Clearing a draft does not revoke a link. The independent Architect and review gates still run after confirmation. Track execution on the dashboard.

This editor covers conversational coding requests in chats with an ID. Workspace operations, direct commands and single-message mode retain their existing review paths. The draft uses the existing 24-hour storage policy. On upgrade include interactive_plan.py in the manager control directory, keep the signed client and owner identity configured, and run python3 -B test_project_manager.py before reloading the idle manager.

### Conversational memory

Try “I want to create a personal website.” Reply “From scratch”, then send just a short project name. For an existing repository, provide the full public GitHub HTTPS URL and a local name. Review the proposed workspace change. Creating a workspace is separate from developing the website.

For a feature, try “Make it nicer.” Answer the clarification in the same chat with the location, desired result and tests. The manager combines your replies with the original goal. Check the full request on the owner page. A chat “yes” cannot approve it. Approved workflow questions still use the dashboard inbox and the questions command.

Use “show draft” to see your unfinished request, answers and current question. Use “forget draft” before changing topics. This clears only the planning draft. It preserves chat history, existing proposals, approved work and project memory. Repeated answers are ignored. If a question repeats or five clarifications are insufficient, the manager clears the draft and asks you to restate the goal.

One unfinished draft is stored per owner and chat on the manager host under control-state/coding-drafts. The signed client sends a keyed identifier. Request text is plaintext in owner-only files, so keep secrets out of chat. Drafts survive refreshes. They expire after 24 hours since the last saved answer and are removed on the next draft access. Changing workspace invalidates a draft when next accessed in the other workspace. A completed proposal clears the draft. Without a supported chat ID, send one complete request.

Upgrade the owner-only pipe and manager together, including chat_memory.py alongside smart_bridge.py and project_manager.py. Keep your owner ID and signing key. Verify chat isolation with a second chat and test a proposal without approving it.

The model selects an intent. Workspace operations use fixed templates. Conversational coding requests support editable plans. Explicit commands remain available via `help`. Git writes, installs and protected actions still require their existing explicit routes and owner checks. A chat “yes” cannot approve work. Conservative filtering may hold harmless requests containing words like “then” or “delete”. Split independent actions and check every proposal.

Update the manager bridge, project_manager.py and owner-only Open WebUI pipe together. Keep the configured owner identity and signing key private. The client polls over the same signed channel for up to about three minutes. A busy host or unavailable model can delay or block interpretation. Check status before retrying. Never approve a stale proposal.
