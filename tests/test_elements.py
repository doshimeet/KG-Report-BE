"""Widgets asked for in words: in the chat, and in the request box of the Widgets step."""
import pytest

from app import chat, data_query, elements, model
from app.errors import Failure
from tests.test_chat_model import reply_to, scripted  # noqa: F401
from tests.test_chats import a_chat  # noqa: F401
from tests.test_parse import lists  # noqa: F401

LINE = {"type": "chart", "chart_type": "line"}


@pytest.fixture(autouse=True)
def inline(monkeypatch):
    monkeypatch.setattr(chat, "INLINE", True)
    data_query.answers.clear()


@pytest.mark.parametrize("text, named", [
    ("Show a map and a table of inflation", [{"type": "map"}, {"type": "table"}]),
    ("a bar chart with a key figure and some text", [{"type": "chart", "chart_type": "bar"}, {"type": "kpi", "figures": "one"}, {"type": "narrative"}]),
    ("Key figures and a column graph", [{"type": "kpi", "figures": "all"}, {"type": "chart", "chart_type": "bar"}]),
    ("plot inflation in Kenya", [{"type": "chart"}]),
    ("Forest area and context in Kenya", []),
])
def test_the_elements_named_in_words(text, named):
    assert elements.named(text) == named


def types(widget):
    return [part["type"] for part in widget["content"]["elements"]]


def test_the_chat_makes_the_widget_that_was_asked_for(client, a_chat):
    reply = reply_to(client, a_chat["id"], "Show a widget with a line chart, a table and a text of inflation in Kenya and Uganda, 2015 to 2020")
    [widget] = reply["widgets"]
    assert widget["type"] == "combined" and types(widget) == ["chart", "table", "narrative"]
    assert widget["content"]["elements"][0]["content"]["chart_type"] == "line" and widget["layout"]["height_px"] > 380
    assert widget["verified"]["n"] == widget["verified"]["m"] > 0
    assert "a widget with a line chart, a table and a text" in reply["text"] and "could not find" not in reply["text"]
    made = client.post("/reports/new/widgets/from-chat", json={"chat_id": a_chat["id"], "message_id": reply["id"], "widget_ids": [widget["id"]]}).json()
    stored = client.get(f"/reports/{made['report_id']}").json()
    kept = stored["pages"][0]["widgets"][0]
    assert types(kept) == types(widget) and kept["layout"] == widget["layout"] and stored["verified"]["n"] == stored["verified"]["m"]


def test_the_elements_are_kept_while_the_chat_asks_what_is_missing(client, a_chat):
    assert reply_to(client, a_chat["id"], "A map of inflation in Kenya and Uganda")["question"]["topic"] == "period"
    assert [w["type"] for w in reply_to(client, a_chat["id"], "2015 to 2020")["widgets"]] == ["map"]


def test_separate_widgets_are_made_when_asked_for(client, a_chat):
    reply = reply_to(client, a_chat["id"], "Separate widgets: a map and a table of inflation in Kenya and Uganda, 2015 to 2020")
    assert [w["type"] for w in reply["widgets"]] == ["map", "table"]


def test_the_model_chooses_the_elements(client, a_chat, scripted):
    scripted.said = {"read": {"request": "Inflation in Kenya and Uganda, 2015 to 2020", "widgets": [
        {"title": "Inflation in East Africa", "elements": [{"type": "kpi", "figures": "all", "indicator": "inflation"},
                                                           {"type": "chart", "chart_type": "line", "indicator": "Inflation"},
                                                           {"type": "text", "indicator": "inflation"}]}]},
                     "write": {"text": "Inflation stood at [C1] in 2015."}}
    reply = reply_to(client, a_chat["id"], "how are prices moving in kenia and uganda since 2015?")
    [widget] = reply["widgets"]
    assert widget["title"] == "Inflation in East Africa" and types(widget) == ["kpi", "chart", "narrative"]
    assert reply["model"] == "chat-small" and widget["verified"]["n"] == widget["verified"]["m"]


@pytest.mark.parametrize("bad", [[{"elements": [{"type": "hologram"}]}], [{"elements": []}], "none", [3], [{"elements": [{"type": "chart", "chart_type": "3d"}]}]])
def test_widgets_of_the_model_that_do_not_exist_are_not_made(client, a_chat, scripted, bad):
    scripted.said["read"] = {"request": "Inflation in Kenya and Uganda, 2015 to 2020", "widgets": bad}
    assert [w["type"] for w in reply_to(client, a_chat["id"], "inflation in Kenya and Uganda 2015 to 2020")["widgets"]] == ["chart", "kpi", "table"]


def test_beside_a_report_an_element_alone_is_made_of_its_indicator(client, draft):
    beside = client.post("/chats", json={"report_id": draft["id"]}).json()
    reply = reply_to(client, beside["id"], "Add a map")
    assert [w["type"] for w in reply["widgets"]] == ["map"], reply["text"]


# The request box of the Widgets step

