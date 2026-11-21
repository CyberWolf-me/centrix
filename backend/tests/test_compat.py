"""The OpenAI-compatible runner on a fake provider: no network, no key."""

import json
from datetime import date
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient
from test_api import DILNOZA

from app import db
from app.agent import compat, runs, scripted
from app.config import get_settings
from app.events import events_after
from app.main import create_app
from app.services import businesses, instant

KEY = "sk-test-0123456789abcdef"


class FakeProvider:
    """Answers chat-completions requests from a script and remembers what it was sent."""

    def __init__(self):
        self.script = []
        self.requests = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        self.requests.append(
            SimpleNamespace(url=str(request.url), headers=request.headers, body=body)
        )
        assert self.script, "the runner asked more often than the script expects"
        step = self.script.pop(0)
        if callable(step):
            step = step(body)
        return step if isinstance(step, httpx.Response) else httpx.Response(200, json=step)


def answer(content=None, *calls, reasoning=None):
    """One model answer; usage is left out on purpose, as some providers do."""
    message = {"role": "assistant", "content": content}
    if calls:
        message["tool_calls"] = list(calls)
    if reasoning:
        message["reasoning_content"] = reasoning
    finish = "tool_calls" if calls else "stop"
    return {"id": "r", "choices": [{"index": 0, "message": message, "finish_reason": finish}]}


def call(call_id, name, raw=None, **args):
    arguments = raw if raw is not None else json.dumps(args, ensure_ascii=False)
    return {"id": call_id, "type": "function", "function": {"name": name, "arguments": arguments}}


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setattr(instant, "today", lambda: date(2026, 11, 17))
    for name, value in {
        "APP_AGENT_MODE": "auto",
        "APP_EXAMPLE_STEP_SECONDS": "0",
        "APP_RUN_DEADLINE_SECONDS": "30",
        "APP_RUN_IN_BACKGROUND": "false",
        "APP_LLM_BASE_URL": "https://llm.example/v1/",
        "APP_LLM_API_KEY": KEY,
        "APP_LLM_MODEL": "deepseek-chat",
        "APP_SEARCH_PROVIDER": "",
        "APP_LLM_BACKUP_ENABLED": "false",  # backups only where a test sets them up
    }.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    db.init_engine("sqlite://")
    fake = FakeProvider()
    transport = httpx.MockTransport(fake.handler)
    monkeypatch.setattr(compat, "_client", lambda timeout: httpx.Client(transport=transport))
    monkeypatch.setattr(compat, "_pause", lambda seconds: None)
    with TestClient(create_app()) as client:
        cafe = client.post("/api/businesses", json=DILNOZA).json()["business"]["id"]
        yield SimpleNamespace(client=client, fake=fake, cafe=cafe)
    get_settings.cache_clear()


def texts_for(cafe):
    with db.session() as session:
        return scripted.section_texts(
            businesses.view(session, session.get(db.Business, cafe)), "uz"
        )


def run_plan(cafe):
    with db.session() as session:
        run = runs.start_plan_run(session, session.get(db.Business, cafe), background=False)
        return SimpleNamespace(**runs.run_view(run), session_id=run.session_id)


def events(cafe):
    with db.session() as session:
        return [(e.type, e.payload) for e in events_after(session, cafe, 0, limit=500)]


def save_all(texts, prefix="s", skip=()):
    return [
        call(f"{prefix}{n}", "save_section", section_id=section_id, markdown=text)
        for n, (section_id, text) in enumerate(texts.items())
        if section_id not in skip
    ]


def test_ai_is_available_with_a_compatible_provider(env):
    assert runs.ai_available()
    assert env.client.get("/api/meta/status").json() == {"ai_available": True}


