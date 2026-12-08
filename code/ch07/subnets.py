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
