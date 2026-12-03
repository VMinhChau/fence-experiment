"""Compare exact post-cut lineage decisions on separate on-disk SQLite layouts."""

from __future__ import annotations

import argparse
import json
import platform
import random
import sqlite3
import statistics
import tempfile
import time
from collections import Counter
from contextlib import ExitStack, closing
from itertools import combinations
from math import ceil
from pathlib import Path

from experiments.claim_provenance.scoped_lineage import GROUPS, ROOT_COUNT, build_workload, classify, mask


METHODS = ("scoped", "packed_exact", "root_index")
GROUP_BITS = tuple(mask(group) for group in GROUPS)
MIXES = tuple(f"whole_{share}" for share in (0, 25, 50, 60, 75, 90, 95, 100)) + ("single_root",)
SEED = 20261119
DEFAULT_OUTPUT = Path(__file__).with_name("results") / "scoped_lineage_disk.json"


def recorded_workload(artifacts: int, reads: int) -> list[tuple[int, ...]]:
    with closing(sqlite3.connect(":memory:")) as db:
        build_workload(db, reads, artifacts)
        rows = [[] for _ in range(artifacts)]
        for artifact, root in db.execute("SELECT artifact_id, root FROM audit ORDER BY artifact_id, root"):
            rows[artifact].append(root)
    if any(len(roots) != reads for roots in rows):
        raise ValueError("The captured workload is missing lineage")
    return [tuple(roots) for roots in rows]


def slot_pack(roots: tuple[int, ...]) -> int:
    # ROOT_COUNT is 64 in this workload. Each slot stores one source ID.
    return sum(root << (6 * i) for i, root in enumerate(roots))


