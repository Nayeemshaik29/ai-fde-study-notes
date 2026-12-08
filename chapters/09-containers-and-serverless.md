# 09. Containers and serverless

[Index](../README.md) · Previous: [08](08-storage-and-load-balancers.md) · Next: [10](10-api-gateway-and-iam.md)

## 1. Why it matters for an FDE

Choosing where code runs decides cost, effort and limits. Choose the **simplest platform that meets the need**.

**Customer example (made up):** a team of two wants to deploy your assistant. Kubernetes would give them a second full-time job. A managed container platform gives HTTPS, scaling and revisions with little to operate.

## 2. Concepts: simple words, then the term

| Simple words | Technical term |
|---|---|
| Runs containers across many machines and repairs failures | **Container orchestration** (Kubernetes) |
| Smallest unit Kubernetes runs | **Pod** |
| "Keep N copies of this pod" | **Deployment** |
| Stable address for changing pods | **Service** |
| Entry point for HTTP from outside | **Ingress** / **Gateway API** |
| You give code, the platform runs it when needed | **Serverless** / **FaaS** (function as a service) |
| What starts a function | **Trigger** |
| Delay when a new instance starts | **Cold start** |
| No instances when idle | **Scale to zero** |
| A version of a deployed app | **Revision** |

"Serverless" still has servers. You just do not manage them.

## 3. Diagrams

**Architecture: Kubernetes**

```mermaid
flowchart TB
    subgraph CP[Control plane]
        API[API server] --- ETCD[(etcd)]
        SCH[Scheduler] --- API
        CM[Controller manager] --- API
    end
    subgraph N1[Node 1]
        K1[kubelet] --> P1[Pod: api]
    end
    subgraph N2[Node 2]
        K2[kubelet] --> P2[Pod: api]
        K2 --> P3[Pod: worker]
    end
    K1 & K2 --- API
    ING[Ingress] --> SVC[Service] --> P1 & P2
```

**Architecture: event-driven serverless**

```mermaid
flowchart LR
    U[Upload] --> BL[(Blob)] --> EV[Event] --> F1[Function: extract text]
    F1 --> Q[(Queue)] --> F2[Function: embed and index]
    F2 --> IDX[(Vector index)]
    Q -->|failed 5 times| DLQ[(Dead-letter queue)]
```

**Flow: choose a platform**

```mermaid
flowchart TD
    A{Short event-driven task?} -->|yes| F[Functions / Lambda]
    A -->|no| B{Need Kubernetes APIs,<br/>custom operators, GPU control,<br/>or customer already runs it?}
    B -->|yes| K[AKS / EKS / GKE]
    B -->|no| C{Container web app or worker?}
    C -->|yes| CA[Container Apps / ECS / Cloud Run]
    C -->|no| P[App Service or a VM]
```

## 4. Key components

| Azure | When to use | AWS | GCP |
|---|---|---|---|
| Container Registry (ACR) | Store and scan images | ECR | Artifact Registry |
| Container Apps | APIs, workers, jobs without managing Kubernetes | ECS with Fargate (**ECS Express Mode** for simple web apps) | Cloud Run |
| App Service | Web apps and APIs, code or container | Elastic Beanstalk, ECS Express Mode | Cloud Run, App Engine |
| AKS | Full Kubernetes | EKS | GKE |
| Container Instances | One quick container | Fargate task | Cloud Run job |
| Functions | Event code | Lambda | Cloud Run functions |
| Logic Apps | Low-code workflows and connectors | Step Functions (workflows) | Workflows |
| Service Bus | Reliable messaging | SQS/SNS | Pub/Sub |

