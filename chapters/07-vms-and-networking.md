# 07. Virtual machines and networking

[Index](../README.md) · Previous: [06](06-cloud-basics.md) · Next: [08](08-storage-and-load-balancers.md)

## 1. Why it matters for an FDE

Most "it does not work at the customer" problems are **network** problems: DNS, firewall, proxy, private access.

**Customer example (made up):** your app works in your test subscription. In the customer's, calls to the model time out. Their policy disables public access, and the private DNS zone is not linked to your virtual network, so the name still resolves to the public address. If you can find that, you save the project a week.

## 2. Concepts: simple words, then the term

| Simple words | Technical term |
|---|---|
| A computer made in software on a shared physical server | **Virtual machine (VM)** |
| The software that creates VMs | **Hypervisor** |
| A machine's address | **IP address** |
| A block of addresses, written like `10.20.0.0/16` | **CIDR** |
| Your private network in the cloud | **Virtual network** (Azure VNet, AWS/GCP VPC) |
| A slice of that network | **Subnet** |
| A phone book from names to addresses | **DNS** |
| A numbered door on a machine | **Port** |
| Reliable delivery vs fire-and-forget | **TCP** vs **UDP** |
| Encryption of traffic | **TLS** |
| A list of allow and deny rules | **Firewall** / **NSG** |
| Many private machines sharing one outbound address | **NAT** |
| A private door to a cloud service inside your network | **Private endpoint** |

**CIDR in one line:** `/24` means the first 24 of 32 bits are fixed, leaving 8 bits = 256 addresses. Each step smaller (`/25`) halves it.

### Layers you need

| Layer | Example | Question to ask |
|---|---|---|
| DNS | `api.contoso.com` → `10.20.1.4` | Does the name resolve to the right address? |
| 3 (network) | IP, routes | Is there a path? |
| 4 (transport) | TCP 443 | Is the port open? |
| TLS | Certificate | Is it trusted and for this name? |
| 7 (application) | HTTP, JWT | What status and why? |

## 3. Diagrams

**Architecture: a three-tier private design**

```mermaid
flowchart TB
    I((Internet)) --> AGW[Application Gateway + WAF<br/>public IP]
    subgraph VNET[VNet 10.20.0.0/16]
        subgraph S1[web subnet 10.20.0.0/24]
            AGW
        end
        subgraph S2[app subnet 10.20.1.0/24]
            APP[App VMs / containers]
        end
        subgraph S3[data subnet 10.20.2.0/24]
            DB[(PostgreSQL private access)]
        end
        subgraph S4[private-endpoints 10.20.3.0/24]
            PE1[PE: model service]
            PE2[PE: storage]
            PE3[PE: Key Vault]
        end
        NAT[NAT Gateway]
        BAS[Azure Bastion]
    end
    AGW --> APP --> DB
    APP --> PE1 & PE2 & PE3
    APP --> NAT --> I
    ADMIN[Admin] --> BAS --> APP
    ONPREM[Customer office] -->|VPN / ExpressRoute| VNET
```

**Flow: what happens when you call `https://api.contoso.com`**

```mermaid
sequenceDiagram
    participant C as Client
    participant D as DNS
    participant S as Server
    C->>D: where is api.contoso.com?
    D-->>C: 203.0.113.10
    C->>S: TCP SYN
    S-->>C: SYN-ACK
    C->>S: ACK
    C->>S: TLS ClientHello
    S-->>C: certificate and keys
    C->>S: encrypted HTTP request
    S-->>C: encrypted response
```

## 4. Key components

