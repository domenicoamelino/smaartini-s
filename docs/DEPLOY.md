# Deploy SMARTINI’s and run your first two jobs

Start here for a new installation. Use a dedicated Linux account and a private machine or VM. Local Coding Desk is optional. This procedure does not reproduce the entire UM870. Existing operators should use the [operations guide](OPERATIONS.md) instead of running a second stack.

## Pick a target

| Where you are | Where services run | How to start |
| --- | --- | --- |
| Linux with systemd | Same machine | Run the launcher locally |
| Windows, macOS or Linux | Remote Linux machine | Run the launcher with OpenSSH |
| Windows or macOS only | Linux VM on that computer | Configure SSH to the VM and use the remote path |

Use Python 3.11 or newer, Git and an SSH client on the controller. On Windows PowerShell use `py -3` wherever the controller instructions say `python3`. Native macOS and Windows hosting are unverified. A clean Ubuntu 24.04 VM passed worker startup, Open WebUI sign-in, anonymous dashboard data denial, synthetic text submission, dashboard listing and approval through knowledge.md export. The rehearsal stopped before model inference, audio transcription, indexing into a live Knowledge collection and private HTTPS routing.

## 1. Prepare Linux

Use a non-root account with a working systemd user session. Provision Python with venv and pip, FFmpeg, Git and a local Ollama service. For the optional containers, provide a trusted Docker installation and permission to use it. Treat Docker access as privileged. Verify available memory and disk against the chosen model. Use a small synthetic recording first. The first transcription may download Whisper weights.

On the controller or local Linux computer:

```bash
git clone https://github.com/domenicoamelino/smaartini-s.git
cd smaartini-s
python3 -B tools/test_launch.py
```

For remote installation, verify the host key independently and sign in once with an SSH alias such as smartlab. Run `python3 tools/launch.py --ssh smartlab clone` once. It clones the published default branch into ~/smaartini-s on the target. For a fork, clone that reviewed version there yourself. Check both revisions with `git rev-parse HEAD`. Local edits are not uploaded. For each launcher command below, insert `--ssh smartlab` before the action to run it remotely. Run other shell commands on the Linux target.

## 2. Install the audio and text worker

```bash
ollama pull qwen3.5:9b
python3 tools/launch.py check
python3 tools/launch.py install qwen3.5:9b
python3 tools/launch.py start
python3 tools/launch.py status
```

The example tag must be installed locally. Check available models in the worker and Open WebUI before selecting one. Installation creates a virtual environment and a private worker.env under ~/.local/share/smartinis, enables Text, and writes a user service. It leaves the worker stopped until start. Expect “Worker health OK, audio and text enabled”. Keep this checkout in place. If needed, arrange user-service persistence after logout with the administrator.

### Rehearse without downloading models

On a fresh target with the prerequisites above except Ollama, replace the pull, check and install steps with the following commands. Staging installs the real Python dependencies and writes persistent state. Use a disposable machine if you want to start again.

```bash
python3 tools/launch.py stage qwen3.5:9b
python3 tools/launch.py start
python3 tools/launch.py status
```

For the optional WebUI step below, run the webui command directly on the target with `SMARTINIS_OFFLINE=1` before `python3`. This disables automatic model retrieval in the new WebUI container. Image and Python package installation still need network access. Create the first account through the direct loopback tunnel before testing the HTTPS proxy. Sign in, submit synthetic text, check the dashboard and approve only the reviewed revision. Inspect the exported Markdown before enabling ingestion.

For model jobs on a staged worker, provision Ollama, pull the configured tag, run `python3 tools/launch.py check` and `ollama show qwen3.5:9b`, then test a short synthetic job. Do not rerun install over staged state. Offline WebUI settings persist with its container. Review them before enabling model downloads or embeddings.

## 3. Connect Open WebUI privately

If you already operate a compatible WebUI reachable at loopback port 8080, skip its installation. The Functions must be able to reach the worker on the same host loopback. A separate container network does not share it. A new host can use the two optional commands below. Pick reviewed image versions and resolve immutable references first.

```bash
docker pull ghcr.io/open-webui/open-webui:YOUR_REVIEWED_TAG
docker image inspect ghcr.io/open-webui/open-webui:YOUR_REVIEWED_TAG --format '{{index .RepoDigests 0}}'
python3 tools/launch.py webui ghcr.io/open-webui/open-webui@sha256:REPLACE_WITH_DIGEST
```

