import json
import tarfile

import pytest
import requests

from ai import place_ai
from conftest import with_settings

TOKEN = "secret-token"
GROQ_KEY = "secret-groq-key"
CONFIG = with_settings({"cloudflare": {"account_id": "abc123", "api_token": TOKEN}, "groq": {"api_key": GROQ_KEY}})
SERVICES = {s["name"]: s for s in CONFIG["place_ai"]["services"]}
for service in SERVICES.values():
    service["seconds_between_questions"] = 0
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


def only(name, config=CONFIG):
    return {**config, "place_ai": {**config["place_ai"], "services": [SERVICES[name]]}}


def ask(monkeypatch, answer, job=JOB, config=only("cloudflare")):
    """What place_ai.ask returns when the service gives `answer` (raised when it is an error), and what it was sent."""
    sent = {}

    def post(url, **kwargs):
        sent.update(kwargs, url=url)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(place_ai.requests, "post", post)
    return place_ai.ask(job, config, {}), sent


@pytest.mark.parametrize("content", [json.dumps(GOOD), f"```json\n{json.dumps(GOOD)}\n```"])
def test_the_ai_answer_is_read(monkeypatch, capsys, content):
    """S83.3: the towns and the ad's words come back by subject; the text sent holds no email and no phone number."""
    found, sent = ask(monkeypatch, Answer(content))
    assert found == place_ai.Answer({"place": place_ai.Found([("Valladolid", "Spain")], WORDS)}, "cloudflare", 5.43)
    assert capsys.readouterr().out == ""
    text = json.dumps(sent["json"], ensure_ascii=False)
    assert WORDS in text and JOB["title"] in text and JOB["location"] in text and "1.400 €" in text
    for private in ("hotel.es", "123 45 67", "123.456", "123-456", TOKEN):
        assert private not in text
    assert sent["json"]["chat_template_kwargs"] == {"enable_thinking": False}    # else some answers are cut
    assert sent["timeout"] == SERVICES["cloudflare"]["timeout_seconds"]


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
    assert found.units == (5.43 if answer in UNREADABLE else None)
    assert out.count("\n") == 1 and said in out and TOKEN not in out


def test_a_missing_key_asks_nothing(monkeypatch, capsys):
    found, sent = ask(monkeypatch, Answer("{}"), config=only("cloudflare", with_settings({"cloudflare": {"account_id": "", "api_token": ""}})))
    assert found.found is None and not sent
    assert "cloudflare.account_id" in capsys.readouterr().out


def test_a_long_ad_is_cut(monkeypatch):
    _, sent = ask(monkeypatch, Answer(json.dumps(GOOD)), job={**JOB, "description": "x" * 50_000})
    assert sent["json"]["messages"][-1]["content"].count("x" * 100) == CONFIG["place_ai"]["longest_text"] // 100


USED_UP = Answer(status=429, body={"errors": [{"message": "You have used up your daily free allocation"}]})


@pytest.mark.parametrize("first, config, asked", [
    (USED_UP, CONFIG, {}),
    (Answer(status=500, body="<html>"), CONFIG, {}),
    (Answer(status=307, body="<html>"), CONFIG, {}),    # a network filter
    (requests.Timeout(), CONFIG, {}),
    (Answer("I think it is Valladolid"), CONFIG, {}),
    (None, CONFIG, {"cloudflare": SERVICES["cloudflare"]["daily_questions"]}),     # None: never asked
    (None, {**CONFIG, "cloudflare": {}}, {}),
])
def test_the_next_service_answers(monkeypatch, capsys, first, config, asked):
    """S83.10: a service used up, down, unreadable, at its daily maximum or with no key passes the ad on."""
    hosts = []

    def post(url, **kwargs):
        hosts.append(url.split("/")[2])
        answer = first if "cloudflare" in url else Answer(body={
            "choices": [{"message": {"content": json.dumps(GOOD)}}], "usage": {"total_tokens": 1500}})
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(place_ai.requests, "post", post)
    before = dict(asked)
    found = place_ai.ask(JOB, config, asked)
    assert found == place_ai.Answer({"place": place_ai.Found([("Valladolid", "Spain")], WORDS)}, "groq", 1500)
    assert hosts == ([] if first is None else ["api.cloudflare.com"]) + ["api.groq.com"]
    assert asked["groq"] == 1
    if first is USED_UP:    # not asked again that day
        assert asked["cloudflare"] == SERVICES["cloudflare"]["daily_questions"]
    else:
        assert asked.get("cloudflare", 0) == before.get("cloudflare", 0) + (first is not None)
    out = capsys.readouterr().out
    assert out.count("\n") == 1 and "cloudflare" in out


def test_three_services_with_no_answer_give_none(monkeypatch, capsys):
    monkeypatch.setattr(place_ai.requests, "post", lambda url, **kwargs: Answer(status=503, body="down"))
    monkeypatch.setattr(place_ai.local_ai, "address", lambda service: "http://127.0.0.1:1")
    assert place_ai.ask(JOB, CONFIG, {}).found is None
    assert capsys.readouterr().out.count("\n") == 3


