# 05. Docker

[Index](../README.md) · Previous: [04](04-git-linux-testing-integrations.md) · Next: [06 Cloud](06-cloud-basics.md)

## 1. Why it matters for an FDE

You build on your laptop and run in the customer's environment. A **container** makes both the same.

**Customer example (made up):** a hospital allows no internet access from its servers. You deliver your assistant as images they scan, store in their own registry and run. No "please install Python 3.13 and these 20 libraries".

Be ready to explain **why** each line exists.

## 2. Concepts: simple words, then the term

| Simple words | Technical term |
|---|---|
| A frozen package of app + libraries + settings | **Image** |
| A running copy of that package | **Container** |
| The recipe | **Dockerfile** |
| One step's saved result | **Layer** |
| A warehouse for images | **Registry** (Docker Hub, Azure Container Registry, Amazon ECR) |
| Storage that outlives a container | **Volume** |
| A private cable between containers | **Network** |
| A file describing several containers together | **Docker Compose** |

A container is **not a small virtual machine**. It is a normal process with an isolated view, made with Linux **namespaces** (what it can see) and **cgroups** (what it can use). It shares the host kernel. On macOS and Windows, Docker runs a Linux VM underneath.

| | Container | Virtual machine |
|---|---|---|
| Includes an OS kernel | No | Yes |
| Start time | Usually seconds or less | Slower |
| Isolation | Process level | Stronger, hardware level |
| Size | Often tens to hundreds of MB | Often GBs |

## 3. Diagrams

**Architecture**

```mermaid
flowchart LR
    CLI[docker CLI] --> D[Docker Engine<br/>daemon]
    D --> I[(Local images)]
    D --> C1[api container]
    D --> C2[db container]
    C2 --- V[(volume dbdata)]
    C1 -.backend network.- C2
    D <-->|push / pull| R[(Registry)]
    Host[localhost:8912] --> C1
```

**Flow: from code to running**

```mermaid
flowchart LR
    DF[Dockerfile] -->|docker build| IMG[Image]
    IMG -->|docker tag + push| REG[(Registry)]
    REG -->|docker pull| IMG2[Image on server]
    IMG2 -->|docker run| CT[Container]
    CT -->|docker stop| ST[Stopped]
    ST -->|docker rm| GONE[Removed<br/>writable layer lost]
```

## 4. Key components

| Component | What it does | When to use |
|---|---|---|
| `FROM` | Base image | First line; pick small, maintained, pinned |
| `WORKDIR` | Sets the directory | Instead of `cd` |
| `COPY` | Adds files | Dependencies first, code later |
| `RUN` | Executes at **build** time | Install things |
| `CMD` | Default command at **run** time | Easy to override |
| `ENTRYPOINT` | Fixed program | When the image is one tool |
| `ENV` | Environment variable | Non-secret settings |
| `ARG` | Build-time variable | Versions. Not for secrets |
| `EXPOSE` | Documents the port | Does **not** publish it |
| `USER` | Who runs | Always non-root |
| `HEALTHCHECK` | Is it working? | So Compose can wait |
| Multi-stage build | Build in one stage, copy results to a clean one | Smaller, safer images |
| `.dockerignore` | Keeps files out of the build | `.env`, `.git`, `.venv` |
| Named volume | Docker-managed storage | Database data |
| Bind mount | Host folder inside container | Local development |
| Bridge network | Default private network | One host |
| Published port `-p host:container` | Lets the outside in | Only what must be reachable |
| Compose service | One container definition | Multi-container apps |

## 5. How to use it

### 5.1 The application

File: [`code/ch05/main.py`](../code/ch05/main.py)

```python
import os

import psycopg
from fastapi import FastAPI, HTTPException

app = FastAPI()
DSN = os.environ["DATABASE_URL"]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/visits")
def visit():
    try:
        with psycopg.connect(DSN, connect_timeout=3) as db:
            db.execute("CREATE TABLE IF NOT EXISTS visits (id bigserial PRIMARY KEY)")
            db.execute("INSERT INTO visits DEFAULT VALUES")
            return {"visits": db.execute("SELECT count(*) FROM visits").fetchone()[0]}
    except psycopg.OperationalError:
        raise HTTPException(503, "database unavailable")
```

File: [`code/ch05/requirements.txt`](../code/ch05/requirements.txt)

```text
fastapi==0.165.2
uvicorn==0.56.0
psycopg[binary]==3.3.10
```

### 5.2 Dockerfile

File: [`code/ch05/Dockerfile`](../code/ch05/Dockerfile)

