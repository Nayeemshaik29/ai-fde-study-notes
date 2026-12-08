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