def test_the_small_ai_is_held_to_the_form_of_the_answer(monkeypatch):
    """S83.10: with no form imposed, it puts "words" outside "place" in 1 answer out of 4."""
    monkeypatch.setattr(place_ai.local_ai, "address", lambda service: "http://127.0.0.1:1")
    _, sent = ask(monkeypatch, Answer(json.dumps(GOOD)), config=only("github_machine"))
    place = sent["json"]["response_format"]["schema"]["properties"]["place"]
    assert place["required"] == ["towns", "words"]
    _, sent = ask(monkeypatch, Answer(json.dumps(GOOD)))
    assert "response_format" not in sent["json"]


@pytest.mark.parametrize("second_towns, agree", [(["VALLADOLID"], True), (["Valladolid", "Barcelona"], False), ([], False)])
def test_the_two_sizes_of_the_small_ai_must_name_the_same_towns(monkeypatch, capsys, second_towns, agree):
    """S83.10: alone, one size finds too few towns and the other judges good jobs too far."""
    small = SERVICES["github_machine"]
    second = {"place": {"towns": [{"town": t, "country": "Spain"} for t in second_towns], "words": "x"}}
    monkeypatch.setattr(place_ai.local_ai, "address", lambda service: "http://" + service["model"])

    def post(url, **kwargs):
        assert url == f"http://{kwargs['json']['model']}/v1/chat/completions"
        content = GOOD if kwargs["json"]["model"] == small["model"] else second
        return Answer(body={"choices": [{"message": {"content": json.dumps(content)}}], "usage": {"total_tokens": 1000}})

    monkeypatch.setattr(place_ai.requests, "post", post)
    found = place_ai.ask(JOB, only("github_machine"), {})
    assert found.units == 2000
    assert found.found == ({"place": place_ai.Found([("Valladolid", "Spain")], WORDS)} if agree else None)
    assert ("different towns" in capsys.readouterr().out) != agree


def test_the_small_ai_starts_only_on_the_github_machine(monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(place_ai.local_ai, "_start", lambda service: pytest.fail("started"))
    with pytest.raises(RuntimeError, match="GitHub"):
        place_ai.local_ai.address(SERVICES["github_machine"])


def test_a_small_ai_that_cannot_start_is_tried_once(monkeypatch):
    tries = []

    def start(service):
        tries.append(service)
        raise OSError("no download")

    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(place_ai.local_ai, "_start", start)
    monkeypatch.setattr(place_ai.local_ai, "_started", {})
    for _ in range(2):
        with pytest.raises(RuntimeError, match="no download"):
            place_ai.local_ai.address(SERVICES["github_machine"])
    assert len(tries) == 1


def test_the_program_of_the_small_ai_is_unpacked_once(tmp_path):
    """S83.10: unpacked again for the second model, it overwrites the program the first one runs ("Text file busy")."""
    (tmp_path / "llama-server").write_text("program")
    archive = tmp_path / "llama.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(tmp_path / "llama-server", "llama/llama-server")
    server = place_ai.local_ai._unpacked(archive)
    server.write_text("running")
    assert place_ai.local_ai._unpacked(archive).read_text() == "running"


def test_the_question_about_the_work_mode_is_asked_alone(monkeypatch, capsys):
    """S84: the question about the town stays the one tried on the checked ads; only the services tried on the work mode
    are asked about it."""
    said = {"work mode": {"mode": "Remote", "words": WORDS}}
    sent = []

    def post(url, **kwargs):
        sent.append(kwargs["json"]["messages"][0]["content"])
        return Answer(json.dumps(said))

    monkeypatch.setattr(place_ai.requests, "post", post)
    found = place_ai.ask(JOB, only("cloudflare"), {}, "work mode")
    assert found.found == {"work mode": place_ai.Mode("Remote", WORDS)}
    assert "towns" not in sent[0]
    place_ai.ask(JOB, only("cloudflare"), {})
    assert "work mode" not in sent[1] and "Not clear" not in sent[1]
    said["work mode"]["mode"] = "Sometimes"
    assert place_ai.ask(JOB, only("cloudflare"), {}, "work mode").found is None
    sent.clear()
    assert place_ai.ask(JOB, only("github_machine"), {}, "work mode").found is None and sent == []
    assert "work mode" in place_ai.why_none(only("github_machine"), {}, "work mode")


def test_only_the_question_about_the_search_holds_the_keywords(monkeypatch):
    """S85.2"""
    said = {"search": {"match": "no", "words": WORDS}}
    sent = []

    def post(url, **kwargs):
        sent.append(json.dumps(kwargs["json"]["messages"], ensure_ascii=False))
        return Answer(json.dumps(said))

    monkeypatch.setattr(place_ai.requests, "post", post)
    config = only("cloudflare")
    config["place_ai"]["services"] = [{**SERVICES["cloudflare"], "subjects": ["place", "work mode", "search"]}]
    job = {**JOB, "searches": ["gestión de nóminas", "secretaria"]}
    assert place_ai.ask(job, config, {}, "search").found == {"search": place_ai.Match("no", WORDS)}
    assert "gestión de nóminas; secretaria" in sent[0]
    for subject in ("place", "work mode"):
        place_ai.ask(job, config, {}, subject)
    assert not any("nóminas" in question for question in sent[1:])
    said["search"]["match"] = "maybe"
    assert place_ai.ask(job, config, {}, "search").found is None
