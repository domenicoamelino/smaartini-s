# SMARTINI’s Coding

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
