"""Bound, observable model calls with strict replay."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from http.client import HTTPConnection, HTTPException, HTTPSConnection
import json
from math import isfinite
from os import environ
from pathlib import Path
import ssl
from time import perf_counter, sleep


OPTIONS = {"temperature": 0, "num_predict": 64, "seed": 42}
GROQ_MODEL = "qwen/qwen3.8-27b"
RELEASE_PROMPT_VERSION = 2
REPOSITORY_ENV = Path(__file__).resolve().parents[2] / ".env"
GROQ_REQUEST_POLICY = {"minimum_interval_seconds": 2.5, "max_attempts_per_call": 3,
                       "fallback_retry_seconds": 60, "max_retry_after_seconds": 120}


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True)
class Completion:
    text: str
    input_tokens: int | None
    output_tokens: int | None
    system_fingerprint: str | None = None


class GroqRateLimit(ValueError):
    def __init__(self, endpoint, retry_after):
        super().__init__(f"Groq HTTP 429 at {endpoint}")
        try:
            delay = float(retry_after)
        except (TypeError, ValueError):
            delay = -1
        self.retry_after = delay if isfinite(delay) and delay >= 0 else None


class Ollama:
    def __init__(self, model, timeout):
        self.timeout = timeout
        models = self.request("/api/tags")["models"]
        entry = next((item for item in models if item["name"] == model), None)
        if entry is None or entry.get("remote_host") or model.endswith(":cloud"):
            raise ValueError(f"Local model {model!r} is not installed")
        self.identity = {"provider": "ollama-local", "model": model, "model_digest": entry["digest"],
                         "server_version": self.request("/api/version")["version"], "options": dict(OPTIONS),
                         "think": False, "timeout_seconds": timeout}

    def request(self, endpoint, body=None):
        data = json.dumps(body).encode() if body is not None else None
        connection = HTTPConnection("127.0.0.1", 11434, timeout=self.timeout)
        try:
            connection.request("POST" if data is not None else "GET", endpoint, body=data,
                               headers={"Content-Type": "application/json"})
            response = connection.getresponse()
            if response.status != 200:
                raise ValueError(f"Ollama HTTP {response.status} at {endpoint}")
            return json.load(response)
        finally:
            connection.close()

    def infer(self, messages):
        result = self.request("/api/chat", {"model": self.identity["model"], "messages": messages,
                                           "options": self.identity["options"], "think": False, "stream": False})
        if result.get("done") is not True or result.get("model") != self.identity["model"]:
            raise ValueError("Unexpected model or unfinished response")
        text = result["message"]["content"]
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Empty generated response")
        return Completion(text, result.get("prompt_eval_count"), result.get("eval_count"))


class Groq:
    def __init__(self, model, timeout):
        key = environ.get("GROQ_API_KEY", "").strip()
        if not key and REPOSITORY_ENV.is_file():
            from dotenv import dotenv_values

            key = (dotenv_values(REPOSITORY_ENV, interpolate=False).get("GROQ_API_KEY") or "").strip()
        if not key:
            raise ValueError("Set GROQ_API_KEY in the shell or repository .env")
        if not key.isascii() or not key.isprintable() or " " in key:
            raise ValueError("GROQ_API_KEY contains invalid characters")
        self.api_key = key
        self.timeout = timeout
        self.tls_context = ssl.create_default_context()
        default_paths = ssl.get_default_verify_paths()
        custom_trust = environ.get(default_paths.openssl_cafile_env) or environ.get(default_paths.openssl_capath_env)
        if not custom_trust and not default_paths.capath and self.tls_context.cert_store_stats()["x509_ca"] == 0:
            from certifi import where

            self.tls_context.load_verify_locations(cafile=where())
        options = {"temperature": 0, "max_completion_tokens": 64, "seed": 42, "stream": False}
        if model == GROQ_MODEL:
            options["reasoning_effort"] = "none"
        self.identity = {"provider": "groq", "model": model, "model_digest": None,
                         "options": options, "timeout_seconds": timeout}
        catalog = self.request("GET", "models")
        if not any(entry.get("id") == model and entry.get("active", True) for entry in catalog["data"]):
            raise ValueError(f"Groq model {model!r} is unavailable for this API key")

    def request(self, method, endpoint, payload=None):
        body = json.dumps(payload).encode() if payload is not None else None
        connection = HTTPSConnection("api.groq.com", timeout=self.timeout, context=self.tls_context)
        try:
            connection.request(method, f"/openai/v1/{endpoint}", body=body, headers={
                "Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json",
            })
            response = connection.getresponse()
            if response.status == 429:
                raise GroqRateLimit(endpoint, response.getheader("Retry-After"))
            if response.status != 200:
                raise ValueError(f"Groq HTTP {response.status} at {endpoint}")
            return json.load(response)
        except ssl.SSLCertVerificationError as error:
            raise ValueError(f"Groq TLS verification failed at {endpoint}: {error.verify_message}") from None
        except (HTTPException, OSError) as error:
            raise ValueError(f"Groq connection failed at {endpoint}: {type(error).__name__}") from None
        finally:
            connection.close()

    def infer(self, messages):
        result = self.request("POST", "chat/completions", {
            "model": self.identity["model"], "messages": messages, **self.identity["options"],
        })
        if result.get("model") != self.identity["model"]:
            raise ValueError("Groq returned a different model")
        choices = result.get("choices")
        if not isinstance(choices, list) or len(choices) != 1 or not choices[0].get("finish_reason"):
            raise ValueError("Expected one finished Groq completion")
        content = choices[0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise ValueError("Empty Groq completion")
        usage = result.get("usage") or {}
        return Completion(content, usage.get("prompt_tokens"), usage.get("completion_tokens"),
                          result.get("system_fingerprint"))


LIVE_PROVIDERS = {"groq": (Groq, GROQ_MODEL), "ollama": (Ollama, "qwen3:4b")}


class ModelJournal:
    """Record raw requests and outcomes. Replay must match the entire request."""

    def __init__(self, mode, *, limit, stream, provider=None, model=None, timeout=120, replay=()):
        if mode not in ("mock", "replay", "live"):
            raise ValueError(f"Unknown inference mode: {mode}")
        self.mode = mode
        self.limit = limit
        self.stream = stream
        self.attempted = 0
        self.used = set()
        self.backend = None
        self.request_policy = GROQ_REQUEST_POLICY if mode == "live" and provider == "groq" else None
        self.next_request_at = 0.0
        self.rate_limit_paused = False
        self.release_prompt_version = RELEASE_PROMPT_VERSION
        if mode == "live":
            if provider is None:
                raise ValueError("Live inference requires an explicit provider")
            if provider not in LIVE_PROVIDERS:
                raise ValueError(f"Unknown live provider: {provider}")
            backend, default_model = LIVE_PROVIDERS[provider]
            self.backend = backend(default_model if model is None else model, timeout)
        self.identity = self.backend.identity if self.backend else {"provider": "mock", "model": "fixture-v1"}
        self.replay = {}
        if mode == "replay":
            for row in replay:
                key = row["request_id"]
                if key in self.replay or row["mode"] not in ("mock", "live"):
                    raise ValueError("Replay input requires unique original request IDs")
                self.replay[key] = row
            identities = {fingerprint(row["identity"]) for row in self.replay.values()}
            if len(identities) != 1:
                raise ValueError("Replay requires a single recorded model identity")
            versions = {row.get("release_prompt_version", 1) for row in self.replay.values()}
            if versions not in ({1}, {RELEASE_PROMPT_VERSION}):
                raise ValueError("Replay requires a single supported release prompt version")
            self.release_prompt_version = versions.pop()
            self.identity = next(iter(self.replay.values()))["identity"]

    def call(self, key, messages, *, mock_text):
        if key in self.used:
            raise ValueError(f"Duplicate model request: {key}")
        self.used.add(key)
        request_hash = fingerprint({"id": key, "messages": messages, "identity": self.identity})
        row = {"request_id": key, "request_hash": request_hash, "messages": messages,
               "identity": self.identity, "mode": self.mode, "release_prompt_version": self.release_prompt_version,
               "text": None, "error": None,
               "latency_ms": None, "input_tokens": None, "output_tokens": None, "attempted": False}
        if self.mode == "replay":
            previous = self.replay.get(key)
            if previous is None or previous["request_hash"] != request_hash or previous["messages"] != messages:
                raise ValueError(f"Missing or incompatible replay request: {key}")
            row.update({field: previous[field] for field in ("text", "error", "input_tokens", "output_tokens")})
            if "system_fingerprint" in previous:
                row["system_fingerprint"] = previous["system_fingerprint"]
            row["recorded_mode"] = previous["mode"]
        elif self.attempted >= self.limit:
            row["error"] = "MODEL_CALL_BUDGET_EXHAUSTED"
        elif self.mode == "mock":
            self.attempted += 1
            row["attempted"] = True
            row["text"] = mock_text
        else:
            self.infer_live(messages, row)
        self.stream.write(json.dumps(row, sort_keys=True) + "\n")
        self.stream.flush()
        return row

    def infer_live(self, messages, row):
        policy = self.request_policy
        if self.rate_limit_paused:
            row["error"] = "GROQ_RATE_LIMIT_PAUSED"
            return
        max_attempts = policy["max_attempts_per_call"] if policy else 1
        remaining = min(max_attempts, self.limit - self.attempted)
        inference_seconds = wait_seconds = 0.0
        rate_limits = []
        for attempt in range(1, remaining + 1):
            wait = self.next_request_at - perf_counter()
            if wait > 0:
                sleep(wait)
                wait_seconds += wait
            started = perf_counter()
            if policy:
                self.next_request_at = started + policy["minimum_interval_seconds"]
            self.attempted += 1
            row["attempted"] = True
            try:
                completion = self.backend.infer(messages)
            except GroqRateLimit as error:
                row["error"] = str(error)
                rate_limits.append(error.retry_after)
                delay = error.retry_after if error.retry_after is not None else policy["fallback_retry_seconds"]
                if attempt == max_attempts or delay > policy["max_retry_after_seconds"]:
                    self.rate_limit_paused = True
                    break
                self.next_request_at = max(self.next_request_at, perf_counter() + delay)
            except (HTTPException, OSError, ValueError, KeyError, TypeError) as error:
                row["error"] = f"{type(error).__name__}: {error}"
                break
            else:
                row.update(text=completion.text, error=None, input_tokens=completion.input_tokens,
                           output_tokens=completion.output_tokens)
                if completion.system_fingerprint is not None:
                    row["system_fingerprint"] = completion.system_fingerprint
                break
            finally:
                inference_seconds += perf_counter() - started
        row["latency_ms"] = round(inference_seconds * 1000, 3)
        if policy:
            row.update(provider_attempts=attempt, provider_wait_ms=round(wait_seconds * 1000, 3),
                       rate_limit_retry_after_seconds=rate_limits)
