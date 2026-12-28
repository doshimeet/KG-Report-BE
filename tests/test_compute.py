"""POST /data/compute: the same request made twice at once, and a request that names very many figures."""
import pytest
from sqlalchemy import event
from sqlalchemy.orm import Session

from app import data_query, db

INFLATION = {"database_id": "WB_WDI", "indicator_id": "WB_WDI_FP_CPI_TOTL_ZG"}
QUERY = {"indicators": [INFLATION], "economies": ["KEN", "UGA"], "period": {"from": 2015, "to": 2020}}


@pytest.fixture(autouse=True)
def forget():
    data_query.answers.clear()


@pytest.fixture
def figures(client):
    """The claim IDs of the values of a data query."""
    return [point["claim_id"] for series in client.post("/data/query", json=QUERY).json()["series"] for point in series["points"]]


def test_the_same_calculation_saved_by_another_request_at_that_moment_is_not_an_error(client, figures):
    beaten = []

    def save_first(session):
        mine = [row for row in session.new if isinstance(row, db.QueryClaim)]
        if mine and not beaten:
            beaten.append(True)
            with db.open_session() as other:
                other.add_all(db.QueryClaim(id=row.id, owner_id=row.owner_id, query_id=row.query_id, data=row.data, created_at=row.created_at)
                              for row in mine)
                other.commit()

    event.listen(Session, "before_commit", save_first)
    try:
        reply = client.post("/data/compute", json={"operation": "average", "claim_ids": figures})
    finally:
        event.remove(Session, "before_commit", save_first)
    assert reply.status_code == 200 and beaten
    assert client.get(f"/claims/{reply.json()['series'][0]['points'][0]['claim']}").status_code == 200


def test_very_many_figures_are_looked_up_in_batches_a_database_takes(client, figures):
    sizes = []

    def count(connection, cursor, statement, parameters, context, executemany):
        if statement.lstrip().startswith("SELECT") and "claims" in statement:
            sizes.append(len(parameters))

    event.listen(db.engine, "before_cursor_execute", count)
    try:
        reply = client.post("/data/compute", json={"operation": "add", "claim_ids": figures + [f"clm_none{n}" for n in range(4000)]})
    finally:
        event.remove(db.engine, "before_cursor_execute", count)
    # The made-up IDs are refused, after every one of them was looked up.
    assert reply.status_code == 422
    assert sizes and max(sizes) <= 2000