def test_plan_run_calls_tools_rewrites_a_rejected_section_and_finishes(env):
    texts = texts_for(env.cafe)

    def after_rejection(body):
        result = json.loads(body["messages"][-1]["content"])
        assert body["messages"][-1]["tool_call_id"] == "c4"
        assert result["saved"] is False and result["rejected_numbers"][0]["raw"] == "9,11 mln"
        return answer(None, *save_all(texts))

    env.fake.script = [
        answer("Raqamlaringizni o'qiyapman.", call("c1", "get_plan"), reasoning="hmm..."),
        answer(None, call("c2", "market_snapshot"), call("c3", "get_benchmarks")),
        # An invented figure first: it must be rejected and the rejection sent back.
        answer(None, call("c4", "save_section", section_id="loan", markdown="Oylik to'lov 9,11 mln so'm.")),
        after_rejection,
        answer("Reja tayyor."),
    ]  # fmt: skip
    run = run_plan(env.cafe)
    assert (run.mode, run.status, run.cost_usd, run.session_id) == ("ai", "done", None, None)
    assert run.detail.startswith("runner=compat model=deepseek-chat stop=end requests=5")
    assert "fallback" not in run.detail

    first = env.fake.requests[0]
    assert first.url == "https://llm.example/v1/chat/completions"
    assert first.headers["authorization"] == f"Bearer {KEY}"
    assert first.body["model"] == "deepseek-chat"
    names = [t["function"]["name"] for t in first.body["tools"]]
    assert names == list(compat.PLANNER_TOOLS) and "record_fact" not in names
    assert all(
        t["type"] == "function" and "parameters" in t["function"] for t in first.body["tools"]
    )
    system = first.body["messages"][0]["content"]
    assert "market_snapshot" in system and "web_search" not in system and "/mnt/" not in system
    # The reasoning text never goes back to the provider.
    for request in env.fake.requests:
        assert all("reasoning_content" not in m for m in request.body["messages"])
    assert env.fake.requests[1].body["messages"][2]["content"] == "Raqamlaringizni o'qiyapman."

    log = events(env.cafe)
    types = [t for t, _ in log]
    assert types.count("plan.section_rejected") == 1
    assert types.count("plan.section_saved") == len(texts)
    assert [p["step"] for t, p in log if t == "run.step"] == ["read", "market", "write", "check"]
    assert types[-1] == "run.finished" and log[-1][1]["status"] == "done"
    notes = [p["text"] for t, p in log if t == "run.activity"]
    assert "Raqamlaringizni o'qiyapman." in notes and "Reja tayyor." in notes
    plan = env.client.get(f"/api/businesses/{env.cafe}/plan").json()
    assert all(s["narrative"] for s in plan["sections"] if s["id"] != "appendix")


def test_malformed_arguments_and_unoffered_tools_get_an_error_result(env):
    texts = texts_for(env.cafe)

    def check_errors(body):
        results = {m["tool_call_id"]: json.loads(m["content"]) for m in body["messages"][-2:]}
        assert "not valid JSON" in results["bad"]["error"]
        assert "Unknown tool: record_fact" in results["fact"]["error"]
        return answer(None, *save_all(texts))

    env.fake.script = [
        answer(
            None,
            call("bad", "save_section", raw='{"section_id": "loan", "markdown": "unterminated'),
            call("fact", "record_fact", label="x", value=5, source_url="https://x.uz", quote="q"),
        ),
        check_errors,
        answer("Tayyor."),
    ]
    run = run_plan(env.cafe)
    assert run.status == "done"
    with db.session() as session:
        assert not session.query(db.Fact).count()  # the planner cannot record facts here


def test_early_stop_asks_once_then_fills_the_rest_from_the_calculators(env):
    texts = texts_for(env.cafe)
    env.fake.script = [
        answer(None, *save_all(texts, skip=("risks", "taxes"))),
        answer("Tayyor."),
        # Reminded about the missing sections, the model writes one and stops again.
        answer(None, call("t", "save_section", section_id="taxes", markdown=texts["taxes"])),
        answer("Tayyor."),
    ]
    run = run_plan(env.cafe)
    assert run.status == "done"
    assert "fallback=risks" in run.detail
    reminder = env.fake.requests[2].body["messages"][-1]
    assert reminder["role"] == "user" and "risks" in reminder["content"]
    assert "taxes" in reminder["content"]

    notes = [p["text"] for t, p in events(env.cafe) if t == "run.activity"]
    assert any("hisob-kitoblardan yozyapman" in n for n in notes)
    plan = env.client.get(f"/api/businesses/{env.cafe}/plan").json()
    risks = next(s for s in plan["sections"] if s["id"] == "risks")
    assert risks["narrative"]["markdown"] == texts["risks"]


