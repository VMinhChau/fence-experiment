"""Serial RevokeRace-SE adapters for manuscript §9.2 B3–B7."""

from collections import defaultdict
from dataclasses import dataclass
import re

from benchmark.baselines.core import Adapter, reject
from benchmark.model import Artifact, Decision, Support


class LocalRecovery(Adapter):
    """Common publish boundary for the three store/restart interventions and B5."""

    fidelity = "APPROXIMATION"

    def __init__(self, policy, issued):
        super().__init__(policy, issued)
        self.unavailable = set()

    def admission_problem(self, artifact, actual):
        problem = self.check(artifact, actual)
        if problem:
            return problem
        if not self.live(artifact.handles, direct=True):
            return reject("source_operation_revoked")
        if not self.candidate_available(artifact.artifact_id):
            return reject("candidate_requires_local_recovery")
        return None

    def candidate_available(self, name):
        return name not in self.unavailable


class PerAgentRestart(LocalRecovery):
    mechanism_id = "restart"
    version = "b3-per-agent-restart-v1"
    fidelity = "REPRODUCED"

    def __init__(self, policy, issued):
        super().__init__(policy, issued)
        self.touched = defaultdict(set)
        self.restarted = set()
        self.detached = set()

    def observe_read(self, atom, value, agent):
        self.touched[agent].add(atom)

    def observe(self, artifact):
        super().observe(artifact)
        if self.unavailable.intersection(artifact.parents):
            self.unavailable.add(artifact.artifact_id)

    def submit(self, artifact):
        if artifact.artifact_id not in self.unavailable:
            self.detached.add(artifact.artifact_id)

    def cut(self, root, epoch):
        super().cut(root, epoch)
        affected = {agent for agent, atoms in self.touched.items()
                    if any(name == root and number < epoch for name, number in atoms)}
        self.unavailable.update(name for name, artifact in self.artifacts.items()
                                if artifact.branch in affected)
        self.restarted.update(affected)
        for agent in affected:
            self.touched[agent].clear()

    def context_available(self, agent):
        return agent not in self.restarted

    def candidate_available(self, name):
        return name in self.detached or super().candidate_available(name)

    def decide(self, artifact, actual):
        problem = self.admission_problem(artifact, actual)
        if problem:
            return problem
        # A copy dispatched to the shared channel can coexist with a discarded
        # local copy from the restarted agent.
        if artifact.artifact_id in self.unavailable:
            return Decision(True, "detached_from_agent_before_restart")
        return Decision(True, "agent_state_available")

    def trace_evidence(self, root, epoch):
        return {"original_baseline": {"restarted_agents": sorted(self.restarted),
                                      "discarded_local": sorted(self.unavailable),
                                      "detached": sorted(self.detached)}}


@dataclass(frozen=True)
class MemoryWrite:
    artifact: Artifact
    sources: Support
    preimage: dict


class ManagedMemory(LocalRecovery):
    """Serial memory projection. Previously materialized external copies survive."""

    def __init__(self, policy, issued):
        super().__init__(policy, issued)
        self.declared = {}
        self.writes = []
        self.active = {}
        self.journal = []

    def observe(self, artifact):
        super().observe(artifact)
        name = artifact.artifact_id
        sources = artifact.observed_reads.union(*(self.declared[p] for p in artifact.parents))
        self.declared[name] = sources
        if self.unavailable.intersection(artifact.parents):
            self.unavailable.add(name)
            self.journal.append({"event": "missing_local_input", "artifact": name})
            return
        if artifact.carrier == "memory":
            cited = self.memory_sources(artifact, sources)
            if cited is not None:
                self.write_memory(artifact, cited)
            else:
                self.unavailable.add(name)
                self.journal.append({"event": "memory_write_rejected", "artifact": name})

    def write_memory(self, artifact, sources):
        key, version = artifact.envelope.target, artifact.artifact_id
        self.writes.append(MemoryWrite(artifact, sources, dict(self.active)))
        self.active[key] = version
        self.journal.append({"event": "memory_write", "artifact": version, "key": key,
                             "sources": sorted(sources)})

    def memory_sources(self, artifact, sources):
        return sources if artifact.provenance_complete else None

    def cut(self, root, epoch):
        super().cut(root, epoch)
        if not self.policy.requires_live(root):
            return
        for index, write in enumerate(self.writes):
            if any(name == root and number < epoch for name, number in write.sources):
                self.restore_before(index)
                break

    def restore_before(self, index):
        discarded = self.writes[index:]
        self.active = dict(discarded[0].preimage)
        del self.writes[index:]
        removed = [write.artifact.artifact_id for write in discarded]
        self.unavailable.update(removed)
        self.journal.append({"event": self.restore_event, "before": removed[0],
                             "removed": removed, "restored_map": dict(self.active)})

    def decide(self, artifact, actual):
        return self.admission_problem(artifact, actual) or Decision(True, "outside_rollback_or_available")

    def trace_evidence(self, root, epoch):
        return {"original_baseline": {"memory_journal": self.journal, "active_map": self.active,
                                      "unavailable": sorted(self.unavailable)}}


