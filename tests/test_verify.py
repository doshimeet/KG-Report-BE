import pytest

from app import verifier

CLAIMS = {"clm_2023": {"value": "1811.216518"}, "clm_half": {"value": "2.665"}, "clm_minus": {"value": "-1234.5"}}


@pytest.mark.parametrize("display, value, same", [
    ("1,811.22", "1811.216518", True), ("1811.22", "1811.216518", True), ("1,811.2", "1811.216518", True),
    ("1,811", "1811.216518", True), ("1,811.21", "1811.216518", False), ("1,812", "1811.216518", False),
    ("1,800", "1811.216518", False), ("2.67", "2.665", True), ("2.66", "2.665", False),
    ("-1,234.50", "-1234.5", True), ("1,234.50", "-1234.5", False), ("1,811.2165180", "1811.216518", True),
    ("1.8E3", "1811.216518", False), ("about 1,811", "1811.216518", False), ("", "1811.216518", False),
])
def test_a_shown_number_matches_when_it_is_the_value_rounded_to_the_decimals_shown(display, value, same):
    assert verifier.matches(display, value) is same


def text(*children):
    return {"blocks": [{"type": "paragraph", "children": list(children)}]}


def test_a_number_that_names_its_claim_and_shows_its_value_is_marked():
    content, count = verifier.check(text({"text": "It was "}, {"claim": "clm_2023", "display": "1,811.22", "verified": False},
                                         {"text": " in 2023."}), CLAIMS)
    assert content["blocks"][0]["children"][1]["verified"] is True
    assert count == {"n": 1, "m": 1}


def test_a_mark_sent_by_the_caller_is_not_believed():
    content, count = verifier.check(text({"claim": "clm_2023", "display": "1,900.00", "verified": True}), CLAIMS)
    assert content["blocks"][0]["children"][0]["verified"] is False
    assert count == {"n": 0, "m": 1}


def test_a_number_that_names_no_known_claim_is_not_marked():
    _, count = verifier.check(text({"claim": "clm_gone", "display": "1,811.22", "verified": True}), CLAIMS)
    assert count == {"n": 0, "m": 1}


def test_the_content_given_is_left_as_it_was():
    given = text({"claim": "clm_2023", "display": "1,811.22", "verified": False})
    verifier.check(given, CLAIMS)
    assert given["blocks"][0]["children"][0]["verified"] is False


@pytest.mark.parametrize("typed, numbers", [
    (" in 2023. The country office expects about 1,850 next year.", 1),
    ("In 2019, 2020 and 2023, in constant 2015 US$.", 0),
    ("Growth was 3.5% and then 4%.", 2),
    ("The G20 met after COVID-19 for the 21st time.", 0),
    ("It rose by 12 and then by 1,250.75.", 2),
    ("The index stood at 2019.5 points.", 1),
    ("No number here.", 0),
], ids=["a typed value counts and a year does not", "years", "percentages", "names with digits", "two values",
        "a year with decimals is a value", "none"])
def test_a_number_typed_into_text_counts_as_not_verified(typed, numbers):
    _, count = verifier.check(text({"text": typed}), CLAIMS)
    assert count == {"n": 0, "m": numbers}


def test_a_number_that_belongs_to_the_name_of_an_indicator_is_not_counted():
    poverty = {"clm_p": {"value": "36.1", "indicator": {"name": "Poverty headcount ratio at $2.15 a day (2017 PPP)"}}}
    _, count = verifier.check(text({"text": "Living on less than $2.15 a day, against $3.65 elsewhere."}), poverty)
    assert count == {"n": 0, "m": 1}


def test_the_edit_of_the_example_counts_one_of_two(example):
    _, count = verifier.check(example("patch-draft-request")["content"], CLAIMS)
    assert count == example("patch-draft-reply")["verified"] == {"n": 1, "m": 2}


def test_a_chart_and_a_table_are_checked_point_by_point():
    chart = {"series": [{"points": [{"x": "2023", "y": 1811.216518, "claim": "clm_2023", "display": "1,811.22", "verified": False},
                                    {"x": "2022", "y": 1.0, "claim": "clm_half", "display": "9.99", "verified": False}]}],
             "description": "Line chart from 2019 to 2023."}
    content, count = verifier.check(chart, CLAIMS)
    assert [point["verified"] for point in content["series"][0]["points"]] == [True, False]
    assert count == {"n": 1, "m": 2}
