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