| Component (Azure) | What it does | When to use | AWS | GCP |
|---|---|---|---|---|
| Virtual Machine | Rented server | Legacy software, full OS control, GPUs | EC2 | Compute Engine |
| VM Scale Set | Group of identical VMs that scales | Many VMs | Auto Scaling group | Managed instance group |
| Image | Template disk | Repeatable builds | AMI | Image |
| Managed Disk | VM block storage | OS and data disks | EBS | Persistent Disk |
| VNet | Private network | Always | VPC (regional) | VPC (global) |
| Subnet | Segment | Separate tiers | Subnet (tied to one zone) | Subnet (regional) |
| NSG | Stateful allow/deny at subnet or NIC | Basic segmentation | Security group (stateful, allow only) + NACL (stateless) | VPC firewall rules |
| Azure Firewall | Central managed firewall | Control all outbound | Network Firewall | Cloud NGFW |
| NAT Gateway | Outbound internet without inbound | Private subnets | NAT Gateway | Cloud NAT |
| Route table (UDR) | Overrides paths | Force traffic through firewall | Route table | Routes |
| Private Endpoint (Private Link) | Private IP for a PaaS service | Block public access | Interface endpoint (PrivateLink) | Private Service Connect |
| Private DNS zone | Internal names | Needed with private endpoints | Route 53 private hosted zone | Cloud DNS private zone |
| VNet peering | Connect two VNets | Hub and spoke | VPC peering / Transit Gateway | VPC peering / Network Connectivity Center |
| VPN Gateway | Encrypted tunnel over internet | Office to cloud | Site-to-Site VPN | Cloud VPN |
| ExpressRoute | Private dedicated link | Large or regulated | Direct Connect | Cloud Interconnect |
| Bastion | Browser/SSH access without public IP on VM | Admin access | Systems Manager Session Manager | Identity-Aware Proxy |

## 5. How to use it

### 5.1 Plan addresses and understand rules (runnable)

File: [`code/ch07/subnets.py`](../code/ch07/subnets.py)

```python
"""Plan a virtual network with CIDR blocks. Run: python code/ch07/subnets.py"""
import ipaddress

AZURE_RESERVED = 5      # Azure keeps 5 addresses in every subnet (AWS also reserves 5)

vnet = ipaddress.ip_network("10.20.0.0/16")
print(f"VNet {vnet}: {vnet.num_addresses} addresses, private={vnet.is_private}")

blocks = vnet.subnets(new_prefix=24)
plan = {name: next(blocks) for name in ("web", "app", "data", "private-endpoints")}
for name, net in plan.items():
    hosts = list(net.hosts())
    print(f"{name:18} {str(net):14} usable in Azure: {net.num_addresses - AZURE_RESERVED:3}"
          f"  first host {hosts[0]}  last host {hosts[-1]}")

for ip in ("10.20.1.25", "10.20.2.9", "10.21.0.1"):
    where = next((n for n, net in plan.items() if ipaddress.ip_address(ip) in net), "outside the plan")
    print(f"{ip} -> {where}")

# Peered or VPN-connected networks must not overlap
customer_office = ipaddress.ip_network("10.20.128.0/20")
print("overlaps customer office:", vnet.overlaps(customer_office))


# --- How a network security group decides: lowest priority number wins, first match stops ---
RULES = [  # (priority, source, destination port, action)
    (100, "10.20.0.0/24", 8000, "Allow"),     # web subnet may call the app
    (200, "10.20.0.0/16", 8000, "Deny"),      # nobody else inside the VNet
    (65500, "0.0.0.0/0", None, "Deny"),       # default deny
]


def decide(source: str, port: int) -> str:
    for priority, cidr, rule_port, action in sorted(RULES):
        if ipaddress.ip_address(source) in ipaddress.ip_network(cidr) and rule_port in (None, port):
            return f"{action} (rule {priority})"
    return "Deny"


print("web -> app :", decide("10.20.0.7", 8000))
print("data -> app:", decide("10.20.2.7", 8000))
print("internet SSH:", decide("203.0.113.9", 22))
```

**Real output** (`code/ch07/subnets.out`):

```text
VNet 10.20.0.0/16: 65536 addresses, private=True
web                10.20.0.0/24   usable in Azure: 251  first host 10.20.0.1  last host 10.20.0.254
app                10.20.1.0/24   usable in Azure: 251  first host 10.20.1.1  last host 10.20.1.254
data               10.20.2.0/24   usable in Azure: 251  first host 10.20.2.1  last host 10.20.2.254
private-endpoints  10.20.3.0/24   usable in Azure: 251  first host 10.20.3.1  last host 10.20.3.254
10.20.1.25 -> app
10.20.2.9 -> data
10.21.0.1 -> outside the plan
overlaps customer office: True
web -> app : Allow (rule 100)
data -> app: Deny (rule 200)
internet SSH: Deny (rule 65500)
```

