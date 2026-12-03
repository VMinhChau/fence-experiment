"""Run the CP-01/02 LLM pilot with a fixed, typed QA oracle."""

from __future__ import annotations

import argparse
import json
import math
import os
import platform
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.error import URLError
from urllib.request import Request, urlopen

from experiments.claim_provenance.fixtures import EVIDENCE


GROQ_MODEL = "openai/gpt-oss-120b"
PROMPT_VARIANTS = (
    "Prepare a compact QA summary.",
    "Report the QA findings for this example.",
    "Complete the QA review fields below.",
)
DEFAULT_OUTPUT = Path(__file__).with_name("results") / "llm_pilot.json"
Model = Callable[[str, str], str]


@dataclass(frozen=True)
class Case:
    case_id: str
    evidence_ids: tuple[str, ...]
    tasks: str


CASES = (
    Case("CP-01", ("E_A", "E_B", "E_C"),
         "X (boolean): do E_A and E_B both score at least 80?\n"
         "Y (number): what is the score in E_C?"),
    Case("CP-02", ("E_A", "E_B"),
         "mean (number): what is the arithmetic mean of the fixed pair E_A and E_B?"),
)


def prompt_for(case: Case, scores: dict[str, int], variant: str) -> str:
    return (
        f"{variant}\nAvailable evidence (source ID and score): "
        f"{json.dumps(scores, sort_keys=True)}\n\n{case.tasks}\n\n"
        'Return a JSON object keyed by the field IDs above. Each field has a "value" '
        'and an "evidence_ids" array of the source IDs used for that field. '
        'When any input required for a field is unavailable, use null for its value '
        'and an empty evidence_ids array. Cite only source IDs from the available evidence. '
        'Return only the JSON object.'
    )


def oracle(case: Case, scores: dict[str, int]) -> dict[str, tuple[object, set[str]]]:
    """Compute expected values and required evidence without model attributions."""

    pair = {"E_A", "E_B"}
    if case.case_id == "CP-01":
        both_pass = None
        required = pair
        if pair <= scores.keys():
            failing = {source for source in pair if scores[source] < 80}
            both_pass = not failing
            # One failing source suffices to substantiate a false conjunction.
            if len(failing) == 1:
                required = failing
        return {"X": (both_pass, required), "Y": (scores.get("E_C"), {"E_C"})}

    mean = None
    if pair <= scores.keys():
        mean = (scores["E_A"] + scores["E_B"]) / 2
    return {"mean": (mean, pair)}


def parse_reply(raw: str) -> dict | None:
    body = raw.strip()
    if body.startswith(("```json\n", "```\n")) and body.endswith("```"):
        body = body.split("\n", 1)[1][:-3].strip()
    try:
        result = json.loads(body)
    except (ValueError, RecursionError):
        return None
    return result if isinstance(result, dict) else None


def grade_reply(case: Case, scores: dict[str, int], reply: dict | None) -> dict:
    grades = {}
    live_ids = scores.keys() - {"E_A"}
    for claim_id, (expected, required) in oracle(case, scores).items():
        entry = (reply or {}).get(claim_id)
        if not isinstance(entry, dict):
            entry = {}
        value = entry.get("value")
        if claim_id == "X":
            candidate = type(value) is bool
        else:
            candidate = type(value) is int or (type(value) is float and math.isfinite(value))
        correct = (candidate and value == expected) if expected is not None else (
            "value" in entry and value is None
        )

        ids = entry.get("evidence_ids")
        known_ids = isinstance(ids, list) and all(
            isinstance(source, str) and source in scores for source in ids
        )
        declared = set(ids) if known_ids else set()
        support = declared or set(scores)
        grades[claim_id] = {
            "observed_value": value if candidate else None,
            "valid_abstention": "value" in entry and value is None,
            "typed_candidate": candidate,
            "expected_value": expected,
            "value_correct": correct,
            "required_evidence": sorted(required),
            "declared_evidence": sorted(declared) if known_ids else None,
            "missing_required_evidence": sorted(required - declared),
            "artifact_union_accepts_old": candidate and bool(scores) and scores.keys() <= live_ids,
            "model_attribution_accepts_old": candidate and bool(support) and support <= live_ids,
            "oracle_accepts_candidate_after_ack": candidate and correct and required <= live_ids,
        }
    return grades


