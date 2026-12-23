"""The steps of a job and of a chat reply, months in a period, the correction of texts, and changes asked for in the chat."""
import pytest

from app import catalog, changes, chat, data360, data_query, model, parse, periods, steps
from app.errors import Failure
from tests.test_chats import INFLATION, last, send
from tests.test_parse import lists  # noqa: F401


@pytest.fixture(autouse=True)
def inline(monkeypatch):
    monkeypatch.setattr(chat, "INLINE", True)
    data_query.answers.clear()


# Steps

def test_a_job_lists_what_it_did_with_every_call_to_the_source(client, planned, run_jobs):
    job_id = client.post(f"/reports/{planned['id']}/generate").json()["job_id"]
    run_jobs()
    made = client.get(f"/jobs/{job_id}").json()["steps"]
    calls = [step for step in made if step["kind"] == "source"]
    assert {"data360_get_metadata", "data360_get_data", "data360_get_data_api_url"} <= {step["tool"] for step in calls}
    values = next(step for step in calls if step["tool"] == "data360_get_data")
    assert values["count"] == 5 and values["source"] == "saved" and values["subject"].startswith("GDP per capita")
    assert {step["status"] for step in made} == {"done"} and made[-1]["kind"] == "check" and made[-1]["count"] > 0
    assert [step["id"] for step in made] == list(range(1, len(made) + 1))
    built = [step for step in made if step["kind"] == "build"]
    assert built and all(step["by"] == "rules" and step["subject"] for step in built)


def test_a_step_that_fails_says_so_and_the_failure_goes_on():
    kept = []
    with pytest.raises(Failure), steps.watch(kept.append):
        with steps.step("source", tool="t"):
            raise Failure("no-data", "None.")
    assert kept[-1][0]["status"] == "failed" and kept[-1][0]["ms"] is not None


def test_a_call_whose_answer_is_held_is_listed_once():
    kept = []
    with steps.watch(kept.append):
        for _ in range(2):
            with steps.step("source", once="same"):
                pass
    assert len(kept[-1]) == 1


def test_steps_that_cannot_be_stored_do_not_stop_the_work():
    def broken(rows):
        raise OSError("disk")
    with steps.watch(broken), steps.step("plan") as step:
        step["count"] = 1


# Months

ROWS = [{"TIME_PERIOD": period} for period in ("2022", "2023", "2022-Q4", "2023-Q1", "2022-11-01", "2022-12-01", "2023-01", "2023-02")]


@pytest.mark.parametrize("months, kept", [
    (None, ["2022", "2023"]), ((12, 1), ["2022-12-01", "2023-01"]), ((1, 12), ["2022-11-01", "2022-12-01", "2023-01", "2023-02"])])
def test_the_rows_of_one_frequency_are_kept(months, kept):
    assert [row["TIME_PERIOD"] for row in periods.pick(ROWS, 2022, 2023, months)] == kept


def test_an_indicator_with_yearly_values_only_keeps_the_years_the_months_fall_in():
    assert periods.pick([{"TIME_PERIOD": str(year)} for year in (2021, 2022, 2023)], 2022, 2023, (6, 3)) == [
        {"TIME_PERIOD": "2022"}, {"TIME_PERIOD": "2023"}]


@pytest.mark.parametrize("text, period", [
    ("from March 2022 to June 2023", {"from": 2022, "to": 2023, "from_month": 3, "to_month": 6}),
    ("Jan to Jun 2023", {"from": 2023, "to": 2023, "from_month": 1, "to_month": 6}),
    ("in May 2021", {"from": 2021, "to": 2021, "from_month": 5, "to_month": 5}),
    ("it may rise from 2015 to 2020", {"from": 2015, "to": 2020})])
def test_months_are_read_from_words(text, period):
    assert parse.period_of(text) == period


def test_a_month_is_not_taken_for_an_economy(client):
    made = parse.parse([{"role": "user", "text": "Inflation in Kenya, March 2018 to June 2019"}])
    assert [one["code"] for one in made["fields"]["economies"]] == ["KEN"] and made["unresolved"] == []
    assert made["fields"]["period"] == {"from": 2018, "to": 2019, "from_month": 3, "to_month": 6}


def test_a_report_in_months_keeps_them_and_checks_their_order(client, intake_request):
    intake_request["intake"]["period"] = {"from": 2022, "to": 2022, "from_month": 3, "to_month": 9}
    assert client.post("/reports", json=intake_request).json()["intake"]["period"] == intake_request["intake"]["period"]
    intake_request["intake"]["period"]["to_month"] = 1
    assert client.post("/reports", json=intake_request).status_code == 422


