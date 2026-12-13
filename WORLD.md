# SubNetWorld v0.1.0 qualification matrix

Anchor Engineering · Ubuntu Codex Formal

## Fixed inputs

- Source anchor: private SubNetFabric tag `subnetfabric-v0.1.0`, commit `0619381ecffee337d68e48ebeea6b87dc2aa398d`.
- Fabric ZIP: `/mnt/data/SubNetFabric-0.1.0-rc2.zip`, SHA-256 `e1adfdeb85af2755fb67d7d29d6551c29f5c35e056dee1cc6ce2b47fce08f9ce`.
- Fabric return: `/tmp/fb/SubNetFabric-Return.tar.gz`, SHA-256 `8d906aac760f73f2a5230b098e50038c8ffe7efaf002cdeeede9169e847021cb`.
- All three Worlds use this one immutable, independently reviewed Fabric history. Use its successful generation-1 exchange and initial inventory, observed provider removal and absent-link negative during the gap, and successful generation-2 exchange and replacement inventory as phase gates. Bind these observations to the same job and surviving client, with distinct original and replacement providers. Record evidence member digests and source record identifiers. Missing or inconsistent evidence blocks execution.

## Frozen model

Run World-001, World-002 and World-003 sequentially from separate empty state. World-002 repeats the World-001 definition. World-003 varies only the available-tick service budget from 2 to 3. World IDs are run labels outside the model definition and repeat comparison.

Tick 0 initializes an empty FIFO and admits and serves zero jobs. Process each tick from 1 through 99 once in increasing order. Apply the verified phase gate before admission. The initial phase is available on ticks 1–19, the outage is unavailable on ticks 20–39, and replacement restores availability starting at tick 40. Admit one job per tick, numbered by its arrival tick, dropping the arriving job if 100 jobs are already queued. Then serve up to the available-tick budget from the head, or serve zero during the outage. Tick 100 finalizes only. Use integer state and deterministic output without clocks, randomness or network work in the model.

## Pass gates

| Gate | Required result | Evidence |
| --- | --- | --- |
| W0 · Recover Fabric baseline | Verify the source anchor and both input digests. Verify the ZIP manifest, then run the pinned Fabric executable's full offline review against the return and its independently supplied digest. Require a qualified Fabric PASS and the ordered, cross-checked observations above. | Anchor, digest and review receipt, phase references and extracted values |
| W1 · Validate definition | Parse a strict, versioned declarative definition. Reject duplicate, missing and unknown fields, wrong types, out-of-bounds values, inconsistent timing and missing or mismatched input evidence. Fix every model variable except the explicitly declared service-budget branch. | Canonical definition, definition digest, rejection controls |
| W2 · Initialize | A fresh invocation starts at tick 0 with an empty queue, zero counters and the initial observation bound. Each invocation uses its own state and output location. | Tick-0 records for all three Worlds |
| W3 · Evolve in order | Emit a deterministic record for every tick, including phase, arrivals, admission, drops, service and queue state or depth. Verify FIFO, capacity, no service during the outage and conservation at every tick. | Complete ordered traces and invariant checks |
| W4 · Recover | Gate outage and restoration on the corresponding Fabric observations. At tick 39 backlog is 20. Replacement service begins at tick 40. For World-001 the first empty post-service tick after restoration is 59. | Bound phase transitions, tick checks and final metrics |
| W5 · Repeat exactly | Complete a fresh World-002 after World-001. Canonical definition, phase evidence, tick trace and metrics are byte-identical to World-001. Verify equality by comparison and record hashes. | Two run receipts, content comparison and digests |
| W6 · Branch one variable | Complete a fresh World-003 after World-002. Show the definition diff is limited to service budget 2 → 3. Phase evidence and arrivals match. Verify the branch metrics below. | Definition diff, trace and metrics comparison |
| W7 · Collapse and reconstruct | Finalize all Worlds at tick 100 with empty queues, reconciled counters and no carried state. A separate offline implementation independently verifies input, rebuilds phase references, definitions, tick traces and metrics from immutable inputs, and compares the results to the recorded outputs. Reject altered evidence or an altered trace even if its outer output digest has been refreshed. | Finalization and reconciliation records, offline report and negative controls |
| W8 · Recover and tag privately | After local execution and independent verification pass, publish versioned source and recovery material in the separate private `sarobinson2011/SubNetWorld` repository. Read back privacy, tag/commit, and artifacts from a fresh checkout and reproduce offline results. Preserve Fabric inputs and its repo. | Verified private commit/tag, recovery digests and readback/reconstruction receipt |

## Expected logical measurements

| Metric | World-001 and World-002 | World-003 |
| --- | ---: | ---: |
| Arrivals / admitted / served / dropped | 99 / 99 / 99 / 0 | 99 / 99 / 99 / 0 |
| Outage length, ticks | 20 | 20 |
| Peak queue after admission, before service | 21 | 21 |
| Peak queue after service | 20 | 20 |
| Queue after service at tick 40 | 19 | 18 |
| First empty post-service tick from restoration | 59 | 49 |
| Available ticks through first empty tick, including tick 40 | 20 | 10 |
| Sum of post-service queue depths, job-ticks | 400 | 300 |
| Maximum service tick minus arrival tick | 20 | 20 |
| Queue at tick 100 | 0 | 0 |

At every tick, totals satisfy arrivals = admitted + dropped and admitted = served + queued. Check the literal tick boundaries, FIFO identity order, model capacity and finalization. Negative controls cover a bad input digest, a missing or substituted phase observation, an invalid definition, and modified output independently of its outer digest.

The prior Fabric run supplies observed service availability transitions on one Ubuntu host. All World arrivals, service budgets, durations and backlog figures are simulated. The three sequential invocations reuse one history. This establishes deterministic queue behavior under the signed-off definition. It supplies no new VM experiment, cross-host result, physical attestation or live throughput or capacity measurement.
