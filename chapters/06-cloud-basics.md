# 06. Cloud basics: high availability, security, scaling

[Index](../README.md) · Previous: [05](05-docker.md) · Next: [07 VMs and networking](07-vms-and-networking.md)

> Azure commands in chapters 06–10 are **UNTESTED**. No cloud resource was created. Check the linked official page before running, set a budget alert first, and delete what you create.

## 1. Why it matters for an FDE

Your solution runs in the customer's cloud. Their questions are always: **Will it stay up? Is our data safe? Will it handle our load? What will it cost?**

**Customer example (made up):** a bank asks, "What happens to your assistant if one data centre fails?" A good answer names the zones, the data replication, the model fallback and the recovery time. A weak answer is "the cloud handles it".

Azure comes first here because many enterprise customers use it. AWS and Google Cloud have matching services, so learn the idea once and then map the names.

## 2. Concepts: simple words, then the term

| Simple words | Technical term |
|---|---|
| Renting computers and services over the internet | **Cloud computing** |
| A geographic area with data centres | **Region** |
| A separate data-centre group inside a region, with its own power and cooling | **Availability zone** |
| Stays working when parts fail | **High availability (HA)** |
| Getting back after a big disaster | **Disaster recovery (DR)** |
| Adding capacity | **Scaling**: **vertical** (bigger machine) or **horizontal** (more machines) |
| Adding and removing capacity automatically | **Autoscaling** / elasticity |
| Who secures what | **Shared responsibility model** |
| The promise in a contract | **SLA** (service level agreement) |
| Your internal target | **SLO** (service level objective) |
| How much data you may lose, in time | **RPO** (recovery point objective) |
| How long you may be down | **RTO** (recovery time objective) |

### Service models

| Model | You manage | Provider manages | Azure example |
|---|---|---|---|
| **IaaS** | OS, runtime, app, data | Hardware, virtualisation | Virtual Machines |
| **PaaS** | App, data | OS, runtime, patching | App Service, Azure Database for PostgreSQL |
| **Serverless** | Code or container, data | Servers and scaling | Functions, Container Apps |
| **SaaS** | Configuration, users, data | Everything else | Microsoft 365 |

In **every** model you stay responsible for your data, identities and access.

## 3. Diagrams

**Architecture: a highly available AI app on Azure**

```mermaid
flowchart TB
    U[Users] --> FD[Azure Front Door<br/>global entry + WAF]
    subgraph R1[Region: primary]
        AG[Application Gateway / ingress]
        subgraph Z1[Zone 1]
            A1[API replica]
        end
        subgraph Z2[Zone 2]
            A2[API replica]
        end
        subgraph Z3[Zone 3]
            A3[API replica]
        end
        DB[(PostgreSQL<br/>zone-redundant standby)]
        ST[(Blob Storage ZRS/GZRS)]
        KV[Key Vault]
        AI[Model deployment]
        MON[Azure Monitor + App Insights]
    end
    R2[(Secondary region<br/>backups, replica, 2nd model deployment)]
    FD --> AG --> A1 & A2 & A3
    A1 & A2 & A3 --> DB & ST & AI & KV
    A1 -.telemetry.-> MON
    DB -.async copy.-> R2
    ST -.async copy.-> R2
```

**Flow: autoscaling**

```mermaid
flowchart LR
    M[Measure<br/>CPU, requests, queue length] --> C{Above target?}
    C -->|yes, and below max| UP[Add replica]
    C -->|well below, and above min| DOWN[Remove replica<br/>after a cool-down]
    C -->|no| M
    UP --> H[Health probe passes] --> LB[Load balancer sends traffic] --> M
    DOWN --> M
```

## 4. Key components

### Azure foundation