```dockerfile
# syntax=docker/dockerfile:1

# ---- build stage: has the tools needed to build wheels ----
FROM python:3.13-alpine AS build
WORKDIR /build
# copied alone so this layer is cached
COPY requirements.txt .
RUN pip wheel --no-cache-dir --wheel-dir /wheels -r requirements.txt

# ---- runtime stage: only what is needed to run ----
FROM python:3.13-alpine
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
# do not run as root
RUN adduser -D -u 10001 app
COPY --from=build /wheels /wheels
RUN pip install --no-cache-dir --no-index /wheels/* && rm -rf /wheels
COPY --chown=app:app main.py .
USER app
EXPOSE 8000
HEALTHCHECK --interval=5s --timeout=3s --retries=5 \
  CMD wget -qO- http://127.0.0.1:8000/health || exit 1
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Why the order matters: Docker reuses a layer if its inputs did not change. Requirements change rarely, code changes often. Copy requirements first and rebuilds take seconds.

### 5.3 Compose: services, volumes, networking

File: [`code/ch05/compose.yaml`](../code/ch05/compose.yaml)

```yaml
name: fdenotes-demo

services:
  api:
    build: .
    image: fdenotes/visits:1.0
    ports:
      - "127.0.0.1:8912:8000"          # host:container, bound to this machine only
    environment:
      DATABASE_URL: postgresql://app:${DB_PASSWORD:?set DB_PASSWORD}@db:5432/app
    depends_on:
      db:
        condition: service_healthy     # wait until the database accepts connections
    networks: [frontend, backend]

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: ${DB_PASSWORD:?set DB_PASSWORD}
      POSTGRES_DB: app
    volumes:
      - dbdata:/var/lib/postgresql/data     # named volume survives container removal
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d app"]
      interval: 3s
      retries: 20
    networks: [backend]                # no published port: only the api can reach it

volumes:
  dbdata:

networks:
  frontend:
  backend:
```

Inside a Compose network, containers find each other **by service name** (`db`), through Docker's DNS. `localhost` inside a container means **that container**, not your laptop.

### 5.4 Run, push, pull

File: [`code/ch05/lab.sh`](../code/ch05/lab.sh)

```bash
#!/usr/bin/env bash
# Build, run, inspect, persist, push and pull. Everything stays on your machine.
# Run from code/ch05:  bash lab.sh
set -euo pipefail
export DB_PASSWORD=${DB_PASSWORD:-$(openssl rand -hex 12)}
say() { echo "--- $*"; }

