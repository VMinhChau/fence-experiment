"""Check B10 quiescence against reopened one-channel evidence in SQLite."""

import argparse
from collections import Counter
from contextlib import closing
import gzip
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from benchmark.baselines.fidelity import EvidencedQuiescence
from benchmark.followup.b7_reader_conformance import policy_for
from benchmark.followup.phase11_preflight import archived_metrics, comparison_metrics, matrix
from benchmark.followup.phase11_source_contracts import release_artifact
from benchmark.followup.suite import simulate
from benchmark.oracle import assess
from benchmark.policies import POLICIES, Policy
from benchmark.runner import json_text
from benchmark.scenarios import A, INITIAL
from benchmark.scheduler import execute


def ledger_hash(previous, kind, key, payload):
    return sha256(json_text(["B10 channel evidence v1", previous, kind, key, payload]).encode()).hexdigest()


class ChannelJournal:
    """Durably append evidence for one worker-to-release channel."""

    def __init__(self, path):
        self.path = path
        with closing(self.connect()) as db:
            mode, = db.execute("PRAGMA journal_mode=WAL").fetchone()
            if mode != "wal":
                raise ValueError("the durable channel profile requires SQLite WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS event (
                           seq INTEGER PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL, payload TEXT NOT NULL,
                           predecessor TEXT NOT NULL, digest TEXT NOT NULL, UNIQUE(kind, name)
                       )""")

    def connect(self):
        db = sqlite3.connect(self.path)
        db.execute("PRAGMA synchronous=FULL")
        return db

    def append(self, kind, name, data):
        payload = json_text(data)
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            head = db.execute("SELECT digest FROM event ORDER BY seq DESC LIMIT 1").fetchone()
            predecessor = head[0] if head else ""
            digest = ledger_hash(predecessor, kind, name, payload)
            db.execute("INSERT INTO event (kind, name, payload, predecessor, digest) VALUES (?, ?, ?, ?, ?)",
                       (kind, name, payload, predecessor, digest))

    def read(self):
        with closing(self.connect()) as db:
            rows = db.execute("SELECT seq, kind, name, payload, predecessor, digest FROM event ORDER BY seq").fetchall()
        previous = ""
        valid = True
        for order, (seq, kind, name, payload, predecessor, digest) in enumerate(rows, 1):
            valid &= seq == order and predecessor == previous and digest == ledger_hash(previous, kind, name, payload)
            previous = digest
        return rows, valid


def root_key(root, epoch):
    return json_text((root, epoch))


class DurableQuiescence(EvidencedQuiescence):
    """Issue local ACK only when the in-process proof matches durable evidence."""

    version = "b10-durable-channel-candidate-v1"

    def __init__(self, policy, journal):
        super().__init__(policy, INITIAL)
        self.journal = journal

    def submit(self, artifact):
        super().submit(artifact)
        name = artifact.artifact_id
        self.journal.append("send", name, self.send_records[name])

    def deliver(self, artifact):
        super().deliver(artifact)
        name = artifact.artifact_id
        self.journal.append("terminal", name, self.receipts[name])

    def cut(self, root, epoch):
        super().cut(root, epoch)
        self.journal.append("cut", root_key(root, epoch), self.cut_records[root, epoch])

    def install_barrier(self, root, epoch):
        super().install_barrier(root, epoch)
        self.journal.append("barrier", root_key(root, epoch), {"sink": "release"})

    def agrees_with_journal(self, events):
        expected = {("send", name): json_text(record) for name, record in self.send_records.items()}
        expected.update({("terminal", name): json_text(record) for name, record in self.receipts.items()})
        expected.update({("cut", root_key(*key)): json_text(record) for key, record in self.cut_records.items()})
        expected.update({("barrier", root_key(root, epoch)): json_text({"sink": "release"})
                         for root, epoch in self.barriers.items()})
        return expected == {(kind, name): payload for _, kind, name, payload, _, _ in events}

    def can_ack(self, root, epoch):
        if not super().can_ack(root, epoch):
            return False
        events, valid = self.journal.read()
        return valid and self.agrees_with_journal(events)


def control(root):
    full = ChannelJournal(root / "control.sqlite")
    gate = DurableQuiescence(Policy("P1"), full)
    item = release_artifact("retired", A, handles=(A,))
    gate.observe(item)
    gate.submit(item)
    gate.cut("A", 1)
    gate.install_barrier("A", 1)
    gate.account_channel((item.artifact_id,), known=True)
    early_ack = gate.can_ack("A", 1)
    gate.deliver(item)
    gate.account_channel((), known=True)
    gate.journal = ChannelJournal(full.path)
    reopened_ack = gate.can_ack("A", 1)
    events, valid = full.read()
    withheld = {}
    for missing in ("terminal", "barrier"):
        partial = ChannelJournal(root / f"without-{missing}.sqlite")
        for _, kind, name, payload, _, _ in events:
            if kind != missing:
                partial.append(kind, name, json.loads(payload))
        gate.journal = partial
        withheld[missing] = not gate.can_ack("A", 1)
    return {"ack_before_terminal": early_ack, "ack_after_reopen": reopened_ack, "valid_chain": valid,
            "ack_withheld_when_evidence_missing": withheld,
            "pass": not early_ack and reopened_ack and valid and all(withheld.values())}


def execute_arm(case, seed, schedule, adapter):
    if schedule["runner"] == "serial":
        return execute(case["plan"], seed, adapter)
    return simulate(case["plan"], schedule["events"], adapter)


def observed_channel_order(ledger):
    for event in ledger:
        if event["kind"] in ("cut", "barrier"):
            yield event["kind"], root_key(event["root"], event["epoch"])
        elif event["kind"] == "channel_send":
            yield "send", event["artifact"]
        elif event["kind"] == "channel_receive":
            yield "terminal", event["artifact"]


def evaluate(case, seed, schedule, policy_id, path):
    plan = case["plan"]
    policy = policy_for(plan, policy_id)
    legacy = EvidencedQuiescence(policy, INITIAL)
    adapter = DurableQuiescence(policy, ChannelJournal(path))
    old = execute_arm(case, seed, schedule, legacy)
    new = execute_arm(case, seed, schedule, adapter)
    evidence = adapter.trace_evidence(plan.root, 1)
    same = (old.ledger == new.ledger and old.runtime == new.runtime and evidence == legacy.trace_evidence(plan.root, 1))
    events, valid = adapter.journal.read()
    persisted = (valid and adapter.agrees_with_journal(events)
                 and [(kind, name) for _, kind, name, _, _, _ in events] == list(observed_channel_order(new.ledger)))
    verdict = assess(case["gold"], policy_id, new.ledger, require_terminal_channel=True)
    row = {"scenario_id": plan.scenario, "seed": seed, "policy": policy_id, "mechanism": adapter.mechanism_id,
           "version": adapter.version, "fidelity": adapter.fidelity, "ack_contract": adapter.ack_kind,
           "ack": verdict.ack_status, "post_ack_violation": verdict.violation, "retained": len(verdict.retained),
           "regenerated": len(verdict.regenerated), "effects": len(verdict.effects), "replay_source_reads": new.replay_reads,
           "functional_errors": sum(not e["functional"] for e in verdict.effects), "same_ledger_and_decisions": same,
           "persisted_matches_ledger": persisted, "durable_records": len(events),
           "initial_ack_withheld": any(row["kind"] == "ack_withheld" for row in new.runtime)}
    trace = {"run": row, "ledger": new.ledger, "decisions": new.runtime, "channel": evidence,
             "persisted_events": events, "oracle": verdict}
    if not same:
        trace.update(legacy_ledger=old.ledger, legacy_decisions=old.runtime,
                     legacy_channel=legacy.trace_evidence(plan.root, 1))
    return row, trace


def run(output, results):
    registered = matrix()
    archive = archived_metrics(results, EvidencedQuiescence.mechanism_id)
    output.mkdir(parents=True, exist_ok=False)
    manifest = {"scope": "synthetic-release-ledger-main", "mode": "G2-B10-calibration", "policies": POLICIES,
                "legacy_version": EvidencedQuiescence.version, "candidate_version": DurableQuiescence.version,
                "candidate_fidelity": DurableQuiescence.fidelity, "main_cases": registered["main_cases"],
                "source_sha256": registered["source_sha256"], "channel": EvidencedQuiescence.channel,
                "storage": "SQLite WAL, one hash-linked evidence journal per run"}
    (output / "registration.json").write_text(json_text(manifest, pretty=True) + "\n", encoding="utf-8")
    failures = []
    compared = set()
    totals = Counter()
    with TemporaryDirectory() as directory, (output / "runs.jsonl").open("x", encoding="utf-8") as rows, \
            (output / "traces.jsonl.gz").open("xb") as raw, \
            gzip.GzipFile(fileobj=raw, filename="", mode="wb", mtime=0) as traces:
        root = Path(directory)
        checked = control(root)
        for case in registered["main_cases"]:
            name = case["plan"].scenario
            for (seed, schedule), policy in product(case["schedules"].items(), POLICIES):
                key = (name, seed, policy)
                row, trace = evaluate(case, seed, schedule, policy, root / f"{name}-{seed}-{policy}.sqlite")
                row["archive_match"] = None
                if key in archive:
                    compared.add(key)
                    row["archive_match"] = comparison_metrics(row) == archive[key]
                if (not row["same_ledger_and_decisions"] or not row["persisted_matches_ledger"]
                        or row["archive_match"] is False or row["ack"] != "VALID" or row["functional_errors"]):
                    failures.append(key)
                totals.update(pairs=1, equal_pairs=row["same_ledger_and_decisions"],
                              persisted_matches=row["persisted_matches_ledger"], archived_matches=row["archive_match"] is True,
                              effects=row["effects"], durable_records=row["durable_records"],
                              initial_ack_withheld=row["initial_ack_withheld"],
                              post_ack_violation_runs=row["post_ack_violation"] is True)
                rows.write(json_text(row) + "\n")
                traces.write((json_text(trace) + "\n").encode())
    if compared != archive.keys():
        raise ValueError("Unmatched B10 archive keys")
    passed = not failures and checked["pass"]
    summary = {"totals": totals, "failed_checks": failures, "controls": checked, "model_calls": 0,
               "decision": "CALIBRATED_MAIN_PROFILE" if passed else "HOLD"}
    (output / "summary.json").write_text(json_text(summary, pretty=True) + "\n", encoding="utf-8")
    print(f"B10 main calibration: {totals['equal_pairs']}/{totals['pairs']} equal pairs, "
          f"{totals['archived_matches']}/{len(archive)} archived matches, {len(failures)} failed run checks")
    return int(not passed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--results", type=Path, default=Path("results"))
    args = parser.parse_args()
    return run(args.output, args.results)


if __name__ == "__main__":
    raise SystemExit(main())