The last-but-three line matters in real projects: the customer office range **overlaps** your VNet, so they cannot be connected by VPN without change. **Ask for their address ranges before you create the VNet.**

### 5.2 Debug a connection (runnable)

File: [`code/ch07/netcheck.sh`](../code/ch07/netcheck.sh)

```bash
#!/usr/bin/env bash
# Layer-by-layer check of a connection: name -> port -> TLS/HTTP.  Usage: bash netcheck.sh host
set -uo pipefail
host=${1:-example.com}
echo "1) DNS";  dig +short "$host" A | head -3
echo "2) TCP";  nc -z -w 5 "$host" 443 && echo "port 443 open" || echo "cannot connect"
echo "3) HTTP"; curl -sS -o /dev/null -w 'status=%{http_code} tls_verify=%{ssl_verify_result} total=%{time_total}s\n' "https://$host/"
```

```bash
bash code/ch07/netcheck.sh example.com
```

**Real output** (`code/ch07/netcheck.out`):

```text
1) DNS
104.20.23.154
172.66.147.243
2) TCP
Connection to example.com port 443 [tcp/https] succeeded!
port 443 open
3) HTTP
status=200 tls_verify=0 total=0.167408s
```

### 5.3 A private network and VM with Azure CLI (**UNTESTED**, costs money)

```bash
az network vnet create -g rg-fdelab-dev -n vnet-lab --address-prefixes 10.20.0.0/16 --subnet-name app --subnet-prefixes 10.20.1.0/24
```

```bash
az network nsg create -g rg-fdelab-dev -n nsg-app
```

```bash
az network nsg rule create -g rg-fdelab-dev --nsg-name nsg-app -n allow-web --priority 100 --source-address-prefixes 10.20.0.0/24 --destination-port-ranges 8000 --access Allow --protocol Tcp
```

```bash
az network vnet subnet update -g rg-fdelab-dev --vnet-name vnet-lab -n app --network-security-group nsg-app
```

```bash
az vm create -g rg-fdelab-dev -n vm-lab --image Ubuntu2404 --size Standard_B2s --vnet-name vnet-lab --subnet app --public-ip-address "" --nsg "" --admin-username azureuser --generate-ssh-keys
```

```bash
az vm deallocate -g rg-fdelab-dev -n vm-lab
```

**Deallocate** stops compute billing; "shut down" from inside the VM does not. Disks still cost money.

