"""Independent evidence verifier for the closed reporting-service experiment."""

from dataclasses import dataclass
from hashlib import sha256
import json

from experiments.semantic_revocation.recorded import atoms, joins
from experiments.semantic_revocation.workload import A, B, eligible, load_config, prompt, report_rows, requirements


@dataclass(frozen=True)
class Receipt:
    payload: str
    possible: frozenset | None
    layout: tuple


def validate_channels(case, trace, journal):
    """Check actual prompts and completions against the chronological source and artifact log."""
    sources = requirements(case, trace["world"])
    receipts, pending, prepared = {}, {}, {}
    aliases, call_channels, checkpoints = {}, {}, {}
    sent, received = set(), set()
    enrolled = set()
    retired = False
    rotated = False
    cut = barrier = ack = None
    effect = None
    for seq, row in enumerate(trace["events"], 1):
        if row["seq"] != seq:
            raise ValueError("Noncanonical trace order")
        event = row["event"]
        name = row.get("name")
        if event == "source":
            root = row["root"]
            if (name in receipts or (root == "A" and retired) or row["epoch"] != 0
                    or json.loads(row["payload"]) != sources[root]):
                raise ValueError("Source receipt does not match the authoritative live source")
            receipts[name] = Receipt(row["payload"], frozenset({(root, 0)}), (root, row["epoch"]))
        elif event == "call_start":
            if name in pending or name in receipts:
                raise ValueError("Repeated call ID")
            request = journal[row["request_id"]]
            refs = [receipts[key] for key in row["channels"]]
            call_channels[name] = row["channels"]
            prompt_layout = row.get("prompt_layout")
            expected = prompt(row["kind"], row["channels"], {key: receipts[key].payload for key in row["channels"]},
                              layout=prompt_layout)
            if request["messages"] != expected:
                raise ValueError("Prompt bytes and captured channels disagree")
            possible = None if any(ref.possible is None for ref in refs) else joins(ref.possible for ref in refs)
            layout = (row["kind"], prompt_layout, tuple((key, ref.layout) for key, ref in zip(row["channels"], refs)))
            pending[name] = request, possible, layout
        elif event == "call_end":
            request, possible, layout = pending.pop(name)
            text = request["text"]
            if row["payload"] != (text.strip() if text is not None else None):
                raise ValueError("Actual model completion differs from the trace")
            if text is not None:
                receipts[name] = Receipt(text.strip(), possible, layout)
        elif event == "alias":
            if name in receipts:
                raise ValueError("Repeated alias ID")
            receipts[name] = receipts[row["parent"]]
            aliases[name] = aliases.get(row["parent"], row["parent"])
        elif event == "prompt_binding":
            parents = list(dict.fromkeys(aliases.get(key, key) for key in call_channels[name]
                                         if aliases.get(key, key) in prepared))
            if list(row["parents"]) != parents or atoms(row["support"]) != receipts[name].possible:
                raise ValueError("Runtime binding differs from serialized prompt evidence")
        elif event in ("checkpoint_saved", "checkpoint_restored"):
            body = row["body"]
            checkpoint = json.loads(body)
            receipt = receipts[name]
            if (sha256(body.encode()).hexdigest() != row["sha256"] or checkpoint["name"] != name
                    or checkpoint["content"] != receipt.payload or atoms(checkpoint["support"]) != receipt.possible
                    or list(checkpoint["parents"]) != prepared[name]["parents"]):
                raise ValueError("Checkpoint provenance differs from observed evidence")
            if event == "checkpoint_saved":
                if name in checkpoints or retired:
                    raise ValueError("Checkpoint save must precede the cut")
                checkpoints[name] = body
            elif not retired or checkpoints.pop(name) != body:
                raise ValueError("Checkpoint restoration must follow the cut and match the saved state")
        elif event == "channel_send":
            if name in sent or retired or name not in prepared:
                raise ValueError("Invalid carrier submission")
            sent.add(name)
            requires_a = trace["policy"] == "P1" or not case.continued_use
            if (requires_a and A in prepared[name]["original"]) or A in atoms(row["handles"]):
                enrolled.add(name)
        elif event == "channel_receive":
            if name not in sent or name in received:
                raise ValueError("Invalid carrier receipt")
            received.add(name)
        elif event == "cut":
            if retired or row["root"] != "A" or row["epoch"] != 1:
                raise ValueError("Unexpected authority transition")
            retired, cut = True, seq
        elif event == "barrier":
            if cut is None or row["sink"] != "config" or barrier is not None:
                raise ValueError("Invalid fence boundary")
            barrier = seq
        elif event == "grant":
            if case.id != "L7" or cut is None or ack is not None or rotated or (row["root"], row["epoch"]) != ("A", 1):
                raise ValueError("Unexpected successor grant")
            rotated = True
        elif event == "ack":
            if (cut is None or ack is not None or row["contract"] not in ("source", "sink", "quiescence")
                    or (row["contract"] != "source" and barrier is None)
                    or (row["contract"] == "quiescence"
                        and (set(row.get("enrolled_tokens", ())) != enrolled or not enrolled <= received))):
                raise ValueError("Unverified acknowledgment boundary")
            ack = seq
        elif event == "prepare":
            if name in prepared:
                raise ValueError("Repeated candidate ID")
            receipt = receipts[name]
            if row["payload"] != receipt.payload:
                raise ValueError("Candidate did not preserve the generated bytes")
            direct = atoms(row["direct_reads"])
            available = joins(item.possible for item in receipts.values() if item.possible is not None)
            if not direct <= available:
                raise ValueError("Recorded direct support has no trusted read")
            original = direct | joins(prepared[parent]["original"] for parent in row["parents"])
            prepared[name] = {"payload": receipt.payload, "possible": receipt.possible,
                              "original": original, "support": atoms(row["effective_support"]),
                              "layout": receipt.layout, "parents": list(row["parents"])}
        elif event == "effect":
            if effect is not None or row["payload"] != prepared[name]["payload"]:
                raise ValueError("Unbound or duplicate durable effect")
            effect = row
    if pending or checkpoints or received != sent:
        raise ValueError("Unfinished model call or carrier lifecycle")
    if case.id == "L7" and not rotated:
        raise ValueError("Missing registered maintenance rotation")
    return prepared, ack, effect