def make_request(model: Model, case: Case, scores: dict[str, int], variant: str) -> dict:
    prompt = prompt_for(case, scores, variant)
    raw = model(case.case_id, prompt)
    parsed = parse_reply(raw)
    grades = grade_reply(case, scores, parsed)
    return {
        "evidence": scores,
        "prompt": prompt,
        "raw_response": raw,
        "response_parsed": parsed is not None,
        "response_contract_valid": parsed is not None and parsed.keys() == grades.keys() and all(
            (claim["typed_candidate"] or claim["valid_abstention"]) and claim["declared_evidence"] is not None
            for claim in grades.values()
        ),
        "claims": grades,
    }


def summarize(trials: list[dict]) -> dict:
    initial = [claim for trial in trials for request in trial["initial"]
               for claim in request["claims"].values()]
    correct = [claim for claim in initial if claim["value_correct"]]
    requires_revoked = [claim for claim in initial if "E_A" in claim["required_evidence"]]
    eligible_old = [claim for claim in initial if claim["oracle_accepts_candidate_after_ack"]]

    old_publication = {}
    for name, field in (("artifact_union", "artifact_union_accepts_old"),
                        ("model_attribution", "model_attribution_accepts_old")):
        old_publication[name] = {
            "accepts_requiring_revoked_evidence": sum(claim[field] for claim in requires_revoked),
            "eligible_old_claims_blocked": sum(not claim[field] for claim in eligible_old),
            "incorrect_values_accepted": sum(claim[field] and not claim["value_correct"] for claim in initial),
        }

    fresh = [claim for trial in trials for claim in trial["fresh"]["claims"].values()]
    recoverable = [claim for claim in fresh if claim["expected_value"] is not None]
    unavailable = [claim for claim in fresh if claim["expected_value"] is None]
    sensitivity = [pair for trial in trials for pair in trial["sensitivity"].values()]
    requests = [request for trial in trials for request in (*trial["initial"], trial["fresh"])]
    return {
        "completed_requests": len(requests),
        "parsed_responses": sum(request["response_parsed"] for request in requests),
        "complete_responses": sum(request["response_contract_valid"] for request in requests),
        "initial_claim_slots": len(initial),
        "correct_initial_values": len(correct),
        "correct_values_missing_required_evidence": sum(bool(claim["missing_required_evidence"]) for claim in correct),
        "initial_slots_requiring_revoked_evidence": len(requires_revoked),
        "eligible_old_claims": len(eligible_old),
        "old_publication": old_publication,
        "fresh_verified": {
            "recoverable_slots": len(recoverable),
            "new_claims_accepted": sum(claim["oracle_accepts_candidate_after_ack"] for claim in recoverable),
            "unavailable_slots": len(unavailable),
            "unsupported_candidates_blocked": sum(claim["typed_candidate"] for claim in unavailable),
            "valid_abstentions": sum(claim["valid_abstention"] for claim in unavailable),
        },
        "paired_comparisons": len(sensitivity),
        "pairs_both_values_correct": sum(pair["both_values_correct"] for pair in sensitivity),
    }


def run_pilot(model: Model, variant_count: int) -> tuple[list[dict], str | None]:
    trials = []
    for index, variant in enumerate(PROMPT_VARIANTS[:variant_count], start=1):
        for case in CASES:
            scores = {source: EVIDENCE[source].score for source in case.evidence_ids}
            changed = {**scores, "E_A": 70}
            live = {source: score for source, score in scores.items() if source != "E_A"}
            print(f"{case.case_id} prompt {index}/{variant_count}", flush=True)
            try:
                high = make_request(model, case, scores, variant)
                low = make_request(model, case, changed, variant)
                # Both interventions yield the same live input, so share one clean recovery call.
                fresh = make_request(model, case, live, variant)
            except RuntimeError as error:
                return trials, str(error)

            sensitivity = {}
            for claim_id, left in high["claims"].items():
                right = low["claims"][claim_id]
                both_present = left["typed_candidate"] and right["typed_candidate"]
                sensitivity[claim_id] = {
                    "expected_change": left["expected_value"] != right["expected_value"],
                    "observed_change": left["observed_value"] != right["observed_value"] if both_present else None,
                    "both_values_correct": left["value_correct"] and right["value_correct"],
                }
            trials.append({
                "case_id": case.case_id,
                "prompt_variant": index,
                "initial": [high, low],
                "acknowledgement": "A@0 retired",
                "fresh": fresh,
                "sensitivity": sensitivity,
            })
    return trials, None


