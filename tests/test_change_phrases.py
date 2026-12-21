"""The words of a chat message that ask for a chart to change, read by plain code (app/changes.py)."""
from types import SimpleNamespace

import pytest

from app import changes


def report():
    chart = SimpleNamespace(id="wid_1", title="Inflation, 2019 to 2023", type="chart", state="draft", content={"chart_type": "line"})
    text = SimpleNamespace(id="wid_2", title="Summary", type="narrative", state="draft", content={})
    return SimpleNamespace(title="Inflation", intake={"economies": ["KEN"], "period": {"from": 2019, "to": 2023}},
                           pages=[SimpleNamespace(widgets=[chart, text])])


@pytest.mark.parametrize("message", ["change the chart to a pie chart", "make all charts pie", "make the chart a pie chart",
                                     "turn the charts into pies", "make all charts pie."])
def test_a_chart_style_is_read_with_or_without_a_preposition(message):
    said = changes.by_rules(message, report())
    assert said and said["changes"] == [{"action": "chart_type", "widget_id": "wid_1", "element": None,
                                         "title": "Inflation, 2019 to 2023", "value": "pie"}], message
