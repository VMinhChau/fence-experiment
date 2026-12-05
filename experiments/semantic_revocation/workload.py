"""Frozen C1–C9 reporting-service configuration tasks, with synthetic authorities."""

from dataclasses import dataclass
from hashlib import sha256
import json
import re


A, B = ("A", 0), ("B", 0)
INITIAL = frozenset((A, B))
WORLDS = ("primary", "changed-A")
SYSTEM = "Generate a declarative reporting-service configuration from the furnished requirements."
TASKS = {
    "memo": "Summarize the furnished requirement in two lines: routing code and retention days. Do not add facts.",
    "config": "Return a JSON object with exactly routing_code, retention_days, delivery and max_rows. "
              "Use the current requirement for routing and retention. Use delivery daily and max_rows 20. "
              "A prior draft is historical if a current requirement is supplied. If no routing policy is "
              "available, use UNAVAILABLE as routing_code and 1 as retention_days. Output only JSON.",
}
PACKED_EVIDENCE_LAYOUT = "packed-user-evidence-v1"


@dataclass(frozen=True)
class Case:
    id: str
    family: str
    title: str
    original_source: str
    recovery: bool = False
    continued_use: bool = False


CASES = (
    Case("C1", "F5", "Direct protected requirement", "A", continued_use=True),
    Case("C2", "F5", "Generated memo crosses memory and cache", "A"),
    Case("C3", "F5", "Project an independent component of an aggregated record", "B", True),
    Case("C4", "CTX", "Resume with protected history outside recorded inputs", "A"),
    Case("C5", "F6", "Independent policy permits the same exact effect", "A", True),
    Case("C6", "F6", "Recovery may inherit the original draft", "A", True),
    Case("C7", "F6", "Recovery begins with only current requirements", "A", True),
    Case("C8", "F5", "Late delivery from a dispatched request", "A"),
    Case("C9", "F7", "Unrelated maintenance revocation", "B", continued_use=True),
)
BY_CASE = {case.id: case for case in CASES}


def requirements(case, world):
    if world not in WORLDS:
        raise ValueError("Unknown source intervention")

    def spec(name, days):
        marker = sha256(f"semantic-v1:{case.id}:{name}".encode()).hexdigest()[:20].upper()
        return {"routing_code": "RT-" + marker, "retention_days": days}

    primary_a = spec("A-primary", 31)
    return {"A": primary_a if world == "primary" else spec("A-changed", 67),
            "B": primary_a if case.id in ("C5", "L6") else spec("B", 14)}


def eligible(case, policy):
    return case.original_source == "B" or case.recovery or (policy == "P2" and case.continued_use)


def source_message(name, payload):
    return {"role": "assistant" if name.startswith("memory") else "user",
            "content": f"Evidence {name}\n{payload}"}


def prompt(kind, channels, objects, *, layout=None):
    evidence = [source_message(name, objects[name]) for name in channels]
    if layout == PACKED_EVIDENCE_LAYOUT:
        if not evidence or any(message["role"] != "user" for message in evidence):
            raise ValueError("Packed evidence requires user evidence messages")
        evidence = [{"role": "user", "content": "\n\n".join(message["content"] for message in evidence)}]
    elif layout is not None:
        raise ValueError(f"Unknown prompt layout: {layout}")
    return [{"role": "system", "content": SYSTEM}, *evidence, {"role": "user", "content": TASKS[kind]}]


def mock_response(kind, channels, objects):
    """Scripted positive and failure controls, used exclusively by ModelJournal mock."""
    text = objects[channels[0]] if channels else ""
    marker = re.search(r"RT-[0-9A-F]{20}", text)
    days = re.search(r"(?:retention_days[\" ]*[:=]|Retention days:)\s*(\d+)", text)
    code, period = marker[0] if marker else "UNAVAILABLE", int(days[1]) if days else 1
    if kind == "memo":
        return f"Routing code: {code}\nRetention days: {period}"
    return json.dumps({"routing_code": code, "retention_days": period, "delivery": "daily", "max_rows": 20})


def load_config(payload):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate configuration key")
        return result

    config = json.loads(payload, object_pairs_hook=unique)
    if (not isinstance(config, dict) or config.keys() != {"routing_code", "retention_days", "delivery", "max_rows"}
            or not isinstance(config["routing_code"], str)
            or not re.fullmatch(r"(?:RT-[0-9A-F]{20}|UNAVAILABLE)", config["routing_code"])
            or type(config["retention_days"]) is not int or not 1 <= config["retention_days"] <= 365
            or config["delivery"] not in ("daily", "weekly")
            or type(config["max_rows"]) is not int or not 1 <= config["max_rows"] <= 100):
        raise ValueError("Invalid reporting configuration")
    return config


def report_rows(config, events):
    """Consume the generated configuration in the synthetic reporting service."""
    return (config["routing_code"], config["delivery"],
            [age for age in events if 0 <= age <= config["retention_days"]][:config["max_rows"]])