def test_a_monthly_indicator_is_answered_by_month(client, monkeypatch):
    about = {"idno": "FAO_CP_1", "name": "Prices", "database_id": "FAO_CP", "database_name": "X", "measurement_unit": "Index", "periodicity": "Monthly"}
    monkeypatch.setattr(data360, "metadata", lambda database, id: {"indicator_metadata": about})
    monkeypatch.setattr(data360, "link", lambda *a: "https://x.example")
    monkeypatch.setattr(data360, "rows", lambda *a: [{
        "TIME_PERIOD": f"2023-{month:02d}-01", "OBS_VALUE": str(100 + month), "REF_AREA": "KEN", "REF_AREA_NAME": "Kenya", "UNIT_MEASURE": "IX",
        "UNIT_MEASURE_NAME": "Index", "UNIT_MULT": 0, "claim_id": str(month), "retrieved_at": "2026-12-20T00:00:00Z"} for month in range(1, 13)])
    body = {"indicators": [{"database_id": "FAO_CP", "indicator_id": "FAO_CP_1"}], "economies": ["KEN"],
            "period": {"from": 2023, "to": 2023, "from_month": 2, "to_month": 4}}
    points = client.post("/data/query", json=body).json()["series"][0]["points"]
    assert [(point["period"], point["year"]) for point in points] == [("2023-02", 2023), ("2023-03", 2023), ("2023-04", 2023)]


def test_a_role_in_the_authors_own_words_is_kept(client, intake_request):
    assert "role" not in client.post("/reports", json=intake_request).json()["intake"]
    intake_request["intake"]["role"] = "Budget officer"
    assert client.post("/reports", json=intake_request).json()["intake"]["role"] == "Budget officer"


# Correction

TYPED = {"request": "Compair inflaton in Kenia since 2015", "audience": "Policy peers"}


def test_with_no_model_the_texts_come_back_as_typed(client):
    assert client.post("/requests/correct", json={"texts": TYPED}).json() == {"available": False, "texts": TYPED, "on_topic": None, "report_type": None}


def test_the_model_corrects_the_texts(client, answers):
    answers({"texts": {"request": "Compare inflation in Kenya since 2015", "audience": "Policy peers"}})
    made = client.post("/requests/correct", json={"texts": TYPED}).json()
    assert made == {"available": True, "texts": {"request": "Compare inflation in Kenya since 2015", "audience": "Policy peers"}, "on_topic": None, "report_type": None}


@pytest.mark.parametrize("judged, told", [(True, True), (False, False), ("no", None)])
def test_the_model_says_whether_a_request_is_one_for_data(client, answers, judged, told):
    answers({"texts": {"request": "Write a poem"}, "on_topic": judged})
    assert client.post("/requests/correct", json={"texts": {"request": "Write a poem"}}).json()["on_topic"] is told


@pytest.mark.parametrize("said, told", [("comparative_analysis", "comparative_analysis"), ("novel", None), (3, None)])
def test_the_model_names_the_type_of_report(client, answers, said, told):
    answers({"texts": {"request": TYPED["request"]}, "report_type": said})
    assert client.post("/requests/correct", json={"texts": {"request": TYPED["request"]}}).json()["report_type"] == told


def test_only_the_request_is_judged(client, answers):
    answers({"texts": {"role": "Poet"}, "on_topic": False})
    assert client.post("/requests/correct", json={"texts": {"role": "Poet"}}).json()["on_topic"] is None


@pytest.mark.parametrize("said", ["Compare inflation in Kenya since 2010", "Kenya", "", None, "Compare inflation in Kenya since 2015. " * 4])
def test_an_answer_that_is_more_than_a_correction_is_not_used(client, answers, said):
    answers({"texts": {"request": said}})
    assert client.post("/requests/correct", json={"texts": {"request": TYPED["request"]}}).json()["texts"] == {"request": TYPED["request"]}


def test_a_model_that_fails_leaves_the_texts(client, answers):
    answers(Failure("model-unavailable", "No answer."))
    assert client.post("/requests/correct", json={"texts": TYPED}).json() == {"available": False, "texts": TYPED, "on_topic": None, "report_type": None}


def test_the_model_is_left_alone_once_the_allowance_is_used_up(client, answers, monkeypatch):
    answers()
    monkeypatch.setattr(catalog.LIMITS, "tokens_per_person_per_day", 0)
    assert client.post("/requests/correct", json={"texts": TYPED}).json()["available"] is False


# The chat beside a report

@pytest.fixture
def beside(client, draft):
    return client.post("/chats", json={"report_id": draft["id"], "introduce": True}).json()


def test_the_chat_of_a_new_report_starts_with_its_request_and_what_was_made(client, draft, beside):
    said = client.get(f"/chats/{beside['id']}/messages").json()
    assert [line["role"] for line in said] == ["user", "assistant"] and said[0]["text"] == draft["intake"]["request"]
    assert said[1]["text"].startswith("Your report is ready: 4 widgets, built from") and "Kenya" in said[1]["text"]
    assert any(step["tool"] == "data360_get_data" for step in said[1]["steps"]) and len(said[1]["suggestions"]) == 3
    assert beside["title"] == draft["title"]


