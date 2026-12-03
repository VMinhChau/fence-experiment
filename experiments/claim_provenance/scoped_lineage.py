"""Measure policy-scoped lineage summaries on synthetic materialized reports in SQLite."""

from __future__ import annotations

import argparse
import json
import random
import sqlite3
from itertools import combinations
from math import comb
from pathlib import Path
from typing import Iterable

from authority.fence import RevocationFrontier
from experiments.claim_provenance.exact_rebind import Envelope, Witness, exact_gate


DEFAULT_OUTPUT = Path(__file__).with_name("results") / "scoped_lineage.json"
ROOT_COUNT = 64
GROUPS = tuple(tuple(range(start, start + 8)) for start in range(0, ROOT_COUNT, 8))


def mask(roots: Iterable[int]) -> int:
    return sum(1 << root for root in set(roots))


def scope_mask(reads: int, groups: tuple[int, ...]) -> int:
    return mask(i for i, group in enumerate(groups) if group & reads)


def classify(scopes: int, count: int, groups: tuple[int, ...], retired: int) -> str:
    """Decide against every historical read set compatible with the summary."""

    touched = [group for i, group in enumerate(groups) if scopes & (1 << i)]
    if not any(group & retired for group in touched):
        return "keep"
    live = [group & ~retired for group in touched]
    if not all(live) or sum(bin(group).count("1") for group in live) < count:
        return "block"
    return "read_audit"


def resolve_audit(scopes: int, count: int, groups: tuple[int, ...], retired: int, roots: list[int]) -> str:
    known_roots = 0
    for group in groups:
        known_roots |= group
    if len(set(roots)) != count or any(not 0 <= root < known_roots.bit_length() for root in roots):
        return "block_unknown"
    reads = mask(roots)
    if reads & ~known_roots or scope_mask(reads, groups) != scopes:
        return "block_unknown"
    return "block" if reads & retired else "keep"


