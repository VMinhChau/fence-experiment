"""Run a local Git release and compare post-ACK origin audit evidence."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from .checkpoint_contracts_checker import POLICIES, RESULTS, canonical
from .checkpoint_retention_audit import coverage_frontier


SOURCE = "refs/heads/input"
RELEASE = "refs/tags/approved-release"
APPROVAL = "refs/fence/approval"
CURRENT = "refs/fence/current"
CANDIDATE = "staged-release"
DEFAULT_OUTPUT = RESULTS / "cedar01_git_release_audit.json"
GIT_IDENTITY = {
    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_AUTHOR_NAME": "CEDAR-01", "GIT_COMMITTER_NAME": "CEDAR-01",
    "GIT_AUTHOR_EMAIL": "cedar@example.invalid", "GIT_COMMITTER_EMAIL": "cedar@example.invalid",
    "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z",
    "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C",
}


def git(*args: str, data: str | None = None, check: bool = True) -> subprocess.CompletedProcess:
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    return subprocess.run(["git", *args], input=data, text=True, capture_output=True, check=check,
                          env={**env, **GIT_IDENTITY})


class Repository:
    def __init__(self, path: Path) -> None:
        self.path = path

    def init(self) -> None:
        git("init", "--quiet", "--bare", "--template=", "--object-format=sha1", "--ref-format=files", str(self.path))

    def git(self, *args: str, data: str | None = None, check: bool = True) -> subprocess.CompletedProcess:
        return git(f"--git-dir={self.path}", *args, data=data, check=check)

    def ref(self, name: str) -> str | None:
        return self.git("rev-parse", "--verify", "--quiet", name, check=False).stdout.strip() or None

    def blob(self, body: dict) -> str:
        return self.git("hash-object", "-w", "--stdin", data=canonical(body)).stdout.strip()

    def object(self, oid: str) -> dict:
        return json.loads(self.git("cat-file", "blob", oid).stdout)

    def transaction(self, commands: list[str], reason: str, *, check: bool = True) -> subprocess.CompletedProcess:
        batch = "\n".join(["start", *commands, "prepare", "commit", ""])
        return self.git("update-ref", "--stdin", "--create-reflog", "-m", reason, data=batch, check=check)

    def reflog(self, ref: str) -> list[dict]:
        path = self.path / "logs" / ref
        if not path.is_file():
            return []
        entries = []
        for line in path.read_text(encoding="utf-8").splitlines():
            identity, reason = line.split("\t", 1)
            before, after, _ = identity.split(" ", 2)
            entries.append({"before": None if before == "0" * 40 else before, "after": after, "reason": reason})
        return entries

    def fetch(self, source: Repository) -> str:
        self.git("-c", "protocol.file.allow=always", "fetch", "--quiet", "--no-tags", str(source.path), SOURCE)
        return self.git("rev-parse", "--verify", "FETCH_HEAD^{commit}").stdout.strip()


def authority(root: str) -> str:
    return f"refs/fence/authorities/{root}"


def grant(root: str, commit: str) -> dict:
    return {"source": root, "epoch": 0, "candidate": CANDIDATE, "target": RELEASE, "commit": commit}


def sources(base: Path) -> tuple[dict[str, Repository], str]:
    seed = Repository(base / "seed.git")
    seed.init()
    blob = seed.git("hash-object", "-w", "--stdin", data="CEDAR-01 approved release input\n").stdout.strip()
    tree = seed.git("mktree", data=f"100644 blob {blob}\trelease.txt\n").stdout.strip()
    commit = seed.git("commit-tree", tree, "-m", "Approved release input").stdout.strip()
    seed.transaction([f"create {SOURCE} {commit}"], "prepare source")
    repos = {root: Repository(base / f"{root}.git") for root in "ABCD"}
    for source in repos.values():
        source.init()
        fetched = source.fetch(seed)
        source.transaction([f"create {SOURCE} {fetched}"], "prepare source")
    return repos, commit


def run_release(path: Path, repos: dict[str, Repository], original: str, replacements: str, policy: str,
                late_cut: str | None = None) -> dict:
    gate = Repository(path)
    gate.init()
    live = {root: gate.blob({"source": root, "epoch": 0, "live": True}) for root in repos}
    gate.transaction([f"create {authority(root)} {oid}" for root, oid in live.items()], "initialize authority")
    reads = []
    cuts = []

    def read(root: str) -> tuple[dict, str]:
        observed = grant(root, gate.fetch(repos[root]))
        reads.append(observed)
        return observed, gate.blob(observed)

    def revoke(root: str, phase: str) -> None:
        retired = {"source": root, "epoch": 1, "live": False}
        updated = gate.blob(retired)
        gate.transaction([f"update {authority(root)} {updated} {live[root]}"], "retire authority")
        cuts.append({"phase": phase, "state": gate.object(gate.ref(authority(root))),
                     "ref_update": gate.reflog(authority(root))[-1]})

    original_read, original_oid = read(original)
    gate.transaction([f"verify {authority(original)} {live[original]}", f"create {APPROVAL} {original_oid}",
                      f"create {CURRENT} {original_oid}"], "approve candidate")
    revoke("A", "after_approval")
    for root in replacements:
        current, current_oid = read(root)
        if current["commit"] != original_read["commit"]:
            raise AssertionError("Rebind changed the approved release effect")
        gate.transaction([f"verify {authority(root)} {live[root]}", f"verify {APPROVAL} {original_oid}",
                          f"update {CURRENT} {current_oid} {gate.ref(CURRENT)}"], "rebind current grant")

    reopened = Repository(path)
    approved_oid, current_oid = reopened.ref(APPROVAL), reopened.ref(CURRENT)
    approved, current = reopened.object(approved_oid), reopened.object(current_oid)
    if any(approved[field] != current[field] for field in ("candidate", "target", "commit")):
        raise AssertionError("Current grant did not match the exact approved effect")
    roots = {current["source"]}
    if policy == "original_read":
        roots.add(approved["source"])
    verify_refs = {APPROVAL: approved_oid, CURRENT: current_oid,
                   **{authority(root): live[root] for root in sorted(roots)}}
    before = {ref: reopened.ref(ref) for ref in verify_refs}
    if late_cut:
        revoke(late_cut, "after_snapshot")
    committed = reopened.transaction([f"verify {ref} {oid}" for ref, oid in verify_refs.items()]
                                     + [f"create {RELEASE} {approved['commit']}"],
                                     "publish approved release", check=False)
    conflict = re.search(r"cannot lock ref '([^']+)': is at \w+ but expected \w+", committed.stderr)
    history = reopened.reflog(CURRENT)
    return {
        "policy": policy, "rebinds": replacements, "adapter_reads": reads, "cut_ack": cuts,
        "approved_read": approved, "current_grant": current, "current_grant_oid": current_oid,
        "grant_history": history,
        "grant_objects": {entry["after"]: reopened.object(entry["after"]) for entry in history},
        "publish": {"status": committed.returncode, "prepared": "prepare: ok" in committed.stdout,
                    "conflicting_ref": conflict[1] if conflict else None,
                    "before": before, "expected_refs": verify_refs, "ref": reopened.ref(RELEASE),
                    "reflog": reopened.reflog(RELEASE)},
    }


def verify_release(row: dict, commit: str) -> bool:
    """Score the observed adapter reads and committed refs separately from gate status."""
    reads = row["adapter_reads"]
    approval, latest = reads[0], reads[-1]
    if row["approved_read"] != approval or row["current_grant"] != latest:
        raise AssertionError("Git refs disagreed with the adapter evidence")
    if [item["source"] for item in reads[1:]] != list(row["rebinds"]) or any(item["commit"] != commit for item in reads):
        raise AssertionError("Unexpected source fetch or release bytes")
    retired = {event["state"]["source"] for event in row["cut_ack"]}
    if any(event["state"] != {"source": event["state"]["source"], "live": False, "epoch": 1}
           or event["ref_update"]["reason"] != "retire authority" for event in row["cut_ack"]):
        raise AssertionError("A revocation did not reach its local Git ref")
    current_live = latest["source"] not in retired
    original_live = approval["source"] not in retired
    expected_write = current_live and (row["policy"] == "current_effect" or original_live)
    write = row["publish"]
    expected_log = [{"before": None, "after": commit, "reason": "publish approved release"}] if expected_write else []
    if (write["status"] == 0) != expected_write or write["ref"] != (commit if expected_write else None):
        raise AssertionError("Git release ref disagreed with the reference decision")
    if write["reflog"] != expected_log or write["prepared"] != expected_write:
        raise AssertionError("Git release reflog disagreed with the protected effect")
    if not expected_write:
        retired_root = approval["source"] if current_live else latest["source"]
        if write["conflicting_ref"] != authority(retired_root):
            raise AssertionError("Git did not report the expected authority conflict")
    for event in row["cut_ack"]:
        ref = authority(event["state"]["source"])
        if event["phase"] == "after_snapshot" and ref in write["before"]:
            if write["before"][ref] != write["expected_refs"][ref] or write["before"][ref] != event["ref_update"]["before"]:
                raise AssertionError("The late cut did not invalidate a live snapshot")
    return expected_write and original_live


def history_origin(row: dict) -> str:
    """Use a trusted, contiguous reflog rooted at the candidate's approval."""
    history, objects = row["grant_history"], row["grant_objects"]
    previous = None
    effect = {field: row["current_grant"][field] for field in ("candidate", "target", "commit")}
    for step, entry in enumerate(history):
        reason = "approve candidate" if step == 0 else "rebind current grant"
        if entry["before"] != previous or entry["reason"] != reason:
            raise AssertionError("Grant history did not join continuously to the approval")
        previous = entry["after"]
        if {field: objects[previous][field] for field in effect} != effect:
            raise AssertionError("Grant history changed the candidate or effect")
    if previous != row["current_grant_oid"] or objects[previous] != row["current_grant"]:
        raise AssertionError("Grant history did not reach the release witness")
    return objects[history[0]["after"]]["source"]


