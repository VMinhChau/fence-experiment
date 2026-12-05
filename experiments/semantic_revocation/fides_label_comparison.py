"""Compare the V2 prompt label boundary with published FIDES label primitives."""

import argparse
import ast
from abc import ABC, abstractmethod
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from enum import Enum
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any, FrozenSet, Generic, TypeVar, cast

from experiments.semantic_revocation.context_study import BY_ID as CONTEXT_CASES
from experiments.semantic_revocation.matched_context_study import FilteredIFCContextRun
from experiments.semantic_revocation.recorded import write_json, write_jsonl
from experiments.semantic_revocation.runner import Run


NOTEBOOK_REVISION = "669c046c4adbc56ee49c9672fdd30c54937ea062"
NOTEBOOK_SHA = "1772a3b8604f874974e06c47d2e2e1ebd268f7de6c11a5545f7187f75c35a19c"
SDK_REVISION = "567e4d458b59b83ac9b19088a43a2853094c6df1"
SDK_SHA = "afed32374786889539e06594aa618c6aa8b9f39db5334f39ec9aa29df15d4160"
SDK_DEFINITIONS = {"_Principal", "_canonical_principals", "_principal_list", "IntegrityLabel", "ConfidentialityLabel",
                   "ContentLabel", "combine_labels", "check_confidentiality_allowed"}
A0, B0, A1 = ("A", 0), ("B", 0), ("A", 1)
UNIVERSE = frozenset((A0, B0, A1))
PHASES = {"before_cut": (frozenset((A0, B0)), frozenset((A0, B0))),
          "after_cut": (frozenset((A0, B0)), frozenset((B0,))),
          "after_rotation": (UNIVERSE, frozenset((A1, B0)))}
PROFILES = {"P1": ("P1", False), "P2_without_continuation": ("P2", False), "P2_continue_A": ("P2", True)}
CHANNELS = ("memory-left", "memory-right")


def pinned_text(path, digest):
    source = path.read_bytes()
    if sha256(source).hexdigest() != digest:
        raise ValueError(f"Source differs from the reviewed revision: {path}")
    return source.decode("utf-8")


def load_primitives(notebook, sdk):
    cells = json.loads(pinned_text(notebook, NOTEBOOK_SHA))["cells"]
    cell, = (cell for cell in cells if cell.get("id") == "d01c3e45")
    parsed = ast.parse("".join(cell["source"]))
    definitions = [node for node in parsed.body if isinstance(node, ast.ClassDef)
                   and node.name in ("Lattice", "PowersetLattice")]
    math = {"ABC": ABC, "abstractmethod": abstractmethod, "Any": Any, "FrozenSet": FrozenSet,
            "Generic": Generic, "T": TypeVar("T")}
    exec(compile(ast.Module(definitions, []), str(notebook), "exec"), math)

    # Execute the reviewed definitions in isolation. The SDK feature decorator
    # and serialization base are unnecessary for these two pure operations.
    parsed = ast.parse(pinned_text(sdk, SDK_SHA))
    definitions = [node for node in parsed.body if isinstance(node, (ast.ClassDef, ast.FunctionDef))
                   and node.name in SDK_DEFINITIONS]
    constant, = (node for node in parsed.body if isinstance(node, ast.Assign)
                 and any(isinstance(target, ast.Name) and target.id == "PRINCIPAL_METADATA_KEY" for target in node.targets))
    for node in definitions:
        node.decorator_list = [d for d in node.decorator_list
                               if not (isinstance(d, ast.Call) and isinstance(d.func, ast.Name)
                                       and d.func.id == "experimental")]
    if {node.name for node in definitions} != SDK_DEFINITIONS:
        raise ValueError("Unexpected FIDES SDK declarations")
    future = ast.parse("from __future__ import annotations").body[0]
    namespace = {"__name__": __name__, "Enum": Enum, "dataclass": dataclass, "SerializationMixin": object,
                 "Any": Any, "cast": cast, "Mapping": Mapping, "Sequence": Sequence}
    isolated = ast.fix_missing_locations(ast.Module([future, constant, *definitions], []))
    exec(compile(isolated, str(sdk), "exec"), namespace)
    return math["PowersetLattice"], namespace


def subsets(atoms):
    ordered = sorted(atoms)
    return tuple(frozenset(atom for atom, include in zip(ordered, mask, strict=True) if include)
                 for mask in product((False, True), repeat=len(ordered)))


def principal(atom):
    root, epoch = atom
    return {"tenant_id": "releaserace-fixture", "user_id": f"{root}:{epoch}"}


