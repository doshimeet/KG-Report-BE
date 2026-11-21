import pytest

from app import claims, data360

KENYA = ("WB_WDI", "WB_WDI_NY_GDP_PCAP_KD", ["KEN"], 2019, 2023)


def row_2023():
    return data360.rows(*KENYA)[-1]


def claim_for(row, **changed):
    return claims.from_row(row, data360.indicator(*KENYA[:2]) | changed, data360.link(*KENYA))


def test_the_2023_row_becomes_the_claim_of_the_example(example):
    made, expected = claim_for(row_2023()), example("claim")
    assert made.pop("id").startswith("clm_")
    del expected["id"]
    del expected["verdict"]  # the verifier adds it
    assert made == expected


def test_a_value_stays_the_text_data360_sent():
    # as a number this would lose its last digit
    assert claim_for(row_2023() | {"OBS_VALUE": "1811.2165180"})["value"] == "1811.2165180"


def test_a_changed_value_changes_the_fingerprint():
    assert claim_for(row_2023() | {"OBS_VALUE": "1811.3"})["fingerprint"] != claim_for(row_2023())["fingerprint"]


def test_fetching_the_same_row_later_keeps_the_fingerprint():
    later = row_2023() | {"retrieved_at": "2027-01-01T00:00:00Z"}
    assert claim_for(later)["fingerprint"] == claim_for(row_2023())["fingerprint"]


def test_a_column_the_claim_has_no_field_for_is_kept():
    assert claim_for(row_2023() | {"SEX": "F"})["disaggregations"] == {"SEX": "F"}


def test_an_indicator_without_a_licence_or_a_method_gives_none():
    made = claim_for(row_2023(), license=None, methodology=None)
    assert (made["license"], made["methodology"]) == (None, None)


@pytest.mark.parametrize("value, shown", [
    ("1698.895783", "1,698.90"), ("2.665", "2.67"), ("-1234.5", "-1,234.50"), ("54027487", "54,027,487.00"),
], ids=["a zero is kept", "a half goes up", "below zero", "a whole number"])
def test_a_value_is_shown_with_two_decimals_and_commas(value, shown):
    assert claims.display(value) == shown


@pytest.fixture
def claim_2023(client, planned, run_jobs):
    """The ID of the claim behind the key figure of the Kenya report."""
    client.post(f"/reports/{planned['id']}/generate")
    run_jobs()
    widgets = client.get(f"/reports/{planned['id']}").json()["pages"][0]["widgets"]
    return next(widget for widget in widgets if widget["type"] == "kpi")["content"]["items"][0]["value"]["claim"]


def test_the_claim_behind_the_key_figure_reads_like_the_example(client, example, stable, claim_2023):
    reply = client.get(f"/claims/{claim_2023}")
    assert reply.status_code == 200
    made = reply.json()
    assert stable(made) == stable(example("claim") | {"verdict": None})  # the verifier adds the verdict
    assert (made["id"], made["value"], made["retrieved_at"]) == (claim_2023, "1811.216518", "2026-11-16T16:07:17Z")


def test_an_unknown_claim_and_a_claim_of_another_author_answer_404(client, claim_2023, switch_author):
    assert client.get("/claims/clm_000000").status_code == 404
    switch_author()
    reply = client.get(f"/claims/{claim_2023}")
    assert (reply.status_code, reply.headers["content-type"]) == (404, "application/problem+json")
