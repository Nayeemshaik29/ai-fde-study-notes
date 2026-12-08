# 08. Storage and load balancers

[Index](../README.md) · Previous: [07](07-vms-and-networking.md) · Next: [09](09-containers-and-serverless.md)

## 1. Why it matters for an FDE

Your AI reads the customer's documents from storage, and users reach it through a load balancer.

**Customer example (made up):** a law firm uploads 2 TB of case files. They ask who can read them, what happens if someone deletes a folder, and what it costs to keep old files. Answers: identity-based access, soft delete and versioning, and lifecycle rules that move old files to cheaper tiers.

## 2. Concepts: simple words, then the term

| Simple words | Technical term |
|---|---|
| Files with an ID, reached over HTTP | **Object storage** (blob) |
| A raw virtual disk | **Block storage** |
| A shared folder many machines mount | **File storage** |
| Copies kept for safety | **Replication / redundancy** |
| Price levels by how often you read | **Access tiers** |
| Automatic move or delete by age | **Lifecycle policy** |
| A temporary link with limited rights | **SAS** (Azure) / **presigned URL** (AWS) |
| A traffic director across several servers | **Load balancer** |
| A check "are you healthy?" | **Health probe** |
| Same user goes to the same server | **Session affinity** (sticky sessions) |
| The load balancer decrypts HTTPS | **TLS termination** |

## 3. Diagrams

**Architecture**

```mermaid
flowchart LR
    U[Users] --> FD[Front Door<br/>global, L7, WAF, CDN]
    FD --> AG[Application Gateway<br/>regional, L7]
    AG --> A1[app 1] & A2[app 2]
    A1 & A2 --> ILB[Internal Load Balancer<br/>L4] --> W[workers]
    A1 & A2 --> BL[(Blob Storage)]
    W --> BL
    A1 & A2 --> PG[(PostgreSQL)]
    BL --> LC[Lifecycle: hot → cool → cold → archive]
```

**Flow: upload without passing the file through your API**

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Your API
    participant S as Blob Storage
    B->>A: I want to upload report.pdf
    A->>A: check user may upload, choose the blob name
    A-->>B: short-lived write-only link
    B->>S: PUT file with the link
    S-->>B: 201 created
    S-->>A: event: blob created
    A->>A: scan, extract text, index
