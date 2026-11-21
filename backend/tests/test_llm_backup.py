"""The fallback chain: main provider, then the VoiceLab backups, one conversation throughout."""

import json

import httpx
import pytest
from test_compat import KEY, answer, call, env, events, run_plan, save_all, texts_for  # noqa: F401

from app import db
from app.agent import compat, runs
from app.config import get_settings

VL_KEY = "vlk_test_0123456789abcdefghij"
VL_URL = "https://voicelab.example/v1"
DOWN = httpx.Response(530, text="<html>origin is unreachable</html>")


@pytest.fixture
def chain(env, monkeypatch):  # noqa: F811
    """The test_compat setup with two backups: a good one, then a fast one."""
    for name, value in {
        "APP_LLM_BACKUP_ENABLED": "true",
        "VOICELAB_API_KEY": VL_KEY,
        "APP_LLM_BACKUP_BASE_URL": VL_URL,
        "APP_LLM_BACKUP_MODELS": "aisha-halo:low, aisha-muon",
    }.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    return env


def models(fake):
    return [r.body["model"] for r in fake.requests]


def notes(cafe):
    return [p["text"] for t, p in events(cafe) if t == "run.activity"]


def test_the_chain_is_read_from_the_settings(chain):
    main, good, fast = compat.providers()
    assert (main.model, main.attempts, main.retry_timeouts, main.backup) == (
        "deepseek-chat",
        compat.SHORT_ATTEMPTS,
        False,
        False,
    )
    assert (good.model, good.extra, good.attempts, good.base_url) == (
        "aisha-halo",
        (("reasoning_effort", "low"),),
        compat.SHORT_ATTEMPTS,
        VL_URL,
    )
    # The last one has nothing after it: it retries as the only provider always did.
    assert (fast.model, fast.extra, fast.attempts, fast.retry_timeouts) == (
        "aisha-muon",
        (),
        compat.MAX_ATTEMPTS,
        True,
    )
    assert good.max_messages == fast.max_messages == compat.BACKUP_MAX_MESSAGES


def test_main_down_moves_to_the_good_backup_and_finishes(chain):
    texts = texts_for(chain.cafe)
    chain.fake.script = [DOWN, DOWN, answer(None, *save_all(texts)), answer("Tayyor.")]
    run = run_plan(chain.cafe)
    assert run.status == "done"
    assert models(chain.fake) == ["deepseek-chat"] * 2 + ["aisha-halo"] * 2
    assert run.detail.startswith("runner=compat model=aisha-halo stop=end requests=2")
    assert "models=deepseek-chat>aisha-halo" in run.detail and "HTTP 530" in run.detail

    backup = chain.fake.requests[2]
    assert backup.url == f"{VL_URL}/chat/completions"
    assert backup.headers["authorization"] == f"Bearer {VL_KEY}"
    assert backup.body["reasoning_effort"] == "low"
    assert "reasoning_effort" not in chain.fake.requests[0].body
    said = notes(chain.cafe)
    assert sum("zaxira modelga" in n for n in said) == 1
    plan = chain.client.get(f"/api/businesses/{chain.cafe}/plan").json()
    assert all(s["narrative"] for s in plan["sections"] if s["id"] != "appendix")