def compare_views(rows: list[dict], commit: str) -> dict:
    report = {}
    for rebinds in ("C", "CD"):
        labels = [row for row in rows if row["rebinds"] == rebinds and row["policy"] == "current_effect"]
        observations = {key: [] for key in ("release_reflog", "current_record", "previous_grant", "complete_grant_history",
                                           "original_read_receipt")}
        for row in labels:
            truth = verify_release(row, commit)
            release = {"release_ref": row["publish"]["ref"], "release_reflog": row["publish"]["reflog"]}
            current = {**release, "current_grant": row["current_grant"], "retired": [event["state"] for event in row["cut_ack"]]}
            previous = row["grant_objects"][row["grant_history"][-1]["before"]]
            origin = history_origin(row)
            original_receipt = row["adapter_reads"][0]
            retired = {event["state"]["source"] for event in row["cut_ack"]}
            if (origin not in retired) != truth or (original_receipt["source"] not in retired) != truth:
                raise AssertionError("Origin evidence failed to recover the reference label")
            observations["release_reflog"].append((canonical(release), truth))
            for key, evidence in (("current_record", None), ("previous_grant", previous),
                                  ("complete_grant_history", origin), ("original_read_receipt", original_receipt)):
                observations[key].append((canonical({**current, "extra": evidence}), truth))
        report[rebinds] = {}
        for key, records in observations.items():
            frontier = coverage_frontier(records)
            report[rebinds][key] = {"zero_error_definitive_labels": max(
                step["definitive_labels"] for step in frontier if step["minimum_errors"] == 0), "frontier": frontier}
    return report


def run() -> dict:
    with TemporaryDirectory(prefix="cedar01-git-release-") as scratch:
        base = Path(scratch)
        repos, commit = sources(base)
        cases = [(origin, replacements, policy, None) for replacements in ("C", "CD")
                 for origin in "AB" for policy in POLICIES]
        cases += [("B", "C", policy, cut) for cut in "CB" for policy in POLICIES]
        rows = [run_release(base / f"run-{index}.git", repos, *case) for index, case in enumerate(cases)]
    for row in rows:
        verify_release(row, commit)
    primary = rows[:8]
    return {"git_version": git("--version").stdout.strip(), "release_commit": commit,
            "checked_attempts": len(rows), "durable_writes": sum(row["publish"]["ref"] is not None for row in rows),
            "primary_attempts": len(primary), "views": compare_views(primary, commit), "runs": rows}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    result = run()
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Checked {result['checked_attempts']} release attempts and {result['durable_writes']} Git ref writes.")
    print(f"Results: {args.output}")


if __name__ == "__main__":
    main()
