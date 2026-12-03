"""V2 authorization at the FENCE boundary with distinct support and lifecycle edges."""

from authority.fence import Artifact as SupportedArtifact
from benchmark.baselines import OriginalFence
from benchmark.baselines.core import Adapter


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
