"""Offline contract checks for the AI review layer."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import ai_assist


ROOT = Path(__file__).resolve().parents[1]


class DraftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.articles = json.loads((ROOT / "data/articles.json").read_text(encoding="utf-8"))
        cls.cases = json.loads((ROOT / "data/mock_cases.json").read_text(encoding="utf-8"))

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        cache = Path(self.tmp.name) / "ai_cases.json"
        self.path_patch = patch.object(ai_assist, "_cache_path", return_value=cache)
        self.path_patch.start()
        self.addCleanup(self.path_patch.stop)

    def _fake(self, case, quote=None):
        place = case["places"][0]
        return json.dumps({
            "action": case["action"], "justification": case["reason"],
            "proposed_text": "Expert-reviewed replacement goes here.",
            "placement": case["home"], "changes_per_place": [],
            "expert_checks": ["Confirm the intended scope."],
            "citations": [{"article_id": place["article_id"],
                           "quote": quote if quote is not None else place["quote"]}],
        })

    def test_all_mock_cases_fill_offline_prompt(self):
        with patch.object(ai_assist, "_setting", return_value=""):
            for case in self.cases:
                result = ai_assist.draft_case(case, self.articles)
                self.assertEqual(result["mode"], "manual")
                self.assertIn(case["title"], result["prompt"])
                for place in case["places"]:
                    self.assertIn(place["article_id"], result["prompt"])
                self.assertFalse(result["citations_verified"])

    def test_manual_setting_overrides_existing_key(self):
        case = self.cases[0]
        with patch.object(ai_assist, "_setting", side_effect=lambda n: "manual" if n == "REGLENS_AI_PROVIDER" else "fake"), \
             patch.object(ai_assist, "_call_model") as call:
            result = ai_assist.draft_case(case, self.articles)
        self.assertEqual(result["mode"], "manual")
        call.assert_not_called()

    def test_valid_response_and_cache(self):
        case = self.cases[0]
        with patch.object(ai_assist, "_setting", side_effect=lambda n: "fake" if n == "ANTHROPIC_API_KEY" else ""), \
             patch.object(ai_assist, "_call_model", return_value=("fake-model", self._fake(case))) as call:
            result = ai_assist.draft_case(case, self.articles)
            self.assertEqual(result["mode"], "api")
            self.assertTrue(result["citations_verified"])
            self.assertTrue(result["proposed_text"].startswith("DRAFT"))
            cached = ai_assist.draft_case(case, self.articles)
            self.assertEqual(cached["mode"], "cached")
            self.assertEqual(call.call_count, 1)
            altered = copy.deepcopy(case)
            altered["reason"] += " changed"
            ai_assist.draft_case(altered, self.articles)
            self.assertEqual(call.call_count, 2)

    def test_invented_quote_flagged(self):
        case = self.cases[0]
        with patch.object(ai_assist, "_setting", side_effect=lambda n: "fake" if n == "ANTHROPIC_API_KEY" else ""), \
             patch.object(ai_assist, "_call_model", return_value=("fake-model", self._fake(case, "invented quotation"))):
            result = ai_assist.draft_case(case, self.articles)
        self.assertFalse(result["citations_verified"])
        self.assertEqual(result["unverified"][0]["reason"], "quote not found exactly")

    def test_invalid_json_and_timeout_do_not_raise(self):
        case = self.cases[0]
        with patch.object(ai_assist, "_setting", side_effect=lambda n: "fake" if n == "ANTHROPIC_API_KEY" else ""), \
             patch.object(ai_assist, "_call_model", return_value=("fake-model", "not JSON")):
            self.assertEqual(ai_assist.draft_case(case, self.articles)["mode"], "error")
        with patch.object(ai_assist, "_setting", side_effect=lambda n: "fake" if n == "ANTHROPIC_API_KEY" else ""), \
             patch.object(ai_assist, "_call_model", side_effect=TimeoutError("timeout")):
            self.assertEqual(ai_assist.draft_case(case, self.articles)["mode"], "error")

    def test_source_objects_untouched_and_quote_check_exact(self):
        case = self.cases[0]
        original = copy.deepcopy(self.articles)
        place = case["places"][1]
        self.assertIn("\n", place["quote"])
        draft = {"citations": [{"article_id": place["article_id"],
                                "quote": place["quote"].replace("\n", " ")}]}
        self.assertFalse(ai_assist.verify_draft(draft, self.articles)["citations_verified"])
        self.assertEqual(self.articles, original)
        self.assertNotIn("citations_verified", draft)

    def test_large_article_context_fits_small_model_and_keeps_quote(self):
        prompt = ai_assist.build_case_prompt(self.cases[0], self.articles)
        self.assertLess(len(prompt), 10000)
        for place in self.cases[0]["places"]:
            self.assertIn(place["quote"], prompt)

    def test_recommend_and_wording_have_separate_cached_drafts(self):
        case = self.cases[0]
        with patch.object(ai_assist, "_setting", side_effect=lambda n: "fake" if n == "ANTHROPIC_API_KEY" else ""), \
             patch.object(ai_assist, "_call_model", return_value=("fake-model", self._fake(case))) as call:
            ai_assist.draft_case(case, self.articles)
            ai_assist.draft_case(case, self.articles, "unify_wording")
            self.assertEqual(ai_assist.draft_case(case, self.articles)["mode"], "cached")
            self.assertEqual(ai_assist.draft_case(case, self.articles, "unify_wording")["mode"], "cached")
        self.assertEqual(call.call_count, 2)


if __name__ == "__main__":
    unittest.main()


# ---------------------------------------------------------------- AI-1: OpenAI-compatible endpoint, paste-back, ping
import http.server
import threading


class _FakeServer:
    """Minimal OpenAI-compatible server: GET /v1/models, POST /v1/chat/completions."""

    def __init__(self, replies, reject_json_mode=False, overflow_above=None, always_400=None):
        self.replies, self.requests, self.authorizations, self.reject = list(replies), [], [], reject_json_mode
        self.overflow_above, self.always_400 = overflow_above, always_400
        self.max_model_len = 8192
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, code, body):
                data = json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                self._send(200, {"data": [{"id": "fake-qwen", "max_model_len": outer.max_model_len}]})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.requests.append(body)
                outer.authorizations.append(self.headers.get("Authorization"))
                if outer.always_400:
                    return self._send(400, {"object": "error", "message": outer.always_400, "code": 400})
                if outer.overflow_above and body.get("max_tokens", 0) > outer.overflow_above:
                    prompt = 8192 - outer.overflow_above
                    return self._send(400, {"object": "error", "type": "BadRequestError", "code": 400, "message":
                        f"This model's maximum context length is 8192 tokens. However, you requested "
                        f"{body['max_tokens']} output tokens and your prompt contains at least {prompt} input "
                        f"tokens, for a total of at least {prompt + body['max_tokens']} tokens."})
                if outer.reject and "response_format" in body:
                    return self._send(400, {"error": "response_format not supported"})
                content = outer.replies.pop(0) if outer.replies else "{}"
                self._send(200, {"model": body["model"], "choices": [{"message": {"content": content}}]})

        self.httpd = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/v1"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()


class EndpointTests(DraftTests):
    def _settings(self, url, **extra):
        values = {"REGLENS_LLM_BASE_URL": url, "REGLENS_LLM_MODEL": "", "REGLENS_AI_PROVIDER": "",
                  "ANTHROPIC_API_KEY": "", "OPENAI_API_KEY": "", "REGLENS_LLM_THINKING": "", **extra}
        return patch.object(ai_assist, "_setting", side_effect=lambda name: values.get(name, ""))

    def _serve(self, replies, **kw):
        ai_assist._SERVER_INFO.clear()
        server = _FakeServer(replies, **kw)
        self.addCleanup(server.close)
        return server

    def test_endpoint_draft_with_think_block_and_thinking_off(self):
        case = self.cases[0]
        server = self._serve(["<think>long reasoning</think>" + self._fake(case)])
        with self._settings(server.url):
            result = ai_assist.draft_case(case, self.articles)
        self.assertEqual(result["mode"], "api")
        self.assertEqual(result["model"], "fake-qwen")  # read from /models
        self.assertTrue(result["citations_verified"])
        self.assertEqual(server.requests[0]["chat_template_kwargs"], {"enable_thinking": False})
        self.assertEqual(server.requests[0]["temperature"], 0)

    def test_explicit_qwen_model_and_key_and_cache_identity(self):
        case = self.cases[0]
        server = self._serve([self._fake(case), self._fake(case)])
        model = "Qwen/Qwen3.8-27B-FP8"
        with self._settings(server.url, REGLENS_LLM_MODEL=model, REGLENS_LLM_API_KEY="sample-key"):
            first = ai_assist.draft_case(case, self.articles)
            cached = ai_assist.draft_case(case, self.articles)
        self.assertEqual(first["mode"], "api")
        self.assertEqual(cached["mode"], "cached")
        self.assertEqual(server.requests[0]["model"], model)
        self.assertEqual(server.authorizations[0], "Bearer sample-key")
        with self._settings(server.url, REGLENS_LLM_MODEL="another-served-alias", REGLENS_LLM_API_KEY="sample-key"):
            changed = ai_assist.draft_case(case, self.articles)
        self.assertEqual(changed["mode"], "api")
        self.assertEqual(server.requests[1]["model"], "another-served-alias")

    def test_context_overflow_retries_with_a_budget_that_fits(self):
        case = self.cases[0]
        server = self._serve([self._fake(case)], overflow_above=900)
        with self._settings(server.url):
            got = ai_assist.draft_case(case, self.articles)
        self.assertEqual(got["mode"], "api")
        self.assertGreater(server.requests[0]["max_tokens"], 900)       # first try overflowed
        self.assertLessEqual(server.requests[-1]["max_tokens"], 900 - 64)  # retried inside the context
        self.assertIn("response_format", server.requests[-1])           # JSON mode kept

    def test_budget_leaves_room_for_a_long_prompt(self):
        long = [{"role": "user", "content": "x" * 20000}]
        with patch.object(ai_assist, "_setting", side_effect=lambda n: ""):
            self.assertLessEqual(ai_assist._estimate_tokens(long) + ai_assist._answer_budget(long), 8192)
            self.assertEqual(ai_assist._answer_budget([{"role": "user", "content": "short"}]), 1800)

    def test_budget_follows_the_servers_own_context(self):
        case = self.cases[0]
        server = self._serve([self._fake(case)])
        server.max_model_len = 4096
        ai_assist._SERVER_INFO.clear()
        with self._settings(server.url):
            ai_assist.draft_case(case, self.articles)
        sent = server.requests[0]
        est = ai_assist._estimate_tokens(sent["messages"])
        self.assertLessEqual(est + sent["max_tokens"], 4096)

    def test_other_400_shows_the_server_message(self):
        case = self.cases[0]
        server = self._serve([], always_400="Unknown chat template argument")
        with self._settings(server.url):
            got = ai_assist.draft_case(case, self.articles)
        self.assertEqual(got["mode"], "error")
        self.assertIn("Unknown chat template argument", got["error"])
        self.assertTrue(got.get("prompt"))

    def test_retry_once_on_invalid_answer(self):
        case = self.cases[1]
        server = self._serve(["not json at all", self._fake(case)])
        with self._settings(server.url):
            result = ai_assist.draft_case(case, self.articles)
        self.assertEqual(result["mode"], "api")
        self.assertEqual(len(server.requests), 2)
        self.assertIn("not usable", server.requests[1]["messages"][-1]["content"])

    def test_missing_proposed_wording_retries_and_replaces_incomplete_cache(self):
        case = self.cases[1]
        incomplete = json.loads(self._fake(case))
        incomplete["proposed_text"] = ""
        server = self._serve([json.dumps(incomplete), self._fake(case)])
        with self._settings(server.url, REGLENS_LLM_MODEL="Qwen/Qwen3.8-27B-FP8"):
            old = {"case_id": case["id"], "mode": "api", "action": case["action"],
                   "proposed_text": "", "evidence_hash": ai_assist._evidence_hash(case, self.articles, "recommend")}
            ai_assist._save_cache({case["id"]: old})
            result = ai_assist.draft_case(case, self.articles)
        self.assertEqual(result["mode"], "api")
        self.assertTrue(result["proposed_text"].startswith("DRAFT"))
        self.assertEqual(len(server.requests), 2)

    def test_server_without_json_mode_falls_back(self):
        case = self.cases[2]
        server = self._serve([self._fake(case)], reject_json_mode=True)
        with self._settings(server.url):
            result = ai_assist.draft_case(case, self.articles)
        self.assertEqual(result["mode"], "api")
        self.assertNotIn("response_format", server.requests[-1])

    def test_server_rejection_shows_reason_without_key(self):
        case = self.cases[2]
        server = self._serve([], always_400="Request denied for sample-key " + "x" * 2000)
        with self._settings(server.url, REGLENS_LLM_API_KEY="sample-key"):
            result = ai_assist.draft_case(case, self.articles, force=True)
        self.assertEqual(result["mode"], "error")
        self.assertIn("Request denied for [redacted]", result["error"])
        self.assertNotIn("sample-key", result["error"])
        self.assertLess(len(result["error"]), 600)
        self.assertEqual(len(server.requests), 2)

    def test_endpoint_down_returns_error_with_prompt(self):
        with self._settings("http://127.0.0.1:9/v1", REGLENS_LLM_TIMEOUT="2"):
            result = ai_assist.draft_case(self.cases[0], self.articles)
        self.assertEqual(result["mode"], "error")
        self.assertTrue(result["prompt"])

    def test_paste_back_with_chat_text_and_invented_quote(self):
        case = self.cases[0]
        pasted = "Here is my assessment:\n```json\n" + self._fake(case) + "\n```\nThe expert should confirm scope."
        good = ai_assist.ingest_response(case, self.articles, pasted)
        self.assertEqual(good["mode"], "pasted")
        self.assertTrue(good["citations_verified"])
        bad = ai_assist.ingest_response(case, self.articles, self._fake(case, quote="an invented sentence"))
        self.assertFalse(bad["citations_verified"])
        junk = ai_assist.ingest_response(case, self.articles, "I think it is fine.")
        self.assertEqual(junk["mode"], "error")

    def test_ping(self):
        server = self._serve(['{"ok": true}'])
        with self._settings(server.url):
            result = ai_assist.ping()
        self.assertTrue(result["ok"])
        self.assertEqual(result["model"], "fake-qwen")
