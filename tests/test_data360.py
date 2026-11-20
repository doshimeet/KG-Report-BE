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
        data360.indicator("WB_WDI", "WB_WDI_SP_POP_TOTL")
    assert error.value.code == "no-saved-reply"