def test_server_errors_and_rate_limits_are_retried(env):
    texts = texts_for(env.cafe)
    env.fake.script = [
        httpx.Response(503, json={"error": {"message": "overloaded"}}),
        httpx.Response(429, headers={"retry-after": "1"}, json={"error": {"message": "slow"}}),
        answer(None, *save_all(texts)),
        answer("Tayyor."),
    ]
    assert run_plan(env.cafe).status == "done"
    assert len(env.fake.requests) == 4


def test_a_wrong_key_fails_clearly_without_leaking_it(env):
    message = f"Incorrect API key provided: {KEY}"
    env.fake.script = [httpx.Response(401, json={"error": {"message": message}})]
    run = run_plan(env.cafe)
    assert run.status == "failed"
    assert "HTTP 401" in run.detail and "APP_LLM_API_KEY" in run.detail
    assert KEY not in run.detail and KEY[:12] not in run.detail
    assert len(env.fake.requests) == 1  # not retried
    finished = events(env.cafe)[-1]
    assert finished[0] == "run.finished" and KEY not in json.dumps(finished[1])
    # A setup problem is not hidden behind template text.
    plan = env.client.get(f"/api/businesses/{env.cafe}/plan").json()
    assert not any(s["narrative"] for s in plan["sections"])


def test_a_wrong_model_name_is_reported(env):
    env.fake.script = [httpx.Response(404, json={"error": {"message": "Model Not Exist"}})]
    run = run_plan(env.cafe)
    assert run.status == "failed" and "APP_LLM_MODEL" in run.detail


def test_chat_what_if_changes_an_assumption_and_is_checked(env):
    env.fake.script = [
        answer(None, call("u1", "update_assumptions", changes={"assumptions": {"monthly_rent": 15_000_000}})),
        answer("Ijara oshsa, oylik foyda 21,13 mln so'm bo'ladi."),  # invented
        answer("Ijara oshsa, kutilgan oylik foyda 25,72 mln so'm bo'ladi."),
    ]  # fmt: skip
    with db.session() as session:
        business = session.get(db.Business, env.cafe)
        run = runs.start_chat_run(session, business, "Ijara 15 mln bo'lsa-chi?", background=False)
        assert (run.status, run.session_id, run.cost_cents) == ("done", None, None)

    chat = env.client.get(f"/api/businesses/{env.cafe}/chat").json()
    assert chat["available"]
    assert [m["role"] for m in chat["messages"]] == ["user", "assistant"]
    assert chat["messages"][1]["text"].endswith("25,72 mln so'm bo'ladi.")
    assert chat["messages"][1]["unverified"] == []
    assert env.client.get(f"/api/businesses/{env.cafe}").json()["inputs_version"] == 2

    first = env.fake.requests[0].body
    assert [t["function"]["name"] for t in first["tools"]] == list(compat.ADVISOR_TOOLS)
    assert first["messages"][-1] == {"role": "user", "content": "Ijara 15 mln bo'lsa-chi?"}
    assert "current_figures" in first["messages"][0]["content"]
    retry = env.fake.requests[2].body["messages"][-1]
    assert retry["role"] == "user" and "21,13 mln" in retry["content"]

    # The next question carries the earlier turns, rebuilt from our own messages.
    env.fake.script = [answer("Ha.")]
    with db.session() as session:
        runs.start_chat_run(session, session.get(db.Business, env.cafe), "Rahmat", background=False)
    sent = env.fake.requests[-1].body["messages"][1:]
    assert [m["role"] for m in sent] == ["user", "assistant", "user"]
    assert sent[1]["content"].endswith("25,72 mln so'm bo'ladi.") and sent[2]["content"] == "Rahmat"


def test_chat_reply_with_figures_no_tool_gave_is_marked(env):
    env.fake.script = [answer("Foyda 21,13 mln so'm."), answer("Foyda 21,13 mln so'm.")]
    with db.session() as session:
        business = session.get(db.Business, env.cafe)
        assert runs.start_chat_run(session, business, "Foyda?", background=False).status == "done"
    reply = env.client.get(f"/api/businesses/{env.cafe}/chat").json()["messages"][1]
    assert reply["unverified"] == ["21,13 mln"]


def test_example_mode_still_wins(env, monkeypatch):
    monkeypatch.setenv("APP_AGENT_MODE", "example")
    get_settings.cache_clear()
    assert not runs.ai_available()
    run = run_plan(env.cafe)
    assert (run.mode, run.status) == ("example", "done")
    assert env.fake.requests == []
