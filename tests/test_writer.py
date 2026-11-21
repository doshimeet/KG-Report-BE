import pytest

from app import builders, writer


def series(*values, economy=("KEN", "Kenya"), indicator=("NY_GDP", "GDP per capita (constant 2015 US$)"), start=2019):
    """Claims for one economy and one indicator, one a year from start."""
    return [{"id": f"clm_{economy[0]}{start + n}", "value": value, "period": str(start + n),
             "indicator": {"id": indicator[0], "name": indicator[1]},
             "economy": {"code": economy[0], "name": economy[1]},
             "database": {"id": "WB_WDI", "name": "World Development Indicators (WDI)"},
             "retrieved_at": "2026-11-16T16:07:17Z"} for n, value in enumerate(values)]


def text(content):
    """The blocks as a reader sees them. A number that names a claim is in brackets."""
    return ["".join(piece.get("text") or f"[{piece['display']}]" for piece in block["children"])
            for block in content["blocks"]]


KENYA = series("1645.709618", "1609.334141", "1698.895783", "1747.531988", "1811.216518")


def test_the_kenya_paragraph():
    assert text(writer.write(KENYA)) == [
        "GDP per capita (constant 2015 US$) in Kenya was [1,811.22] in 2023, up from [1,645.71] in 2019. "
        "It dipped to [1,609.33] in 2020 and rose in each of the three years after."]


def test_the_order_the_claims_arrive_in_does_not_matter():
    assert writer.write(KENYA[::-1]) == writer.write(KENYA)


def test_a_number_in_the_text_names_its_claim_and_no_number_is_typed_in():
    pieces = writer.write(KENYA)["blocks"][0]["children"]
    assert [piece["claim"] for piece in pieces if "claim" in piece] == ["clm_KEN2023", "clm_KEN2019", "clm_KEN2020"]
    assert all(set(piece) == {"claim", "display", "verified"} or set(piece) == {"text"} for piece in pieces)
    # years are the only digits outside a claim, apart from the 2015 in the indicator's own name
    plain = "".join(piece.get("text", "") for piece in pieces).replace("(constant 2015 US$)", "")
    assert not any(value in plain for value in ("1,811", "1,645", "1,609", "1811", "1645", "1609"))


@pytest.mark.parametrize("values, sentence", [
    (("1", "2", "3", "4"), "was [4.00] in 2022, up from [1.00] in 2019. It rose in every year of the period."),
    (("4", "3", "2", "1"), "was [1.00] in 2022, down from [4.00] in 2019. It fell in every year of the period."),
    (("1", "5", "3", "2"), "was [2.00] in 2022, up from [1.00] in 2019. It peaked at [5.00] in 2020 and fell in each of the two years after."),
    (("3", "1", "5", "4"), "was [4.00] in 2022, up from [3.00] in 2019. It dipped to [1.00] in 2020."),
    (("3", "4", "1", "2"), "was [2.00] in 2022, down from [3.00] in 2019. It dipped to [1.00] in 2021 and rose the year after."),
    (("2", "3", "3", "4"), "was [4.00] in 2022, up from [2.00] in 2019."),
    (("4", "3", "3", "2"), "was [2.00] in 2022, down from [4.00] in 2019."),
    (("2", "5", "2"), "was [2.00] in 2021, the same as [2.00] in 2019. It peaked at [5.00] in 2020 and fell the year after."),
    (("2", "5", "5", "2"), "was [2.00] in 2022, the same as [2.00] in 2019."),
    (("1", "2"), "was [2.00] in 2020, up from [1.00] in 2019."),
    (("7",), "was [7.00] in 2019."),
], ids=["rises every year", "falls every year", "a peak and then down", "a dip and then mixed", "a dip one year before the end",
        "a flat year on the way up", "a flat year on the way down", "back where it started", "two years share the peak",
        "two years", "one year"])
def test_the_sentences_follow_the_shape_of_the_series(values, sentence):
    assert text(writer.write(series(*values))) == ["GDP per capita (constant 2015 US$) in Kenya " + sentence]


def test_each_indicator_and_economy_gets_its_own_paragraph():
    made = (series("1", "2", economy=("USA", "United States")) + series("3", "4")
            + series("5", "6", indicator=("SP_POP", "Population, total")))
    assert text(writer.write(made)) == [
        "GDP per capita (constant 2015 US$) in Kenya was [4.00] in 2020, up from [3.00] in 2019.",
        "GDP per capita (constant 2015 US$) in United States was [2.00] in 2020, up from [1.00] in 2019.",
        "Population, total in Kenya was [6.00] in 2020, up from [5.00] in 2019."]


@pytest.mark.parametrize("values, sentence", [
    ([claim["value"] for claim in KENYA], " The value is lowest in 2020 and rises in each later year."),
    (("1", "5", "3", "4"), " The value is highest in 2020."),
    (("1", "2", "3"), " The value rises in every year."),
    (("2", "3", "3", "4"), ""),
    (("1", "2"), ""),
], ids=["kenya", "a peak and then mixed", "rises every year", "a flat year", "two years"])
def test_the_chart_description_says_how_the_value_moved_without_a_value(values, sentence):
    assert writer.trend(series(*values)) == sentence


@pytest.mark.parametrize("type, values, said", [
    ("kpi", ("1", "2", "3"), "The highest value of the period, 2019 to 2021."),
    ("kpi", ("3", "2", "1"), "The lowest value of the period, 2019 to 2021."),
    ("kpi", ("1", "5", "3", "4"), "Up from 2021."),
    ("kpi", ("1", "5", "4", "3"), "Down from 2021."),
    ("kpi", ("1", "5", "3", "3"), "Unchanged from 2021."),
    ("kpi", ("7",), None),
    ("chart", ("3", "1", "2", "4"), "The value is lowest in 2020 and rises in each later year."),
    ("chart", ("2", "3", "3", "4"), "Higher in 2022 than in 2019."),
    ("chart", ("4", "3", "3", "2"), "Lower in 2022 than in 2019."),
    ("chart", ("2", "3", "3", "2"), "The same in 2022 as in 2019."),
    ("table", ("3", "1", "2", "4"), "Values from 2019 to 2022. The highest is in 2022 and the lowest in 2020."),
    ("table", ("3", "1", "1", "4"), None),
    ("table", ("7",), None),
])
def test_an_insight_says_what_stands_out_without_a_value(type, values, said):
    made = writer.insight(type, series(*values))
    assert made == (said and {"children": [{"text": said}], "origin": "template"})


def test_two_economies_get_no_insight_from_the_template():
    assert writer.insight("chart", series("1", "2", "3") + series("1", "2", "3", economy=("USA", "United States"))) is None


def test_the_source_line_names_each_database_once():
    other = series("1", indicator=("X", "Another"))
    other[0]["database"] = {"id": "IMF_WEO", "name": "World Economic Outlook"}
    assert builders.source_line(KENYA + other) == (
        "Source: World Development Indicators (WDI), World Bank; World Economic Outlook. Retrieved November 16, 2026.")