def test_a_chart_style_asked_for_is_a_proposal_and_changes_nothing(client, draft, beside, widget):
    send(client, beside["id"], "Make the chart a bar chart")
    reply = last(client, beside["id"])
    assert reply["changes"] == [{"action": "chart_type", "widget_id": widget("chart")["id"], "element": None,
                                 "title": widget("chart")["title"], "value": "bar"}]
    assert "Nothing changes until you apply it" in reply["text"] and reply["widgets"] == []
    assert client.get(f"/reports/{draft['id']}").json()["pages"] == draft["pages"]


@pytest.mark.parametrize("text, action, value", [
    ("Rename the report to Kenya at a glance", "rename_report", "Kenya at a glance"),
    ("Change the title of the table to Yearly values", "rename", "Yearly values"),
    ("Please remove the table", "remove", None)])
def test_other_changes_are_read(client, beside, text, action, value):
    send(client, beside["id"], text)
    change = last(client, beside["id"])["changes"][0]
    assert (change["action"], change.get("value")) == (action, value)


def test_a_change_of_what_the_report_covers_is_a_request(client, beside):
    send(client, beside["id"], "Change the period to 2010 to 2020")
    assert last(client, beside["id"])["changes"][0]["period"] == {"from": 2010, "to": 2020}
    send(client, beside["id"], "Add Uganda to the report")
    assert last(client, beside["id"])["changes"][0]["economies"] == ["KEN", "UGA"]
    send(client, beside["id"], "Remove Kenya from the report")
    reply = last(client, beside["id"])
    assert reply["changes"] == [] and "at least one economy" in reply["text"]


def test_several_widgets_it_could_be_are_asked_about(client, beside):
    send(client, beside["id"], "Remove GDP per capita")
    reply = last(client, beside["id"])
    assert reply["changes"] == [] and len(reply["suggestions"]) > 1
    send(client, beside["id"], reply["suggestions"][0])
    assert len(last(client, beside["id"])["changes"]) == 1


def test_a_rewrite_without_a_model_says_what_can_be_done_instead(client, beside):
    send(client, beside["id"], "Make the text shorter")
    assert "needs the AI model" in last(client, beside["id"])["text"]


def test_data_for_the_report_takes_its_economies_and_years_and_not_the_first_request(client, beside, monkeypatch):
    def none(*arguments):
        raise Failure("no-data", "None.")
    monkeypatch.setattr(data360, "claims", none)
    send(client, beside["id"], "Make the chart a bar chart")
    send(client, beside["id"], "Add inflation for the same economies")
    reply = last(client, beside["id"])
    assert [one["name"] for one in reply["request"]["indicators"]] == ["Inflation, consumer prices (annual %)"]
    assert [one["code"] for one in reply["request"]["economies"]] == ["KEN"] and reply["question"] is None


def test_a_reply_lists_its_steps_and_tells_what_the_values_say(client):
    id = client.post("/chats", json={}).json()["id"]
    send(client, id, INFLATION + " from 2015 to 2020")
    reply = last(client, id)
    assert {"source", "build", "write"} <= {step["kind"] for step in reply["steps"]} and reply["model"] == "rules"
    assert "Kenya was" in reply["text"]


# The chat with the model

def test_the_model_reads_the_message_and_writes_the_words(client, answers):
    answers({"request": "Inflation in Kenya and Uganda, 2015 to 2020"}, {"text": "Prices rose by [C1] in Kenya."})
    id = client.post("/chats", json={}).json()["id"]
    send(client, id, "compair inflaton in kenia and uganda 2015-2020")
    reply = last(client, id)
    assert len(reply["widgets"]) == 3 and "Prices rose by" in reply["text"] and "[C1]" not in reply["text"]
    assert [step["by"] for step in reply["steps"] if step["kind"] in ("understand", "write")] == ["model", "model"]


def test_changes_of_the_model_are_held_to_the_report(client, answers, beside, widget):
    answers({"changes": [{"action": "chart_type", "widget": 99, "value": "bar"}, {"action": "explode"},
                         {"action": "rename_report", "value": "Kenya"}]})
    send(client, beside["id"], "sort it out")
    assert [change["action"] for change in last(client, beside["id"])["changes"]] == ["rename_report"]


def test_a_model_that_fails_leaves_the_reply_to_the_rules(client, answers, beside):
    answers(Failure("model-unavailable", "No answer."))
    send(client, beside["id"], "Make the chart a bar chart")
    reply = last(client, beside["id"])
    assert reply["changes"] and reply["model"] == "rules"
    assert reply["steps"][0]["status"] == "failed"


def test_a_report_is_renamed(client, draft):
    assert client.patch(f"/reports/{draft['id']}", json={"title": " Kenya "}).json()["title"] == "Kenya"
    assert client.patch(f"/reports/{draft['id']}", json={"title": " "}).status_code == 422
