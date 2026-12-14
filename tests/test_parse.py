"""POST /requests/parse: the words of a conversation become the fields of a request. Data360's lists are faked here."""
import pytest

from app import data360

ECONOMIES = {"kenya": ("KEN", "Kenya"), "uganda": ("UGA", "Uganda"), "ken": ("KEN", "Kenya"), "low income": ("LIC", "Low income")}
INDICATORS = {"inflation": ("WB_WDI", "WB_WDI_FP_CPI_TOTL_ZG", "Inflation, consumer prices (annual %)", "1960-2024"),
              "gdp per capita": ("WB_WDI", "WB_WDI_NY_GDP_PCAP_CD", "GDP per capita (current US$)", "1960-2022"),
              "population": ("WB_WDI", "WB_WDI_SP_POP_TOTL", "Population, total", "1960-2024")}


@pytest.fixture(autouse=True)
def lists(monkeypatch):
    def economies(text, expand=True):
        found = ECONOMIES.get(text.lower())
        return [{"code": found[0], "name": found[1], "is_group": found[0] == "LIC", "score": 100, "members": None}] if found else []

    def indicators(text, economy=None, first=None, last=None):
        found = INDICATORS.get(text.lower())
        return [{"database": {"id": found[0], "name": "WDI"}, "id": found[1], "name": found[2], "years": found[3],
                 "available": True, "description": None, "unit": None, "periodicity": "Annual", "available_years": None,
                 "dimensions": None}] if found else []
    monkeypatch.setattr(data360, "economies", economies)
    monkeypatch.setattr(data360, "indicators", indicators)


def say(client, *texts, context=None):
    roles = [{"role": "user", "text": text} for text in texts]
    return client.post("/requests/parse", json={"messages": roles, "context": context}).json()


def test_a_complete_message_gives_every_field(client):
    body = say(client, "Compare inflation in Kenya and Uganda from 2015 to 2020")
    assert body["complete"] is True and body["question"] is None
    assert [e["code"] for e in body["fields"]["economies"]] == ["KEN", "UGA"]
    assert body["fields"]["indicators"][0]["id"] == "WB_WDI_FP_CPI_TOTL_ZG"
    assert body["fields"]["period"] == {"from": 2015, "to": 2020}


def test_the_missing_field_is_asked_in_the_order_economies_indicators_period(client):
    assert say(client, "Show me inflation")["question"]["topic"] == "economies"
    assert say(client, "Kenya and Uganda")["question"]["topic"] == "indicators"
    reply = say(client, "inflation in Kenya")
    assert reply["question"]["topic"] == "period" and "Latest year" in reply["question"]["suggestions"]


def test_a_later_answer_fills_the_gap_the_first_message_left(client):
    body = say(client, "Compare inflation in Kenya and Uganda", "2015 to 2020")
    assert body["complete"] is True and body["fields"]["period"] == {"from": 2015, "to": 2020}


def test_an_answer_that_adds_nothing_asks_again_and_says_it_was_unclear(client):
    body = say(client, "Compare inflation in Kenya and Uganda", "hmm")
    assert (body["question"]["topic"], body["question"]["unclear"]) == ("period", True)


def test_a_name_with_no_match_is_listed_and_never_guessed(client):
    body = say(client, "inflation in Atlantis and Kenya, 2015 to 2020")
    assert [e["code"] for e in body["fields"]["economies"]] == ["KEN"]
    assert {"kind": "economy", "name": "Atlantis"} in body["unresolved"]


def test_you_choose_lets_the_assistant_pick_the_years(client):
    body = say(client, "inflation in Kenya", "you choose")
    assert body["complete"] is True and body["assumed"] == ["period"] and body["fields"]["period"]["to"] <= 2024


def test_the_report_beside_the_chat_supplies_what_is_not_said(client):
    body = say(client, "population", context={"economies": ["KEN"], "period": {"from": 2019, "to": 2023}})
    assert body["complete"] is True and set(body["from_report"]) == {"economies", "period"}


def test_years_are_cut_to_those_with_values(client):
    body = say(client, "GDP per capita in Kenya from 2015 to 2024")
    assert body["limited"] is True and body["fields"]["period"] == {"from": 2015, "to": 2022}


@pytest.mark.parametrize("words, years", [("inflation in Kenya since 2018", 2018), ("inflation in Kenya in 2020", 2020)])
def test_a_year_is_read_from_the_words(client, words, years):
    assert say(client, words)["fields"]["period"]["from"] == years


def test_a_group_is_matched_by_its_name(client):
    assert [e["code"] for e in say(client, "inflation in low income countries, last 5 years")["fields"]["economies"]] == ["LIC"]


def test_an_empty_conversation_is_refused(client):
    assert client.post("/requests/parse", json={"messages": []}).status_code == 422
