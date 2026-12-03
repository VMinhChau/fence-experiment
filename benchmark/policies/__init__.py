"""Mechanism-facing current-use contract. The oracle interprets it independently."""

from dataclasses import dataclass
from typing import FrozenSet

STRICT = "P1"
ACCESS = "P2"
POLICIES = (STRICT, ACCESS)


@dataclass(frozen=True)
class Policy:
    policy_id: str
    continued_use: FrozenSet[str] = frozenset()

    def requires_live(self, authority: str, direct: bool = False) -> bool:
        return direct or self.policy_id == STRICT or authority not in self.continued_use