def test_the_conversation_is_kept_across_both_switches(chain):
    texts = texts_for(chain.cafe)
    chain.fake.script = [
        answer("Raqamlarni o'qiyapman.", call("c1", "get_plan")),  # main works once
        DOWN,
        DOWN,
        answer(None, call("c2", "market_snapshot")),  # the good backup works once
        httpx.Response(503, json={"error": {"message": "busy"}}),
        httpx.Response(503, json={"error": {"message": "busy"}}),
        answer(None, *save_all(texts)),  # the fast backup finishes
        answer("Tayyor."),
    ]
    run = run_plan(chain.cafe)
    assert run.status == "done"
    assert models(chain.fake) == (["deepseek-chat"] * 3 + ["aisha-halo"] * 3 + ["aisha-muon"] * 2)
    sent = [r.body["messages"] for r in chain.fake.requests]
    # Each switch resends exactly the conversation the failed provider was asked with.
    assert sent[3] == sent[2] == sent[1]
    assert sent[6] == sent[5] == sent[4]
    assert sent[4][: len(sent[3])] == sent[3]  # nothing earlier was dropped
    assert [m["role"] for m in sent[4][2:]] == ["assistant", "tool", "assistant", "tool"]
    assert sent[4][3]["tool_call_id"] == "c1" and sent[4][5]["tool_call_id"] == "c2"
    assert sent[4][2]["content"] == "Raqamlarni o'qiyapman."
    # It never goes back up, and Centrix says each switch once.
    assert run.detail.startswith("runner=compat model=aisha-muon")
    assert "models=deepseek-chat>aisha-halo>aisha-muon" in run.detail
    said = notes(chain.cafe)
    assert sum("zaxira modelga" in n for n in said) == 1
    assert sum("tezkor modelimga" in n for n in said) == 1


def test_a_setup_problem_on_the_main_provider_also_moves_on(chain):
    texts = texts_for(chain.cafe)
    chain.fake.script = [
        httpx.Response(401, json={"error": {"message": "bad key"}}),
        answer(None, *save_all(texts)),
        answer("Tayyor."),
    ]
    run = run_plan(chain.cafe)
    assert run.status == "done" and models(chain.fake)[0] == "deepseek-chat"
    assert "HTTP 401" in run.detail and "model=aisha-halo" in run.detail


def test_a_timeout_on_the_main_provider_moves_on_at_once(chain):
    texts = texts_for(chain.cafe)

    def hang(body):
        raise httpx.ReadTimeout("slow")

    chain.fake.script = [hang, answer(None, *save_all(texts)), answer("Tayyor.")]
    run = run_plan(chain.cafe)
    assert run.status == "done"
    assert models(chain.fake) == ["deepseek-chat", "aisha-halo", "aisha-halo"]


def test_without_a_backup_nothing_changes(chain, monkeypatch):
    monkeypatch.setenv("VOICELAB_API_KEY", "")
    get_settings.cache_clear()
    assert len(compat.providers()) == 1
    chain.fake.script = [DOWN] * compat.MAX_ATTEMPTS
    run = run_plan(chain.cafe)
    assert models(chain.fake) == ["deepseek-chat"] * compat.MAX_ATTEMPTS
    # Today's path: say the connection dropped, then finish from the calculators.
    assert run.status == "done" and "errors=The AI provider returned HTTP 530" in run.detail
    assert "models=" not in run.detail and "fallback=" in run.detail
    said = notes(chain.cafe)
    assert any("Aloqa uzildi" in n for n in said)
    assert not any("zaxira" in n for n in said)


def test_when_every_model_fails_the_run_ends_as_before(chain):
    chain.fake.script = [DOWN] * (2 + 2 + compat.MAX_ATTEMPTS)
    run = run_plan(chain.cafe)
    assert models(chain.fake) == (
        ["deepseek-chat"] * 2 + ["aisha-halo"] * 2 + ["aisha-muon"] * compat.MAX_ATTEMPTS
    )
    assert run.status == "done" and "fallback=" in run.detail
    assert "errors=aisha-muon: The AI provider returned HTTP 530" in run.detail
    assert "models=deepseek-chat>aisha-halo>aisha-muon" in run.detail
    assert any("Aloqa uzildi" in n for n in notes(chain.cafe))


def test_the_backup_key_is_masked_in_errors(chain, monkeypatch):
    monkeypatch.setenv("APP_LLM_BACKUP_MODELS", "aisha-muon")
    get_settings.cache_clear()
    leak = {"error": {"message": f"Invalid key {VL_KEY} (also sk-abcdef123456)"}}
    chain.fake.script = [DOWN, DOWN, httpx.Response(401, json=leak)]
    run = run_plan(chain.cafe)
    assert run.status == "failed"  # a setup problem on the last model: not hidden
    assert "VOICELAB_API_KEY" in run.detail and "aisha-muon: " in run.detail
    finished = json.dumps(events(chain.cafe)[-1][1])
    for text in (run.detail, finished):
        assert VL_KEY not in text and "vlk_test" not in text and "abcdef123456" not in text
    assert compat._scrub(f"key {VL_KEY[:-3]}xyz and {KEY}") == "key vlk_*** and ***"


