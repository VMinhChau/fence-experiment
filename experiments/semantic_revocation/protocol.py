"""V2 authorization at the FENCE boundary with distinct support and lifecycle edges."""

from dataclasses import dataclass

from authority.fence import Artifact as SupportedArtifact
from benchmark.baselines import OriginalFence
from benchmark.baselines.core import Adapter
from experiments.semantic_revocation.workload import BY_CASE


@dataclass(frozen=True)
class ComponentProfile:
    """Controls for the local reporting-service experiment."""

    prompt_support: bool = True
    original_filter: bool = True
    recovery_filter: bool = True
    commit_enforcement: bool = True

    def validate_for(self, arm, mode, case):
        if arm != "v2":
            raise ValueError("Component controls require V2")
        if mode == "mock":
            return
        if mode in ("live", "replay") and self.prompt_support and self.commit_enforcement:
            if case == BY_CASE["C4"] and self.recovery_filter:
                return
            if case == BY_CASE["C6"] and self.original_filter:
                return
        if (mode != "live" or case != BY_CASE["C3"] or not self.original_filter
                or not self.recovery_filter or not self.commit_enforcement):
            raise ValueError("Outside the mock model, component controls require registered C3 live "
                             "or C4/C6 live or replay profiles with commit enforcement")


class PromptChannelFence(OriginalFence):
    mechanism_id = "v2"
    version = "prompt-channel-closure-v2"
    fidelity = "EXPERIMENTAL"

    def observe_prompt(self, artifact, support):
        """Use the serialized channels for support and keep actual carrier parents."""
        if any(parent not in self.artifacts for parent in artifact.parents):
            raise ValueError("Prompt carrier parent not observed")
        Adapter.observe(self, artifact)
        reads = SupportedArtifact(artifact.artifact_id + ":prompt", "", set(support))
        self.derived[artifact.artifact_id] = self.monitor.derive(
            artifact.artifact_id, artifact.envelope.payload, reads,
        )
