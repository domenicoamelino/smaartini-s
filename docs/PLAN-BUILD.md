# Gantt with Plan and Build

This optional owner-only chat connects to [Local Coding Desk](https://github.com/domenicoamelino/local-coding-desk). It uses the separate Gantt pilot checkout. Audio, Notes and general chats work independently.

## Start a saved conversation

1. Select **SMARTINI’s Coding / Plan & Build** in Open WebUI and send `help`. Use a saved owner chat for every confirmation.
2. Send **Update my Gantt project from GitHub**. Check the URL and main revision. Confirm the exact Git request to clone on first use or fast-forward later. Use `git status` to see the pilot revision. A dirty checkout or divergent history needs manual inspection.
3. Try **Change only the normal background of the primary toolbar buttons in assets/styles.css to #234567. Preserve hover, text, borders, layout and behavior.** Other examples include **Rename the Workstream button to New workstream** or **Increase the spacing between toolbar buttons by two pixels**.
4. Review the files, proposed change and check. Answer a question with `answer` and your preference. Send the exact Build code within five minutes or `cancel`. Refusals and incomplete plans should stop. Never confirm a plan that missed a requirement.
5. Follow the workflow link or send `status`. Inspect the candidate and offline Chromium results. Each Build edits a disposable copy. The browser sees the logo, while the model sees the three bounded source files and operator guidance.
6. To keep the latest verified result, request **commit candidate** before starting another task. Read the diff and separately approve the local pilot commit. To publish, request **push to GitHub** and confirm the outgoing range. A push targets main and requires host credentials. No automatic publication occurs.

## Connect the optional Pipe

Follow the [pilot installation guide](https://domenicoamelino.github.io/local-coding-desk/docs/planbuild.html) on the dedicated Linux host. The server requires the existing shared relay key and host networking. Keep the key outside source control. Configure the Git identity and the reviewed repository URL on the host. The shipped file policy targets only the refactored Gantt layout.

In a private copy of `openwebui_planbuild.py`, replace OWNER_UUID with your Open WebUI owner ID and DASHBOARD_URL with the authenticated monitor address ending in /agents/. Import the source into a non-global Pipe under Admin → Functions. Restrict it to the owner, save and enable. Verify help in a saved chat and verify another account has no access. Keep the legacy integration disabled. Never paste secrets into chat.

If a confirmation expires, request a fresh review. For a connection timeout check status and git status before retrying. The service remembers the latest candidate in memory. Restarting invalidates pending reviews. To disconnect, disable only this optional Pipe.
