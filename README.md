# SubNetWorld 0.1.0

How long does a queue take to empty once a service returns? World-001 uses three recorded observations from SubNetFabric as the initial, absent and replacement states for a deterministic FIFO model. World-002 repeats it from empty state. World-003 changes only the service budget.

The two successful exchanges and intervening timeout were recorded on Ubuntu. The 20-tick outage, a job arriving each active tick, and service budgets of two and three jobs per available tick are modelling assumptions. One history supports three computations. No live capacity or independent replication is implied. The model never starts a VM, contacts a service or changes the recording.

## Reproduce offline

Use Python 3.12 on Linux. Verify the distribution against the release SHA-256, extract to a fresh directory, and run from there. Supply the private SubNetFabric-Return.tar.gz separately. Its required digest is in baseline.json. The reference paths in WORLD.md describe the original build workspace. Substitute your own paths.

```bash
set -eu
umask 077
sha256sum --strict -c SHA256SUMS
python3 offline.py python3 -IB world.py batch SubNetFabric-0.1.0-rc2.zip "$HISTORY" results
(cd results && sha256sum --strict -c SHA256SUMS)
```

The offline wrapper uses libseccomp.so.2 to deny socket and connect calls to the process tree. For a single run use the run subcommand with the same two inputs followed by baseline.json or branch.json and a fresh output path. The runner refuses an existing location. A failed batch may leave partial evidence. Preserve it and use another directory. A complete batch has a receipt and a digest manifest. An independent verifier is supplied with the private acceptance dossier.

Each World starts in a separate Python process. The pinned Fabric reviewer must reconstruct the recorded run before the model starts. Each tick references a verified phase record. Admission precedes service. Job IDs equal arrival ticks, and queue depth is measured after service. Tick 100 closes the model with no remaining jobs. Only the evidence survives process exit.

## Recovery

From the private tagged source tree use Python 3.12 and Git. The dependency is stored under recovery in the source snapshot and at the top level in the release ZIP.

```bash
python3 -IB build.py recovery/SubNetFabric-0.1.0-rc2.zip ../SubNetWorld-0.1.0.zip
```

Compare the result with the private release digest. See WORLD.md for the frozen controls and expected measurements. Raw host evidence stays outside Git.
