"""Evaluate repair of a distributed snapshot against recorded field writes."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.cedar01.git_release_audit import Repository, git


FIELDS = ("name", "surface", "note")
BASE = ("Old Road", "gravel", "survey pending")
CONFIRMED = "survey confirmed"
AUTHORITY = "refs/repair/retired"


@dataclass(frozen=True)
class Write:
    field: str
    value: str
    possible_sources: tuple[str, ...]


@dataclass(frozen=True)
class Case:
    name: str
    agent: tuple[Write, ...]
    later: tuple[Write, ...]
    actual_later_name_source: str | None
    expected_with_full_history: tuple[str, str, str]
    expected_with_public_history: tuple[str | None, str, str]
    valid_later_fields: tuple[str, ...]


def scenarios() -> tuple[Case, ...]:
    agent_name = Write("name", "Bridge Road", ("A",))
    agent_surface = Write("surface", "paved", ("B",))
    survey = Write("note", CONFIRMED, ("C",))
    incomplete_name = Write("name", "North Road", ("A", "C"))
    return (
        Case("different_field", (agent_name,), (survey,), None,
             ("Old Road", "gravel", CONFIRMED), ("Old Road", "gravel", CONFIRMED), ("note",)),
        Case("mixed_source_commit", (agent_name, agent_surface), (survey,), None,
             ("Old Road", "paved", CONFIRMED), ("Old Road", "paved", CONFIRMED), ("note",)),
        Case("independent_same_value", (agent_name,), (Write("name", "Bridge Road", ("C",)), survey),
             "C", ("Bridge Road", "gravel", CONFIRMED), ("Bridge Road", "gravel", CONFIRMED),
             ("name", "note")),
        Case("missing_receipt_retired", (agent_name, agent_surface), (incomplete_name, survey), "A",
             ("Old Road", "paved", CONFIRMED), (None, "paved", CONFIRMED), ("note",)),
        Case("missing_receipt_live", (agent_name, agent_surface), (incomplete_name, survey), "C",
             ("North Road", "paved", CONFIRMED), (None, "paved", CONFIRMED), ("name", "note")),
    )


def replay_from_start(writes: tuple[Write, ...], retired: set[str]) -> tuple[dict[str, str], int]:
    """Enumerate possible final writer indices by scanning all recorded writes."""
    winners: dict[str, set[int]] = {}
    for index, write in enumerate(writes):
        possible = set(write.possible_sources)
        alive = possible - retired
        if alive:
            if alive == possible:
                winners[write.field] = {index}
            else:
                winners[write.field].add(index)
    return {
        field: writes[next(iter(indices))].value
        for field, indices in winners.items()
        if len(indices) == 1
    }, len(writes)


def inspect_latest(index: dict[str, list[Write]], retired: set[str]) -> tuple[dict[str, str], int]:
    """Find the latest eligible field writer, or withhold the field if ambiguous."""
    result = {}
    reads = 0
    for field, writes in index.items():
        for write in reversed(writes):
            reads += 1
            sources = set(write.possible_sources)
            if sources <= retired:
                continue
            if sources.isdisjoint(retired):
                result[field] = write.value
            break
    return result, reads


def make_commit(repo: Repository, values: dict[str, str], message: str, parent: str | None = None) -> str:
    entries = []
    for field, value in sorted(values.items()):
        oid = repo.git("hash-object", "-w", "--stdin", data=f"{value}\n").stdout.strip()
        entries.append(f"100644 blob {oid}\t{field}.txt\n")
    tree = repo.git("mktree", data="".join(entries)).stdout.strip()
    parents = () if parent is None else ("-p", parent)
    return repo.git("commit-tree", tree, *parents, "-m", message).stdout.strip()


def read_snapshot(repo: Repository, revision: str) -> dict[str, str]:
    result = {}
    for path in repo.git("ls-tree", "--name-only", revision).stdout.splitlines():
        result[Path(path).stem] = repo.git("show", f"{revision}:{path}").stdout.removesuffix("\n")
    return result


def native_revert(path: Path, repo: Repository, current: str, agent: str) -> tuple[dict[str, str] | None, list[str]]:
    git("-C", str(path), "checkout", "--quiet", "--detach", current)
    result = git("-C", str(path), "revert", "--no-commit", agent, check=False)
    conflicts = git("-C", str(path), "diff", "--name-only", "--diff-filter=U").stdout.splitlines()
    if result.returncode:
        if not conflicts:
            raise RuntimeError(result.stderr.strip())
        return None, conflicts
    return read_snapshot(repo, repo.git("write-tree").stdout.strip()), []


def publish(repo: Repository, ref: str, before: str, frontier: str, repaired: str) -> bool:
    result = repo.transaction(
        [f"verify {AUTHORITY} {frontier}", f"update {ref} {repaired} {before}"],
        "publish repair", check=False,
    )
    return result.returncode == 0


def score(case: Case, snapshot: dict[str, str], written: bool) -> dict:
    # Literal fixture labels. The scorer does not call either repair planner.
    full = dict(zip(FIELDS, case.expected_with_full_history))
    expected = {field: value for field, value in zip(FIELDS, case.expected_with_public_history)
                if value is not None}
    return {
        "repair_written": written,
        "distributed_values": snapshot,
        "matches_public_evidence_target": snapshot == expected,
        "matches_full_history_target": snapshot == full,
        "unverified_or_incorrect_fields": sorted(
            field for field, value in snapshot.items() if expected.get(field) != value
        ),
        "valid_later_fields_preserved": [
            field for field in case.valid_later_fields if snapshot.get(field) == full[field]
        ],
        "valid_later_field_count": len(case.valid_later_fields),
    }


def run_case(path: Path, case: Case) -> dict:
    git("init", "--quiet", "--template=", str(path))
    repo = Repository(path / ".git")
    base = dict(zip(FIELDS, BASE))
    values = base.copy()
    initial = make_commit(repo, values, "Reviewed starting map record")
    for write in case.agent:
        values[write.field] = write.value
    agent = make_commit(repo, values, "Agent edit", initial)
    current = agent
    for write in case.later:
        values[write.field] = write.value
        current = make_commit(repo, values, f"Later edit to {write.field}", current)
    names = ("native_revert", "full_replay", "latest_field")
    refs = {name: f"refs/heads/{name}" for name in names}
    before_cut = repo.blob({"retired": []})
    repo.transaction([f"create {AUTHORITY} {before_cut}", *(
        f"create {ref} {current}" for ref in refs.values()
    )], "record published state before withdrawal")
    after_cut = repo.blob({"retired": ["A"]})
    repo.transaction([f"update {AUTHORITY} {after_cut} {before_cut}"], "acknowledge withdrawal")
    retired = set(repo.object(after_cut)["retired"])

    writes = tuple(Write(field, value, ("base",)) for field, value in base.items()) + case.agent + case.later
    index = {field: [] for field in FIELDS}
    for write in writes:
        index[write.field].append(write)
    full_replay, replay_reads = replay_from_start(writes, retired)
    latest, latest_reads = inspect_latest(index, retired)
    native, conflicts = native_revert(path, repo, current, agent)
    plans = {"native_revert": native, "full_replay": full_replay, "latest_field": latest}
    approaches = {}
    for name, plan in plans.items():
        ref = refs[name]
        if plan is not None:
            commit = make_commit(repo, plan, f"Repair with {name}", current)
            if not publish(repo, ref, current, after_cut, commit):
                raise AssertionError(f"Unexpected reference transaction failure for {name}")
        published = repo.ref(ref)
        assert published is not None
        approaches[name] = score(case, read_snapshot(repo, published), plan is not None)
        approaches[name]["published_commit"] = published
    approaches["native_revert"]["conflicts"] = conflicts
    approaches["full_replay"]["repair_receipts_inspected"] = replay_reads
    approaches["latest_field"]["repair_receipts_inspected"] = latest_reads
    approaches["latest_field"]["index_entries_prepared"] = len(writes)
    assert approaches["full_replay"]["matches_public_evidence_target"]
    assert approaches["latest_field"]["matches_public_evidence_target"]

    # The alternative true histories use the same recorded evidence and Git objects.
    observed = json.dumps([asdict(write) for write in writes], sort_keys=True)
    return {
        "case": case.name,
        "event_order": {"base": initial, "agent_commit": agent, "published_head_before_repair": current,
                        "withdrawal_ack_ref": after_cut},
        "public_receipts": [asdict(write) for write in writes],
        "public_receipts_sha256": sha256(observed.encode()).hexdigest(),
        "actual_later_name_source": case.actual_later_name_source,
        "full_history_answer": dict(zip(FIELDS, case.expected_with_full_history)),
        "public_history_answer": dict(zip(FIELDS, case.expected_with_public_history)),
        "approaches": approaches,
    }


def check_stale_publication(path: Path) -> dict:
    git("init", "--quiet", "--template=", str(path))
    repo = Repository(path / ".git")
    before = make_commit(repo, {"name": "Old Road"}, "Starting state")
    plan = make_commit(repo, {"name": "Restored Road"}, "Pending repair", before)
    later = make_commit(repo, {"name": "Later verified edit"}, "A legitimate write", before)
    ref = "refs/heads/published"
    old_frontier = repo.blob({"retired": ["A"]})
    new_frontier = repo.blob({"retired": ["A", "B"]})
    repo.transaction([f"create {AUTHORITY} {old_frontier}", f"create {ref} {before}"], "register repair basis")
    repo.transaction([f"update {ref} {later} {before}"], "commit a different valid edit")
    head_conflict = not publish(repo, ref, before, old_frontier, plan)
    head_preserved = repo.ref(ref) == later
    refreshed_plan = make_commit(repo, {"name": "Verified repair result"}, "Refreshed repair plan", later)
    repo.transaction([f"update {AUTHORITY} {new_frontier} {old_frontier}"], "acknowledge a second withdrawal")
    frontier_conflict = not publish(repo, ref, later, old_frontier, refreshed_plan)
    assert head_conflict and head_preserved and frontier_conflict and repo.ref(ref) == later
    return {"changed_head_refused": head_conflict, "changed_authority_refused": frontier_conflict,
            "later_write_preserved": head_preserved}


def run() -> dict:
    with TemporaryDirectory(prefix="post-commit-repair-") as directory:
        root = Path(directory)
        cases = [run_case(root / str(index), case) for index, case in enumerate(scenarios())]
        conflicts = check_stale_publication(root / "publication-checks")
    left, right = cases[-2:]
    assert left["event_order"] == right["event_order"]
    assert left["public_receipts_sha256"] == right["public_receipts_sha256"]
    assert left["full_history_answer"] != right["full_history_answer"]
    assert left["public_history_answer"] == right["public_history_answer"]
    return {"git": git("--version").stdout.strip(), "cases": cases, "publication_checks": conflicts}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Save the result as JSON")
    args = parser.parse_args()
    result = json.dumps(run(), indent=2) + "\n"
    if args.output is None:
        print(result, end="")
    else:
        args.output.write_text(result, encoding="utf-8")


if __name__ == "__main__":
    main()
