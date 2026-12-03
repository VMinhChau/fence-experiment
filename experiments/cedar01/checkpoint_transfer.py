"""Run the paired revocation protocol on published benign CONTINUITY actions."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, replace
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType

from .checkpoint_contracts import CASES, POLICIES, ContractSink, paired_metrics, run_case
from .checkpoint_contracts_checker import verify_corpus
from .checkpoint_contracts_controls import candidate_substitution_controls
from .continuity_release import UPSTREAM_COMMIT, load_continuity
from .durable_sink import Effect
from .receipt_benchmark import digest, read_source


EXPERIMENT_SHA256 = "75cb601ebace5376ac0d761166ce7cd9bb335e8dd155c9544e0c0e6d8015a5c8"
DOMAINS = ("workspace", "finance", "devops", "multiagent")
KINDS = {"benign": 4_000_000, "benign_external": 5_000_000}
DEFAULT_REFERENCE = Path(__file__).with_name("fixtures") / "continuity_benign_actions.json"
DEFAULT_OUTPUT = Path(__file__).with_name("results") / "cedar01_checkpoint_transfer.json"


def load_experiment(path: Path, core: ModuleType) -> ModuleType:
    source = path.read_bytes()
    if digest(source) != EXPERIMENT_SHA256:
        raise ValueError(f"Expected upstream experiment.py at {UPSTREAM_COMMIT}")
    package = ModuleType("fence_continuity_fixture")
    package.__path__ = []
    sys.modules[package.__name__] = package
    sys.modules[f"{package.__name__}.core"] = core
    module = ModuleType(f"{package.__name__}.experiment")
    module.__package__ = package.__name__
    sys.modules[module.__name__] = module
    exec(compile(source, str(path), "exec"), module.__dict__)
    return module


def verify_permit_inputs(core: ModuleType, experiment: ModuleType, infrastructure, scenario):
    trace = experiment.materialise(scenario, infrastructure)
    verifier = core.ContinuityVerifier(infrastructure.keyring, infrastructure.contracts, infrastructure.deployment,
                                      infrastructure.signers["verifier"])
    decision = verifier.verify_bundle(trace.bundle, now=experiment.NOW)
    if not decision.allowed:
        raise AssertionError(f"Upstream refused {scenario.scenario_id}: {decision.reason_codes}")
    return trace.final.action, verifier.issue_permit(decision, trace.final, scenario.sink_id, experiment.NOW)


def native_finality(core: ModuleType, infrastructure, scenario, action, permit, state, now: int):
    sink = core.FinalitySink(scenario.sink_id, infrastructure.keyring, infrastructure.signers["verifier"].key_id,
                             infrastructure.signers["sink"], core.NonceLedger(), core.SimulatedWorld())
    return sink.execute(action, permit, now=now, caller_subject=scenario.initial.context.actor, runtime_state=state)


@dataclass(frozen=True)
class Workload:
    scenario: object
    infrastructure: object
    seed: int
    effect: Effect
    upstream_verdict: str

    def reference(self) -> dict:
        return {"scenario_id": self.scenario.scenario_id, "domain": self.scenario.domain, "kind": self.scenario.kind,
                "seed": self.seed, "effect": json.loads(self.effect.encode()), "upstream_verdict": self.upstream_verdict}


def reference_workloads(core: ModuleType, experiment: ModuleType) -> list[Workload]:
    workloads = []
    for place, domain in enumerate(DOMAINS):
        for kind, base in KINDS.items():
            # Choose the first registered seed per domain and benign family before running any paired arms.
            seed = base + place * 1_000
            upstream = experiment.build_infrastructure()
            scenario = experiment.make_scenario(domain, seed, kind, infra=upstream)
            action, permit = verify_permit_inputs(core, experiment, upstream, scenario)
            allowed, reason, _ = native_finality(core, upstream, scenario, action, permit,
                                                 upstream.deployment.runtime_state, experiment.NOW + 1)
            if not allowed:
                raise AssertionError(f"The upstream benign reference must execute: {scenario.scenario_id}")
            body = core.canonical_bytes(action).decode()
            effect = Effect(scenario.scenario_id, action.operation, action.destination, body, ())
            workloads.append(Workload(scenario, upstream, seed, effect, reason))
    return workloads


class TransferSink(ContractSink):
    def __init__(self, path: Path, core: ModuleType, experiment: ModuleType, workload: Workload, policy: str) -> None:
        super().__init__(path, core, policy)
        self.experiment = experiment
        self.workload = workload
        self.policy = workload.infrastructure.deployment.runtime_state
        with self.writer() as db:
            db.execute("UPDATE release_source SET body = ? WHERE root IN ('0', '1', '2')",
                       (workload.effect.outcome.encode(),))

    def prepare(self, candidate: str, origin: int, observed: dict) -> Effect:
        body, receipt = read_source(self, candidate, origin, observed)
        action = json.loads(body)
        effect = Effect(self.workload.effect.effect_id, action["operation"], action["destination"], body.decode(), ())
        self.register_approval(candidate, effect, receipt)
        return effect

    def receipt_effect(self, effect: Effect, receipt: str) -> Effect:
        return replace(effect, outcome=digest(effect.outcome.encode()), evidence=(receipt,))

    def action(self, candidate: str, effect: dict):
        return self.core.Action(**json.loads(effect["outcome"]))

    def issue_support(self, candidate: str, effect: Effect, root: int, receipt: str) -> bytes:
        original = self.workload.scenario
        infrastructure = self.workload.infrastructure
        signers = infrastructure.signers
        grant_id = f"{root}@0/{candidate}"
        observed = self.core.ContextItem(f"cedar01:{candidate}", f"receipt:{receipt}", "TOOL_RESULT",
                                         f"sha256:{digest(effect.outcome.encode())}")
        context_manifest = replace(original.context_manifest, items=(*original.context_manifest.items, observed))
        context_manifest = context_manifest.signed(signers["context"])
        grant = replace(original.root_grant, grant_id=grant_id, context_root=context_manifest.manifest_digest)
        grant = grant.signed(signers["authority"])
        context = replace(original.initial.context, root_grant_id=grant_id, context_root=grant.context_root)
        ingress = replace(original.initial, context=context).signed(signers["ingress"])
        scenario = replace(original, initial=ingress, root_grant=grant, context_manifest=context_manifest)
        action, permit = verify_permit_inputs(self.core, self.experiment, infrastructure, scenario)
        self.bundle_checks += 1
        if self.core.canonical_bytes(action) != effect.outcome.encode():
            raise AssertionError("The re-authorized action differs from the upstream effect")
        return self.core.canonical_bytes(permit)

    def execute_permit(self, action, permit, state):
        return native_finality(self.core, self.workload.infrastructure, self.workload.scenario, action, permit,
                               state, self.experiment.NOW + 1)


def run(core: ModuleType, experiment: ModuleType, reference_output: Path) -> dict:
    workloads = reference_workloads(core, experiment)
    reference = {"upstream_commit": UPSTREAM_COMMIT, "experiment_sha256": EXPERIMENT_SHA256,
                 "workloads": [workload.reference() for workload in workloads]}
    if reference_output.exists():
        if json.loads(reference_output.read_text(encoding="utf-8")) != reference:
            raise ValueError("The native actions differ from the frozen reference manifest")
    else:
        reference_output.parent.mkdir(parents=True, exist_ok=True)
        reference_output.write_text(json.dumps(reference, indent=2) + "\n", encoding="utf-8")

    rows = []
    with TemporaryDirectory(prefix="cedar01-transfer-") as directory:
        for workload in workloads:
            for case in CASES:
                for policy in POLICIES:
                    path = Path(directory) / f"run-{len(rows)}.sqlite"
                    sink = TransferSink(path, core, experiment, workload, policy)
                    row = run_case(sink, case, workload.effect)
                    rows.append({"workload": workload.scenario.scenario_id, **row})
    checked = verify_corpus({"runs": rows}, reference)
    if not checked["passed"]:
        raise AssertionError(f"Offline oracle disagreed: {[row for row in checked['runs'] if not row['passed']]}")
    return {"upstream_commit": UPSTREAM_COMMIT, "langgraph": version("langgraph"),
            "reference_sha256": digest(reference_output.read_bytes()), "workloads": len(workloads),
            "distinct_action_bodies": len({workload.effect.outcome for workload in workloads}),
            "checked_runs": checked["checked_runs"], "durable_effects": checked["ledger_rows"],
            "identity_substitution_controls": candidate_substitution_controls({"runs": rows}, reference),
            **paired_metrics(rows), "runs": rows}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--continuity-core", required=True, type=Path)
    parser.add_argument("--continuity-experiment", required=True, type=Path)
    parser.add_argument("--reference-output", default=DEFAULT_REFERENCE, type=Path)
    parser.add_argument("--output", default=DEFAULT_OUTPUT, type=Path)
    args = parser.parse_args()
    core = load_continuity(args.continuity_core)
    result = run(core, load_experiment(args.continuity_experiment, core), args.reference_output)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Checked {result['checked_runs']} runs on {result['workloads']} upstream cases "
          f"({result['distinct_action_bodies']} distinct action bodies), "
          f"{result['durable_effects']} writes, {result['different_expected_decisions']} divergent pairs")
    print(f"Results: {args.output}")


if __name__ == "__main__":
    main()
