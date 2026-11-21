"""The start form by voice: speech to text (fake VoiceLab), one model call (fake), strict checks."""

from __future__ import annotations

import json

import httpx
import pytest

from app import voice
from app.agent import compat, extract
from app.config import get_settings
from tests.test_voice import KEY, client, lab  # noqa: F401 - fixtures

SAID = (
    "I want to open a café in Chilanzar, I have 150 million of my own and need a "
    "200 million loan, rent is about 12 million"
)
ANSWER = {
    "type": {"value": "cafe", "heard": "a café"},
    "region": None,
    "district": {"value": "1726294", "heard": "in Chilanzar"},
    "own": {"value": 150000000, "heard": "150 million of my own"},
    "loan": {"value": "200 000 000", "heard": "200 million loan"},
    "check": None,
    "customers": None,
    "rent": {"value": 12000000, "heard": "rent is about 12 million"},
}


class FakeModel:
    """A chat-completions provider that answers with `answer` (a dict, or raw text)."""

    def __init__(self, answer):
        self.answer = answer
        self.requests: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(json.loads(request.content))
        content = self.answer if isinstance(self.answer, str) else json.dumps(self.answer)
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


@pytest.fixture
def model(monkeypatch, lab):  # noqa: F811
    fake = FakeModel(ANSWER)
    monkeypatch.setenv("APP_LLM_BASE_URL", "https://llm.example/v1")
    monkeypatch.setenv("APP_LLM_API_KEY", "sk-test-llm-key-123")
    get_settings.cache_clear()
    monkeypatch.setattr(
        compat, "_client", lambda timeout: httpx.Client(transport=httpx.MockTransport(fake))
    )
    return fake


def post(client, lang="en", stt="auto", audio=b"\x1aE\xdf\xa3 webm bytes", kind="audio/webm"):  # noqa: F811
    return client.post(
        f"/api/voice/intake?lang={lang}&stt={stt}", content=audio, headers={"Content-Type": kind}
    )


def test_a_cafe_in_chilanzar_with_its_money(client, lab, model):  # noqa: F811
    lab.transcript = SAID
    response = post(client)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["transcript"] == SAID and body["language"] == "en"
    assert body["fields"] == {
        "type": "cafe",
        "district": "1726294",
        "region": "1726",  # a district brings its region
        "own": 150_000_000,
        "loan": 200_000_000,
        "rent": 12_000_000,
    }
    assert body["heard"]["own"] == "150 million of my own"
    assert body["say"] == (
        "Got it: cafe, Chilanzar district, 150 million of your own, a 200 million loan, "
        "rent of 12 million a month. Anything to change?"
    )
    # The model got the lists to choose from and the transcript, and nothing secret.
    (request,) = model.requests
    assert (
        "cafe:" in request["messages"][0]["content"]
        and "1726294" in request["messages"][0]["content"]
    )
    assert request["messages"][1]["content"] == SAID
    assert KEY not in response.text and "sk-test" not in response.text


def test_russian_and_uzbek_confirmations(client, lab, model):  # noqa: F811
    lab.transcript = SAID
    assert post(client, lang="ru").json()["say"] == (
        "Понял: кафе, Чиланзарский район, свои 150 миллионов, кредит 200 миллионов, "
        "аренда 12 миллионов в месяц. Что-нибудь поменять?"
    )
    lab.stt_polls = 0
    assert post(client, lang="uz").json()["say"] == (
        "Tushundim: kafe, Chilonzor tumani, o‘zingizda 150 million, 200 million kredit, "
        "ijara oyiga 12 million. Biror narsani o‘zgartiramizmi?"
    )


def test_the_language_to_hear_goes_to_voicelab(client, lab, model):  # noqa: F811
    lab.transcript = SAID
    post(client, stt="ru")
    sent = next(r for r in lab.calls if r.url.path == "/v1/stt")
    assert b'name="language"\r\n\r\nru' in sent.content
    lab.stt_polls = 0
    post(client, stt="auto")
    sent = [r for r in lab.calls if r.url.path == "/v1/stt"][-1]
    assert b'name="language"\r\n\r\nauto' in sent.content


def test_what_is_not_in_our_lists_or_not_said_is_dropped(client, lab, model):  # noqa: F811
    lab.transcript = "A bakery in Atlantis, rent 9 million"
    model.answer = {
        "type": {"value": "bakery", "heard": "A bakery"},
        "district": {"value": "9999999", "heard": "in Atlantis"},
        "region": {"value": "0000", "heard": "Atlantis"},
        "own": {"value": 300000000, "heard": "300 million of my own"},  # never said
        "check": {"value": 45000, "heard": ""},  # no words for it
        "rent": {"value": 9, "heard": "rent 9 million"},  # not plausible as so'm
        "customers": "80",
    }
    body = post(client).json()
    assert body["fields"] == {"type": "bakery"}
    assert body["say"] == "Got it: bakery. Anything to change?"


def test_a_district_named_instead_of_coded(client, lab, model):  # noqa: F811
    lab.transcript = "Кафе в Чиланзаре"
    model.answer = (
        "```json\n"
        + json.dumps({"district": {"value": "Чиланзар", "heard": "в Чиланзаре"}})
        + "\n```"
    )
    body = post(client, lang="ru").json()
    assert body["fields"] == {"district": "1726294", "region": "1726"}


