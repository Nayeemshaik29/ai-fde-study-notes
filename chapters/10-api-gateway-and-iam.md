# 10. API gateway, identity and access management

[Index](../README.md) · Previous: [09](09-containers-and-serverless.md) · Next: [11 LLM basics](11-llm-basics.md)

## 1. Why it matters for an FDE

"Who can see what?" decides whether an enterprise AI project goes live.

**Customer example (made up):** an HR assistant must answer salary questions for HR staff only. If the assistant searches with one powerful service account, any employee can ask it for anyone's salary. The assistant must act with the **user's** permissions.

Learn to explain this chapter to a person who does not work in security.

## 2. Concepts: simple words, then the term

| Simple words | Technical term |
|---|---|
| One front door for many APIs, with rules | **API gateway** |
| Who are you? | **Authentication** (AuthN) |
| What may you do? | **Authorization** (AuthZ) |
| The system that keeps identities | **Identity provider** (Microsoft Entra ID) |
| Log in once, use many apps | **Single sign-on (SSO)** with **OpenID Connect** or SAML |
| Second proof such as an app prompt | **Multi-factor authentication (MFA)** |
| Permissions bundled by job | **RBAC** (role-based access control) |
| Decisions from attributes (department, location, data label) | **ABAC** |
| Only the access needed | **Least privilege** |
| An identity for a program | **Service principal** / **workload identity** |
| An identity the cloud manages, with no secret for you to hold | **Managed identity** |
| Passing the user's identity to the next service | **On-behalf-of (OBO)** flow |

## 3. Diagrams

**Architecture**

```mermaid
flowchart LR
    U[User] -->|sign in| E[Microsoft Entra ID<br/>MFA, Conditional Access]
    E -->|tokens| U
    U -->|access token| G[API Management<br/>validate JWT, rate limit, log]
    G --> API[Assistant API<br/>role + data checks]
    API -->|managed identity| KV[Key Vault]
    API -->|managed identity| M[Model service]
    API -->|user's identity or<br/>filter by user's groups| S[(Search / data)]
    G --> LOG[(Logs → Sentinel)]
```

**Flow: user signs in and the API calls another API for them**

```mermaid
sequenceDiagram
    participant U as User app
    participant E as Entra ID
    participant A as Assistant API
    participant D as Document API
    U->>E: sign in (code + PKCE)
    E-->>U: token for Assistant API
    U->>A: request + token
    A->>A: check signature, iss, aud, exp, roles
    A->>E: on-behalf-of: exchange token
    E-->>A: token for Document API, as this user
    A->>D: request + new token
    D-->>A: only what this user may see
    A-->>U: answer
```

## 4. Key components

### API gateway

| Job | Meaning |
|---|---|
| Routing | Path to the right backend |
| Authentication | Validate keys or tokens at the edge |
| Rate limit and quota | Protect backends and budgets |
| Transformation | Change headers or shapes |
| Caching | Reuse answers |
| Observability | One place for logs and metrics |
| Versioning and developer portal | Publish APIs to other teams |

| Azure | AWS | GCP | Self-managed |
|---|---|---|---|
| API Management | API Gateway | Apigee, API Gateway | Kong, Spring Cloud Gateway, nginx |