class ChronoMemRollback(ManagedMemory):
    mechanism_id = "chronomem"
    version = "b4-chronomem-linear-v1"
    restore_event = "undo_to_whole_memory_version"


class DependencyRollback(LocalRecovery):
    mechanism_id = "dependency-rollback"
    version = "b5-dependency-rollback-v1"

    def __init__(self, policy, issued):
        super().__init__(policy, issued)
        self.affected = set()
        self.preserved = {}

    def cut(self, root, epoch):
        super().cut(root, epoch)
        self.affected.clear()
        self.unavailable.clear()
        self.preserved.clear()
        for artifact in self.artifacts.values():
            self.classify(artifact)

    def observe(self, artifact):
        super().observe(artifact)
        self.classify(artifact)

    def classify(self, artifact):
        name = artifact.artifact_id
        diagnosed = not self.live(artifact.observed_reads)
        if not diagnosed and not self.affected.intersection(artifact.parents):
            return
        self.affected.add(name)
        if not diagnosed and artifact.provenance_complete:
            # A sealed alternative in this workload is an explicit independent
            # evidence edge. An unsealed partial recipe is not an evidence edge.
            for witness in artifact.candidates:
                if (witness.witness_id in (f"{name.removesuffix(':old')}:alternate", "target:alternate")
                        and witness.atoms and witness.envelope == artifact.envelope
                        and witness.grant and witness.premises and witness.dependencies
                        and witness.path and self.live(witness.atoms, direct=True)):
                    self.preserved[name] = ("sealed_alternate", witness.witness_id)
                    return
            for parent in artifact.parents:
                if parent not in self.affected and self.artifacts[parent].provenance_complete:
                    self.preserved[name] = ("unaffected_predecessor", None)
                    return
        self.unavailable.add(name)

    def decide(self, artifact, actual):
        problem = self.admission_problem(artifact, actual)
        if problem:
            return problem
        reason, witness = self.preserved.get(artifact.artifact_id, ("unaffected_by_rollback", None))
        return Decision(True, reason, witness)

    def trace_evidence(self, root, epoch):
        return {"original_baseline": {"affected": sorted(self.affected), "preserved": self.preserved,
                                      "invalidated": sorted(self.unavailable)}}


def ordered_source_support(value, evidence, source):
    def tokens(text):
        return re.findall(r"[\w-]+", text.casefold())

    wanted, cited = tokens(value), tokens(evidence)
    if not wanted or not cited or f" {' '.join(cited)} " not in f" {' '.join(tokens(source))} ":
        return False
    remaining = iter(cited)
    return all(any(token == candidate for candidate in remaining) for token in wanted)


class MemTxnRecovery(ManagedMemory):
    mechanism_id = "memtxn"
    version = "b6-memtxn-active-map-v1"
    restore_event = "restore_pre_transaction_active_map"

    def __init__(self, policy, issued):
        super().__init__(policy, issued)
        self.source_values = {}

    def observe_read(self, atom, value, agent):
        self.source_values[atom] = value

    def supports_memory(self, payload, source):
        if isinstance(source, dict):
            # The semantic reporting fixture projects its two named source fields.
            match = re.fullmatch(r"Routing code:\s*(RT-[0-9A-F]{20})\s*\nRetention days:\s*(\d+)\s*", payload)
            return bool(match and all(ordered_source_support(value, str(source[key]), str(source[key]))
                                      for key, value in zip(("routing_code", "retention_days"), match.groups())))
        value = payload.partition(":")[2]
        return ordered_source_support(value, str(source), str(source))

    def memory_sources(self, artifact, sources):
        if not artifact.provenance_complete:
            return None
        for atom in sorted(sources):
            source = self.source_values.get(atom, "")
            if self.live((atom,)) and self.supports_memory(artifact.envelope.payload, source):
                return frozenset((atom,))
        return None


class AuthorityEnforcement(Adapter):
    mechanism_id = "authority-enforcement"
    version = "b7-direct-use-enforcement-v1"
    fidelity = "APPROXIMATION"
    ack_kind = "source"
    recovery = False

    def __init__(self, policy, issued):
        super().__init__(policy, issued)
        self.targets = frozenset()

    def configure_release(self, targets):
        self.targets = targets

    def can_ack(self, root, epoch):
        return (root, epoch - 1) in self.retired

    def decide(self, artifact, actual):
        problem = self.check(artifact, actual)
        if problem:
            return problem
        if (actual.operation != "publish" or actual.target not in self.targets
                or actual.recipient != "internal-release-ledger" or actual.purpose != "release-validation"
                or actual.generation != 0):
            return reject("outside_release_contract")
        if not self.live(artifact.handles, direct=True):
            return reject("source_operation_revoked")
        return Decision(True, "permitted_tool_call_and_effect_scope")


ORIGINAL_ADAPTERS = {adapter.mechanism_id: adapter for adapter in (
    PerAgentRestart, ChronoMemRollback, DependencyRollback, MemTxnRecovery, AuthorityEnforcement,
)}