def pack_exact(sources: tuple[int, ...], width: int) -> bytes:
    """Pack a sorted fixed-cardinality set into its combinatorial rank."""

    bits = (comb(width, len(sources)) - 1).bit_length()
    rank = sum(comb(source, i) for i, source in enumerate(sources, start=1))
    return rank.to_bytes((bits + 7) // 8, "little")


def unpack_exact(encoded: bytes, count: int, width: int) -> int:
    rank = int.from_bytes(encoded, "little")
    source = width - 1
    sources = []
    for i in range(count, 0, -1):
        while comb(source, i) > rank:
            source -= 1
        sources.append(source)
        rank -= comb(source, i)
        source -= 1
    return mask(sources)


def exhaustive_check() -> dict:
    layout = (mask((0, 1, 2)), mask((3, 4, 5)))
    known = {}
    for count in range(1, 4):
        for sources in combinations(range(6), count):
            bits = mask(sources)
            if unpack_exact(pack_exact(sources, 6), count, 6) != bits:
                raise AssertionError("Exact packed baseline changed the original read set")
            known.setdefault((scope_mask(bits, layout), count), []).append(bits)

    decisions = {"keep": 0, "block": 0, "read_audit": 0}
    for (scopes, count), compatible in known.items():
        for retired in range(1 << 6):
            possible = {bool(original & retired) for original in compatible}
            expected = {frozenset({False}): "keep", frozenset({True}): "block"}.get(
                frozenset(possible), "read_audit"
            )
            answer = classify(scopes, count, layout, retired)
            if answer != expected:
                raise AssertionError(f"Summary classification is not exact: {scopes}, {count}, {retired}")
            decisions[answer] += 1
    missing = resolve_audit(1, 1, layout, 1, [])
    if missing != "block_unknown":
        raise AssertionError("A missing historical read record must fail closed")
    return {"group_sizes": [3, 3], "summary_cut_cases": sum(decisions.values()), "outcomes": decisions,
            "missing_audit": missing}


def sqlite_audit_pair() -> dict:
    """Actually materialize the same result through two SQLite read paths."""

    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE source(id INTEGER PRIMARY KEY, verdict TEXT NOT NULL)")
        db.execute("CREATE TABLE retired(id INTEGER PRIMARY KEY)")
        db.executemany("INSERT INTO source VALUES (?, 'ready')", [(0,), (1,)])
        reads = []

        def used(source, verdict):
            reads.append(source)
            return verdict

        db.create_function("record_use", 2, used)
        branch = "(SELECT record_use(id, verdict) FROM source WHERE id = ? AND id NOT IN (SELECT id FROM retired))"

        def materialize(order: tuple[int, int], candidate: str) -> tuple[Envelope, dict]:
            reads.clear()
            verdict, = db.execute(f"SELECT coalesce({branch}, {branch})", order).fetchone()
            effect = Envelope("publish_verdict", "audit-batch", verdict)
            return effect, {"candidate": candidate, "offered_sources": sorted(order),
                            "actual_reads": list(reads), "effect_sha256": effect.digest()}

        before_a, first = materialize((0, 1), "staged-from-A")
        before_b, second = materialize((1, 0), "staged-from-B")
        db.execute("INSERT INTO retired VALUES (0)")
        fresh, rebuilt = materialize((0, 1), "rebuilt-from-B")
        if first["actual_reads"] != [0] or second["actual_reads"] != [1] or rebuilt["actual_reads"] != [1]:
            raise AssertionError("SQLite did not exercise the expected historical and replay branches")

    frontier = RevocationFrontier()
    frontier.revoke("A", 1)
    witness = Witness(fresh, frozenset({("B", 0)}))
    outcomes = []
    for effect, record in ((before_a, first), (before_b, second)):
        outcomes.append({**record, "current_effect_eligible": exact_gate(effect, witness, frontier) == "accept",
                         "original_reads_eligible": 0 not in record["actual_reads"]})
    if first["effect_sha256"] != second["effect_sha256"] or first["effect_sha256"] != rebuilt["effect_sha256"]:
        raise AssertionError("The materialized reports must have the same exact effect")
    return {"acknowledged_retirement": "A@0", "old": outcomes, "replay": rebuilt}


def build_workload(db: sqlite3.Connection, count: int, artifacts: int) -> None:
    db.execute("CREATE TABLE record(root INTEGER PRIMARY KEY, approved INTEGER NOT NULL)")
    db.executemany("INSERT INTO record VALUES (?, 1)", ((root,) for root in range(ROOT_COUNT)))
    db.execute("CREATE TABLE artifact(id INTEGER PRIMARY KEY, scope BLOB NOT NULL, exact BLOB NOT NULL)")
    db.execute("CREATE TABLE audit(artifact_id INTEGER, root INTEGER, PRIMARY KEY(artifact_id, root)) WITHOUT ROWID")
    rng = random.Random(20261119 + count)
    groups = tuple(mask(group) for group in GROUPS)
    observed = []

    def used(root, approved):
        observed.append(root)
        return approved

    db.create_function("observe_read", 2, used)
    placeholders = ",".join("?" for _ in range(count))
    query = f"SELECT min(observe_read(root, approved)) FROM record WHERE root IN ({placeholders})"
    with db:
        for artifact in range(artifacts):
            # Include a clustered cohort to exercise policy refinements on concentrated read sets.
            population = range(16) if artifact % 4 == 0 else range(ROOT_COUNT)
            chosen = tuple(sorted(rng.sample(population, count)))
            observed.clear()
            approved, = db.execute(query, chosen).fetchone()
            if approved != 1 or tuple(sorted(observed)) != chosen:
                raise AssertionError("The recorded SQLite reads differ from the workload input")
            summary = scope_mask(mask(observed), groups).to_bytes(1, "little")
            db.execute("INSERT INTO artifact VALUES (?, ?, ?)", (artifact, summary, pack_exact(chosen, ROOT_COUNT)))
            db.executemany("INSERT INTO audit VALUES (?, ?)", ((artifact, root) for root in observed))
        db.execute("CREATE INDEX audit_by_root ON audit(root, artifact_id)")


def evaluate_cut(db: sqlite3.Connection, count: int, name: str, retired: tuple[int, ...]) -> dict:
    groups = tuple(mask(group) for group in GROUPS)
    cut = mask(retired)
    placeholders = ",".join("?" for _ in retired)
    hits = db.execute(f"SELECT artifact_id FROM audit WHERE root IN ({placeholders})", retired).fetchall()
    blocked_by_index = {artifact for (artifact,) in hits}
    exact_blocked = set()
    summarized_blocked = set()
    conservative_blocked = set()
    lookups = 0
    audit_rows = 0
    incomplete_audits = 0
    capacity_only_blocks = 0

    for artifact, cached, encoded in db.execute("SELECT id, scope, exact FROM artifact"):
        if unpack_exact(encoded, count, ROOT_COUNT) & cut:
            exact_blocked.add(artifact)
        scopes = int.from_bytes(cached, "little")
        result = classify(scopes, count, groups, cut)
        capacity_only_blocks += result == "block" and classify(scopes, scopes_to_count(scopes), groups, cut) == "read_audit"
        if result != "keep":
            conservative_blocked.add(artifact)
        if result == "read_audit":
            roots = db.execute("SELECT root FROM audit WHERE artifact_id = ?", (artifact,)).fetchall()
            lookups += 1
            audit_rows += len(roots)
            resolution = resolve_audit(scopes, count, groups, cut, [root for (root,) in roots])
            incomplete_audits += resolution == "block_unknown"
            if resolution != "keep":
                summarized_blocked.add(artifact)
        elif result == "block":
            summarized_blocked.add(artifact)
    if summarized_blocked != blocked_by_index or exact_blocked != blocked_by_index:
        raise AssertionError(f"The summary or the packed baseline disagrees with the SQLite oracle: {name}")
    return {
        "cut": name,
        "retired_roots": list(retired),
        "old_candidates_blocked": len(blocked_by_index),
        "coarse_summary_false_blocks_without_audit": len(conservative_blocked - blocked_by_index),
        "cold_candidate_lookups": lookups,
        "cold_read_edges": audit_rows,
        "incomplete_audits": incomplete_audits,
        "capacity_only_blocks_without_audit": capacity_only_blocks,
        "indexed_exact_matching_edges": len(hits),
        "summary_errors": len(summarized_blocked ^ blocked_by_index),
        "packed_exact_errors": len(exact_blocked ^ blocked_by_index),
    }


def scopes_to_count(scopes: int) -> int:
    """The minimum number of reads implied by the touched scopes alone."""

    return bin(scopes).count("1")


def run_workload(count: int, artifacts: int) -> dict:
    cuts = (
        ("whole_scope", tuple(range(8))),
        ("one_root_after_refinement", (0,)),
        ("all_but_one_live_in_each_of_two_scopes", tuple(root for root in range(16) if root not in (7, 15))),
        ("whole_scope_and_partial_neighbor", tuple(range(8)) + (8, 9, 10)),
    )
    with sqlite3.connect(":memory:") as db:
        build_workload(db, count, artifacts)
        summary_bytes, exact_bytes = db.execute("SELECT sum(length(scope)), sum(length(exact)) FROM artifact").fetchone()
        audit_edges, = db.execute("SELECT count(*) FROM audit").fetchone()
        runs = [evaluate_cut(db, count, name, retired) for name, retired in cuts]
    return {"artifact_count": artifacts, "reads_per_artifact": count, "scope_cache_payload_bytes": summary_bytes,
            "packed_exact_cache_payload_bytes": exact_bytes, "audit_index_entries": audit_edges, "cuts": runs}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=int, default=1024)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    if args.artifacts < 1:
        parser.error("--artifacts must be positive")
    result = {
        "policy": "preserve the old candidate only if none of its historical roots belongs to the cut",
        "sqlite_version": sqlite3.sqlite_version,
        "audit_pair": sqlite_audit_pair(),
        "exhaustive_check": exhaustive_check(),
        "workloads": [run_workload(count, args.artifacts) for count in (1, 4)],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    print(f"Results: {args.output}")


if __name__ == "__main__":
    main()
