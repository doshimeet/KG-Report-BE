"""The answers of the guided form reach the AI model, and the titles it makes from them."""
import pytest

from app import brief, writer
from app.errors import Failure
from app.settings import settings
from tests.test_writer import KENYA, text

INTAKE = {"request": "How has income changed in Kenya,\nand why?", "report_type": "country_profile", "persona": {"id": "economist", "version": 1},
          "audience": "Investors", "tone": "Briefing", "length": "short", "period": {"from": 2019, "to": 2023}, "external_publishing": True}
GOOD = {"text": "It stood at [C5] in 2023."}


def test_every_answer_of_the_form_reaches_the_model(answers):
    answers(GOOD)
    assert text(writer.write(KENYA, INTAKE)) == ["It stood at [1,811.22] in 2023."]
    asked = answers.asked[0]
    for part in ('"How has income changed in Kenya, and why?"', "Type of report: Country profile.", "The author writes as: Economist.",
                 "Audience: Investors.", "Tone: Briefing.", "Period: 2019 to 2023.", "at most 90 words", "published outside"):
        assert part in asked


def test_a_role_in_the_authors_own_words_comes_before_the_persona(answers):
    answers(GOOD)
    writer.write(KENYA, INTAKE | {"role": "Budget officer"})
    assert "The author writes as: Budget officer." in answers.asked[0] and "Economist" not in answers.asked[0]


def test_what_the_author_typed_is_not_sent_to_a_model_that_may_not_read_it(answers, monkeypatch):
    answers(GOOD)
    monkeypatch.setattr(settings, "model_is_private", False)
    writer.write(KENYA, INTAKE)
    assert "How has income changed" not in answers.asked[0]


@pytest.mark.parametrize("length, size", [("short", "short"), ("Medium", "medium"), ("Medium to long", "medium"), ("Long", "long"), ("", "medium")])
def test_the_length_of_the_form_sets_that_of_the_main_text(answers, length, size):
    answers(GOOD)
    writer.write(KENYA, INTAKE | {"length": length})
    assert writer.SUMMARY[size] in answers.asked[0]


def test_a_text_beside_a_chart_stays_short(answers):
    answers(GOOD)
    writer.write(KENYA, INTAKE | {"length": "long"}, note=True)
    assert writer.TASKS["note"] in answers.asked[0] and writer.SUMMARY["long"] not in answers.asked[0]


@pytest.fixture
def plan_with(client, intake_request, run_jobs, answers):
    """Plans a report of one page the author built, with these replies of the model."""
    def plan(*replies, page=None, title=None):
        answers(*replies)
        sent = {**intake_request, "title": title}
        sent["intake"] = {**sent["intake"], "pages": [{"title": page, "widgets": [{"elements": [{"type": "chart"}]}]}]}
        id = client.post("/reports", json=sent).json()["id"]
        client.post(f"/reports/{id}/plan")
        run_jobs()
        return client.get(f"/reports/{id}").json()
    return plan


NAMED = {"title": "Income in Kenya, 2019 to 2023.", "pages": ["Income per person"]}


def test_the_model_names_the_report_and_its_pages(plan_with):
    made = plan_with(NAMED)
    assert made["title"] == "Income in Kenya, 2019 to 2023" and [page["title"] for page in made["pages"]] == ["Income per person"]


def test_titles_the_author_gave_are_kept(plan_with, answers):
    made = plan_with(page="My page", title="My report")
    assert made["title"] == "My report" and made["pages"][0]["title"] == "My page" and not answers.asked


@pytest.mark.parametrize("reply", [Failure("model-unavailable", "No answer."), {}, {"title": "Income rose 10.1 percent", "pages": ["a", "b"]},
                                   {"title": "", "pages": [3]}], ids=["no answer", "nothing", "a value and too many", "empty"])
def test_titles_that_break_a_rule_are_not_used(plan_with, reply):
    made = plan_with(reply)
    assert made["status"] == "outline" and made["title"] == made["intake"]["request"][:80] and made["pages"][0]["title"] == "Page 1"