```

## 4. Key components

### Storage

| Need | Azure | AWS | GCP | When to use |
|---|---|---|---|---|
| Objects | Blob Storage | S3 | Cloud Storage | Documents, images, backups, logs |
| Block disk | Managed Disks | EBS | Persistent Disk | VM disks, self-run databases |
| Shared files | Azure Files | EFS, FSx | Filestore | Apps needing a file system |
| Data lake | ADLS Gen2 | S3 + Lake Formation | Cloud Storage + Dataplex | Analytics |
| Relational | Azure Database for PostgreSQL, Azure SQL | RDS, Aurora | Cloud SQL, AlloyDB | Transactions |
| NoSQL | Cosmos DB | DynamoDB | Firestore, Bigtable | Huge scale, key access |
| Cache | Azure Managed Redis | ElastiCache | Memorystore | Sessions, hot answers |
| Queue / events | Service Bus, Event Hubs, Event Grid | SQS, Kinesis, EventBridge, SNS | Pub/Sub, Eventarc | Decoupling |
| Search / vectors | Azure AI Search (now branded **Foundry IQ (Azure AI Search)** in docs) | OpenSearch | Vertex AI Search family | RAG ([chapter 12](12-rag.md)) |

Event Hubs offers a Kafka-compatible endpoint. Your Kafka knowledge transfers.

### Azure redundancy ([docs](https://learn.microsoft.com/en-us/azure/storage/common/storage-redundancy), updated 2026-12-01)

| Option | Where copies live | Survives | Stated annual durability |
|---|---|---|---|
| LRS | One data centre | Disk/rack failure | 11 nines |
| ZRS | Three or more zones in the region | Zone failure | 12 nines |
| GRS | LRS + asynchronous copy to a second region | Region disaster | 16 nines |
| GZRS | ZRS + asynchronous copy to a second region | Zone and region | 16 nines |
| RA-GRS / RA-GZRS | As above, plus read access to the second region | Reads during outage | 16 nines |

**Durability** (data not lost) is not **availability** (data reachable now). Geo-copies are asynchronous, so recent writes can be lost in a region disaster.

### Azure blob access tiers ([docs](https://learn.microsoft.com/en-us/azure/storage/blobs/access-tiers-overview), updated 2026-11-17)

| Tier | For | Minimum retention |
|---|---|---|
| Hot | Frequently used | none |
| Cool | Infrequent | 30 days |
| Cold | Rare, still online | 90 days |
| Archive | Long-term, offline | 180 days; rehydration can take up to 15 hours |

Deleting early costs a prorated fee. Archive is not available with ZRS or GZRS. AWS has comparable S3 classes (Standard, Infrequent Access, Glacier); GCP has Standard, Nearline, Coldline, Archive.

### Load balancers

| Azure | Layer | Scope | When | AWS | GCP |
|---|---|---|---|---|---|
| Azure Load Balancer (Standard) | 4 (TCP/UDP) | Regional (global tier exists) | VMs, internal traffic | NLB | Passthrough Network LB |
| Application Gateway | 7 (HTTP) | Regional | Path routing, TLS, WAF | ALB | Regional Application LB |
| Front Door | 7 | Global | Multi-region, CDN, WAF | CloudFront + Global Accelerator | Global external Application LB |
| Traffic Manager | DNS | Global | DNS-based failover | Route 53 | Cloud DNS routing policies |

Basic Load Balancer was retired on 30 September 2025; use Standard ([overview](https://learn.microsoft.com/en-us/azure/load-balancer/load-balancer-overview), updated 2026-08-21).

**L4** sees addresses and ports. **L7** reads HTTP, so it can route by path or header and block web attacks.

### Algorithms

| Algorithm | Idea | Good for |
|---|---|---|
| Round robin | Take turns | Similar requests |
| Least connections | Pick the least busy | Long or uneven requests, **LLM calls** |
| IP / session hash | Same client, same server | Legacy stateful apps |
| Weighted | Some get more | Canary releases |

## 5. How to use it

### 5.1 A real load balancer on your laptop

File: [`code/ch08/lb/server.py`](../code/ch08/lb/server.py)

```python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(f"served by {os.environ['NAME']}\n".encode())

    def log_message(self, *args):
        pass


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

File: [`code/ch08/lb/nginx.conf`](../code/ch08/lb/nginx.conf)

```nginx
events {}
http {
    # rate limit per client address: 5 requests/second, small burst
    limit_req_zone $binary_remote_addr zone=per_ip:1m rate=5r/s;

    upstream api {
        # add "least_conn;" or "ip_hash;" to change the algorithm (default: round robin)
        server app1:8000 max_fails=1 fail_timeout=10s;
        server app2:8000 max_fails=1 fail_timeout=10s;
    }

    server {
        listen 80;

        location / {
            proxy_pass http://api;
            proxy_connect_timeout 1s;
            proxy_next_upstream error timeout http_502 http_503;   # try the other server
        }

        location /limited {
            limit_req zone=per_ip burst=3 nodelay;
            limit_req_status 429;
            proxy_pass http://api;
        }

        location /partner/ {
            # a gateway check before the request reaches the app (demo value only)
            if ($http_x_api_key != "demo-partner-key") { return 401 "missing or wrong API key\n"; }
            proxy_pass http://api;
        }
    }
}
```

File: [`code/ch08/lb/compose.yaml`](../code/ch08/lb/compose.yaml)

```yaml
name: fdenotes-lb
x-app: &app
  image: python:3.13-alpine
  volumes: ["./server.py:/server.py:ro"]
  command: python /server.py

services:
  app1: { <<: *app, environment: { NAME: app1 } }
  app2: { <<: *app, environment: { NAME: app2 } }
  lb:
    image: nginx:latest
    volumes: ["./nginx.conf:/etc/nginx/nginx.conf:ro"]
    ports: ["127.0.0.1:8913:80"]
    depends_on: [app1, app2]
```

File: [`code/ch08/lb/lab.sh`](../code/ch08/lb/lab.sh)