Azure API Management tiers: classic (Developer, Basic, Standard, Premium), v2 (Basic v2, Standard v2, Premium v2) and Consumption ([docs](https://learn.microsoft.com/en-us/azure/api-management/api-management-key-concepts), updated 2026-06-25).

It also has **AI gateway** policies for model traffic ([docs](https://learn.microsoft.com/en-us/azure/api-management/genai-gateway-capabilities), updated 2026-06-25):

| Policy | Purpose |
|---|---|
| `llm-token-limit` | Tokens per minute or quota per caller |
| `llm-emit-token-metric` | Token usage metrics for charge-back |
| `llm-semantic-cache-lookup` / `-store` | Reuse answers to similar questions (needs a compatible external cache) |
| `llm-content-safety` | Check content before it reaches the model |

(Microsoft's page lists the last one as `llm-content-safety-policy`; check the policy reference for the exact XML element name before using it.)

**Semantic caching warning:** never share cached answers between users with different permissions.

### Identity and access

| Azure | What it does | AWS | GCP |
|---|---|---|---|
| Entra ID | Users, groups, apps, sign-in | IAM Identity Center, Cognito (app users) | Cloud Identity, Identity Platform |
| App registration | Defines an app: IDs, permissions, redirect URIs | Cognito app client | OAuth client |
| Azure RBAC role assignment | principal + role + scope | IAM policy attached to a principal or resource | IAM binding: principal + role on resource |
| Managed identity | Identity for Azure resources | IAM role for the service | Service account attached to the resource |
| Workload identity federation | External CI or workload gets tokens without stored secrets | OIDC federation + `AssumeRoleWithWebIdentity` | Workload Identity Federation |
| Conditional Access | Rules such as "require compliant device" | IAM policy conditions | Context-Aware Access |
| Privileged Identity Management | Temporary admin | Temporary elevated access tooling | Privileged Access Manager |

Two kinds of Azure roles are easy to confuse:

- **Control plane:** manage the resource (create, delete, configure).
- **Data plane:** use the data inside (read blobs, call a model). `Owner` does not automatically mean you can read blob data.

Delegated vs application permissions: **delegated** = app acts for a signed-in user, limited by both. **Application** = app acts alone, often very broad. Prefer delegated for user-facing assistants.

## 5. How to use it

### 5.1 Validate tokens correctly (runnable)

File: [`code/ch10/tokens_and_rbac.py`](../code/ch10/tokens_and_rbac.py)

```python
"""Validate a token the way a resource API should (signature via public key, issuer, audience, expiry),
then authorise with roles and scopes. A local key pair plays the identity provider.
Run: python code/ch10/tokens_and_rbac.py"""
import json
import time

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

ISSUER = "https://login.example/tenant-123/v2.0"
AUDIENCE = "api://assistant"

# --- identity provider side ---
private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
public_jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private_key.public_key()))
JWKS = {"keys": [{**public_jwk, "kid": "key-1", "use": "sig", "alg": "RS256"}]}


def issue(**claims) -> str:
    base = {"iss": ISSUER, "aud": AUDIENCE, "exp": int(time.time()) + 600, "sub": "user-1"}
    return jwt.encode(base | claims, private_key, algorithm="RS256", headers={"kid": "key-1"})


# --- your API side: it only ever has the PUBLIC keys ---
def validate(token: str) -> dict:
    kid = jwt.get_unverified_header(token)["kid"]
    key = next(k for k in jwt.PyJWKSet.from_dict(JWKS).keys if k.key_id == kid)
    return jwt.decode(token, key.key, algorithms=["RS256"], audience=AUDIENCE, issuer=ISSUER,
                      options={"require": ["exp", "iss", "aud", "sub"]})


ROLE_PERMISSIONS = {"Reader": {"docs:read"}, "Editor": {"docs:read", "docs:write"}}


def authorise(claims: dict, permission: str) -> bool:
    return any(permission in ROLE_PERMISSIONS.get(r, set()) for r in claims.get("roles", []))


for label, token in {
    "reader": issue(roles=["Reader"]),
    "editor": issue(roles=["Editor"]),
    "token for another API": issue(aud="api://payroll"),
    "wrong issuer": issue(iss="https://evil.example"),
    "expired": issue(exp=int(time.time()) - 60),
}.items():
    try:
        claims = validate(token)
        print(f"{label:22} valid; read={authorise(claims, 'docs:read')} write={authorise(claims, 'docs:write')}")
    except jwt.PyJWTError as exc:
        print(f"{label:22} rejected: {type(exc).__name__}")
```

**Real output** (`code/ch10/tokens_and_rbac.out`):

```text
reader                 valid; read=True write=False
editor                 valid; read=True write=True
token for another API  rejected: InvalidAudienceError
wrong issuer           rejected: InvalidIssuerError
expired                rejected: ExpiredSignatureError
```

Check all of: **signature** (keys from the provider's JWKS endpoint, cached, refreshed on unknown key ID), **issuer**, **audience**, **expiry**, then **roles/scopes**, then **ownership of the object**. A token for another API must be refused.

Real Entra ID values: issuer `https://login.microsoftonline.com/{tenant-id}/v2.0`, keys listed through the tenant's OpenID configuration document. In production, use a maintained library (MSAL, or your gateway's `validate-jwt`).

### 5.2 A gateway check

The nginx lab in [chapter 08](08-storage-and-load-balancers.md) showed rate limiting and an API-key check. An API key identifies an **application**, not a person.

An Azure API Management inbound policy (**UNTESTED**):

```xml
<inbound>
  <base />
  <validate-azure-ad-token tenant-id="YOUR_TENANT_ID">
    <audiences><audience>api://assistant</audience></audiences>
  </validate-azure-ad-token>
  <rate-limit-by-key calls="60" renewal-period="60"
      counter-key="@(context.Request.Headers.GetValueOrDefault("Authorization",""))" />
</inbound>
```

### 5.3 Managed identity (**UNTESTED**)

```bash
az containerapp identity assign -n assistant-api -g rg-fdelab-dev --system-assigned
```

```bash
az role assignment create --assignee PRINCIPAL_ID --role "Storage Blob Data Reader" --scope STORAGE_ACCOUNT_RESOURCE_ID
```

In code, `DefaultAzureCredential()` uses your CLI login on your laptop and the managed identity in Azure. No keys anywhere. Because it tries several sources, in production prefer naming the exact credential (`ManagedIdentityCredential`) to avoid surprises.

AWS least-privilege policy example (**UNTESTED**):

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": ["s3:GetObject"],
    "Resource": "arn:aws:s3:::my-docs-bucket/acme/*"
  }]
}
```

AWS evaluation rule: everything is denied by default; an explicit **Deny** beats any Allow.

### 5.4 Permission-aware AI: the design that matters

| Approach | How | Note |
|---|---|---|
| Security trimming | Store allowed groups with each chunk; filter search by the user's groups **before** the model sees text | Keep permissions in sync |
| Pass-through | Call the source system as the user (OBO) | Most accurate, more calls |
| Per-tenant index | Separate data | Strong isolation, more to run |
| Prompt instruction "do not reveal salaries" | | **Not access control. Never rely on it.** |

Working code for security trimming is in [chapter 20](20-project-knowledge-assistant.md).

## 6. Java/Spring comparison

| Spring | Here |
|---|---|
| Spring Cloud Gateway | API Management / API Gateway |
| `RequestRateLimiter` filter | Gateway rate-limit policy |
| `spring-security-oauth2-resource-server` with `issuer-uri` | Does signature/issuer/expiry checks for you; add an audience validator |
| `@PreAuthorize` | App-level RBAC |
| `SecurityContext` | The user claims you pass down |
| Service-to-service client credentials | Managed identity removes the stored secret |

Interview line from your own work: "In my projects the gateway validates the JWT and forwards the user ID. I know services must not trust that header from anyone but the gateway, so the network or a signed token has to enforce it." Check that this is true of your code before saying it.

## 7. Common mistakes, debugging, trade-offs

| Mistake | Fix |
|---|---|
| Decoding a JWT without verifying | Always verify |
| Not checking audience | Check it |
| Gateway auth only; backend trusts everything | Defence in depth |
| One shared admin service account for the AI | User-scoped access |
| Secrets in app settings forever | Managed identity, rotation |
| Role assigned at subscription scope | Narrowest scope |
| Using ID tokens to call APIs | Use access tokens |

**Debugging 401/403:** decode the token locally (never paste production tokens into websites) and check `aud`, `iss`, `exp`, `roles`/`scp`. For Azure 403, check which identity is really used and whether the role is data-plane. New role assignments can take a few minutes to apply.

```kusto
SigninLogs
| where TimeGenerated > ago(24h) and ResultType != "0"
| summarize failures = count() by AppDisplayName, ResultType, ResultDescription
| order by failures desc
```

(**UNTESTED**: needs Entra sign-in logs in the workspace.)

**Trade-offs:** a gateway centralises policy but is another hop and a possible single point of failure. Per-user access is safer but harder than a service account. Short token lifetimes limit damage but need refresh handling.

## 8. Interview questions

### Basic
**Q. AuthN vs AuthZ?** Who you are vs what you may do.

**Q. What is least privilege?** Give only the access needed, for only as long as needed.

**Q. What does an API gateway do?** Routing, authentication, limits, observability in front of services.

### Medium
**Q. Managed identity vs service principal with secret?** Both identify an app. With a managed identity Azure creates and rotates the credential, so there is no secret to leak.

**Q. RBAC vs ABAC?** Roles vs attribute rules. Often combined.

**Q. OAuth scope vs role?** A scope is what the app was permitted to do for the user. A role is what the user or app is assigned. Check what applies.

**Q. Load balancer vs API gateway?** A balancer spreads traffic. A gateway applies API-level rules per caller.

### Scenario
**Q. The assistant revealed a document the user should not see.** Treat as an incident: disable or restrict the feature, preserve logs, find which retrieval returned the chunk and why (missing filter, stale permissions, cache), assess who else was affected, notify per their process, fix, and add a permission test to the eval set.

**Q. The customer uses Okta, not Entra.** OpenID Connect is standard. Configure issuer, audience and keys for Okta; map their groups to our roles; for cloud resources use federation.

**Q. A partner needs access to one API.** A separate app identity or subscription key, narrow scope, quota, IP restriction if possible, logging, an expiry date, and a way to revoke.

## 9. Hands-on task

1. Replace the HS256 login in your chapter 02 API with RS256 validation like `tokens_and_rbac.py`.
2. Add a test proving a token with the wrong audience gets 401.
3. Draw who holds which secret in a design you built; for each, say how a cloud identity could remove it.
4. Write a one-page "access model" for the HR assistant in section 1.

## Revision sheet

- Gateway: route, authenticate, limit, transform, cache, observe.
- Validate: signature, iss, aud, exp, roles/scopes, ownership.
- RBAC = principal + role + scope. Control plane ≠ data plane.
- Managed identity > secrets.
- Delegated (as user) vs application (as itself).
- Permission filter **before** the model sees text. Prompts are not access control.

## Key terms

| Term | Meaning |
|---|---|
| Claim | A fact inside a token |
| JWKS | Published set of public signing keys |
| Principal | Anyone or anything that can be granted access |
| Scope | Where a role applies, or what a token permits |
| Conditional Access | Sign-in rules based on context |
| SCIM | Standard for syncing users and groups |