| Component | What it does | When to use |
|---|---|---|
| Tenant (Microsoft Entra ID) | Identity boundary of an organisation | Always exists |
| Management group | Groups subscriptions | Large organisations, shared policy |
| Subscription | Billing and quota boundary | Separate prod and non-prod |
| Resource group | Container for resources with one lifecycle | One per app per environment |
| Azure Resource Manager | API behind portal, CLI and templates | Everything goes through it |
| Bicep / Terraform | Infrastructure as code | Anything you will repeat or review |
| Azure Policy | Allows or blocks configurations | "Only India regions", "no public storage" |
| RBAC | Who can do what, at which scope | [Chapter 10](10-api-gateway-and-iam.md) |
| Key Vault | Stores secrets, keys, certificates | Never keep secrets in code |
| Azure Monitor, Log Analytics, Application Insights | Metrics, logs (KQL), app traces | From day one |
| Defender for Cloud | Security posture and threat protection | Production |
| Microsoft Sentinel | SIEM over your logs | Security teams already watch it |
| Cost Management | Budgets and analysis | Before the first resource |

### Same idea in AWS and GCP

| Idea | Azure | AWS | GCP |
|---|---|---|---|
| Identity boundary | Entra tenant | Organization + IAM Identity Center | Organization + Cloud Identity |
| Billing/isolation unit | Subscription | Account | Project |
| Resource grouping | Resource group | Tags, CloudFormation stack | Project, labels |
| Guardrail policy | Azure Policy | Service control policies, AWS Config | Organization Policy |
| Infrastructure as code | Bicep, ARM | CloudFormation, CDK | Infrastructure Manager (Terraform) |
| Secrets | Key Vault | Secrets Manager, KMS | Secret Manager, Cloud KMS |
| Monitoring | Azure Monitor, App Insights | CloudWatch, X-Ray | Cloud Monitoring, Logging, Trace |
| Audit of changes | Activity log | CloudTrail | Cloud Audit Logs |
| Security posture | Defender for Cloud | Security Hub, GuardDuty | Security Command Center |
| SIEM | Microsoft Sentinel | Security Lake + partner SIEM | Google Security Operations |

These are closest equivalents, not identical products.

## 5. How to use it

### 5.1 Availability and capacity arithmetic (runnable)

File: [`code/ch06/availability.py`](../code/ch06/availability.py)

```python
"""Availability and scaling arithmetic. Run: python code/ch06/availability.py"""
import math

MINUTES_PER_30_DAYS = 30 * 24 * 60


def downtime_minutes(availability: float) -> float:
    return (1 - availability) * MINUTES_PER_30_DAYS


def serial(*parts: float) -> float:
    """All parts are needed (web -> database -> model). Availability multiplies, so it drops."""
    return math.prod(parts)


def redundant(part: float, copies: int) -> float:
    """Any one copy is enough, IF copies fail independently (rarely perfectly true)."""
    return 1 - (1 - part) ** copies


def replicas_needed(peak_rps: float, rps_per_replica: float, target_use: float = 0.7,
                    spare: int = 1) -> int:
    """Run below full load and keep a spare so one failure does not overload the rest."""
    return math.ceil(peak_rps / (rps_per_replica * target_use)) + spare


# The percentages below are example inputs, not any provider's SLA.
for a in (0.99, 0.999, 0.9999):
    print(f"{a:.2%} allows {downtime_minutes(a):6.1f} minutes down per 30 days")

chain = serial(0.9995, 0.999, 0.999)
print(f"web+db+model in series: {chain:.4%} -> {downtime_minutes(chain):.0f} min")
two_models = serial(0.9995, 0.999, redundant(0.999, 2))
print(f"with a second model region: {two_models:.4%} -> {downtime_minutes(two_models):.0f} min")
print("replicas for 120 req/s at 15 req/s each:", replicas_needed(120, 15))

# Little's law: requests in flight = arrival rate x time each one takes.
for latency in (0.2, 4.0):
    print(f"20 req/s with {latency}s latency => {20 * latency:.0f} requests in flight")
```

**Real output** (`code/ch06/availability.out`):

```text
99.00% allows  432.0 minutes down per 30 days
99.90% allows   43.2 minutes down per 30 days
99.99% allows    4.3 minutes down per 30 days
web+db+model in series: 99.7502% -> 108 min
with a second model region: 99.8500% -> 65 min
replicas for 120 req/s at 15 req/s each: 13
20 req/s with 0.2s latency => 4 requests in flight
20 req/s with 4.0s latency => 80 requests in flight
```

