"""Exercise the standalone verifier on disposable copies with fresh checksums."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def encode(record):
    return (json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n").encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def refresh(folder):
    receipt = folder / "receipt.json"
    meta = json.loads(receipt.read_bytes())
    hashes = {n: sha((folder / n).read_bytes()) for n in meta["files"]}
    meta["files"] = hashes
    receipt.write_bytes(encode(meta))
    hashes["receipt.json"] = sha(receipt.read_bytes())
    (folder / "SHA256SUMS").write_text(
        "".join(f"{hashes[n]}  {n}\n" for n in sorted(hashes)), encoding="ascii")


def check(label, kit, history, batch, expected=None):
    verifier = Path(__file__).resolve().with_name("independent.py")
    process = subprocess.run([sys.executable, "-IB", verifier, kit, history, batch],
                             capture_output=True, text=True, timeout=210)
    if expected is None:
        if process.returncode or json.loads(process.stdout)["result"] != "PASS":
            raise RuntimeError("reference failed " + process.stderr)
        print(label, "accepted")
    elif process.returncode == 1 and process.stderr.strip() == "FAIL " + expected:
        print(label, "rejected", expected)
    else:
        raise RuntimeError(label + " did not fail as required " + process.stderr)


def controls(kit, history, batch):
    check("reference", kit, history, batch)
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        bad = root / "altered"
        bad.write_bytes(kit.read_bytes() + b"!")
        check("modified ZIP", bad, history, batch, "Fabric ZIP digest")
        bad.write_bytes(history.read_bytes() + b"!")
        check("modified return", kit, bad, batch, "Fabric return digest")
        for case, file in (("FIFO permutation", "ticks.jsonl"),
                           ("substituted phase", "phases.json"),
                           ("missing phase", "phases.json"),
                           ("wrong budget", "definition.json"),
                           ("duplicate field", "definition.json"),
                           ("boolean count", "definition.json"),
                           ("modified metric", "metrics.json")):
            copy = shutil.copytree(batch, root / case)
            # Change all three Worlds, preserving repeat agreement.
            for world in sorted(copy.glob("World-*")):
                path = world / file
                if case == "FIFO permutation":
                    rows = [json.loads(b) for b in path.read_bytes().splitlines()]
                    rows[40]["served"].reverse()
                    path.write_bytes(b"".join(map(encode, rows)))
                    continue
                if case == "duplicate field":
                    path.write_bytes(b'{"capacity":100,' + path.read_bytes()[1:])
                    continue
                value = json.loads(path.read_bytes())
                if case == "wrong budget":
                    value["service_budget"] = 4
                elif case == "boolean count":
                    value["arrivals_per_tick"] = True
                elif case == "missing phase":
                    del value["gap"]
                elif case == "substituted phase":
                    original = value["initial"]
                    repl = value["replacement"]
                    for key in ("provider", "transaction", "inventory", "events", "link", "members"):
                        repl[key] = original[key]
                    del repl["sha256"]
                    repl["sha256"] = sha(encode(repl))
                    trace = world / "ticks.jsonl"
                    rows = [json.loads(b) for b in trace.read_bytes().splitlines()]
                    for record in rows[40:]:
                        record["phase_sha256"] = repl["sha256"]
                    trace.write_bytes(b"".join(map(encode, rows)))
                elif case == "modified metric":
                    value["queue_job_ticks"] += 1
                path.write_bytes(encode(value))
            refresh(copy)
            check(case, kit, history, copy, "reconstruction mismatch World-001/" + file)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("usage: independent_controls.py FABRIC_ZIP RETURN WORLD_OUTPUT_DIRECTORY")
    controls(*map(Path, sys.argv[1:]))