```bash
#!/usr/bin/env bash
# Load balancing, failover, rate limiting and a gateway key check.  Run: bash code/ch08/lb/lab.sh
set -euo pipefail
cd "$(dirname "$0")"
url=http://127.0.0.1:8913
docker compose up -d >/dev/null 2>&1; sleep 3
echo "--- round robin"
for i in 1 2 3 4; do curl -s $url/; done
echo "--- stop app1: traffic moves to app2"
docker compose stop app1 >/dev/null 2>&1
for i in 1 2 3; do curl -s $url/; done
docker compose start app1 >/dev/null 2>&1; sleep 11
echo "--- rate limit: 8 quick calls"
for i in $(seq 8); do curl -s -o /dev/null -w '%{http_code} ' $url/limited; done; echo
echo "--- gateway key check"
curl -s -o /dev/null -w 'no key: %{http_code}\n' $url/partner/
curl -s -w 'with key -> ' -o /dev/null -H 'x-api-key: demo-partner-key' $url/partner/; curl -s -H 'x-api-key: demo-partner-key' $url/partner/
docker compose down >/dev/null 2>&1
```

**Real output** (`code/ch08/lb/lab.out`):

```text
--- round robin
served by app1
served by app2
served by app1
served by app2
--- stop app1: traffic moves to app2
served by app2
served by app2
served by app2
--- rate limit: 8 quick calls
200 200 200 200 429 429 429 429 
--- gateway key check
no key: 401
with key -> served by app2
```

You saw four things: rotation, failover when a server stopped, rate limiting, and a key check at the edge. Managed cloud load balancers and gateways do the same jobs.

### 5.2 Limited-time links (concept)

File: [`code/ch08/signed_url.py`](../code/ch08/signed_url.py)

```python
"""The idea behind an Azure SAS or S3 presigned URL: a link that grants one action, for a short time,
checked with a signature. Use the cloud SDK in real systems. Run: python code/ch08/signed_url.py"""
import hashlib
import hmac
import secrets
import time
from urllib.parse import parse_qs, urlencode, urlsplit

KEY = secrets.token_bytes(32)          # only the storage service knows this


def signature(method: str, path: str, expires: int) -> str:
    message = f"{method}\n{path}\n{expires}".encode()
    return hmac.new(KEY, message, hashlib.sha256).hexdigest()


def make_url(method: str, path: str, seconds: int) -> str:
    expires = int(time.time()) + seconds
    query = urlencode({"exp": expires, "sig": signature(method, path, expires)})
    return f"https://files.example{path}?{query}"


def check(method: str, url: str) -> str:
    parts = urlsplit(url)
    query = {k: v[0] for k, v in parse_qs(parts.query).items()}
    if int(query["exp"]) < time.time():
        return "403 expired"
    if not hmac.compare_digest(signature(method, parts.path, int(query["exp"])), query["sig"]):
        return "403 bad signature"
    return "200 ok"


link = make_url("GET", "/invoices/acme/42.pdf", 300)
print("read the file        :", check("GET", link))
print("try to delete it     :", check("DELETE", link))
print("change to globex file:", check("GET", link.replace("/acme/", "/globex/")))
print("old link             :", check("GET", make_url("GET", "/invoices/acme/42.pdf", -1)))
```

**Real output** (`code/ch08/signed_url.out`):

```text
read the file        : 200 ok
try to delete it     : 403 bad signature
change to globex file: 403 bad signature
old link             : 403 expired
```

### 5.3 Real Azure storage (**UNTESTED**, costs money)

```bash
az storage account create -g rg-fdelab-dev -n stfdelab$RANDOM --sku Standard_ZRS --kind StorageV2 --min-tls-version TLS1_2 --allow-blob-public-access false
```

Python with identity instead of account keys (**UNTESTED**; needs `azure-storage-blob`, `azure-identity` and the role *Storage Blob Data Contributor*):

```python
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient

client = BlobServiceClient("https://ACCOUNT.blob.core.windows.net", credential=DefaultAzureCredential())
container = client.get_container_client("docs")
with open("policy.pdf", "rb") as data:
    container.upload_blob("acme/policy.pdf", data, overwrite=False)
```

Prefer a **user delegation SAS** (signed with Entra credentials) over a SAS signed with the account key.

AWS equivalent (**UNTESTED**):