def compare_case(lattice, sdk, profile, phase, stage, supports):
    policy, continuation = PROFILES[profile]
    issued, active = PHASES[phase]
    authorized = active | ({A0} if continuation and phase != "before_cut" else set())
    case = replace(CONTEXT_CASES["reference"], continued_use=continuation)
    requests = []
    for factory, arm in ((Run, "v2"), (FilteredIFCContextRun, "ifc")):
        run = factory(case, "primary", policy, arm, "fixture", SimpleNamespace(mode="mock"), None)
        run.active = set(active)
        run.flow.update(zip(CHANNELS, supports, strict=True))
        run.objects.update({name: f"synthetic memo {name}" for name in CHANNELS})
        request = run.new_prompt(stage, "config", CHANNELS)
        requests.append((request[1], request[3], request[4]))

    destination = lattice(frozenset(authorized), UNIVERSE)
    retained = [(channel, lattice(support, UNIVERSE)) for channel, support in zip(CHANNELS, supports, strict=True)
                if lattice(support, UNIVERSE).leq(destination)]
    combined = lattice.bottom(UNIVERSE)
    for _, label in retained:
        combined = combined.join(label)
    notebook_result = (tuple(channel for channel, _ in retained), combined.subset)

    level = sdk["ConfidentialityLabel"]
    key = sdk["PRINCIPAL_METADATA_KEY"]
    sdk_labels = {channel: sdk["ContentLabel"](confidentiality=level.USER_IDENTITY,
                                              metadata={key: [principal(atom) for atom in sorted(support)]})
                  if support else sdk["ContentLabel"]() for channel, support in zip(CHANNELS, supports, strict=True)}
    sdk_channels = tuple(channel for channel, label in sdk_labels.items()
                         if sdk["check_confidentiality_allowed"](label, level.USER_IDENTITY,
                                                                authorized_principals=[principal(a) for a in sorted(authorized)]))
    sdk_label = sdk["combine_labels"](*(sdk_labels[channel] for channel in sdk_channels))
    by_id = {principal(atom)["user_id"]: atom for atom in issued}
    sdk_support = frozenset(by_id[p["user_id"]] for p in sdk_label.metadata.get(key, ()))
    oracle_channels = tuple(channel for channel, support in zip(CHANNELS, supports, strict=True) if support <= authorized)
    oracle_support = frozenset().union(*(support for channel, support in zip(CHANNELS, supports, strict=True)
                                        if channel in oracle_channels))
    oracle = oracle_channels, oracle_support
    matches = {"same_v2_ifc_prompt": requests[0] == requests[1],
               "v2_matches_oracle": (requests[0][2], requests[0][1]) == oracle,
               "notebook_matches_oracle": notebook_result == oracle,
               "sdk_matches_oracle": (sdk_channels, sdk_support) == oracle}
    return {"profile": profile, "phase": phase, "prompt_stage": stage, "offered_support": supports,
            "authorized_atoms": authorized, "retained_channels": oracle_channels, "joined_support": oracle_support,
            **matches, "matches": all(matches.values())}


def run(notebook, sdk, output):
    lattice, primitives = load_primitives(notebook, sdk)
    output.mkdir(parents=True, exist_ok=False)
    registration = {"scope": "per-item filter and join on two explicit synthetic channels", "phases": PHASES,
                    "policies": PROFILES, "stages": ("original", "recovery"), "model_calls": 0,
                    "projection": "local epoch permissions supplied to the FIDES lattice or destination principal set",
                    "notebook_revision": NOTEBOOK_REVISION, "notebook_sha256": NOTEBOOK_SHA,
                    "sdk_revision": SDK_REVISION, "sdk_sha256": SDK_SHA}
    rows = [compare_case(lattice, primitives, profile, phase, stage, supports)
            for profile, phase, stage in product(PROFILES, PHASES, registration["stages"])
            for supports in product(subsets(PHASES[phase][0]), repeat=len(CHANNELS))]
    totals = Counter()
    for row in rows:
        totals.update(cases=1, matched=row["matches"], v2_ifc_same=row["same_v2_ifc_prompt"],
                      notebook_matches=row["notebook_matches_oracle"], sdk_matches=row["sdk_matches_oracle"])
    write_json(output / "registration.json", registration)
    write_jsonl(output / "runs.jsonl", rows)
    write_json(output / "summary.json", {**totals, "model_calls": 0})
    print(f"FIDES prompt-boundary comparison: {totals['matched']}/{totals['cases']} matches")
    return int(totals["matched"] != totals["cases"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--notebook", type=Path, required=True)
    parser.add_argument("--sdk", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    return run(args.notebook, args.sdk, args.output)


if __name__ == "__main__":
    raise SystemExit(main())
