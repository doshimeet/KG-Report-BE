import pytest

from app import data360


def test_the_indicator_comes_from_the_saved_reply():
    found = data360.indicator("WB_WDI", "WB_WDI_NY_GDP_PCAP_KD")
    assert (found["name"], found["periodicity"]) == ("GDP per capita (constant 2015 US$)", "Annual")


def test_an_indicator_data360_does_not_have_is_an_error():
    with pytest.raises(data360.Data360Error) as error:
        data360.indicator("WB_WDI", "WB_WDI_NOT_A_REAL_CODE")
    assert error.value.code == "indicator-not-found"
    assert "WB_WDI_NOT_A_REAL_CODE" in error.value.message


def test_a_call_with_no_saved_reply_is_an_error():
    with pytest.raises(data360.Data360Error) as error:
        data360.indicator("WB_WDI", "WB_WDI_SP_URB_TOTL")
    assert error.value.code == "no-saved-reply"


def test_a_value_sent_once_for_each_edition_is_used_once():
    def row(year, value, claim, **more):
        return {"REF_AREA": "IND", "TIME_PERIOD": year, "OBS_VALUE": value, "claim_id": claim, "retrieved_at": "2026-12-23T00:00:00Z", **more}

    found = [row("2022", "6.65", "a"), row("2022", "6.65", "b"), row("2023", "5.5", "c"), row("2023", "5.36", "d"), row("2023", "5.36", "e")]
    assert [(one["TIME_PERIOD"], one["OBS_VALUE"], one["claim_id"]) for one in data360.once(found)] == [("2022", "6.65", "a"), ("2023", "5.36", "d")]
    # What the rows are about tells them apart, so these are no copies.
    assert len(data360.once([row("2023", "5.5", "f", SEX="F"), row("2023", "5.5", "g", SEX="M")])) == 2


KENYA = ("WB_WDI", "WB_WDI_NY_GDP_PCAP_KD", ["KEN"], 2019, 2023)


def test_the_rows_come_from_the_saved_reply_oldest_first():
    rows = data360.rows(*KENYA)
    assert [(row["TIME_PERIOD"], row["OBS_VALUE"]) for row in rows] == [
        ("2019", "1645.709618"), ("2020", "1609.334141"), ("2021", "1698.895783"),
        ("2022", "1747.531988"), ("2023", "1811.216518")]
    assert {row["retrieved_at"] for row in rows} == {"2026-11-16T16:07:17Z"}


@pytest.mark.parametrize("fields, code", [
    ({"error": "No metadata found for indicator ID 'WB_WDI_NOT_A_REAL_CODE'"}, "no-data"),
    ({}, "no-data"),
    ({"data": [{"REF_AREA": "KEN", "TIME_PERIOD": "2023", "OBS_VALUE": "1811.216518"}], "has_more": True}, "too-many-rows"),
], ids=["data360 reports an error", "no rows", "the reply is cut off"])
def test_a_reply_that_cannot_be_used_is_an_error(monkeypatch, fields, code):
    # the three shapes are the ones Data360 sent for an unknown indicator, an empty answer and a page of a longer one
    reply = {"data": [], "has_more": False, "error": None} | fields
    monkeypatch.setattr(data360, "load", lambda tool, arguments: {"saved_at": "2026-11-16T16:07:17Z", "reply": reply})
    with pytest.raises(data360.Data360Error) as error:
        data360.rows(*KENYA)
    assert error.value.code == code


def test_several_economies_are_asked_for_in_one_call():
    assert data360.asked("WB_WDI", "WB_WDI_NY_GDP_PCAP_KD", ["KEN", "USA"], 2019, 2023)["country_code"] == "KEN;USA"