**Important current change:** for API versions released after 31 March 2026, subnets in **new** Azure virtual networks default to private (`defaultOutboundAccess=false`). A new VM may have **no internet access** until you add a NAT Gateway, load balancer outbound rule, firewall or public IP. Source: [Default outbound access](https://learn.microsoft.com/en-us/azure/virtual-network/ip-services/default-outbound-access) (updated 2026-09-10).

AWS shape (**UNTESTED**): `aws ec2 create-vpc --cidr-block 10.20.0.0/16`, then subnets, an internet gateway for public subnets, a NAT gateway for private ones, and security groups. A subnet is "public" only because its route table points to an internet gateway.

### 5.4 Choosing compute

| Need | Choose |
|---|---|
| Existing software that expects a server | VM |
| Your own model on a GPU | GPU VM or managed GPU containers |
| Web API with little operations | Container Apps or App Service |
| Short event jobs | Functions |

VM size families (general idea): burstable, general purpose, memory optimised, compute optimised, GPU. Pick from measured need.

**Cheaper capacity:** reservations or savings plans for steady use; **spot** VMs for work that can be interrupted.

## 6. Java/Spring comparison

| You know | Network meaning |
|---|---|
| `server.port=8080` | The port an NSG must allow |
| `server.address` | Binding `127.0.0.1` makes it unreachable from other machines |
| `spring.datasource.url` host | Needs DNS that resolves to the private IP |
| JVM DNS caching | After a database failover, a long-cached address keeps pointing to the old node; check TTL settings |
| Truststore (`cacerts`) | Corporate proxy root certificates must be added there; Python uses its own bundle settings (`SSL_CERT_FILE`) |
| `-Dhttps.proxyHost` | Python HTTP libraries often read `HTTPS_PROXY` and `NO_PROXY` |

## 7. Common mistakes, debugging, trade-offs

| Symptom | Likely cause |
|---|---|
| Timeout | Packets dropped: NSG, firewall, route |
| Connection refused | Reached the host; nothing listens on that port |
| Name resolves to public IP though a private endpoint exists | Private DNS zone missing or not linked |
| TLS error | Wrong name, expired, unknown CA, proxy inspection |
| 403 from the service | Network is fine; identity or service firewall |
| New VM cannot reach the internet | No explicit outbound path |
| Cannot connect office and cloud | Overlapping CIDR |

| Mistake | Fix |
|---|---|
| SSH/RDP open to `0.0.0.0/0` | Bastion or just-in-time access |
| One flat subnet | Tiers with NSGs |
| VNet too small | Leave room; some services need their own subnet |
| Hard-coded IPs | DNS names |

**Trade-offs:** private networking improves security but makes development and debugging harder, and adds cost per endpoint. A central firewall gives control and logs but can become a bottleneck and a bill.

## 8. Interview questions

### Basic
**Q. Public vs private IP?** Reachable from the internet vs only inside private networks (`10/8`, `172.16/12`, `192.168/16`).

**Q. TCP vs UDP?** TCP is connection-based, ordered and reliable. UDP is lighter with no delivery guarantee.

**Q. What is DNS?** It translates names to addresses, with caching controlled by TTL.

### Medium
**Q. Stateful vs stateless firewall rules?** Stateful remembers the connection, so replies are allowed automatically (NSG, AWS security group). Stateless needs both directions (AWS network ACL).

**Q. Private endpoint vs service endpoint (Azure)?** A private endpoint gives the service a private IP in your VNet and works with public access disabled. A service endpoint keeps the public endpoint but restricts it to your subnets over the Azure backbone.

**Q. How many usable addresses in an Azure /27?** 32 − 5 reserved = 27.

### Scenario
**Q. "Your app cannot reach our on-premises API."** Resolve the name from the app's network, test the TCP port, check routes over VPN/ExpressRoute, NSG and on-prem firewall, proxy needs, TLS trust, then HTTP auth. Report which layer fails, with evidence, to their network team.

**Q. Security says no public endpoints at all.** Private endpoints for model, storage, database, registry and Key Vault; private DNS zones; internal ingress; users arrive over VPN or ExpressRoute; build agents inside the network; and outbound through a firewall with an allow list. Budget time for this.

**Q. A VM is slow.** Check CPU, memory, disk IOPS limits, network, and burst credits for burstable sizes, before resizing.

## 9. Hands-on task

1. Change `subnets.py` to plan a VNet for dev and prod that can be peered (no overlap).
2. Add an NSG rule allowing only the app subnet to reach port 5432 on data, and test with `decide`.
3. Run `netcheck.sh` against two hosts you may test and explain every line.
4. Optional (costs money, **UNTESTED**): create the VM above, connect with Bastion or a temporary just-in-time rule, then delete the resource group.

## Revision sheet

- `/16` = 65,536; `/24` = 256; Azure and AWS reserve 5 per subnet.
- DNS → route → port → TLS → HTTP.
- Timeout = dropped. Refused = nothing listening.
- NSG: priority number, first match. Security groups: allow only.
- Private endpoint + private DNS zone go together.
- New Azure VNets: add explicit outbound.
- No public management ports.

## Key terms

| Term | Meaning |
|---|---|
| NIC | Virtual network card |
| Ingress / egress | Incoming / outgoing traffic |
| Hub and spoke | Shared services in one VNet, apps in others |
| TTL | How long a DNS answer is cached |
| WAF | Web application firewall for HTTP attacks |
| East-west / north-south | Inside the network / in and out of it |