say "build and start"
docker compose up -d --build --wait >/dev/null 2>&1
docker compose ps --format '{{.Service}}: {{.State}} ({{.Health}})'
say "call the API twice"
curl -s -X POST http://127.0.0.1:8912/visits; echo
curl -s -X POST http://127.0.0.1:8912/visits; echo
say "remove containers, keep the volume, start again"
docker compose down >/dev/null 2>&1
docker compose up -d --wait >/dev/null 2>&1
curl -s -X POST http://127.0.0.1:8912/visits; echo
say "service name resolves inside the network"
docker compose exec -T api python -c 'import socket;print("db ->", "resolved" if socket.gethostbyname("db") else "no")'
say "runs as non-root"
docker compose exec -T api id -u
say "push to and pull from a throwaway local registry"
docker run -d --name fdenotes-registry -p 127.0.0.1:5001:5000 registry:2 >/dev/null
sleep 2
docker tag fdenotes/visits:1.0 localhost:5001/visits:1.0
docker push localhost:5001/visits:1.0 | tail -1 | sed 's/sha256:[0-9a-f]*/sha256:<digest>/'
docker image rm localhost:5001/visits:1.0 >/dev/null
docker pull localhost:5001/visits:1.0 | tail -1
say "cleanup (only what this lab created)"
docker rm -f fdenotes-registry >/dev/null
docker image rm localhost:5001/visits:1.0 >/dev/null
docker compose down -v >/dev/null 2>&1
echo done
```

```bash
cd code/ch05 && bash lab.sh
```

**Real output** (`code/ch05/lab.out`):

```text
--- build and start
api: running (healthy)
db: running (healthy)
--- call the API twice
{"visits":1}
{"visits":2}
--- remove containers, keep the volume, start again
{"visits":3}
--- service name resolves inside the network
db -> resolved
--- runs as non-root
10001
--- push to and pull from a throwaway local registry
1.0: digest: sha256:<digest> size: 856
localhost:5001/visits:1.0
--- cleanup (only what this lab created)
done
```

The third request returned 3 after the containers were removed. The **volume** kept the data. `docker compose down -v` deletes volumes too; be careful with `-v`.

The image built here was 133 MB on my machine.

### 5.5 Push to a real registry (**UNTESTED**: needs your account; may cost money)

```bash
docker login
```

```bash
docker tag fdenotes/visits:1.0 YOUR_DOCKERHUB_USER/visits:1.0
```

```bash
docker push YOUR_DOCKERHUB_USER/visits:1.0
```

Azure Container Registry:

```bash
az acr login --name YOURREGISTRY
```

```bash
docker tag fdenotes/visits:1.0 YOURREGISTRY.azurecr.io/visits:1.0
```

```bash
docker push YOURREGISTRY.azurecr.io/visits:1.0
```

Build for the server's CPU. A Mac with Apple silicon builds `arm64` by default; many servers are `amd64`:

```bash
docker build --platform linux/amd64 -t visits:1.0 .
```

(**UNTESTED** here.)

### 5.6 Everyday commands

| Need | Command |
|---|---|
| Running / all containers | `docker ps`, `docker ps -a` |
| Logs | `docker logs -f NAME`, `docker compose logs -f api` |
| Shell inside | `docker exec -it NAME sh` |
| Details | `docker inspect NAME` |
| Resource use | `docker stats` |
| Layers and size | `docker history IMAGE` |
| Disk use | `docker system df` |
| Cleanup | `docker rm`, `docker image rm`. `docker system prune` removes much at once: read the prompt first. |

## 6. Java/Spring comparison

| Topic | Spring Boot | Python |
|---|---|---|
| Artifact | Fat JAR | Source + installed wheels |
| Build stage | `maven:...` | `python:...` + `pip wheel` |
| Runtime base | `eclipse-temurin:*-jre` | `python:*-slim` or `-alpine` |
| No-Dockerfile option | Buildpacks (`spring-boot:build-image`) | Buildpacks too |
| Memory | JVM reads container limits; tune `MaxRAMPercentage` | Watch worker count × memory |
| Start time | Often seconds | Usually quicker, unless loading models |

Alpine uses `musl` instead of `glibc`. Some Python packages have no ready wheel for it and compile slowly or fail. If that happens, use `python:3.13-slim`.

## 7. Common mistakes, debugging, trade-offs

| Symptom | Likely cause | Check |
|---|---|---|
| Container exits at once | Main process ended or crashed | `docker logs`, exit code in `ps -a` |
| Exit code 137 | Killed (often out of memory) | `docker inspect` → `OOMKilled` |
| "Connection refused" from host | App listens on `127.0.0.1` inside the container | Bind to `0.0.0.0` |
| App cannot reach DB at `localhost` | Wrong host name | Use the service name |
| `depends_on` but DB not ready | No health condition | `condition: service_healthy` |
| Data vanished | No volume, or `down -v` | Named volume |
| "exec format error" | Wrong CPU architecture | `--platform` |
| Port already used | Another process | Change the host port |

**Security mistakes**

| Mistake | Fix |
|---|---|
| Secrets in `ENV`, `ARG` or copied files | Inject at run time; secret manager; build secrets |
| Running as root | `USER` |
| `latest` tag in production | Version tags, or pin by digest |
| Mounting the Docker socket | Avoid: it gives control of the host |
| Unscanned images | Scan (for example with Trivy) |
| Publishing the database port to `0.0.0.0` | No port, or bind `127.0.0.1` |

**Trade-offs:** smaller base images mean less attack surface but fewer debugging tools. Compose is simple and runs on one host; Kubernetes handles many hosts and self-healing but is much more to operate.

## 8. Interview questions

### Basic
**Q. Image vs container?** The image is the read-only package. A container is a running instance with its own writable layer.

**Q. `CMD` vs `ENTRYPOINT`?** `ENTRYPOINT` is the program; `CMD` is the default arguments or command, easy to override.

**Q. Why a volume?** The container's writable layer is lost when the container is removed.

### Medium
**Q. How do you make an image smaller?** Small base, multi-stage build, `.dockerignore`, clean package caches in the same `RUN`, install only runtime dependencies.

**Q. How do containers talk?** On a shared network, by service name through built-in DNS. Published ports are only for traffic from outside.

**Q. What happens on `docker stop`?** The main process gets `SIGTERM`, then `SIGKILL` after a timeout. Use the exec form of `CMD` so your app receives the signal and can finish requests.

### Scenario
**Q. The customer cannot pull from the internet.** Export images (`docker save`), move them by their approved process, import (`docker load`) and push to their registry. Provide checksums, an SBOM (list of components) and scan results.

**Q. Image works on your Mac, crashes on their Linux server.** Check CPU architecture first, then environment variables, file permissions for the non-root user, network and proxy.

**Q. The image is 3 GB because it includes a model.** Keep the model out of the image: mount it or download at start from private storage with a checksum. Or call a hosted model.

## 9. Hands-on task

1. Containerise your ticket API from chapter 02 with the same structure.
2. Add Postgres with a volume and health check.
3. Break it three ways (bind to `127.0.0.1`, use `localhost` for the DB, remove the volume) and write down each symptom.
4. Add a CI step that builds the image and scans it.

## Revision sheet

- Image → container. Dockerfile → layers → cache.
- Multi-stage, non-root, `.dockerignore`, pinned tags, health check, no secrets.
- `-p host:container`; `0.0.0.0` inside; service name for DNS.
- Volumes persist; `down -v` destroys.
- `build, run, ps, logs, exec, inspect, tag, push, pull`.
- 137 = killed, often memory. "exec format error" = architecture.

## Key terms

| Term | Meaning |
|---|---|
| OCI | Open standard for images and runtimes |
| Digest | Content hash that identifies an exact image |
| Tag | A movable name for an image |
| Build context | Files sent to the builder |
| SBOM | Software bill of materials |
| Orchestrator | System that runs containers across machines |
