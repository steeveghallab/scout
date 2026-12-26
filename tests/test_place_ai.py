import json

import pytest
import requests

import place_ai
from conftest import with_settings

TOKEN = "secret-token"
CONFIG = with_settings({"cloudflare": {"account_id": "abc123", "api_token": TOKEN}})
WORDS = "uno de nuestros hoteles de 5* en Valladolid"
JOB = {"title": "Recepcionista en Valladolid", "location": "Sant Adrià de Besòs", "contact_email": "ana@hotel.es",
       "description": f"Buscamos para {WORDS}. Salario 1.400 €. Escribe a rrhh\\_es@hotel.es o ana@hotel.es, "
                      "llama al 93 123 45 67, (+34) 600.123.456 o 600-123-456."}
GOOD = {"place": {"towns": [{"town": "Valladolid", "country": "Spain"}], "words": WORDS}}


class Answer:
    def __init__(self, content=None, status=200, body=None):
        self.status_code = status
        self.ok = status < 400
        self._body = body if body is not None else {"choices": [{"message": {"content": content}}],
                                                            "usage": {"neurons": 5.43}}

    def json(self):
        if isinstance(self._body, str):
            raise ValueError(self._body)
        return self._body


def ask(monkeypatch, answer, job=JOB, config=CONFIG):
    """What place_ai.ask returns when the service gives `answer` (raised when it is an error), and what it was sent."""
    sent = {}

    def post(url, **kwargs):
        sent.update(kwargs, url=url)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(place_ai.requests, "post", post)
    return place_ai.ask(job, config), sent


@pytest.mark.parametrize("content", [json.dumps(GOOD), f"```json\n{json.dumps(GOOD)}\n```"])
def test_the_ai_answer_is_read(monkeypatch, capsys, content):
    """S83.3: the towns and the ad's words come back by subject; the text sent holds no email and no phone number."""
    found, sent = ask(monkeypatch, Answer(content))
    assert found == place_ai.Answer({"place": place_ai.Found([("Valladolid", "Spain")], WORDS)}, 5.43)
    assert capsys.readouterr().out == ""
    text = json.dumps(sent["json"], ensure_ascii=False)
    assert WORDS in text and JOB["title"] in text and JOB["location"] in text and "1.400 €" in text
    for private in ("hotel.es", "123 45 67", "123.456", "123-456", TOKEN):
        assert private not in text
    assert sent["json"]["chat_template_kwargs"] == {"enable_thinking": False}    # else some answers are cut
    assert sent["timeout"] == CONFIG["place_ai"]["timeout_seconds"]


def test_an_ad_that_names_no_town_is_an_answer(monkeypatch):
    found, _ = ask(monkeypatch, Answer('{"place": {"towns": [], "words": ""}}'))
    assert found.found == {"place": place_ai.Found([], "")}


UNREADABLE = [Answer(content) for content in (
    "I think it is Valladolid", None, '{"place": {"towns": "Valladolid", "words": "x"}}',
    '{"place": {"towns": [{"town": null}], "words": "x"}}', '{"title": {}}')]


@pytest.mark.parametrize("answer, said", [
    (Answer(status=500, body="<html>"), "500"),
    (Answer(status=429, body={"errors": [{"message": f"You have used up your daily free allocation {TOKEN}"}]}),
     "daily free allocation"),
    (requests.Timeout(TOKEN), "Timeout"),
    (requests.exceptions.InvalidHeader(TOKEN), "InvalidHeader"),
    (Answer(status=429, body={"errors": [{"message": "Too many requests"}]}), "Too many requests"),
    (Answer(body="not json"), "cannot be read"),
    (Answer(body=[]), "cannot be read"),
    *((answer, "cannot be read") for answer in UNREADABLE),
])
def test_no_answer_is_said_in_one_line_without_the_key(monkeypatch, capsys, answer, said):
    found, _ = ask(monkeypatch, answer)
    out = capsys.readouterr().out
    assert found.found is None
    assert found.used_up == (said == "daily free allocation")
    assert found.units == (5.43 if answer in UNREADABLE else None)
    assert out.count("\n") == 1 and said in out and TOKEN not in out


def test_a_missing_key_asks_nothing(monkeypatch, capsys):
    found, sent = ask(monkeypatch, Answer("{}"), config=with_settings({"cloudflare": {"account_id": "", "api_token": ""}}))
    assert found.found is None and not sent
    assert "cloudflare.account_id" in capsys.readouterr().out


def test_a_long_ad_is_cut(monkeypatch):
    _, sent = ask(monkeypatch, Answer(json.dumps(GOOD)), job={**JOB, "description": "x" * 50_000})
    assert sent["json"]["messages"][-1]["content"].count("x" * 100) == CONFIG["place_ai"]["longest_text"] // 100
