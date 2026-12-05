# Papeer on AWS EC2 with Docker — Complete Setup & Runbook

How to build the Papeer app image on the Mac, push it to Docker Hub, and run it on an Ubuntu EC2 server. It covers the one-time setup, the routine "I changed the code, redeploy it" steps, and every problem hit during the first deployment (Dec 2026), with fixes.

> **Quick start (everything already set up):** jump to [§6 Everyday commands](#6-everyday-commands-cheat-sheet).

---

## 0. Key facts to remember

| Item | Value |
|---|---|
| Docker Hub repository | `sushanttwayana/rag-research-paper-project` |
| Tags pushed so far | `v1` (first deploy), `v2` (upload fix: files are indexed on drop), `latest` (= newest) |
| Container name on the server | `rag-paper-app` |
| App port | `8501` (Streamlit) |
| EC2 user | `ubuntu` (Ubuntu AMI). Not `ec2-user`, which is the Amazon Linux user |
| EC2 public IP (Dec 2026) | `13.48.25.138`. **Changes if the instance is stopped and started**, unless an Elastic IP is attached |
| SSH key on the Mac | `~/Downloads/sushant-ec2-rag.pem` |
| App URL | `http://<EC2-PUBLIC-IP>:8501` |
| Mac CPU / server CPU | Mac = **arm64** (Apple Silicon), EC2 = **x86_64 / amd64**. Always build with `--platform linux/amd64` |

### How the pieces connect

```
 Browser ──► EC2 :8501 ── Docker container "rag-paper-app" (Streamlit app)
                              │  (--network host → uses the server's localhost)
                              ├─► localhost:31415 ──┐
                              ├─► localhost:11434 ──┤ SSH reverse tunnel ──► Mac: FreeLLM app (:31415)
                              │                     └──────────────────────► Mac: Ollama qwen3:8b (:11434)
                              ├─► Qdrant Cloud (vector store, via QDRANT_URL)
                              └─► Tavily (web search, via TAVILY_API_KEY)
```

**Why the tunnel:** FreeLLM, the model router holding all the free-tier API keys, is a **desktop app on the Mac**. It can't run on the headless Ubuntu server. The SSH tunnel lets the server reach FreeLLM and Ollama on the Mac. Consequence: **the EC2 app only answers questions while the Mac is on, FreeLLM and Ollama are running, and the tunnel terminal is open.** §9 covers how to remove that dependency.

---

## 1. What is in the Docker image

`Dockerfile` (project root) builds from `python:3.12-slim` and contains:

- **Runtime packages only**, from `requirements.txt`. Evaluation, notebook and test tools (DeepEval, pytest, Jupyter, debugpy, kubernetes, chromadb…) are in `requirements-dev.txt` and are **not** in the image. This cut the image from 1.81 GB to 1.45 GB.
- **The reranker model** (`jinaai/jina-reranker-v1-turbo-en`), downloaded into the image at build time so the container doesn't download it at startup.
- `backend/`, `documents/`, `app.py`.
- A health check against Streamlit's `/_stcore/health`. `docker ps` shows `(healthy)`.

**Not** in the image, on purpose (see `.dockerignore`):

| Excluded | Why |
|---|---|
| `.env` | Secrets. Passed at run time with `--env-file` |
| `sessions.json`, `checkpoints.db*` | Local chat history. The container creates its own |
| `evaluate.py`, `evals/`, `requirements-dev.txt` | Evaluation runs on the Mac only |
| `embedding_cache/`, `model_cache/`, `logs/`, `test/`, `.venv/`, `.git/` | Local caches and dev files |

> ⚠️ **Chat history is not persistent.** Sessions and chats live inside the container and are **deleted when the container is removed** (every redeploy). Uploaded documents live in Qdrant Cloud, but the list of sessions that points to them is lost.

Local development needs everything:
```bash
pip install -r requirements-dev.txt     # = requirements.txt + evaluation/dev tools
```

---

## 2. One-time setup on the Mac

### 2.1 Make the `docker` command available in every terminal

Docker Desktop's command-line tool lives inside the app bundle. Terminals that don't have it on `PATH` (for example a conda/venv shell) fail with `zsh: command not found: docker`.

```bash
echo 'export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"' >> ~/.zshrc
source ~/.zshrc
docker version --format '{{.Server.Version}}'   # prints a version → OK
```
If it says *cannot connect to the Docker daemon*, open **Docker Desktop** and wait until it shows "running".

### 2.2 Log in to Docker Hub

```bash
docker login        # Docker Hub username + password (or access token)
```

### 2.3 Protect the SSH key

```bash
chmod 400 ~/Downloads/sushant-ec2-rag.pem
```

---

## 3. One-time setup on AWS / the EC2 server

### 3.1 Launch the instance (AWS console)

- AMI: **Ubuntu Server** (x86_64)
- Instance type: any x86 type with **≥ 2 GB RAM**; the image is 1.45 GB and the reranker runs in memory. t3.small or larger.
- Storage: ≥ 20 GB
- Key pair: `sushant-ec2-rag` → the `.pem` downloaded to `~/Downloads/`
- *Optional but recommended:* attach an **Elastic IP** so the public IP doesn't change on stop/start.

### 3.2 Security group inbound rules

| Type | Port | Source | Why |
|---|---|---|---|
| SSH | 22 | **My IP** | Terminal access and the tunnel |
| Custom TCP | 8501 | **My IP** | The app |

> ⚠️ Don't open 8501 to `0.0.0.0/0`. The app has **no login**, so anyone with the URL could use your API quotas and Qdrant data. When your home IP changes, update both rules (EC2 → Security Groups → Edit inbound rules → "My IP").

### 3.3 Connect

```bash
ssh -i ~/Downloads/sushant-ec2-rag.pem ubuntu@<EC2-PUBLIC-IP>
```

### 3.4 Install Docker Engine on Ubuntu

Run on the server:

```bash
# Prerequisites + Docker's GPG key
sudo apt update
sudo apt install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

# Docker's apt repository
sudo tee /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
sudo apt update

# Docker Engine
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# Check
sudo systemctl status docker      # "active (running)"; press q to exit
sudo docker run hello-world
```

### 3.5 Let the `ubuntu` user run Docker without `sudo`

Without this, every docker command fails with
`permission denied while trying to connect to the docker API at unix:///var/run/docker.sock`.

```bash
sudo usermod -aG docker ubuntu
newgrp docker            # applies to this terminal; new SSH logins get it automatically
docker ps                # an empty table, no "permission denied" → OK
```

### 3.6 Put the `.env` on the server

From the **Mac**, in the project folder:
```bash
cd ~/sushant/rag-papeer-project
scp -i ~/Downloads/sushant-ec2-rag.pem .env ubuntu@<EC2-PUBLIC-IP>:~/.env
```
On the **server**:
```bash
chmod 600 ~/.env
```

The `.env` must contain (values not shown here):
```
FREELLM_BASE_URL=http://localhost:31415/v1
FREELLM_API_KEY=...
QDRANT_URL=...
QDRANT_API_KEY=...
TAVILY_API_KEY=...
```

- **Keep `FREELLM_BASE_URL=http://localhost:31415/v1` unchanged.** With the tunnel and `--network host`, `localhost` on the server reaches FreeLLM on the Mac. Ollama uses its default `http://localhost:11434`, so it needs no line.
- **`--env-file` format rules:** one `KEY=value` per line, **no spaces around `=`**, **no quotes**, **no comment after a value**. `FREELLM_API_KEY=abc  # key` would send `abc  # key` as the key.
- Edit on the server with `nano ~/.env` (Ctrl+O, Enter to save; Ctrl+X to exit). Note `~/.env`, not `~.env`.

---

## 4. Build a new image and push it (Mac)

Do this every time the code changes (`app.py`, `backend/`, `requirements.txt`, `Dockerfile`, `documents/`).

### 4.1 Test locally first (recommended)

```bash
cd ~/sushant/rag-papeer-project
streamlit run app.py          # with the project's Python env; open http://localhost:8501
```
Check the change works before building the image. The local app uses the same `.env`.

### 4.2 Build for amd64 and push in one step

Pick the next version number (`v3`, `v4`, …). Run `docker images` or check Docker Hub for the last one.

```bash
cd ~/sushant/rag-papeer-project
docker buildx build --platform linux/amd64 \
  -t sushanttwayana/rag-research-paper-project:v3 \
  -t sushanttwayana/rag-research-paper-project:latest \
  --push .
```
Wait for `pushing manifest … done`.

- **`--platform linux/amd64` is required.** A plain `docker build` on the Mac makes an **arm64** image, and the x86 server can't run it (`exec format error`).
- `--push` uploads straight to Docker Hub. An amd64 build isn't kept in the Mac's local image list, which is normal.
- **Time:** the first build, or any change to `requirements.txt`, takes several minutes because the packages install under emulation. A code-only change reuses the cached layers and takes seconds, and only the changed layer is uploaded.
- Use a **new tag for every deploy**. Old tags stay on Docker Hub for rollback.

### 4.3 Local-only build (Mac testing of the container, not for EC2)

```bash
docker build -t rag-paper-project .
docker run --rm -p 8501:8501 --env-file .env \
  -e FREELLM_BASE_URL=http://host.docker.internal:31415/v1 \
  -e OLLAMA_BASE_URL=http://host.docker.internal:11434 \
  --name rag-paper-local rag-paper-project
```
Inside a container on the Mac, `localhost` is the container itself. `host.docker.internal` is the Mac.

---

## 5. Deploy / redeploy on EC2

### 5.1 Start the tunnel (Mac, a dedicated terminal, keep it open)

Make sure the **FreeLLM app** and **Ollama** are running on the Mac, then:

```bash
ssh -i ~/Downloads/sushant-ec2-rag.pem -N \
  -o ServerAliveInterval=60 -o ExitOnForwardFailure=yes \
  -R 31415:localhost:31415 \
  -R 11434:localhost:11434 \
  ubuntu@<EC2-PUBLIC-IP>
```
It prints nothing and keeps running; that's correct. Closing this terminal, sleeping the Mac or losing Wi-Fi stops the app's model calls.

### 5.2 Check the tunnel (server, a second SSH session)

```bash
ssh -i ~/Downloads/sushant-ec2-rag.pem ubuntu@<EC2-PUBLIC-IP>

# FreeLLM needs the key, otherwise it answers {"error":"Invalid API key"}
KEY=$(grep '^FREELLM_API_KEY=' ~/.env | cut -d= -f2-)
curl -s http://localhost:31415/v1/models -H "Authorization: Bearer $KEY" | head -c 200; echo
# → {"object":"list","data":[{"id":"auto", ...   = OK

curl -s http://localhost:11434/api/tags | head -c 200; echo
# → {"models":[{"name":"qwen3:8b", ...           = OK
```

> `Invalid API key` from the **first** curl **without** the `-H "Authorization…"` header is **not** an error. It proves the tunnel works, because FreeLLM itself answered.

### 5.3 Pull and (re)start the container (server)

```bash
docker pull sushanttwayana/rag-research-paper-project:v3

docker rm -f rag-paper-app        # remove the old container (OK if it says "No such container")

docker run -d --restart unless-stopped --network host --env-file ~/.env \
  --name rag-paper-app sushanttwayana/rag-research-paper-project:v3

docker logs -f rag-paper-app      # wait for "You can now view your Streamlit app", then Ctrl+C
```

| Flag | Why |
|---|---|
| `-d` | Run in the background |
| `--restart unless-stopped` | Restart automatically after a crash or server reboot |
| `--network host` | The container shares the server's network, so `localhost:31415` / `:11434` reach the tunnel, and the app is directly on port 8501. **No `-p 8501:8501` needed** |
| `--env-file ~/.env` | Secrets and URLs |

Ctrl+C on `docker logs -f` only stops watching. The app keeps running.

### 5.4 Verify

1. Open `http://<EC2-PUBLIC-IP>:8501`.
2. Start a **new chat**, drop a PDF/MD/TXT into **Upload Files**. It's indexed automatically, and "Added: … (N chunks)" appears under the box, then the title appears under **Loaded Documents**. There's no "Add Files" button any more (since v2).
3. Ask a question about the document. The answer has `[1]` citations and a **📚 Sources** list.
4. `docker ps` → `rag-paper-app … Up … (healthy)`.

### 5.5 Rollback

```bash
docker rm -f rag-paper-app
docker run -d --restart unless-stopped --network host --env-file ~/.env \
  --name rag-paper-app sushanttwayana/rag-research-paper-project:v2     # previous good tag
```

---

## 6. Everyday commands (cheat sheet)

**Mac: new version:**
```bash
cd ~/sushant/rag-papeer-project
docker buildx build --platform linux/amd64 \
  -t sushanttwayana/rag-research-paper-project:vN \
  -t sushanttwayana/rag-research-paper-project:latest --push .
```

**Mac: tunnel (keep open while using the app):**
```bash
ssh -i ~/Downloads/sushant-ec2-rag.pem -N -o ServerAliveInterval=60 -o ExitOnForwardFailure=yes \
  -R 31415:localhost:31415 -R 11434:localhost:11434 ubuntu@<EC2-PUBLIC-IP>
```

**Server: deploy version N:**
```bash
docker pull sushanttwayana/rag-research-paper-project:vN
docker rm -f rag-paper-app
docker run -d --restart unless-stopped --network host --env-file ~/.env \
  --name rag-paper-app sushanttwayana/rag-research-paper-project:vN
docker logs -f rag-paper-app
```

**Server: day-to-day:**
```bash
docker ps                                   # running? healthy?
docker logs --tail 100 rag-paper-app        # recent logs
docker logs rag-paper-app 2>&1 | grep -iE "error|fail|exception|429" | tail -20   # just problems
docker restart rag-paper-app                # restart (e.g. after the tunnel was down)
docker stop rag-paper-app                   # stop (keeps the container)
docker start rag-paper-app                  # start it again
docker rm -f rag-paper-app                  # delete the container (chat history is lost)
docker image prune -a                       # free disk: delete images no container uses
uname -m                                    # server CPU: x86_64 → build with linux/amd64
```

**After changing `~/.env`:** the container reads it only at start, so remove and re-run it (§5.3). `docker restart` is not enough.

---

## 7. Troubleshooting: problems hit during the first deployment

| Symptom | Cause | Fix |
|---|---|---|
| Build fails: `COPY goldens.json .` → `"/goldens.json": not found` | Old Dockerfile; the test sets moved to `evals/` | Fixed in the current Dockerfile (evaluation files aren't in the image any more) |
| `zsh: command not found: docker` (Mac) | Docker Desktop's command-line tool isn't on `PATH` in that shell | §2.1 |
| `Cannot connect to the Docker daemon` (Mac) | Docker Desktop not running | Open Docker Desktop |
| `exec format error` in `docker logs` | Image built for arm64 (plain `docker build` on the Mac) | Rebuild with `docker buildx build --platform linux/amd64 … --push` |
| `permission denied … /var/run/docker.sock` (server) | `ubuntu` not in the `docker` group | §3.5 |
| `curl localhost:31415` → `{"error":"Invalid API key"}` | Test request sent without the key. The tunnel **works** | Use the curl with `-H "Authorization: Bearer $KEY"` (§5.2) |
| `curl localhost:31415` → connection refused / empty | Tunnel not open, or FreeLLM not running on the Mac | Start FreeLLM, re-run the tunnel (§5.1), then `docker restart rag-paper-app` |
| Tunnel prints `Warning: remote port forwarding failed` | An old tunnel session still holds the port on the server | Close any other tunnel terminal on the Mac, wait ~1 min for the server to release the port, then retry |
| `ssh: connect … timed out` | Your home IP changed, so the security group blocks it; or the instance's public IP changed | Update the SG rules to "My IP"; check the instance's current public IP in the console |
| Page at `:8501` doesn't load | Port 8501 not allowed from your IP, or container not running | SG rule (§3.2); `docker ps`; `docker logs rag-paper-app` |
| `Conflict. The container name "/rag-paper-app" is already in use` | Old container still exists | `docker rm -f rag-paper-app`, then run again |
| Pasted `docker run` fails oddly | Command pasted twice (`docker run -d --restart docker run …`) | Paste only the clean command block |
| Uploaded file isn't in "Loaded Documents"; answers say "couldn't find the answer" | **v1 only:** dropping a file just selected it; the separate "Add Files" click was easy to miss, and result messages were wiped | Fixed in **v2**: files are indexed on drop and the result shows under the box |
| Every answer is "couldn't find the answer…" for a loaded document | Question really not covered, **or** model calls failing (tunnel down / free-tier quota) | Check `docker logs … \| grep -iE "error\|429"`; verify the tunnel (§5.2) |
| `All models exhausted` / 429 in logs | FreeLLM free-tier quotas used up (shared with local use and evaluation runs) | Wait for the reset (per-minute or daily), avoid running `evaluate.py` at the same time |
| Log line `Ollama not reachable … using fallback models` | Ollama tunnel port not up | Harmless: fast tasks use gpt-oss-20b via FreeLLM instead. Fix the tunnel for lower latency |

---

## 8. Things to know

- **The code version lives in the image tag.** To know what's deployed: `docker ps --format '{{.Image}}'` on the server.
- **The Mac must be awake** while the EC2 app is used. On macOS, prevent sleep while the tunnel is open with `caffeinate -dims` in another terminal.
- **Quota is shared.** The EC2 app, the local app and `evaluate.py` all go through the same FreeLLM free tiers. Don't run a full evaluation while demoing the server.
- **Evaluation runs on the Mac only:** `python evaluate.py --concurrency 1`, with `requirements-dev.txt` installed. Results go to `evals/runs/<run-id>/`; reports are in `documents/evaluation_previous.md` and `documents/evaluation_latest.md`.
- **Costs:** the EC2 instance bills while it's running, even if the app is idle. Stop it from the console when not needed. The public IP then changes, unless an Elastic IP is attached; an Elastic IP is free only while attached to a running instance.

---

## 9. Possible improvements (not done yet)

| Improvement | What it solves | How |
|---|---|---|
| **Call model providers directly instead of FreeLLM** | Removes the Mac/tunnel dependency; the server works 24/7 | Set `FREELLM_BASE_URL`, `*_MODEL`, `*_FALLBACKS` in `.env` to an OpenAI-compatible provider (e.g. NVIDIA NIM), and `EMBEDDING_BASE_URL` / `EMBEDDING_API_KEY` to Google's Gemini endpoint. Embeddings **must stay `gemini-embedding-001` (3072-dim)** or existing Qdrant collections won't match. No code change needed (`backend/llm_config.py` reads all of it from env) |
| **Persistent chat history** | Sessions survive redeploys | Move `sessions.json`, `checkpoints.db`, `embedding_cache/` and `logs/` into one data folder and mount it: `-v ~/papeer-data:/app/data` |
| **Login / HTTPS** | Safe to open beyond "My IP" | Reverse proxy (Caddy/nginx) with basic auth + a domain and TLS |
| **Elastic IP** | URL doesn't change after stop/start | EC2 → Elastic IPs → Allocate → Associate with the instance |
| **Auto-reconnecting tunnel** | Tunnel survives Wi-Fi drops | `brew install autossh`, then `autossh -M 0 -N -o ServerAliveInterval=30 -R 31415:localhost:31415 -R 11434:localhost:11434 -i ~/Downloads/sushant-ec2-rag.pem ubuntu@<EC2-PUBLIC-IP>` |
