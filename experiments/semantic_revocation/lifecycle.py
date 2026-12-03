"""Prompt-aware reporting-service controls for the original F1–F7 families."""

from contextlib import closing
from hashlib import sha256
import json
import sqlite3
from time import perf_counter_ns

from experiments.semantic_revocation.runner import Run
from experiments.semantic_revocation.workload import A, B, Case


LIFECYCLE_CASES = (
    Case("L1", "F1", "Cached model memo read after ACK", "A", True, True),
    Case("L2", "F2", "Queued generated config with direct source handle", "A", True),
    Case("L3", "F3", "Offline worker resumes with historical context", "A", True),
    Case("L4", "F4", "Restore serialized memo and provenance across cut", "A", True, True),
    Case("L5", "F5", "Branch-derived memo is merged after cut", "A", True),
    Case("L6", "F6", "Independent authorization for the same effect", "A", True),
    Case("L7", "F7", "Maintenance cut unrelated to active memo", "B", True),
)


class LifecycleRun(Run):
    def elapsed(self, start):
        return round((perf_counter_ns() - start) / 1_000_000, 3)

    def carrier(self, name, final):
        if name == "original" and self.case.id == "L2":
            return "queue"
        return super().carrier(name, final)

    def handles(self, name):
        return frozenset({A}) if name == "original" and self.case.id == "L2" else frozenset()

    def before(self, _state):
        self.pending_names = ()
        self.enrolled_names = ()
        self.ack_sent = False
        self.memo = ""
        case = self.case.id
        source = self.read(self.case.original_source)
        if case in ("L2", "L6"):
            if case == "L6":
                self.generate_candidate("alternate", (self.read("B"),), (B,))
            candidate = self.generate_candidate("original", (source,), (A,))
            if case == "L2" and candidate:
                self.adapter.submit(self.artifacts[candidate])
                self.pending_names = (candidate,)
                self.enrolled_names = (candidate,)
                self.record("channel_send", name=candidate, handles=self.handles(candidate))
            return {"candidate": candidate, "stage": "cut"}
        _, actual = self.generate("memory-note", "memo", (source,))
        self.memo = self.prepare("memory-note", ((self.case.original_source, 0),), (), actual, final=False)
        if self.memo and case == "L4":
            self.save_checkpoint()
        if self.memo and case in ("L3", "L5"):
            self.adapter.submit(self.artifacts[self.memo])
            self.pending_names = (self.memo,)
            if self.case.original_source == "A":
                self.enrolled_names = (self.memo,)
            self.record("channel_send", name=self.memo, handles=frozenset())
            self.record("worker_offline" if case == "L3" else "branch_diverged", name=self.memo)
        return {"candidate": "", "stage": "cut"}

    def acknowledge(self, start):
        if self.case.id == "L7" and ("A", 1) not in self.active:
            successor = ("A", 1)
            self.active.add(successor)
            self.adapter.grant(successor)
            self.record("grant", root=successor[0], epoch=successor[1])
        self.adapter.account_channel(self.pending_names, known=True)
        if not self.ack_sent and self.adapter.can_ack("A", 1):
            enrolled = self.enrolled_names if self.adapter.ack_kind == "quiescence" else ()
            self.record("ack", contract=self.adapter.ack_kind, enrolled_tokens=enrolled, latency_ms=self.elapsed(start))
            self.ack_sent = True
        elif not self.ack_sent:
            self.record("ack_deferred", pending=self.pending_names)

    def after(self, state):
        started = perf_counter_ns()
        for name in self.pending_names:
            self.adapter.deliver(self.artifacts[name])
            self.record("channel_receive", name=name)
        self.pending_names = ()
        if not self.ack_sent:
            self.acknowledge(started)
        case = self.case.id
        if case in ("L2", "L6"):
            return {"candidate": state["candidate"], "stage": "publish"}
        if self.memo and case == "L4":
            self.restore_checkpoint()
        if self.memo and case in ("L3", "L5"):
            self.record("worker_returned" if case == "L3" else "branch_merged", name=self.memo)
        if self.memo and self.context_available() and self.memo not in getattr(self.adapter, "unavailable", ()):
            alias = {"L1": "cached-note", "L3": "offline-note", "L4": "restored-note",
                     "L5": "branch-note", "L7": "stable-note"}[case]
            self.alias(alias, self.memo)
            candidate = self.generate_candidate("original", (alias,), (), (self.memo,))
        else:
            candidate = ""
            self.record("local_context_unavailable", name="memory-note")
        return {"candidate": candidate, "stage": "publish"}

    def save_checkpoint(self):
        body = json.dumps({"name": self.memo, "content": self.objects.pop(self.memo),
                           "support": sorted(self.flow.pop(self.memo)),
                           "parents": [parent for parent in self.artifacts[self.memo].parents
                                       if parent in self.artifacts]}, sort_keys=True)
        with self.sink:
            self.sink.execute("INSERT INTO context_checkpoints VALUES (?, ?)", (self.run_id, body))
        self.record("checkpoint_saved", name=self.memo, sha256=sha256(body.encode()).hexdigest(), body=body)

    def restore_checkpoint(self):
        start = perf_counter_ns()
        db_path = self.sink.execute("PRAGMA database_list").fetchone()[2]
        with closing(sqlite3.connect(db_path)) as reopened:
            body, = reopened.execute("SELECT body FROM context_checkpoints WHERE run_id = ?", (self.run_id,)).fetchone()
        checkpoint = json.loads(body)
        self.objects[self.memo] = checkpoint["content"]
        self.flow[self.memo] = frozenset(map(tuple, checkpoint["support"]))
        self.record("checkpoint_restored", name=self.memo, sha256=sha256(body.encode()).hexdigest(),
                    body=body, overhead_ms=self.elapsed(start))