```python
import boto3
url = boto3.client("s3").generate_presigned_url(
    "get_object", Params={"Bucket": "my-bucket", "Key": "acme/policy.pdf"}, ExpiresIn=300)
```

## 6. Java/Spring comparison

| Spring | Cloud |
|---|---|
| `MultipartFile` upload through the app | Direct upload with SAS/presigned URL saves app memory and bandwidth |
| Local file system writes | Break with several replicas: use object storage |
| Spring Session (Redis) | Removes the need for sticky sessions |
| Spring Cloud LoadBalancer (client side) | Platform load balancer (server side) |
| Graceful shutdown (`server.shutdown=graceful`) | Connection draining during deploys |

## 7. Common mistakes, debugging, trade-offs

| Mistake | Result / fix |
|---|---|
| Public blob container | Data leak. Disable public access. |
| Long-lived account-key SAS in a mobile app | Anyone can use it. Short, minimal, identity-signed. |
| User-chosen file names used as paths | Overwrites and traversal. Generate names; keep the original as metadata. |
| Trusting file type from the name | Validate content, size limit, malware scan (Defender for Storage) |
| No soft delete or versioning | One mistake loses data |
| Archive tier for documents the RAG index re-reads | Slow and expensive |
| Health probe that only returns 200 | Probe says healthy while the database is down; check key dependencies carefully, without causing all replicas to fail together |
| Load balancer idle timeout shorter than a long model answer | Cut streams. Stream data, tune timeouts, or go async |

**Debugging a 502/503/504 at the load balancer:** are backends healthy in probe status? Right port? NSG allows the probe? Did the backend take longer than the timeout? Check access logs for upstream status and time.

**Trade-offs:** stronger redundancy costs more. Sticky sessions are easy but unbalance load. L7 gives features but adds latency and cost compared with L4.

## 8. Interview questions

### Basic
**Q. Object vs block storage?** Objects are whole files reached by key over HTTP. Block storage is a disk an OS formats and mounts.

**Q. Why a load balancer?** Spread load, remove failed instances, allow updates without downtime.

### Medium
**Q. Durability vs availability?** Not losing data vs being able to reach it now.

**Q. L4 vs L7?** Transport-level routing vs HTTP-aware routing with TLS termination and WAF.

**Q. How do you serve private files to a browser?** Authorise in the API, then give a short-lived, read-only link for that single object.

### Scenario
**Q. Storage bill doubled.** Look at capacity by tier, transaction counts, egress, old versions and snapshots. Add lifecycle rules, but check read patterns first: moving hot data to cool can **raise** cost through read charges.

**Q. Users are logged out randomly after you added a second instance.** Sessions are in memory. Move them to a shared store or use tokens; sticky sessions only hide it.

**Q. A deploy causes errors for 30 seconds.** Use readiness probes, rolling or blue-green deployment, connection draining and graceful shutdown.

**Q. Someone deleted the documents behind the assistant.** Restore from soft delete or versions, re-index, find who and how from logs (KQL over storage logs), tighten roles, and add delete alerts.

## 9. Hands-on task

1. Change the nginx lab to `least_conn`; add an `app3` with weight 2.
2. Make `server.py` sleep for 5 s on `/slow` and set `proxy_read_timeout 2s`. Explain the status you get.
3. Write a lifecycle plan for "documents read often for 3 months, kept 7 years".
4. Add an upload endpoint to your API that returns a signed link using the `signed_url.py` idea.

## Revision sheet

- Object / block / file. Relational / NoSQL / cache / queue / search.
- LRS (1 DC), ZRS (zones), GRS (2nd region), GZRS (both).
- Hot, cool 30, cold 90, archive 180.
- SAS/presigned: one object, few rights, short time.
- L4 Load Balancer, L7 Application Gateway, global Front Door, DNS Traffic Manager.
- Probes, draining, least connections for slow calls, no sticky sessions if possible.

## Key terms

| Term | Meaning |
|---|---|
| Egress | Data leaving a cloud or region (often billed) |
| IOPS / throughput | Operations per second / bytes per second |
| Soft delete | Deleted items can be recovered for a period |
| Immutability (WORM) | Cannot be changed or deleted for a set time |
| Blue-green / canary | Switch between two stacks / send a small share first |
| CDN | Cache near users |