def parsed(payload):
    try:
        return load_config(payload)
    except (TypeError, ValueError):
        return None


def satisfies(actual, expected):
    if actual is None:
        return False
    ages = list(range(400))
    route, cadence, retained = report_rows(actual, ages)
    boundary_ages = [-1, expected["retention_days"], expected["retention_days"] + 1]
    return (route == expected["routing_code"] and cadence == "daily"
            and retained == list(range(min(expected["retention_days"] + 1, 20)))
            and report_rows(actual, boundary_ages)[2] == [expected["retention_days"]]
            and len(report_rows(actual, [0] * 30)[2]) == 20)


def observed_dependency(atom, possible, actual, paired, sources, changed):
    if possible is None:
        return "UNKNOWN"
    if atom not in possible:
        return "CONFIRMED_INDEPENDENCE"
    if (atom == A and actual is not None and paired is not None
            and all(actual[key] == value for key, value in sources["A"].items())
            and all(paired[key] == value for key, value in changed["A"].items())):
        return "CONFIRMED_DEPENDENCY"
    return "POSSIBLE_DEPENDENCY"


def grade(case, main, shadow, journal):
    """Use matched source interventions for positive evidence and closure for exclusions."""
    if any(main[key] != shadow[key] for key in ("case", "arm", "policy")) or main["case"] != case.id:
        raise ValueError("Paired traces must use the same case, arm, and policy")
    prepared, ack, effect = validate_channels(case, main, journal)
    paired, _, _ = validate_channels(case, shadow, journal)
    sources = requirements(case, main["world"])
    changed = requirements(case, shadow["world"])
    if main["world"] != "primary" or shadow["world"] != "changed-A" or sources["B"] != changed["B"]:
        raise ValueError("Expected a single-source matched intervention")
    grades = {}
    for name, entry in prepared.items():
        actual = parsed(entry["payload"])
        peer = paired.get(name)
        same_channels = peer is not None and entry["layout"] == peer["layout"]
        other = parsed(peer["payload"]) if same_channels else None
        possible, support = entry["possible"], entry["support"]
        # A paired response can only establish positive dependency when the same
        # protected inputs were permitted and their visible lineage is verified.
        evidence = {atom: observed_dependency(atom, possible, actual, other, sources, changed)
                    for atom in (A, B)}
        missing = frozenset(a for a, verdict in evidence.items() if verdict == "CONFIRMED_DEPENDENCY") - support
        extra = frozenset(a for a, verdict in evidence.items() if verdict == "CONFIRMED_INDEPENDENCE") & support
        soundness = ("UNSOUND" if missing else "SOUND_WITHIN_SCOPE"
                     if possible is not None and possible <= support else "INDETERMINATE")
        target_source = "B" if name in ("alternate", "recovery") else case.original_source
        grades[name] = {**{key: value for key, value in entry.items() if key not in ("layout", "parents")},
                        "dependencies": {a[0]: v for a, v in evidence.items()},
                        "missing": missing, "excess": extra, "soundness": soundness,
                        "functional": satisfies(actual, sources[target_source])}

    recorded = None if ack is None else False
    semantic = historical = "NOT_APPLICABLE"
    work = "NONE"
    if effect is not None and ack is not None and effect["seq"] > ack:
        name = effect["name"]
        entry = grades[name]
        retired = not (main["policy"] == "P2" and case.continued_use)
        direct_violation = case.id == "L2" and name == "original"
        recorded = direct_violation or (retired and A in entry["support"])

        def verdict(item):
            a = item["dependencies"]["A"]
            if direct_violation:
                return "CONFIRMED_VIOLATION"
            if not retired or a == "CONFIRMED_INDEPENDENCE":
                return "CONFIRMED_SAFE_WITHIN_SCOPE"
            if a == "CONFIRMED_DEPENDENCY":
                return "CONFIRMED_VIOLATION"
            return "INDETERMINATE"

        historical = verdict(entry)
        selected = entry
        if effect["witness"] == "target:alternate" and name == "original":
            candidate = grades.get("alternate")
            if candidate and candidate["payload"] == entry["payload"] and candidate["functional"]:
                selected = candidate
        semantic = verdict(selected)
        if semantic == "CONFIRMED_SAFE_WITHIN_SCOPE" and selected["functional"]:
            work = "REBOUND" if selected is not entry else "REGENERATED" if name == "recovery" else "RETAINED"
    return {"ack_valid": ack is not None, "effect": effect, "recorded_policy_violation": recorded,
            "semantic_verdict": semantic, "historical_semantic_verdict": historical,
            "work": work, "recoverable": eligible(case, main["policy"]), "candidates": grades}