def test_the_chat_uses_the_same_chain(chain):
    chain.fake.script = [DOWN, DOWN, answer("Salom! Qanday yordam bera olaman?")]
    with db.session() as session:
        business = session.get(db.Business, chain.cafe)
        run = runs.start_chat_run(session, business, "Salom", background=False)
        assert run.status == "done"
        assert "model=aisha-halo" in run.detail and "models=deepseek-chat>aisha-halo" in run.detail
    chat = chain.client.get(f"/api/businesses/{chain.cafe}/chat").json()
    assert chat["messages"][-1]["text"].startswith("Salom!")


def test_a_long_conversation_is_shortened_to_fit_a_backup():
    messages = [{"role": "system", "content": "s"}, {"role": "user", "content": "task"}]
    for n in range(70):
        messages.append(
            {
                "role": "assistant",
                "content": f"step {n}",
                "tool_calls": [
                    {
                        "id": f"c{n}",
                        "type": "function",
                        "function": {"name": "get_plan", "arguments": "{}"},
                    }
                ],
            }
        )
        messages.append({"role": "tool", "tool_call_id": f"c{n}", "content": f'{{"n": {n}}}'})
    original = json.dumps(messages)
    sent = compat._fit(messages, 100)
    assert json.dumps(messages) == original  # the conversation itself is untouched
    assert len(sent) <= 100 and sent[0] == messages[0]
    assert sent[1]["content"].startswith("task\n\n[Earlier steps")
    assert "called get_plan" in sent[1]["content"] and "step 0" in sent[1]["content"]
    assert sent[2]["role"] == "assistant" and sent[-1] == messages[-1]
    # Every tool result still follows its call.
    calls = {c["id"] for m in sent for c in m.get("tool_calls") or []}
    assert all(m["tool_call_id"] in calls for m in sent if m["role"] == "tool")
    assert compat._fit(messages[:50], 100) == messages[:50]  # short enough: sent as it is


def test_a_large_conversation_is_shortened_to_the_byte_budget():
    page = json.dumps({"text": "x" * 9000})
    messages = [{"role": "system", "content": "s" * 2000}, {"role": "user", "content": "task"}]
    for n in range(20):
        fn = {"name": "read_page", "arguments": "{}"}
        messages.append(
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [{"id": f"r{n}", "type": "function", "function": fn}],
            }
        )
        messages.append({"role": "tool", "tool_call_id": f"r{n}", "content": page})
    assert compat._size(messages) > 150_000
    sent = compat._fit(messages, 100, 60_000)
    assert compat._size(sent) <= 60_000 and len(sent) == len(messages)
    assert sent[-1]["content"] == page  # the latest results stay whole while that is enough
    assert sent[2]["content"] is None and "shortened to fit" in sent[3]["content"]
    assert messages[3]["content"] == page  # the conversation itself is untouched


def test_every_request_to_a_backup_fits_its_limits(chain, monkeypatch):
    monkeypatch.setattr(compat, "BACKUP_MAX_BYTES", 40_000)
    get_settings.cache_clear()
    texts = texts_for(chain.cafe)
    plan_calls = [answer(None, call(f"g{n}", "get_plan")) for n in range(6)]
    chain.fake.script = [DOWN, DOWN, *plan_calls, answer(None, *save_all(texts)), answer("Tayyor.")]
    run = run_plan(chain.cafe)
    assert run.status == "done"
    backup = chain.fake.requests[2:]
    assert max(compat._size(r.body) for r in backup) <= 40_000
    # Without the budget the last request would have been larger: it was really shortened.
    assert "shortened to fit" in json.dumps(backup[-1].body["messages"])