**AWS App Runner is no longer open to new customers**; AWS points new users to ECS Express Mode ([docs](https://docs.aws.amazon.com/apprunner/latest/dg/what-is-apprunner.html), checked 2026-12-08). Do not propose it.

Azure Container Apps offers revisions with traffic splitting, event-based autoscaling (KEDA), jobs and scale to zero. Apps that scale on CPU or memory cannot scale to zero ([docs](https://learn.microsoft.com/en-us/azure/container-apps/overview), updated 2026-07-07).

Cloud Run has services, jobs and worker pools ([docs](https://docs.cloud.google.com/run/docs/overview/what-is-cloud-run), checked 2026-12-08).

### Function limits that bite

| Platform | Limit | Source |
|---|---|---|
| Azure Functions Flex Consumption (recommended for new serverless apps) | Default timeout 30 min, no fixed maximum | [Hosting options](https://learn.microsoft.com/en-us/azure/azure-functions/functions-scale), updated 2026-11-17 |
| Azure legacy Consumption plan | Default 5, maximum 10 min | same |
| **Any Azure HTTP-triggered function** | Must respond within **230 seconds** | same |
| AWS Lambda | Maximum 30 min (some managed-instance async cases 90 min); up to 10,240 MB memory | [Lambda quotas](https://docs.aws.amazon.com/lambda/latest/dg/gettingstarted-limits.html), checked 2026-12-08 |

The Azure page was internally inconsistent about Linux Consumption (marked retired in one table, retiring 30 September 2028 in a note). For new work use Flex Consumption and the question disappears.

## 5. How to use it

### 5.1 A testable handler (runnable)

File: [`code/ch09/function.py`](../code/ch09/function.py)

```python
"""A serverless-style handler, written so it can be tested without any cloud.
Run: python code/ch09/function.py"""
import json

PROCESSED: set[str] = set()          # real functions keep this in a database: instances come and go


def summarise(text: str) -> str:
    return text[:40] + ("..." if len(text) > 40 else "")


def handler(event: dict, context=None) -> dict:
    """AWS Lambda style signature for a queue event. Queues deliver at least once."""
    failures = []
    for record in event["Records"]:
        try:
            if record["messageId"] in PROCESSED:
                print("skip duplicate", record["messageId"])
                continue
            ticket = json.loads(record["body"])
            print("summary:", summarise(ticket["text"]))
            PROCESSED.add(record["messageId"])
        except (KeyError, json.JSONDecodeError) as exc:
            print("failed", record["messageId"], type(exc).__name__)
            failures.append({"itemIdentifier": record["messageId"]})
    return {"batchItemFailures": failures}     # only the failed ones are retried


if __name__ == "__main__":
    batch = {"Records": [
        {"messageId": "m1", "body": json.dumps({"text": "The VPN disconnects every ten minutes since Monday"})},
        {"messageId": "m2", "body": "not json"},
        {"messageId": "m1", "body": json.dumps({"text": "duplicate delivery"})},
    ]}
    print(handler(batch))
```

**Real output** (`code/ch09/function.out`):

```text
summary: The VPN disconnects every ten minutes si...
failed m2 JSONDecodeError
skip duplicate m1
{'batchItemFailures': [{'itemIdentifier': 'm2'}]}
```

Three habits shown: **idempotency** (queues deliver at least once), **partial batch failure** (retry only what failed; on AWS this needs `ReportBatchItemFailures` enabled), and **business logic separated** from the cloud wrapper.

### 5.2 The same idea as an Azure Function (**UNTESTED**; needs `azure-functions` and Core Tools)

```python
import azure.functions as func
import json, logging

app = func.FunctionApp()

@app.service_bus_queue_trigger(arg_name="msg", queue_name="tickets", connection="ServiceBus")
def process_ticket(msg: func.ServiceBusMessage):
    ticket = json.loads(msg.get_body().decode())
    logging.info("processing %s", msg.message_id)   # de-duplicate by message_id before side effects
```

```bash
func init --python
```

```bash
func start
```

### 5.3 Deploy a container to Azure Container Apps (**UNTESTED**, costs money)

```bash
az containerapp up --name assistant-api --resource-group rg-fdelab-dev --location centralindia --source . --ingress external --target-port 8000
```

Then add: a managed identity, secrets from Key Vault, minimum replicas (1 or more to avoid cold starts), a maximum (to cap cost), and health probes.

Cloud Run equivalent (**UNTESTED**):

```bash
gcloud run deploy assistant-api --source . --region asia-south1 --no-allow-unauthenticated
```

### 5.4 Kubernetes manifests

The YAML below **parses**, but I did **not** apply it to a cluster. The image and secret names are placeholders.

File: [`code/ch09/k8s.yaml`](../code/ch09/k8s.yaml)

```yaml
# Kubernetes: run 3 copies, restart unhealthy ones, scale on CPU.
apiVersion: apps/v1
kind: Deployment
metadata: { name: assistant-api }
spec:
  replicas: 3
  selector: { matchLabels: { app: assistant-api } }
  template:
    metadata: { labels: { app: assistant-api } }
    spec:
      securityContext: { runAsNonRoot: true, runAsUser: 10001 }
      containers:
        - name: api
          image: myregistry.example/assistant-api:1.0.0
          ports: [{ containerPort: 8000 }]
          resources:
            requests: { cpu: 250m, memory: 256Mi }
            limits: { memory: 512Mi }
          readinessProbe: { httpGet: { path: /health, port: 8000 }, periodSeconds: 5 }
          livenessProbe: { httpGet: { path: /health, port: 8000 }, initialDelaySeconds: 10 }
          envFrom: [{ secretRef: { name: assistant-api-secrets } }]
---
apiVersion: v1
kind: Service
metadata: { name: assistant-api }
spec:
  selector: { app: assistant-api }
  ports: [{ port: 80, targetPort: 8000 }]
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata: { name: assistant-api }
spec:
  scaleTargetRef: { apiVersion: apps/v1, kind: Deployment, name: assistant-api }
  minReplicas: 3
  maxReplicas: 10
  metrics:
    - type: Resource
      resource: { name: cpu, target: { type: Utilization, averageUtilization: 70 } }
```

```bash
kubectl apply -f code/ch09/k8s.yaml
```

```bash
kubectl get pods
```

```bash
kubectl describe pod POD_NAME
```

```bash
kubectl logs deploy/assistant-api --tail=100
```

```bash
kubectl rollout undo deployment/assistant-api
```

Run these only against a **practice** cluster. First check which cluster you are pointed at with `kubectl config current-context`.

| Probe | Question | On failure |
|---|---|---|
| Readiness | Can it take traffic now? | Removed from Service |
| Liveness | Is it stuck? | Restarted |
| Startup | Has it finished starting? | Delays the other probes |

CPU autoscaling needs the metrics server and CPU requests. For LLM-calling apps, CPU is a weak signal; scale on concurrency or queue length (KEDA).

## 6. Java/Spring comparison

| Spring | Here |
|---|---|
| `@Scheduled` in one of many replicas runs everywhere | Use a platform job or a lock (for example ShedLock) |
| `@KafkaListener` | Queue-triggered function or worker |
| JVM start time | Matters for cold starts: GraalVM native image or minimum instances |
| Eureka + Spring Cloud Gateway | Kubernetes Service + Ingress already cover discovery and entry |
| Actuator readiness/liveness groups | Map directly to probes |

## 7. Common mistakes, debugging, trade-offs

| Mistake | Fix |
|---|---|
| Keeping state in memory or local disk | External store |
| Opening a new database connection per invocation | Reuse clients across invocations; use a pooler |
| A function calling a function and waiting | Queue between them, or one function |
| No maximum scale | A bug or attack becomes a large bill |
| Scaling workers past a database or model limit | Cap concurrency |
| Kubernetes for one small app | Managed container platform |
| No memory limit / too small | Eviction or `OOMKilled` |

| Kubernetes symptom | Look at |
|---|---|
| `ImagePullBackOff` | Image name, registry permission |
| `CrashLoopBackOff` | `kubectl logs --previous` |
| `Pending` | Not enough resources, node selectors |
| Service has no endpoints | Label selector mismatch or failing readiness |

**Trade-offs**

| | Functions | Managed containers | Kubernetes |
|---|---|---|---|
| Operations effort | Lowest | Low | High |
| Control | Low | Medium | High |
| Long-running / streaming | Limited | Good | Good |
| Idle cost | Can be zero | Can be zero | Nodes cost money |
| Portability | Lower | Medium (it is a container) | High |

## 8. Interview questions

### Basic
**Q. What is serverless?** The platform runs and scales my code; I pay by use or allocation and do not manage servers.

**Q. Pod vs container?** A pod is one or more containers that share network and storage and are scheduled together.

### Medium
**Q. What is a cold start and how do you reduce it?** Time to create a new instance. Keep minimum instances, shrink the package, lazy-load heavy parts.

**Q. Deployment vs StatefulSet?** Interchangeable replicas vs replicas with stable names and storage.

**Q. How does a rolling update avoid downtime?** New pods must pass readiness before old ones are removed.

### Scenario
**Q. Document processing takes 20 minutes and is started by an HTTP call.** Return 202 with a job ID, put a message on a queue, process in a job or worker, report status. An HTTP function would hit the 230-second limit on Azure.

**Q. The customer insists on Kubernetes; they already run it.** Use it. Ship a Helm chart or manifests that follow their policies (non-root, limits, network policies, their registry and secrets). My preference matters less than their operations.

**Q. Functions scaled to 200 instances and the database refused connections.** Limit maximum instances or concurrency, add a connection pooler, and smooth load with a queue.

## 9. Hands-on task

1. Add a dead-letter list to `function.py`: after 3 failed deliveries of one message, move it aside.
2. Write pytest tests for duplicate, bad JSON and success.
3. If you have a local Kubernetes (Docker Desktop's is enough), deploy the chapter 05 image, delete a pod and watch it return.
4. Write a half-page "why Container Apps, not AKS" note for a customer.

## Revision sheet

- Functions for events, managed containers for most apps, Kubernetes when you truly need it.
- Pod, Deployment, Service, Ingress, ConfigMap, Secret, HPA.
- Readiness vs liveness vs startup.
- Idempotent handlers; dead-letter queue; max scale.
- Azure HTTP function: 230 s. Lambda: 30 min max.
- App Runner closed to new customers.

## Key terms

| Term | Meaning |
|---|---|
| KEDA | Event-based autoscaling for Kubernetes |
| Helm | Package manager for Kubernetes manifests |
| Sidecar | Helper container beside the main one |
| Namespace | Logical partition in a cluster |
| Durable Functions | Stateful orchestrations on Azure Functions |
| Concurrency | Requests handled at once by one instance |
