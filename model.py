"""Deterministic, single-invocation FIFO model for the frozen WORLD.md matrix.

The caller verifies Fabric evidence and supplies its three observation records.
This module validates their digest references. It performs no I/O.
"""

import hashlib
import json
from collections import deque


def definition(budget):
    """Construct a fresh definition. Only service_budget may vary."""
    if type(budget) is not int or budget not in (2, 3):
        raise ValueError("service_budget must be integer 2 or 3")
    return {
        "schema": "subnetworld/0.1.0",
        "fabric_zip_sha256": "e1adfdeb85af2755fb67d7d29d6551c29f5c35e056dee1cc6ce2b47fce08f9ce",
        "fabric_return_sha256": "8d906aac760f73f2a5230b098e50038c8ffe7efaf002cdeeede9169e847021cb",
        "first_arrival": 1,
        "last_arrival": 99,
        "arrivals_per_tick": 1,
        "gap_start": 20,
        "replacement_start": 40,
        "final_tick": 100,
        "capacity": 100,
        "discipline": "fifo",
        "drop_policy": "drop_arriving",
        "service_budget": budget,
    }


def _validate(candidate):
    if type(candidate) is not dict:
        raise ValueError("definition must be an object")
    expected = definition(candidate.get("service_budget"))
    if candidate.keys() != expected.keys():
        raise ValueError("definition has missing or unknown fields")
    for key, value in expected.items():
        # In Python True == 1 and 1.0 == 1. Both are invalid here.
        if type(candidate[key]) is not type(value) or candidate[key] != value:
            raise ValueError(f"invalid definition field {key}")
    return expected


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate field {key!r}")
        result[key] = value
    return result


def _reject_number(value):
    raise ValueError("definition accepts only integer numbers")


def parse(raw):
    """Read one UTF-8 JSON definition, rejecting extensions and duplicate keys."""
    if type(raw) is not bytes:
        raise ValueError("definition input must be bytes")
    try:
        record = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique_object,
            parse_float=_reject_number,
            parse_constant=_reject_number,
        )
    except RecursionError as error:
        raise ValueError("excessive nesting in definition") from error
    return _validate(record)


def _gates(phases):
    expected = {"initial": True, "gap": False, "replacement": True}
    if type(phases) is not dict or phases.keys() != expected.keys():
        raise ValueError("expected exactly initial, gap and replacement observations")
    gates = {}
    for name, record in phases.items():
        if type(record) is not dict or record.get("phase") != name:
            raise ValueError(f"misplaced phase observation for {name}")
        available = record.get("available")
        if available is not expected[name]:
            raise ValueError(f"invalid availability for {name}")
        item = record.copy()
        digest = item.pop("sha256", None)
        raw = json.dumps(item, sort_keys=True, separators=(",", ":"), allow_nan=False)
        if digest != hashlib.sha256((raw + "\n").encode()).hexdigest():
            raise ValueError(f"invalid phase digest for {name}")
        gates[name] = available, digest
    return gates


def _admit(queue, arrivals, capacity):
    admitted, dropped = [], []
    for job in arrivals:
        if len(queue) >= capacity:
            dropped.append(job)
        else:
            queue.append(job)
            admitted.append(job)
    return admitted, dropped


def simulate(definition, phases):
    """Apply phase, admission, and service in that order. Return ticks and metrics."""
    config = _validate(definition)
    gates = _gates(phases)
    gap, restore = config["gap_start"], config["replacement_start"]
    queue = deque()
    ticks = []
    totals = dict(arrivals=0, admitted=0, dropped=0, served=0)
    admission_order, service_order = [], []
    outage_ticks = peak_before = peak_after = queue_sum = max_wait = 0
    first_empty = None

    for t in range(config["final_tick"] + 1):
        phase = "initial" if t < gap else "gap" if t < restore else "replacement"
        available, phase_ref = gates[phase]
        active = config["first_arrival"] <= t <= config["last_arrival"]
        budget = config["service_budget"] if active and available else 0
        if not available:
            outage_ticks += 1

        arrivals = [t] if active else []
        admitted, dropped = _admit(queue, arrivals, config["capacity"])
        before = len(queue)
        served = [queue.popleft() for _ in range(min(before, budget))]
        snapshot = list(queue)
        depth = len(snapshot)
        events = dict(arrivals=arrivals, admitted=admitted, dropped=dropped, served=served)
        for key, jobs in events.items():
            totals[key] += len(jobs)
        admission_order.extend(admitted)
        service_order.extend(served)
        if (before > config["capacity"]
                or (phase == "gap" and served)
                or service_order + snapshot != admission_order
                or totals["arrivals"] != totals["admitted"] + totals["dropped"]
                or totals["admitted"] != totals["served"] + depth):
            raise ValueError(f"queue invariant failed at tick {t}")

        peak_before = max(peak_before, before)
        peak_after = max(peak_after, depth)
        queue_sum += depth
        for job in served:
            max_wait = max(max_wait, t - job)
        if t >= restore and first_empty is None and depth == 0:
            first_empty = t
        ticks.append(dict(tick=t, phase=phase, phase_sha256=phase_ref,
                          **events, queue=snapshot, totals=totals.copy()))

    if queue or first_empty is None or totals["served"] != totals["admitted"]:
        raise ValueError("unreconciled final state")
    metrics = dict(
        **totals,
        outage_ticks=outage_ticks,
        peak_before_service=peak_before,
        peak_after_service=peak_after,
        queue_at_40=len(ticks[restore]["queue"]),
        first_empty_tick=first_empty,
        recovery_ticks=first_empty - restore + 1,
        queue_job_ticks=queue_sum,
        max_wait_ticks=max_wait,
        final_queue=len(queue),
    )
    return ticks, metrics