Three lessons for customer talks:

1. **Series dependencies multiply.** Your app cannot promise more than the weakest chain it depends on.
2. **Redundancy helps only if failures are independent.** Two copies in one zone share the zone.
3. **LLM latency is high, so many requests are in flight.** Plan connections, memory and timeouts for that.

### 5.2 High availability design steps

1. Ask the business for RTO and RPO. Do not guess.
2. Remove single points of failure: at least 2 replicas, across zones.
3. Add health probes so traffic skips sick instances.
4. Make the app **stateless**; keep state in managed, replicated data services.
5. Add timeouts, retries, circuit breakers, queues.
6. Decide DR: **backup and restore** → **pilot light** → **warm standby** → **active-active**. Cost and complexity rise in that order.
7. **Test** restores and failovers. An untested backup is a hope.

For AI parts, add: a second model deployment or region (check data residency first), a smaller fallback model, cached answers for common questions, and a clear "assistant unavailable" path.

### 5.3 Security baseline

| Layer | Do |
|---|---|
| Identity | Single sign-on, MFA, least privilege, **managed identities** instead of keys, just-in-time admin (PIM) |
| Network | Private endpoints, network security groups, WAF at the edge, no public database |
| Data | Encryption at rest (default in most services) and in transit; customer-managed keys if required; classify data; set retention |
| Secrets | Key Vault; rotate |
| Compute | Patch, scan images, non-root |
| Detect | Logs to Log Analytics, analytics rules in Sentinel, alerts someone owns |
| Respond | Runbook, contacts, ability to disable a feature fast |

**Zero Trust** in one line: verify explicitly, use least privilege, assume breach.

A KQL idea for the review meeting (**UNTESTED**; table names depend on what logging is enabled):

```kusto
AzureActivity
| where TimeGenerated > ago(24h)
| where OperationNameValue endswith "roleAssignments/write"
| project TimeGenerated, Caller, ResourceGroup, ActivityStatusValue
```

### 5.4 First safe steps in Azure (**UNTESTED**)

Install the CLI and sign in:

```bash
brew install azure-cli
```

```bash
az login
```

Create a group with an owner tag, near your users:

```bash
az group create --name rg-fdelab-dev --location centralindia --tags owner=YOUR-NAME purpose=study
```

Set a budget with email alerts in the portal: **Cost Management → Budgets → Add**. Do this before creating anything billable.

When finished, delete the whole group (**destructive**: check the name twice):

```bash
az group delete --name rg-fdelab-dev
```

AWS equivalents (**UNTESTED**): `aws configure sso`, then `aws sts get-caller-identity` to confirm who you are. GCP: `gcloud auth login`, `gcloud config set project PROJECT_ID`.

### 5.5 Scaling choices

| Signal | Good for | Watch out |
|---|---|---|
| CPU | CPU-bound services | LLM-proxy apps wait on I/O, so CPU stays low while users queue |
| Requests per replica / concurrency | APIs, LLM apps | Needs a realistic per-replica number from load tests |
| Queue length | Workers | Best signal for background jobs |
| Schedule | Predictable peaks | Wrong on holidays |

Model APIs have **quotas** (tokens and requests per minute). Scaling your app past the model quota only produces 429 errors.

## 6. Java/Spring comparison

| Spring concept | Cloud concept |
|---|---|
| Actuator `/health/readiness` | Readiness probe used by the load balancer |
| Spring profiles | Separate resource groups or subscriptions per environment |
| `application.yml` secrets | Key Vault + managed identity (Spring Cloud Azure can read it) |
| Eureka discovery | Platform DNS and service discovery |
| Spring Cloud Config | App Configuration / Parameter Store |
| Resilience4j | Still needed: the cloud does not retry your business calls correctly for you |

If you have used Eureka, Config Server or your own gateway, be ready to say which of these a managed platform would replace, and what you would keep.

## 7. Common mistakes, debugging, trade-offs