def test_nothing_understood_is_a_422_with_a_friendly_line(client, lab, model):  # noqa: F811
    lab.transcript = "hmm"
    model.answer = dict.fromkeys(extract.FIELDS)
    response = post(client)
    assert response.status_code == 422
    assert response.json()["say"] == "Sorry, I didn’t catch that. Try again?"
    lab.stt_polls = 0
    lab.transcript = ""
    response = post(client, lang="uz")
    assert response.status_code == 422 and "tushunmadim" in response.json()["say"]


def test_limits_and_unavailable(client, lab, model, monkeypatch):  # noqa: F811
    assert post(client, audio=b"").status_code == 400
    monkeypatch.setattr("app.api.voice.MAX_AUDIO", 10)
    assert post(client, audio=b"x" * 11).status_code == 413
    monkeypatch.setattr("app.api.voice.MAX_AUDIO", 10 * 1024 * 1024)
    assert post(client, kind="text/plain").status_code == 503  # not audio VoiceLab takes
    lab.mode = "error"
    response = post(client)
    assert response.status_code == 503 and KEY not in response.text
    lab.mode = "ok"
    monkeypatch.setenv("VOICELAB_API_KEY", "")
    get_settings.cache_clear()
    assert post(client).status_code == 503


def test_no_model_answers(client, lab, model, monkeypatch):  # noqa: F811
    lab.transcript = SAID

    def down(request):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(
        compat, "_client", lambda timeout: httpx.Client(transport=httpx.MockTransport(down))
    )
    response = post(client)
    assert response.status_code == 503 and "sk-test" not in response.text


def test_transcribe_polls_and_maps_the_language(lab):  # noqa: F811
    lab.transcript = "Salom"
    lab.spoken = "uz"
    assert voice.transcribe(b"audio", "audio/webm;codecs=opus", "auto") == {
        "text": "Salom",
        "language": "uz",
    }
    assert lab.stt_polls == 2


def test_a_dollar_sign_from_speech_to_text_is_dropped():
    said = "I have $150 million of my own and need a $ 200 million loan"
    assert extract.clean_transcript(said) == (
        "I have 150 million of my own and need a 200 million loan"
    )
    assert extract.clean_transcript("rent is $ about") == "rent is $ about"


def test_what_it_costs_to_open_and_no_loan(client, lab, model):  # noqa: F811
    lab.transcript = (
        "I want a café, I need about 300 million to open, I have 150 million and I don't "
        "want a loan"
    )
    model.answer = {
        "type": {"value": "cafe", "heard": "a café"},
        "startup_cost": {"value": 300000000, "heard": "I need about 300 million to open"},
        "own": {"value": 150000000, "heard": "I have 150 million"},
        # The model read a loan sum too; "no loan" wins.
        "loan": {"value": 150000000, "heard": "150 million"},
        "no_loan": {"value": True, "heard": "I don't want a loan"},
    }
    body = post(client).json()
    assert body["fields"] == {
        "type": "cafe",
        "startup_cost": 300_000_000,
        "own": 150_000_000,
        "loan": 0,
        "no_loan": True,
    }
    assert body["heard"]["loan"] == "I don't want a loan"
    assert body["say"] == (
        "Got it: cafe, 300 million to open, 150 million of your own, no loan. Anything to change?"
    )
    lab.stt_polls = 0
    assert post(client, lang="ru").json()["say"] == (
        "Понял: кафе, на открытие нужно 300 миллионов, свои 150 миллионов, без кредита. "
        "Что-нибудь поменять?"
    )
    lab.stt_polls = 0
    assert post(client, lang="uz").json()["say"] == (
        "Tushundim: kafe, ochish uchun 300 million kerak, o‘zingizda 150 million, kreditsiz. "
        "Biror narsani o‘zgartiramizmi?"
    )


def test_no_loan_in_russian_and_uzbek(client, lab, model):  # noqa: F811
    lab.transcript = "Хочу открыть кафе без кредита"
    model.answer = {"no_loan": {"value": True, "heard": "без кредита"}}
    assert post(client, lang="ru").json()["fields"] == {"loan": 0, "no_loan": True}
    lab.stt_polls = 0
    lab.transcript = "Kafe ochmoqchiman, kreditsiz"
    model.answer = {"no_loan": {"value": True, "heard": "kreditsiz"}}
    body = post(client, lang="uz").json()
    assert body["fields"] == {"loan": 0, "no_loan": True}
    assert body["say"] == "Tushundim: kreditsiz. Biror narsani o‘zgartiramizmi?"


def test_a_start_up_cost_or_no_loan_that_does_not_hold_is_dropped(client, lab, model):  # noqa: F811
    lab.transcript = "A café, it costs 5 to open, and maybe a loan"
    model.answer = {
        "startup_cost": {"value": 5, "heard": "it costs 5 to open"},  # not plausible as so'm
        "no_loan": {"value": "maybe", "heard": "maybe a loan"},  # not a clear no
        "type": {"value": "cafe", "heard": "A café"},
    }
    assert post(client).json()["fields"] == {"type": "cafe"}
