"""Unit tests use synthetic gates. The full review exercises actual Fabric evidence."""

import hashlib
import json
import unittest
from collections import deque

import model


def encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n").encode()


def observation(phase, available):
    record = dict(phase=phase, available=available)
    return dict(record, sha256=hashlib.sha256(encode(record)).hexdigest())


def gates():
    return {name: observation(name, name != "gap")
            for name in ("initial", "gap", "replacement")}


class DefinitionTests(unittest.TestCase):
    def test_only_budget_can_vary(self):
        first = model.definition(2)
        branch = model.definition(3)
        self.assertEqual(branch, dict(first, service_budget=3))
        for record in (first, branch):
            self.assertEqual(record, model.parse(encode(record)))
        for invalid in (True, False, 2.0, "3", -1, 0, 1, 4, None):
            with self.subTest(invalid=invalid):
                self.assertRaises(ValueError, model.definition, invalid)
                self.assertRaises(ValueError, model.parse, encode(dict(first, service_budget=invalid)))

    def test_fixed_fields_and_direct_calls(self):
        first = model.definition(2)
        for field, value in first.items():
            with self.subTest(field=field):
                missing = first.copy()
                del missing[field]
                self.assertRaises(ValueError, model.parse, encode(missing))
                if field != "service_budget":
                    wrong = value + 1 if type(value) is int else "0" * 64
                    altered = dict(first, **{field: wrong})
                    self.assertRaises(ValueError, model.parse, encode(altered))
                    self.assertRaises(ValueError, model.simulate, altered, gates())
        for delta in (dict(world_id="World-001"), dict(first_arrival=True),
                      dict(gap_start=40), dict(replacement_start=5), dict(final_tick=99)):
            self.assertRaises(ValueError, model.parse, encode(dict(first, **delta)))

    def test_strict_loading(self):
        raw = encode(model.definition(2))
        duplicate = b'{"capacity":100,' + raw[1:]
        for invalid in (raw.decode(), raw + raw, duplicate, raw + b"\xff", b"[]",
                        b"null", b"", b"{}",
                        raw.replace(b'"capacity":100', b'"capacity":100.0'),
                        raw.replace(b'"capacity":100', b'"capacity":NaN')):
            with self.subTest(invalid=invalid):
                self.assertRaises(ValueError, model.parse, invalid)


class EvolutionTests(unittest.TestCase):
    def test_gate_rejection(self):
        baseline = gates()
        for phase in baseline:
            with self.subTest(phase=phase):
                missing = baseline.copy()
                del missing[phase]
                self.assertRaises(ValueError, model.simulate, model.definition(2), missing)
                record = baseline[phase]
                for wrong in (None, {}, observation("wrong", record["available"]),
                              observation(phase, int(record["available"])),
                              observation(phase, not record["available"]),
                              dict(record, sha256="0" * 64), dict(record, changed=True)):
                    altered = dict(baseline, **{phase: wrong})
                    self.assertRaises(ValueError, model.simulate, model.definition(2), altered)
        self.assertRaises(ValueError, model.simulate, model.definition(2), dict(baseline, extra={}))

    def test_capacity_drops_new_arrival(self):
        # The frozen 99-arrival trajectory never reaches capacity. Exercise the edge directly.
        queue = deque(range(1, 100))
        self.assertEqual(model._admit(queue, [100], 100), ([100], []))
        self.assertEqual(model._admit(queue, [101], 100), ([], [101]))
        self.assertEqual(list(queue), list(range(1, 101)))

    def test_each_tick_and_metrics(self):
        phases = gates()
        for budget, at_40, first_empty, area in ((2, 19, 59, 400), (3, 18, 49, 300)):
            with self.subTest(budget=budget):
                ticks, metrics = model.simulate(model.definition(budget), phases)
                self.assertEqual(len(ticks), 101)
                last_served = 0
                for t, record in enumerate(ticks):
                    phase = "initial" if t < 20 else "gap" if t < 40 else "replacement"
                    arrival = [t] if 1 <= t <= 99 else []
                    arrived = min(t, 99)
                    # Closed form: 19 immediate completions then a 20-tick interruption.
                    complete = min(arrived, 19 + budget * max(0, t - 39))
                    self.assertEqual(record, dict(
                        tick=t, phase=phase, phase_sha256=phases[phase]["sha256"],
                        arrivals=arrival, admitted=arrival, dropped=[],
                        served=list(range(last_served + 1, complete + 1)),
                        queue=list(range(complete + 1, arrived + 1)),
                        totals=dict(arrivals=arrived, admitted=arrived, dropped=0, served=complete),
                    ))
                    last_served = complete
                self.assertEqual(metrics, dict(
                    arrivals=99, admitted=99, dropped=0, served=99, outage_ticks=20,
                    peak_before_service=21, peak_after_service=20, queue_at_40=at_40,
                    first_empty_tick=first_empty, recovery_ticks=first_empty - 39,
                    queue_job_ticks=area, max_wait_ticks=20, final_queue=0,
                ))

    def test_fresh_state_and_deterministic_repeat(self):
        config, phases = model.definition(2), gates()
        first, counts = model.simulate(config, phases)
        second = model.simulate(config, phases)
        self.assertEqual(encode((first, counts)), encode(second))
        self.assertEqual((config, phases), (model.definition(2), gates()))
        first[39]["queue"].clear()
        first[39]["totals"].clear()
        counts.clear()
        self.assertEqual(len(second[0][39]["queue"]), 20)
        self.assertEqual(second, model.simulate(config, phases))


if __name__ == "__main__":
    unittest.main()
