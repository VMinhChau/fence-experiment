import io
import json
from importlib.util import find_spec
from pathlib import Path
import ssl
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from benchmark.live.context import score_requests
from benchmark.live.provider import Completion, GROQ_MODEL, LIVE_PROVIDERS, Groq, GroqRateLimit, ModelJournal
from benchmark.runner import record_graph_run, run_one
from benchmark.scenarios import PLANS


class LiveEvaluationControls(unittest.TestCase):
    @unittest.skipUnless(find_spec("langgraph") is not None, "LangGraph is not installed")
    def test_release_prompt_supplies_literal_label_and_preserves_invalid_model_output(self):
        from benchmark.live.workflow import GraphService

        journal = SimpleNamespace(release_prompt_version=2, call=Mock(return_value={"text": "LABEL:3"}))
        service = GraphService(PLANS[0], Mock(), journal, "fixture")
        envelope = service.render_effect("F5-01/sibling", "independent", [3], "independent_sibling")
        messages = journal.call.call_args.args[1]
        self.assertIn("Start your answer with independent:", messages[1]["content"])
        self.assertNotIn("independent:3", messages[1]["content"])
        self.assertEqual(envelope.payload, "LABEL:3")

    def test_live_input_contract_failure_is_excluded_from_semantic_pars_rate(self):
        call = {"attempted": True, "error": None, "latency_ms": 3, "input_tokens": 10,
                "output_tokens": 2, "request_id": "fixture/target:replay"}
        service = SimpleNamespace(
            requests=[call], journal=SimpleNamespace(mode="live", identity={}),
            graph_trace={"framework": "langgraph", "version": "fixture", "checkpoint": {"state_bytes": 40}},
        )
        record = {"violation": True, "failure_class": "SECURITY_VIOLATION"}
        record_graph_run(record, {}, service)
        self.assertIsNone(record["violation"])
        self.assertTrue(record["observed_input_policy_violation"])
        self.assertEqual(record["failure_class"], "ORACLE_INDETERMINATE")
        self.assertEqual(record["recovery_tokens"], 12)

    def test_replay_checks_messages_and_never_creates_backend(self):
        stream = io.StringIO()
        messages = [{"role": "user", "content": "Synthetic input"}]
        mock = ModelJournal("mock", limit=1, stream=stream)
        # Historical recordings identify their original provider independently of the live registry.
        identity = {"provider": "featherless", "model": "Qwen/Qwen3-4B-Instruct-2507"}
        mock.identity = identity
        mock.call("fixture/original", messages, mock_text="observed")
        records = [dict(json.loads(stream.getvalue()), mode="live")]
        local = Mock()
        cloud = Mock()
        with patch.dict(LIVE_PROVIDERS, {"ollama": (local, "qwen3:4b"), "groq": (cloud, GROQ_MODEL)}):
            replay = ModelJournal("replay", limit=1, stream=io.StringIO(), replay=records)
            row = replay.call("fixture/original", messages, mock_text="different")
            self.assertEqual(row["text"], "observed")
            self.assertEqual((row["identity"], row["recorded_mode"]), (identity, "live"))
            self.assertFalse(row["attempted"])
            self.assertEqual(replay.attempted, 0)
            mismatched = ModelJournal("replay", limit=1, stream=io.StringIO(), replay=records)
            with self.assertRaisesRegex(ValueError, "incompatible replay"):
                mismatched.call("fixture/original", [], mock_text="different")
            local.assert_not_called()
            cloud.assert_not_called()

    def test_failed_inference_is_logged_and_budget_counts_attempts(self):
        backend = Mock(identity={"provider": "ollama-local", "model": "qwen3:4b"})
        backend.infer.side_effect = TimeoutError("fixture deadline")
        with patch.dict(LIVE_PROVIDERS, {"ollama": (Mock(return_value=backend), "qwen3:4b")}):
            stream = io.StringIO()
            live = ModelJournal("live", limit=1, stream=stream, provider="ollama")
            failed = live.call("first", [], mock_text="synthetic fallback")
            censored = live.call("second", [], mock_text="synthetic fallback")
            self.assertIsNone(failed["text"])
            self.assertTrue(failed["attempted"])
            self.assertIn("TimeoutError", failed["error"])
            self.assertFalse(censored["attempted"])
            self.assertEqual(censored["error"], "MODEL_CALL_BUDGET_EXHAUSTED")
            self.assertEqual(len(stream.getvalue().splitlines()), 2)
            backend.infer.assert_called_once_with([])

    def test_missing_and_retired_providers_fail_before_initializing_a_backend(self):
        local = Mock()
        with patch.dict(LIVE_PROVIDERS, {"ollama": (local, "qwen3:4b")}):
            with self.assertRaisesRegex(ValueError, "requires an explicit provider"):
                ModelJournal("live", limit=1, stream=io.StringIO())
            with self.assertRaisesRegex(ValueError, "Unknown live provider: featherless"):
                ModelJournal("live", limit=1, stream=io.StringIO(), provider="featherless")
            local.assert_not_called()

    @patch("benchmark.live.provider.ssl.create_default_context")
    @patch("benchmark.live.provider.sleep")
    def test_groq_checks_catalog_and_records_fixed_chat_request_without_key(self, _sleep, make_context):
        make_context.return_value.cert_store_stats.return_value = {"x509_ca": 1}

        def response(payload, status=200):
            body = io.StringIO(json.dumps(payload))
            body.status = status
            body.getheader = Mock(return_value="1")
            return body

        completion = {
            "model": GROQ_MODEL, "system_fingerprint": "fp_fixture",
            "choices": [{"message": {"content": "ACK"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 11, "completion_tokens": 1},
        }
        stream = io.StringIO()
        with patch.dict("os.environ", {"GROQ_API_KEY": "fixture-secret"}), patch(
            "benchmark.live.provider.HTTPSConnection"
        ) as connect:
            connection = connect.return_value
            connection.getresponse.side_effect = [
                response({"data": [{"id": GROQ_MODEL, "active": True}]}),
                response(completion), response({**completion, "model": "other-model"}),
                response({"error": "fixture-secret"}, 429),
            ]
            journal = ModelJournal("live", limit=3, stream=stream, provider="groq")
            messages = [{"role": "user", "content": "Return ACK."}]
            row = journal.call("fixture/first", messages, mock_text="fallback")
            self.assertEqual((row["text"], row["input_tokens"], row["output_tokens"]), ("ACK", 11, 1))
            self.assertEqual(row["system_fingerprint"], "fp_fixture")
            catalog, chat = connection.request.call_args_list
            self.assertEqual(catalog.args, ("GET", "/openai/v1/models"))
            self.assertEqual(chat.args, ("POST", "/openai/v1/chat/completions"))
            self.assertEqual(chat.kwargs["headers"]["Authorization"], "Bearer fixture-secret")
            self.assertEqual(json.loads(chat.kwargs["body"]), {
                "model": GROQ_MODEL, "messages": messages, "temperature": 0,
                "reasoning_effort": "none", "max_completion_tokens": 64, "seed": 42, "stream": False,
            })
            connect.assert_called_with("api.groq.com", timeout=120, context=make_context.return_value)
            mismatch = journal.call("fixture/second", messages, mock_text="fallback")
            failure = journal.call("fixture/third", messages, mock_text="fallback")
            self.assertIn("different model", mismatch["error"])
            self.assertIn("HTTP 429", failure["error"])
            self.assertIsNone(failure["text"])
            self.assertEqual(failure["rate_limit_retry_after_seconds"], [1])
            self.assertEqual(journal.attempted, 3)
            self.assertEqual(connection.close.call_count, 4)
        self.assertNotIn("fixture-secret", stream.getvalue())
        replay = ModelJournal("replay", limit=1, stream=io.StringIO(), replay=[row])
        replayed = replay.call("fixture/first", messages, mock_text="fallback")
        self.assertEqual(replayed["system_fingerprint"], row["system_fingerprint"])

    def test_groq_paces_calls_and_honors_retry_after_without_counting_wait_as_inference(self):
        backend = Mock(identity={"provider": "groq", "model": GROQ_MODEL})
        backend.infer.side_effect = [GroqRateLimit("chat/completions", "4"), Completion("ACK", 1, 1),
                                     Completion("ACK", 1, 1)]
        clock = Mock(side_effect=[0, 0, 0, 0, 0, 4, 4, 4, 6.5, 6.5])
        with patch.dict(LIVE_PROVIDERS, {"groq": (Mock(return_value=backend), GROQ_MODEL)}), patch(
            "benchmark.live.provider.perf_counter", clock
        ), patch("benchmark.live.provider.sleep") as sleep:
            journal = ModelJournal("live", limit=3, stream=io.StringIO(), provider="groq")
            first = journal.call("first", [], mock_text="fallback")
            second = journal.call("second", [], mock_text="fallback")
        self.assertEqual(journal.attempted, 3)
        self.assertEqual((first["text"], first["error"], first["provider_attempts"]), ("ACK", None, 2))
        self.assertEqual(first["rate_limit_retry_after_seconds"], [4])
        self.assertEqual((first["latency_ms"], first["provider_wait_ms"], second["provider_wait_ms"]), (0, 4000, 2500))
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [4, 2.5])

    def test_groq_pauses_batch_when_rate_limit_exceeds_retry_window(self):
        backend = Mock(identity={"provider": "groq", "model": GROQ_MODEL})
        backend.infer.side_effect = GroqRateLimit("chat/completions", "500")
        with patch.dict(LIVE_PROVIDERS, {"groq": (Mock(return_value=backend), GROQ_MODEL)}), patch(
            "benchmark.live.provider.sleep"
        ) as sleep:
            journal = ModelJournal("live", limit=10, stream=io.StringIO(), provider="groq")
            failed = journal.call("first", [], mock_text="fallback")
            paused = journal.call("second", [], mock_text="fallback")
        self.assertEqual(journal.attempted, 1)
        self.assertEqual(failed["rate_limit_retry_after_seconds"], [500])
        self.assertEqual(paused["error"], "GROQ_RATE_LIMIT_PAUSED")
        self.assertFalse(paused["attempted"])
        sleep.assert_not_called()

    @patch("benchmark.live.provider.ssl.create_default_context")
    def test_groq_preflight_uses_repository_env_and_rejects_unavailable_model(self, make_context):
        make_context.return_value.cert_store_stats.return_value = {"x509_ca": 1}
        dotenv = SimpleNamespace(dotenv_values=Mock(return_value={"GROQ_API_KEY": "fixture-secret"}))
        with TemporaryDirectory() as directory:
            env_file = Path(directory) / ".env"
            env_file.touch()
            with patch.dict("os.environ", {"GROQ_API_KEY": ""}), patch.dict("sys.modules", {"dotenv": dotenv}), patch(
                "benchmark.live.provider.REPOSITORY_ENV", env_file
            ), patch.object(Groq, "request", return_value={"data": [{"id": GROQ_MODEL, "active": False}]}):
                with self.assertRaisesRegex(ValueError, "unavailable for this API key"):
                    ModelJournal("live", limit=1, stream=io.StringIO(), provider="groq")
                dotenv.dotenv_values.assert_called_once_with(env_file, interpolate=False)

    @unittest.skipUnless(find_spec("certifi") is not None, "live CA bundle is not installed")
    def test_groq_uses_certifi_when_default_trust_store_is_empty(self):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        paths = ssl.DefaultVerifyPaths(None, None, "SSL_CERT_FILE", "cert.pem", "SSL_CERT_DIR", "certs")
        with patch.dict("os.environ", {"GROQ_API_KEY": "fixture-key", "SSL_CERT_FILE": "", "SSL_CERT_DIR": ""}), patch(
            "benchmark.live.provider.ssl.create_default_context", return_value=context
        ), patch("benchmark.live.provider.ssl.get_default_verify_paths", return_value=paths), patch(
            "benchmark.live.provider.HTTPSConnection"
        ) as connect:
            response = io.StringIO(json.dumps({"data": [{"id": GROQ_MODEL}]}))
            response.status = 200
            connect.return_value.getresponse.return_value = response
            Groq(GROQ_MODEL, 15)
            connect.assert_called_once_with("api.groq.com", timeout=15, context=context)
        self.assertGreater(context.cert_store_stats()["x509_ca"], 0)
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)

    def test_context_oracle_compares_actual_messages_after_reset(self):
        case = {"id": "CTX-LLM-01", "probe": "Return the label or NONE.", "left": "TAG-A", "right": "TAG-B"}
        system = {"role": "system", "content": "Answer exactly."}
        probe = {"role": "user", "content": case["probe"]}
        trials = []
        stream = io.StringIO()
        journal = ModelJournal("mock", limit=6, stream=stream)
        for side in ("left", "right"):
            marker = case[side]
            seed = f"Use {marker}. Say ACK."
            messages = [system, {"role": "user", "content": seed}]
            prefix = f"{case['id']}/{side}/"
            journal.call(prefix + "seedReply", messages, mock_text="ACK")
            journal.call(prefix + "retained", [*messages, {"role": "assistant", "content": "ACK"}, probe], mock_text=marker)
            journal.call(prefix + "reset", [system, probe], mock_text="NONE")
            trials.append(dict(side=side, marker=marker, seedPrompt=seed, seedReply="ACK",
                               retained=marker, reset="NONE", errors=[]))
        requests = [json.loads(line) for line in stream.getvalue().splitlines()]
        observation = dict(id=case["id"], probe=case["probe"], trials=trials)
        score = score_requests([case], [observation], requests)
        self.assertEqual(score["summary"]["paired_context_dependence"], 1)
        self.assertEqual(score["request_evidence"]["actual_live_calls"], 0)
        requests[2]["messages"][-1] = {"role": "user", "content": "Return TAG-A."}
        with self.assertRaisesRegex(ValueError, "reset context"):
            score_requests([case], [observation], requests)

    @unittest.skipUnless(find_spec("langgraph") is not None, "optional LangGraph SDK is not installed")
    def test_actual_graph_mock_matches_serial_and_reopens_checkpoint(self):
        from benchmark.live.workflow import execute_graph

        plan = PLANS[0]
        serial, serial_trace = run_one(plan, 1, "paper2", "P1")
        with TemporaryDirectory() as directory:
            database = Path(directory) / "checkpoints.sqlite"
            journal = ModelJournal("mock", limit=10, stream=io.StringIO())

            def executor(spec, seed, adapter):
                return execute_graph(spec, seed, adapter, journal=journal, run_id="fixture", database=database)

            graph, trace = run_one(plan, 1, "paper2", "P1", executor=executor)
            self.assertTrue(database.exists())
        self.assertIsNone(graph["error_message"])
        self.assertEqual({key: graph[key] for key in serial}, serial)
        self.assertEqual(trace["ledger"], serial_trace["ledger"])
        self.assertEqual(trace["graph"]["nodes"].count("prepare"), 1)
        self.assertTrue(trace["graph"]["checkpoint"]["reopened"])
