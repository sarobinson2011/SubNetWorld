"""Offline verifier for the frozen SubNetWorld 0.1.0 qualification.

Usage: python3 -IB independent.py FABRIC_ZIP RETURN WORLD_OUTPUT_DIRECTORY

No World code is imported. The only executable read from either supplied
archive is the digest-pinned Fabric reviewer from the ZIP. The online tag
check is a separate receipt. This script uses the immutable release pins.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import zipfile

KIT = "e1adfdeb85af2755fb67d7d29d6551c29f5c35e056dee1cc6ce2b47fce08f9ce"
HISTORY = "8d906aac760f73f2a5230b098e50038c8ffe7efaf002cdeeede9169e847021cb"
REVIEWER = "ee729629d33c7849baca18800fed4ca9b561c4b99f39f9367aa80f566fa1ab69"
BUILD = "3e2130ad669d3244c68c1bb26ec92411543169cd"
ORDER = ["World-001", "World-002", "World-003"]


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def line(value):
    return (json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False)
            + "\n").encode("ascii")


def require(result, problem):
    if not result:
        raise ValueError(problem)


def manifest(hashes):
    return "".join(f"{hashes[name]}  {name}\n" for name in sorted(hashes)).encode()


def review(package, history):
    require(digest(package) == KIT, "Fabric ZIP digest")
    require(digest(history) == HISTORY, "Fabric return digest")
    with zipfile.ZipFile(io.BytesIO(package)) as z:
        names = z.namelist()
        require(len(names) == len(set(names)), "duplicate ZIP entry")
        data = {name: z.read(name) for name in names}
    checksum = data.pop("SHA256SUMS")
    require(checksum == manifest({n: digest(b) for n, b in data.items()}), "Fabric manifest")
    app = data["SubNetFabric.pyz"]
    require(digest(app) == REVIEWER and json.loads(data["pins.json"])["source"] == BUILD,
            "Fabric build identity")
    with TemporaryDirectory() as work:
        root = Path(work).resolve()
        exe, evidence = root / "SubNetFabric.pyz", root / "SubNetFabric-Return.tar.gz"
        exe.write_bytes(app)
        evidence.write_bytes(history)
        result = subprocess.run([sys.executable, "-IB", exe, "review", evidence, HISTORY],
                                cwd=root, capture_output=True, timeout=180, check=True)
    return json.loads(result.stdout)


def unique(rows, **fields):
    found = [r for r in rows if all(r.get(k) == v for k, v in fields.items())]
    require(len(found) == 1, f"missing or ambiguous observation {fields}")
    return found[0]


def observations(history, report):
    # Derive line numbers by matching source records, not by trusting phase
    # references, World records or a table of expected Fabric line numbers.
    with tarfile.open(fileobj=io.BytesIO(history), mode="r:gz") as t:
        raw = {m.name: t.extractfile(m).read() for m in t if m.name in
               ("status.json", "host.json", "events.jsonl", "fabric/link.jsonl")
               or m.name.startswith("inventories/")}
    host = json.loads(raw["host.json"])
    status = json.loads(raw["status.json"])
    require((status["state"], status["result"]) == ("FINISHED", "PASS") and
            host["restored"] is True and not host["errors"] and not host["residuals"],
            "Fabric qualification and teardown")
    verified, graduation = report["fabric"], report["graduation"]
    job, boots = host["job_id"], host["boots"]
    require(verified["job_id"] == verified["fabric_id"] == graduation["job_id"] == job,
            "different Fabric job")
    require(set(boots) == {"01", "02", "03"} and len(set(boots.values())) == 3,
            "distinct boots")
    client = boots["02"]
    require(verified["survivor"]["boot_id"] == client, "surviving client")
    for slot, boot in boots.items():
        scored = graduation["slots"][slot]
        require(scored["boot_id"] == verified["slots"][slot]["boot_id"] == boot and
                scored["score"] == scored["cases"] == 12, "graduate " + slot)
    events, links = [[json.loads(b) for b in raw[f].splitlines()]
                     for f in ("events.jsonl", "fabric/link.jsonl")]
    require(digest(raw["fabric/link.jsonl"]) == verified["link_sha256"], "link member")
    for stream in (events, links):
        require(all(r["seq"] == i and r["job_id"] == job for i, r in enumerate(stream, 1)),
                "source ordering and job")
    remove = unique(events, event="host.removed", slot="01")
    launch = unique(events, event="host.launch", slot="03")
    require(remove["proof"]["state"] == "absent" and launch["proof"] == boots["03"],
            "provider turnover")
    references = {}
    chronology = []
    for phase, generation, provider_slot, inv in (
        ("initial", 1, "01", "initial"),
        ("gap", 1, None, "after-removal"),
        ("replacement", 2, "03", "replacement"),
    ):
        up = provider_slot is not None
        path = f"inventories/{inv}.json"
        snap = unique(events, event="host.inventory", path=path, phase=inv)
        live = sorted(["02", provider_slot]) if up else ["02"]
        inventory = json.loads(raw[path])
        require(snap["resident"] == live and
                snap["inventory_sha256"] == digest(line(inventory)[:-1]), "inventory " + inv)
        require(sorted((v["name"], v["state"]) for v in inventory["instances"]) ==
                sorted(("snn-" + verified["slots"][s]["run_id"], "Running") for s in live),
                "inventory residents " + inv)
        if not up:
            chronology.append(remove["monotonic_ns"])
        chronology.append(snap["monotonic_ns"])
        state = "enabled" if up else "absent"
        window = [r for r in links if r["state"] == state and r["generation"] == generation]
        issue = unique(window, op="issue", slot="02")
        witness = unique(window, op="record" if up else "absent")
        outcome = unique(window, op="receive" if up else "timeout", slot="02")
        tx = issue["tx"]
        request, source, receipt = [json.loads(r["stdout"]) for r in (issue, witness, outcome)]
        require(tx and tx == request["tx"] == outcome["tx"] == receipt["tx"] and
                request["actor"] == receipt["actor"], "client transaction " + phase)
        provider = boots[provider_slot or "01"]
        headers = request["request"].split("\r\n")
        require(all(field in headers for field in (
            f"X-Fabric: {job}", f"X-Source: {client}", f"X-Target: {provider}",
            f"X-Generation: {generation}", f"X-Transaction: {tx}")), "request identity")
        if up:
            require(witness["slot"] == provider_slot and witness["tx"] == tx == source["tx"]
                    and source["request"] == request["request"]
                    and source["response"] == receipt["response"], "two-sided exchange")
            response, body = receipt["response"].split("\r\n\r\n")
            require(response.startswith("HTTP/1.1 200 OK\r\n") and json.loads(body) ==
                    dict(provider=provider, generation=generation, transaction=tx,
                         item="blue-pebble"), "provider response")
            ordered = [issue, witness, outcome]
            event_refs = [snap["seq"]]
        else:
            require(source["provider_present"] is False and source["bound"] is False and
                    source["provider"]["boot_id"] == boots["01"] and
                    source["client"]["boot_id"] == client and receipt["outcome"] == "timeout",
                    "absence and failed exchange")
            ordered = [witness, issue, outcome]
            event_refs = [remove["seq"], snap["seq"], launch["seq"]]
        for record in ordered:
            require(record["rc"] == 0, "failed link observation")
            chronology.extend([record["started_ns"], record["ended_ns"]])
        if not up:
            chronology.append(launch["monotonic_ns"])
        window_review = unique(verified["timeline"], phase=phase, generation=generation)
        require(tx == window_review["transactions"]["request" if up else "gap"],
                "pinned review disagrees " + phase)
        ref = dict(phase=phase, job=job, client=client, provider=provider if up else None,
                   available=up, transaction=tx, inventory=path, events=event_refs,
                   link=[witness["seq"], outcome["seq"]],
                   members={k: digest(raw[k]) for k in
                            ("events.jsonl", "host.json", "fabric/link.jsonl", path)})
        ref["sha256"] = digest(line(ref))
        references[phase] = ref
    require(chronology == sorted(set(chronology)), "observation time order")
    require([w["phase"] for w in verified["timeline"]] == list(references) and
            len({p["transaction"] for p in references.values()}) == 3, "phase sequence")
    return references


def predict(cap, phases):
    definition = dict(schema="subnetworld/0.1.0", fabric_zip_sha256=KIT,
                      fabric_return_sha256=HISTORY, first_arrival=1, last_arrival=99,
                      arrivals_per_tick=1, gap_start=20, replacement_start=40,
                      final_tick=100, capacity=100, discipline="fifo",
                      drop_policy="drop_arriving", service_budget=cap)

    # A rank argument avoids simulating a queue. Only 99 jobs can ever enter,
    # so capacity 100 cannot bind. Jobs 1..19 depart immediately. From tick
    # 40 onward there are cap * (tick-39) further service opportunities.
    def completed(tick):
        t = max(0, min(99, tick))
        return min(t, 19 + cap * max(0, t - 39))

    rows = []
    for t in range(101):
        n = min(t, 99)
        first, last = completed(t - 1) + 1, completed(t)
        phase = "initial" if t < 20 else "gap" if t < 40 else "replacement"
        arrivals = [t] if 1 <= t <= 99 else []
        served = list(range(first, last + 1))
        queue = list(range(last + 1, n + 1))
        budget = cap if phases[phase]["available"] and arrivals else 0
        require(len(served) == min(budget, n - first + 1) and
                len(queue) + last == n and n - first + 1 <= 100, f"balance at {t}")
        rows.append(dict(tick=t, phase=phase, phase_sha256=phases[phase]["sha256"],
                         arrivals=arrivals, admitted=arrivals, served=served,
                         queue=queue, dropped=[],
                         totals=dict(arrivals=n, admitted=n, served=last, dropped=0)))
    depths = [len(r["queue"]) for r in rows]
    waits = [r["tick"] - job for r in rows for job in r["served"]]
    first_empty = depths.index(0, 40)
    metrics = dict(**rows[-1]["totals"], outage_ticks=sum(r["phase"] == "gap" for r in rows),
                   peak_before_service=max(len(r["queue"]) + len(r["served"]) for r in rows),
                   peak_after_service=max(depths), queue_at_40=depths[40],
                   first_empty_tick=first_empty, recovery_ticks=first_empty - 39,
                   queue_job_ticks=sum(depths), max_wait_ticks=max(waits), final_queue=depths[-1])
    require(depths[39] == 20 and (first_empty, sum(depths), depths[40]) ==
            {2: (59, 400, 19), 3: (49, 300, 18)}[cap] and sum(waits) == sum(depths)
            and max(waits) == 20 and depths[-1] == 0, "recovery measurements")
    return {"definition.json": line(definition), "phases.json": line(phases),
            "ticks.jsonl": b"".join(map(line, rows)), "metrics.json": line(metrics)}


def layout(folder, names):
    require(not folder.is_symlink() and folder.is_dir() and
            {p.name for p in folder.iterdir()} == set(names), f"directory contents {folder}")


def compare(folder, name, expected):
    path = folder / name
    require(path.is_file() and not path.is_symlink(), f"file type {name}")
    # Byte equality to reconstructed canonical records also rejects duplicate
    # keys, unknown fields, wrong types, alternate spellings and extra lines.
    require(path.read_bytes() == expected, f"reconstruction mismatch {name}")


def verify(package, archive, folder):
    history = archive.read_bytes()
    report = review(package.read_bytes(), history)
    phases = observations(history, report)
    layout(folder, ORDER + ["SHA256SUMS", "receipt.json"])
    hashes = {}
    for name, cap in zip(ORDER, (2, 2, 3)):
        expected = predict(cap, phases)
        layout(folder / name, expected)
        for leaf, blob in expected.items():
            relative = name + "/" + leaf
            compare(folder, relative, blob)
            hashes[relative] = digest(blob)
    receipt = line(dict(schema="world-batch/1", execution=ORDER, repeat_equal=True,
                        branch_delta={"service_budget": [2, 3]}, files=hashes))
    compare(folder, "receipt.json", receipt)
    hashes["receipt.json"] = digest(receipt)
    sums = manifest(hashes)
    compare(folder, "SHA256SUMS", sums)
    return {"result": "PASS", "ticks_verified": 303, "worlds": ORDER,
            "fabric_job": report["fabric"]["job_id"], "manifest_sha256": digest(sums),
            "files": hashes, "phase_sha256": {k: v["sha256"] for k, v in phases.items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("FABRIC_ZIP", "RETURN", "WORLD_OUTPUT_DIRECTORY"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        sys.stdout.buffer.write(line(verify(args.FABRIC_ZIP, args.RETURN,
                                            args.WORLD_OUTPUT_DIRECTORY)))
    except (ValueError, IndexError, KeyError, TypeError, OSError, tarfile.TarError,
            zipfile.BadZipFile, subprocess.SubprocessError) as error:
        sys.exit(f"FAIL {error}")
