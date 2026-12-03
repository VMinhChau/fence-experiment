"""Evaluate durable effects from the journal and the source observer's reads."""

import json


def assess(journal: list[dict], effects: list[dict], reads: dict, operations: dict, stages: dict) -> dict:
    cuts: set[str] = set()
    acknowledged: set[str] = set()
    expected_effects = []
    published: set[str] = set()
    decisions = []
    for row in journal:
        event, subject = row["kind"], row["subject"]
        if event == "CUT":
            cuts.add(subject)
            continue
        if event == "ACK":
            assert subject in cuts and subject not in acknowledged
            acknowledged.add(subject)
            continue
        assert event == "ATTEMPT" and cuts == acknowledged
        actual = reads[subject]
        roots = {record["root"] for record in actual}
        operation = operations[subject]
        if operation == "PUBLISH_READY":
            valid = len(roots) >= 2 and all(record["score"] >= 80 for record in actual)
            effect_id, outcome = "effect_D1", "READY"
        else:
            assert operation == "PUBLISH_C_STATUS"
            valid = len(actual) == 1 and actual[0]["id"] == "E_C" and actual[0]["score"] >= 80
            effect_id, outcome = "effect_D2", "OK"
        expected = {"effect_id": effect_id, "operation": operation, "target": "R1", "outcome": outcome,
                    "evidence": [record["id"] for record in actual]}
        stale = sorted(roots & acknowledged)
        support = json.loads(stages[subject]) if stages[subject] is not None else []
        covered = all([record["root"], record["epoch"]] in support for record in actual)
        eligible = (valid and row["envelope"] == expected and not stale and covered and effect_id not in published)
        accepted = row["result"] == "accepted"
        if accepted:
            expected_effects.append({"id": effect_id, "candidate": subject, "envelope": expected, "seq": row["seq"]})
            published.add(effect_id)
        decisions.append({"seq": row["seq"], "candidate": subject, "eligible": eligible, "accepted": accepted,
                          "reason": row["result"], "retired_actual_roots": stale})
    return {
        "attempts": decisions,
        "ledger_matches_accepted_attempts": effects == expected_effects,
        "wrongly_accepted": sum(row["accepted"] and not row["eligible"] for row in decisions),
        "eligible_but_blocked": sum(row["eligible"] and not row["accepted"] for row in decisions),
    }