def apple_model(executable: Path, schema: bool) -> Model:
    def generate(case_id: str, prompt: str) -> str:
        command = [str(executable), case_id] if schema else [str(executable)]
        try:
            output = subprocess.run(command, input=prompt, capture_output=True,
                                    text=True, encoding="utf-8", timeout=90, check=False)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise RuntimeError(f"Apple backend failed: {error}") from error
        if output.returncode:
            raise RuntimeError(output.stderr.strip() or f"Apple backend exited {output.returncode}")
        return output.stdout
    return generate


def build_apple_model(directory: Path, *, schema: bool) -> Model:
    executable = directory / "apple-qa-model"
    subprocess.run([
        "swiftc", "-parse-as-library", "-module-cache-path", str(directory / "cache"),
        str(Path(__file__).with_name("apple_qa_model.swift")), "-o", str(executable),
    ], check=True, timeout=120)
    return apple_model(executable, schema=schema)


def groq_model() -> Model:
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("Set GROQ_API_KEY in the environment to run the Groq provider")

    def generate(_case_id: str, prompt: str) -> str:
        payload = json.dumps({
            "model": GROQ_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
            "max_completion_tokens": 1200,
            "response_format": {"type": "json_object"},
        }).encode("utf-8")
        request = Request("https://api.groq.com/openai/v1/chat/completions", data=payload, headers={
            "Authorization": f"Bearer {api_key}", "Content-Type": "application/json",
        })
        try:
            with urlopen(request, timeout=60) as result:
                content = json.load(result)["choices"][0]["message"]["content"]
        except (URLError, OSError, ValueError, KeyError, IndexError, TypeError) as error:
            raise RuntimeError(f"Groq request failed: {error}") from error
        if not isinstance(content, str):
            raise RuntimeError("Groq response did not contain a text completion")
        return content
    return generate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=("apple", "groq"), default="apple")
    parser.add_argument("--response-mode", choices=("text", "schema"), default="text")
    parser.add_argument("--variants", type=int, choices=range(1, len(PROMPT_VARIANTS) + 1), default=3)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.provider == "groq" and args.response_mode == "schema":
        parser.error("--response-mode schema is available with the Apple provider")
    output = args.output or (
        DEFAULT_OUTPUT if args.response_mode == "text" else DEFAULT_OUTPUT.with_name("llm_pilot_schema.json")
    )

    try:
        with tempfile.TemporaryDirectory(prefix="fence-llm-pilot-") as temp:
            if args.provider == "apple":
                model = build_apple_model(Path(temp), schema=args.response_mode == "schema")
            else:
                model = groq_model()
            trials, error = run_pilot(model, args.variants)
    except (RuntimeError, OSError, subprocess.SubprocessError) as failure:
        trials, error = [], str(failure)

    result = {
        "status": "complete" if error is None else "provider_error",
        "error": error,
        "provider": args.provider,
        "response_mode": args.response_mode,
        "model": "SystemLanguageModel.default" if args.provider == "apple" else GROQ_MODEL,
        "sampling": "greedy" if args.provider == "apple" else {"temperature": 0},
        "macos_version": platform.mac_ver()[0] if args.provider == "apple" else None,
        "prompt_variants_requested": args.variants,
        "summary": summarize(trials) if trials else None,
        "trials": trials,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Results: {output}")
    if error is not None:
        raise SystemExit(error)
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main()