def create_layout(path: Path, method: str, rows: list[tuple[int, ...]]) -> dict:
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA page_size = 4096")
        with db:
            if method == "root_index":
                db.execute("CREATE TABLE audit(root INTEGER, id INTEGER, PRIMARY KEY(root, id)) WITHOUT ROWID")
                db.executemany("INSERT INTO audit VALUES (?, ?)",
                               sorted((root, index) for index, roots in enumerate(rows) for root in roots))
            else:
                db.execute("CREATE TABLE exact(id INTEGER PRIMARY KEY, roots INTEGER NOT NULL)")
                db.executemany("INSERT INTO exact VALUES (?, ?)",
                               ((index, slot_pack(roots)) for index, roots in enumerate(rows)))
                if method == "scoped":
                    db.execute("CREATE TABLE hot(scope INTEGER, id INTEGER, PRIMARY KEY(scope, id)) WITHOUT ROWID")
                    db.executemany("INSERT INTO hot VALUES (?, ?)", sorted(
                        (mask(root // 8 for root in roots), index) for index, roots in enumerate(rows)
                    ))
        db.execute("VACUUM")
        db.execute("ANALYZE")
        db.commit()
        try:
            pages = dict(db.execute("SELECT name, sum(pgsize) FROM dbstat GROUP BY name"))
        except sqlite3.OperationalError:
            pages = None
    return {"database_bytes": path.stat().st_size, "table_page_bytes": pages}


def sql_list(values: tuple[int, ...] | list[int]) -> str:
    return ",".join("?" for _ in values)


def exact_predicate(reads: int) -> str:
    # SQLite's signed right shift still gives the correct bit after AND 1.
    return " OR ".join(f"((? >> ((p.roots >> {6 * slot}) & 63)) & 1) = 1" for slot in range(reads))


def plan(method: str, retired: tuple[int, ...], reads: int, valid_scopes: tuple[int, ...],
         scan_all_ambiguous: bool = False) -> tuple[str, tuple, list[int]]:
    if method == "root_index":
        return f"SELECT DISTINCT id FROM audit WHERE root IN ({sql_list(retired)})", retired, []

    cut = mask(retired)
    signed_cut = cut - (1 << ROOT_COUNT) if cut & (1 << (ROOT_COUNT - 1)) else cut
    predicate = exact_predicate(reads)
    if method == "packed_exact":
        return f"SELECT p.id FROM exact AS p WHERE {predicate}", (signed_cut,) * reads, []

    blocked, ambiguous = [], []
    for scopes in valid_scopes:
        action = classify(scopes, reads, GROUP_BITS, cut)
        if action == "block":
            blocked.append(scopes)
        elif action == "read_audit":
            ambiguous.append(scopes)

    if scan_all_ambiguous and len(ambiguous) == len(valid_scopes):
        # Every record needs its exact lineage. A scan avoids a keyed join per record.
        return f"SELECT p.id FROM exact AS p WHERE {predicate}", (signed_cut,) * reads, ambiguous

    queries, params = [], []
    if blocked:
        queries.append(f"SELECT id FROM hot WHERE scope IN ({sql_list(blocked)})")
        params.extend(blocked)
    if ambiguous:
        queries.append("SELECT h.id FROM hot AS h CROSS JOIN exact AS p WHERE p.id = h.id "
                       f"AND h.scope IN ({sql_list(ambiguous)}) AND ({predicate})")
        params.extend(ambiguous)
        params.extend([signed_cut] * reads)
    return " UNION ALL ".join(queries) or "SELECT NULL WHERE 0", tuple(params), ambiguous


def connect(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path)
    db.execute("PRAGMA query_only = ON")
    db.execute("PRAGMA cache_size = -2048")
    db.execute("PRAGMA mmap_size = 0")
    return db


def measure(db: sqlite3.Connection, method: str, retired: tuple[int, ...], reads: int,
            valid_scopes: tuple[int, ...], scan_all_ambiguous: bool) -> tuple[set[int], int, list[int]]:
    start = time.perf_counter_ns()
    sql, params, ambiguous = plan(method, retired, reads, valid_scopes, scan_all_ambiguous)
    blocked = {artifact for (artifact,) in db.execute(sql, params)}
    elapsed = time.perf_counter_ns() - start
    return blocked, elapsed, ambiguous


def schedule(samples: int, round_id: int) -> list[tuple[str, tuple[int, ...], tuple[str, ...]]]:
    rng = random.Random(SEED + round_id)
    sequence = []
    for mix in MIXES:
        whole_count = samples * int(mix.removeprefix("whole_")) // 100 if mix.startswith("whole_") else 0
        for i in range(samples):
            if mix == "single_root":
                cut = (rng.randrange(ROOT_COUNT),)
            elif i < whole_count:
                cut = rng.choice(GROUPS)
            else:
                cut = tuple(rng.choice(group) for group in GROUPS)
            sequence.append((mix, cut, tuple(rng.sample(METHODS, len(METHODS)))))
    rng.shuffle(sequence)
    return sequence


def trace_mappings(events: list[dict]) -> dict[str, list[tuple[int, ...]]]:
    """Embed each public removal geometry in a synthetic group of eight roots."""

    if not events:
        raise ValueError("The held-out trace has no removal events")
    rng = random.Random(SEED)
    mappings: dict[str, list[tuple[int, ...]]] = {"scope_aligned": [], "cardinality_only": []}
    for event in events:
        before, removed = event["before"], event["removed"]
        if type(before) is not int or type(removed) is not int or not 1 <= removed <= before:
            raise ValueError("Expected positive removal and membership counts")
        width = len(GROUPS[0])
        if removed > width or (removed == width and removed < before):
            # Use the same events in both projections. A width-sized partial cut
            # cannot fit within one synthetic group as a proper subset.
            continue
        group = rng.choice(GROUPS)
        permutation = rng.sample(group, k=len(group))
        aligned_size = len(group) if removed == before else removed
        mappings["scope_aligned"].append(tuple(sorted(permutation[:aligned_size])))
        mappings["cardinality_only"].append(tuple(sorted(permutation[:removed])))
    if not mappings["scope_aligned"]:
        raise ValueError("No trace events fit the synthetic group width")
    return mappings


def schedule_trace(trace: dict[str, list[tuple[int, ...]]], round_id: int) -> list[tuple[str, tuple[int, ...], tuple[str, ...]]]:
    rng = random.Random(SEED + round_id)
    return [(name, cut, tuple(rng.sample(METHODS, len(METHODS))))
            for name, cuts in trace.items() for cut in cuts]


def describe(observations: list[dict], mixes: tuple[str, ...] = MIXES) -> dict:
    results = {}
    for connection in ("warm", "reopened"):
        for mix in mixes:
            rows = [row for row in observations if row["connection"] == connection and row["mix"] == mix]
            methods = {}
            for name in METHODS:
                times = sorted(row["duration_ns"][name] for row in rows)
                methods[name] = {
                    "p50_ms": round(statistics.median(times) / 1e6, 3),
                    "p95_ms": round(times[ceil(0.95 * len(times)) - 1] / 1e6, 3),
                }
                if name == "scoped":
                    methods[name]["mean_archive_candidate_probes"] = round(
                        statistics.mean(row["archive_candidate_probes"] for row in rows), 1
                    )
                    methods[name]["archive_full_scans"] = sum(row["scoped_full_scan"] for row in rows)
            results[f"{connection}/{mix}"] = {"samples_per_method": len(rows), "methods": methods}
    return results


def run_profile(directory: Path, artifacts: int, reads: int, samples: int, rounds: int,
                *, scan_all_ambiguous: bool,
                trace: dict[str, list[tuple[int, ...]]] | None = None) -> dict:
    rows = recorded_workload(artifacts, reads)
    oracle_by_root: list[set[int]] = [set() for _ in range(ROOT_COUNT)]
    for artifact, sources in enumerate(rows):
        for root in sources:
            oracle_by_root[root].add(artifact)
    scope_counts = Counter(mask(root // 8 for root in sources) for sources in rows)
    valid_scopes = tuple(mask(group_ids) for k in range(1, min(reads, len(GROUPS)) + 1)
                         for group_ids in combinations(range(len(GROUPS)), k))
    paths = {name: directory / f"{reads}-{name}.sqlite" for name in METHODS}
    disk = {name: create_layout(paths[name], name, rows) for name in METHODS}

    observations = []
    plan_checks = {}
    # Confirm the scoped query uses the hot key and only probes the exact table by ID.
    with closing(connect(paths["scoped"])) as db:
        for name, cut in (("whole_scope", GROUPS[0]), ("spread_cut", tuple(group[0] for group in GROUPS))):
            sql, params, _ = plan("scoped", cut, reads, valid_scopes, scan_all_ambiguous)
            plan_checks[name] = [row[3] for row in db.execute(f"EXPLAIN QUERY PLAN {sql}", params)]

    for connection in ("warm", "reopened"):
        with ExitStack() as stack:
            warm = {name: stack.enter_context(closing(connect(paths[name]))) for name in METHODS} if connection == "warm" else {}
            for name, db in warm.items():
                for cut in (GROUPS[0], tuple(group[0] for group in GROUPS)):
                    measure(db, name, cut, reads, valid_scopes, scan_all_ambiguous)
            for round_id in range(rounds):
                sequence = schedule(samples, round_id) if trace is None else schedule_trace(trace, round_id)
                for mix, retired, order in sequence:
                    expected = set().union(*(oracle_by_root[root] for root in retired))
                    elapsed = {}
                    archive = 0
                    full_scan = False
                    for name in order:
                        if connection == "warm":
                            blocked, duration, ambiguous = measure(warm[name], name, retired, reads,
                                                                   valid_scopes, scan_all_ambiguous)
                        else:
                            with closing(connect(paths[name])) as db:
                                blocked, duration, ambiguous = measure(db, name, retired, reads,
                                                                       valid_scopes, scan_all_ambiguous)
                        if blocked != expected:
                            raise AssertionError(f"{name} disagrees with the recorded origin sets: {retired}")
                        elapsed[name] = duration
                        if name == "scoped":
                            archive = sum(scope_counts[scope] for scope in ambiguous)
                            full_scan = scan_all_ambiguous and len(ambiguous) == len(valid_scopes)
                    observations.append({"connection": connection, "mix": mix, "round": round_id + 1,
                                         "retired": retired, "blocked": len(expected),
                                         "duration_ns": elapsed, "archive_candidate_probes": archive,
                                         "scoped_full_scan": full_scan})
    return {
        "artifacts": artifacts, "reads_per_artifact": reads, "disk": disk, "scoped_query_plans": plan_checks,
        "verified_queries": len(observations) * len(METHODS), "incorrect_decisions": 0,
        "latency": describe(observations, MIXES if trace is None else tuple(trace)), "observations": observations,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=int, default=16384)
    parser.add_argument("--samples", type=int, default=40)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--all-ambiguous-scan", action="store_true")
    parser.add_argument("--cut-trace", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.artifacts < 1 or args.rounds < 1 or (args.cut_trace is None and (args.samples < 20 or args.samples % 20)):
        parser.error("Require positive artifacts and rounds, and samples divisible by 20")
    output = args.output or (DEFAULT_OUTPUT.with_name("scoped_lineage_disk_scan.json")
                             if args.all_ambiguous_scan else DEFAULT_OUTPUT)
    trace = None
    source_summary = None
    if args.cut_trace:
        source = json.loads(args.cut_trace.read_text(encoding="utf-8"))
        trace = trace_mappings(source["events"])
        source_summary = {
            "events": len(source["events"]),
            "events_replayed_per_mapping": len(trace["scope_aligned"]),
            "events_excluded_by_group_width": len(source["events"]) - len(trace["scope_aligned"]),
            "counts": source.get("counts"),
            "window": [source.get("start_inclusive_utc"), source.get("stop_exclusive_utc")],
            "whole_group_cuts_by_mapping": {
                name: sum(cut in GROUPS for cut in cuts) for name, cuts in trace.items()
            },
        }
        output = args.output or DEFAULT_OUTPUT.with_name("scoped_lineage_disk_rights.json")

    with tempfile.TemporaryDirectory(prefix="fence-lineage-disk-") as temporary:
        profiles = []
        for reads in (1, 4):
            print(f"Measuring {args.artifacts} artifacts with {reads} reads each", flush=True)
            profiles.append(run_profile(Path(temporary), args.artifacts, reads, args.samples, args.rounds,
                                        scan_all_ambiguous=args.all_ambiguous_scan, trace=trace))
    result = {
        "environment": {"machine": platform.machine(), "macos_version": platform.mac_ver()[0],
                        "sqlite_version": sqlite3.sqlite_version, "page_size": 4096, "cache_size_kib": 2048},
        "schedule": {"samples_per_mix_per_round": args.samples if trace is None else None,
                     "rounds": args.rounds, "seed": SEED,
                     "matched_cut_roots": 8 if trace is None else None,
                     "held_out_trace": source_summary, "timed": "query planning and returning blocked IDs",
                     "scan_all_ambiguous": args.all_ambiguous_scan},
        "profiles": profiles,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for profile in profiles:
        print(f"Reads per artifact: {profile['reads_per_artifact']}")
        print(json.dumps({"disk": profile["disk"], "latency": profile["latency"]}, indent=2))
    print(f"Results: {output}")


if __name__ == "__main__":
    main()