FORM = {"request": "Inflation in Kenya", "economies": [{"code": "KEN", "name": "Kenya"}], "indicators": ["Inflation", "GDP per capita"],
        "period": {"from": 2015, "to": 2020},
        "widgets": [{"id": "a", "title": "", "elements": [LINE | {"indicator": "Inflation"}, {"type": "table", "indicator": "Inflation"}]},
                    {"id": "b", "title": "", "elements": [LINE | {"indicator": "GDP per capita"}]}]}


def ask(client, text):
    reply = client.post("/requests/widgets", json=FORM | {"text": text})
    assert reply.status_code == 200, reply.text
    return reply.json()


def shape(reply):
    return [(w["id"], [(e["type"], e["chart_type"], e["indicator"]) for e in w["elements"]]) for w in reply["widgets"]]


A, B = ("a", [("chart", "line", "Inflation"), ("table", None, "Inflation")]), ("b", [("chart", "line", "GDP per capita")])


@pytest.mark.parametrize("text, widgets", [
    ("Add a map of inflation", [A, B, (None, [("map", None, "Inflation")])]),
    ("Add a bar chart and a text for GDP per capita", [A, B, (None, [("chart", "bar", "GDP per capita"), ("narrative", None, "GDP per capita")])]),
    ("Add a table to widget 2", [A, ("b", [*B[1], ("table", None, "GDP per capita")])]),
    ("Remove widget 1", [B]),
    ("Remove the table", [("a", [A[1][0]]), B]),
    ("Change the line chart in widget 1 to a bar chart", [("a", [("chart", "bar", "Inflation"), A[1][1]]), B]),
    ("Remove inflation", [B]),
])
def test_the_words_change_the_widgets(client, text, widgets):
    reply = ask(client, text)
    assert shape(reply) == widgets and reply["changed"] and not reply["available"] and reply["text"]


def test_the_words_change_what_the_report_covers(client):
    reply = ask(client, "Add Uganda and set the years to 2010 to 2022")
    assert [one["code"] for one in reply["economies"]] == ["KEN", "UGA"] and (reply["period"]["from"], reply["period"]["to"]) == (2010, 2022)
    assert reply["text"] == "Added Uganda. Set the period to 2010 to 2022." and shape(reply) == [A, B]
    assert [one["code"] for one in ask(client, "Only Uganda")["economies"]] == ["UGA"]
    reply = ask(client, "Add a map of population")
    assert reply["indicators"][-1] == "Population, total" and shape(reply)[-1] == (None, [("map", None, "Population, total")])


@pytest.mark.parametrize("text", ["Make it nicer", "Remove Kenya", "Hello"])
def test_words_that_change_nothing_get_help(client, text):
    reply = ask(client, text)
    assert not reply["changed"] and "Add a map of inflation" in reply["text"] and shape(reply) == [A, B]


def test_the_model_reads_the_box(client, answers):
    answers({"add": [{"title": "Prices", "elements": [{"type": "chart", "chart_type": "area", "indicator": "Inflation"}, {"type": "text", "indicator": "population"}]}],
             "replace": [{"widget": 2, "title": "", "elements": [{"type": "kpi", "figures": "one", "indicator": "GDP per capita"}]}],
             "remove": [1, 9], "economies": ["Kenya", "Uganda"], "period": {"from": 2000, "to": 2020}})
    reply = ask(client, "cover uganda too and simplify")
    assert reply["available"] and reply["changed"] and [one["code"] for one in reply["economies"]] == ["KEN", "UGA"]
    assert shape(reply) == [("b", [("kpi", None, "GDP per capita")]), (None, [("chart", "area", "Inflation"), ("narrative", None, "Population, total")])]
    assert "The author typed: cover uganda too and simplify" in answers.asked[0] and "2. (no title): line chart of GDP per capita" in answers.asked[0]


def test_the_model_can_say_what_to_type_instead(client, answers):
    answers({"reply": "Name a widget to change."})
    reply = ask(client, "hmm")
    assert reply["available"] and not reply["changed"] and reply["text"] == "Name a widget to change."


def test_plain_code_reads_the_box_when_the_model_fails(client, answers):
    answers(Failure("model-unavailable", "No answer."))
    assert ask(client, "Remove widget 1")["available"] is False


def test_a_refused_call_says_that_the_ip_address_may_not_be_allowed():
    from urllib.error import HTTPError, URLError
    assert "allowlist" in model.reason(HTTPError("http://x", 403, "no", None, None)) and "allowlist" in model.reason(URLError(TimeoutError()))


def test_an_economy_listed_twice_keeps_its_letter_code(monkeypatch):
    from app import data360
    monkeypatch.undo()
    listed = [{"id": "404", "name": "Kenya", "score": 100, "is_group": False}, {"id": "KEN", "name": "Kenya", "score": 100, "is_group": False}]
    monkeypatch.setattr(data360, "call", lambda tool, body: {"result": listed})
    assert [one["code"] for one in data360.economies("Kenya")] == ["KEN"]


def test_a_hyphenated_word_keeps_its_parts_when_the_widget_words_are_taken_out():
    for name in ("under-five mortality", "single-parent households", "one-year-old immunization"):
        assert name in elements.without(f"a chart of {name} in Kenya")