Use the entire matching repository and digest printed by Docker. The launcher uses host networking and requests loopback binding. Verify with `ss -lnt` that 8080 and 8765 are private. Stop the new container if the selected image ignores the bind setting. Before routing traffic, access the UI locally or with `ssh -L 18080:127.0.0.1:8080 smartlab` and open http://127.0.0.1:18080. Register the trusted administrator first, restrict signup and confirm Ollama answers a test question.

```bash
docker pull nginx:stable-alpine
docker image inspect nginx:stable-alpine --format '{{index .RepoDigests 0}}'
python3 tools/launch.py proxy nginx@sha256:REPLACE_WITH_DIGEST
curl --fail http://127.0.0.1:8088/meeting-proxy-health
```

Inspect existing private HTTPS routes first. On a fresh tailnet host with an unused route an authorized administrator can run `tailscale serve --bg http://127.0.0.1:8088`. Verify login through the resulting private HTTPS origin. Never replace an existing route or expose the raw worker. Review [installation details](INSTALL.md) for reverse proxy settings.

## 4. Add the agents

In the Open WebUI administrator Functions panel create two separate Functions from the reviewed [audio pipe](../openwebui_meeting_pipe.py) and [text pipe](../openwebui_text_pipe.py). Set server-side valves on both. Use WORKER_URL = http://127.0.0.1:8765, WORKER_API_KEY from the private worker.env and PUBLIC_ORIGIN equal to your browser HTTPS origin without a path. Avoid logging the key. Restrict access to trusted users, enable the Functions and open a saved chat.

## 5. Verify the architecture with synthetic data

```mermaid
flowchart TD
  A[Open WebUI Audio] --> B[Private worker and job queue]
  B --> C[Whisper transcript]
  C --> D[Owner transcript review]
  D --> E[Local Ollama recap]
  F[Open WebUI Text] --> G[Markdown draft]
  E --> H[Review dashboard]
  G --> H
  H --> I[Explicit owner approval]
  I --> J[Approved Markdown snapshot]
  J --> K[Optional ingestion helper]
  K --> L[Open WebUI Knowledge]
```

1. **Audio.** Record yourself saying “Demo project Orion. The agreed colour is violet.” Select Audio and upload the short recording. Open Traffic Control and follow the job. Verify the transcript, correct errors, confirm and generate a recap. Check the decision against the recording before approval. See [the audio walkthrough](GETTING-STARTED.md).
2. **Text.** In another saved chat select Text. Enter a date and title, paste `# Orion notes` and a line saying “The demo mascot is a fox.” Save the draft, open review, check the Markdown and save a revision. This path does not require transcription. See [Text](TEXT-ADOPTION.md).
3. **Dashboard.** Open /meeting-ui/dashboard/ on the same private origin. Filter Audio and Text separately. Confirm the right user owns both drafts. Review the saved revisions before using Approve for Knowledge. Inspect the worker data directory for approved exports with `find ~/.local/share/smartinis/data -name knowledge.md`. Approval and indexing are separate operations.
4. **Knowledge.** Create a private test collection in Open WebUI. For a manual trial upload an approved Markdown snapshot to it. In a fresh chat attach only that collection and ask “What colour did Orion choose?” Check the source citation and expected answer violet. Repeat with the mascot. For automatic ingestion follow the [ingestion guide](../ingestion/README.md), pointing meetings_root at the worker’s actual data directory. Verify the collection, API key permissions and dry run before `sync --apply --limit 1`. Inspect status and retrieval before enabling a timer. If you prefer local files, keep reviewed Markdown in a private searchable folder and skip synchronization.
5. **Optional coding.** Follow [Connect Local Coding Desk](CODING.md). Use a separate owner-only Function. The coding manager needs neither your meeting data nor access to Knowledge.

For deeper details see [system architecture](ARCHITECTURE.md), [audio pipeline](AUDIO-PIPELINE-AND-TRAFFIC-CONTROL.md), [Knowledge](KNOWLEDGE-BASE.md) and [Web Check](WEB-CHECK.md).

## Diagnose, update and remove

If setup stops, check `journalctl --user -u smartinis-worker -n 50`, free ports, Ollama model availability and the two loopback health endpoints. If the card cannot connect, check the Function valves, proxy and HTTPS origin. For empty search results check the approved revision, collection permissions and ingestion status before retrying.

Wait for all jobs to finish. Record the revision and image digests, stop the worker and take private backups of the state directory, user unit, WebUI data volume and ingestion settings. Restore-test in isolation. Update a separate checkout and validate dependencies before switching. Roll back code, state and image versions together. For retirement use `systemctl --user disable --now smartinis-worker.service`, then remove only routes and containers created for this installation. Keep your backups, exports and WebUI volume until you verify recovery.