| Mistake | Fix |
|---|---|
| Everything in one zone | Zone-redundant SKUs and replicas |
| Keys in environment files and chat | Managed identity, Key Vault |
| Giving `Owner` to make an error go away | Find the exact missing permission |
| No budget alert | Set it first |
| Click-built production | Infrastructure as code |
| Assuming a service or model exists in the customer's region | Check region availability in week 1 |
| "We have backups" without restore tests | Schedule restore drills |

**Debugging order:** Is there a platform incident (Azure Service Health)? What changed (activity log, deployments)? Where does it fail (App Insights end-to-end trace)? Permission, network, quota or code?

**Trade-offs**

| Choice | Gain | Cost |
|---|---|---|
| Multi-zone | Survives a zone failure | Some price and cross-zone traffic |
| Multi-region active-active | Survives a region failure | Much more cost; data conflicts |
| Managed service | Less operations | Less control, provider limits |
| Customer's own VMs | Full control | You patch and scale |
| One cloud | Simple, deeper features | Dependency on one provider |

## 8. Interview questions

### Basic
**Q. Region vs availability zone?** A region is a geographic area. Zones are physically separate locations inside it.

**Q. Vertical vs horizontal scaling?** Bigger machine vs more machines. Horizontal also improves availability.

**Q. What is shared responsibility?** The provider secures the cloud infrastructure; I secure what I put in it. The split depends on the service model, but data and access are always mine.

### Medium
**Q. RTO vs RPO?** RTO is time to restore service. RPO is how much recent data may be lost. Nightly backups give an RPO of up to about 24 hours.

**Q. SLA vs SLO vs SLI?** SLA is the contract, SLO the internal target, SLI the measured number.

**Q. How do you make an app stateless?** Move sessions, files and caches to external stores; any replica can serve any request.

### Scenario
**Q. The customer demands 99.99% for an assistant that calls one hosted model.** I show that the chain cannot exceed its dependencies, ask what really needs that level (login and search, or generation too), propose degradation (search results with citations when generation fails), a second deployment where residency allows, and an agreed SLO we can measure.

**Q. Traffic grew 10× and users see 429.** Find which limit: gateway, model quota or database. Add backoff and queuing, cache, route simple questions to a smaller model, request more quota, and set per-user limits so one user cannot consume everything.

**Q. Data must stay in India.** Choose Indian regions for compute and storage, check that the **model deployment type** also processes data in the required geography (some "global" deployment types may process elsewhere), check logs and backups, enforce with Azure Policy, and confirm the legal requirement with their compliance team.

## 9. Hands-on task

Draw (paper or Mermaid) a design for your chapter 02 API on Azure with: two zones, managed PostgreSQL, secrets in Key Vault, logs, and a budget. For each box write: what fails if it dies, and what saves you. Then change the availability numbers in `availability.py` and explain the result aloud.

## Revision sheet

- Region ⊃ zones. HA = survive part failure. DR = survive disaster.
- IaaS → PaaS → serverless → SaaS: less to manage, less control.
- Always yours: data, identity, access.
- Series multiplies down; independent redundancy pushes up.
- RTO time, RPO data.
- Stateless app, replicated data, probes, timeouts, queues.
- Azure hierarchy: management group → subscription → resource group → resource.
- Budget first. Managed identity over keys. Policy as guardrail.

## Key terms

| Term | Meaning |
|---|---|
| Elasticity | Capacity follows demand |
| Single point of failure | One part whose failure stops everything |
| Failover | Switching to a healthy copy |
| Quota | Provider limit on use |
| IaC | Infrastructure as code |
| Landing zone | Pre-built governed cloud foundation in an enterprise |
| Data residency | Where data is stored and processed |

Official reading: [Azure Well-Architected Framework](https://learn.microsoft.com/en-us/azure/well-architected/), [Availability zones](https://learn.microsoft.com/en-us/azure/reliability/availability-zones-overview), [AWS Well-Architected](https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html), [Google Cloud Well-Architected](https://docs.cloud.google.com/architecture/framework) (links not individually re-checked on 2026-12-08).
