"""Chats, documents and images. The reply is made in the request (chat.INLINE) and Data360 answers from saved replies."""
import json

import pytest

from app import chat, data360, data_query
from tests.test_parse import lists  # noqa: F401  (the same fake lists of economies and indicators)

INFLATION = "Compare inflation in Kenya and Uganda"


@pytest.fixture(autouse=True)
def inline(monkeypatch):
    monkeypatch.setattr(chat, "INLINE", True)
    data_query.answers.clear()


@pytest.fixture
def a_chat(client):
    return client.post("/chats", json={}).json()


def send(client, chat_id, text, **more):
    return client.post(f"/chats/{chat_id}/messages", json={"text": text, **more}).json()["message_id"]


def last(client, chat_id):
    return client.get(f"/chats/{chat_id}/messages").json()[-1]


def events(client, chat_id, message_id):
    out, name = [], None
    for line in client.get(f"/chats/{chat_id}/messages/{message_id}/events").text.splitlines():
        if line.startswith("event:"):
            name = line[7:]
        elif line.startswith("data:"):
            out.append((name, json.loads(line[6:])))
    return out


def test_a_new_chat_has_no_title_until_the_first_message(client, a_chat):
    assert a_chat["title"] == "" and a_chat["archived"] is False
    send(client, a_chat["id"], INFLATION)
    assert client.get("/chats").json()["items"][0]["title"] == INFLATION


def test_an_incomplete_request_gets_a_question_and_no_widgets(client, a_chat):
    send(client, a_chat["id"], INFLATION)
    reply = last(client, a_chat["id"])
    assert (reply["status"], reply["question"]["topic"], reply["widgets"]) == ("done", "period", [])
    assert "Which years" in reply["text"]


def test_a_complete_request_gets_the_data_in_three_widgets(client, a_chat):
    send(client, a_chat["id"], INFLATION)
    send(client, a_chat["id"], "2015 to 2020")
    reply = last(client, a_chat["id"])
    assert [w["type"] for w in reply["widgets"]] == ["chart", "kpi", "table"] and reply["question"] is None
    assert reply["text"].startswith("Here is the data you asked for:") and "shown in 3 widgets" in reply["text"]
    assert reply["request"]["period"] == {"from": 2015, "to": 2020}
    numbers = [piece for piece in json.dumps(reply["widgets"][2]["content"]).split('"claim": "')[1:]]
    assert numbers and all(n.startswith("clm_") for n in numbers)


def test_the_reply_streams_its_words_then_the_widgets_then_the_whole_message(client, a_chat):
    send(client, a_chat["id"], INFLATION + " from 2015 to 2020")
    reply = last(client, a_chat["id"])
    names = [name for name, _ in events(client, a_chat["id"], reply["id"])]
    assert names[0] == "token" and names[-2:] == ["widgets", "done"]
    assert events(client, a_chat["id"], reply["id"])[-1][1]["id"] == reply["id"]


def test_a_stopped_reply_keeps_its_status(client, a_chat, monkeypatch):
    monkeypatch.setattr(chat, "INLINE", False)
    monkeypatch.setattr(chat.threading, "Thread", lambda **kw: type("T", (), {"start": lambda self: None})())
    mid = send(client, a_chat["id"], INFLATION)
    assert client.post(f"/chats/{a_chat['id']}/messages/{mid}/stop").json()["status"] == "stopped"
    chat.make(a_chat["id"], mid)
    assert last(client, a_chat["id"])["status"] == "stopped"


def test_a_chat_is_renamed_archived_deleted_and_restored(client, a_chat):
    assert client.patch(f"/chats/{a_chat['id']}", json={"title": "Prices"}).json()["title"] == "Prices"
    client.patch(f"/chats/{a_chat['id']}", json={"archived": True})
    assert client.get("/chats").json()["items"] == [] and len(client.get("/chats", params={"archived": True}).json()["items"]) == 1
    assert client.delete(f"/chats/{a_chat['id']}").status_code == 204
    assert client.get(f"/chats/{a_chat['id']}/messages").status_code == 404
    assert client.post(f"/chats/{a_chat['id']}/restore").json()["title"] == "Prices"


def test_clearing_a_chat_keeps_the_chat(client, a_chat):
    send(client, a_chat["id"], INFLATION)
    assert client.delete(f"/chats/{a_chat['id']}/messages").status_code == 204
    assert client.get(f"/chats/{a_chat['id']}/messages").json() == [] and len(client.get("/chats").json()["items"]) == 1


def test_the_chat_is_exported_as_markdown_or_text(client, a_chat):
    send(client, a_chat["id"], INFLATION)
    md = client.get(f"/chats/{a_chat['id']}/export", params={"format": "md"})
    assert md.headers["content-type"].startswith("text/markdown") and "**You:** " + INFLATION in md.text
    assert client.get(f"/chats/{a_chat['id']}/export", params={"format": "txt"}).text.count("You:") == 1
    assert client.get(f"/chats/{a_chat['id']}/export", params={"format": "pdf"}).status_code == 422


def test_another_author_cannot_read_a_chat(client, a_chat, switch_author):
    switch_author()
    assert client.get(f"/chats/{a_chat['id']}/messages").status_code == 404


def test_widgets_of_a_reply_make_a_report_with_their_claims(client, a_chat):
    send(client, a_chat["id"], INFLATION + " from 2015 to 2020")
    reply = last(client, a_chat["id"])
    added = client.post("/reports/new/widgets/from-chat", json={
        "chat_id": a_chat["id"], "message_id": reply["id"], "widget_ids": [w["id"] for w in reply["widgets"]]})
    assert added.status_code == 201
    report = client.get(f"/reports/{added.json()['report_id']}").json()
    assert report["status"] == "draft" and report["verified"]["n"] == report["verified"]["m"] > 0
    assert [w["type"] for w in report["pages"][0]["widgets"]] == ["chart", "kpi", "table"] and len(report["claims"]) == 12
    assert last(client, a_chat["id"])["added"][reply["widgets"][0]["id"]][0]["report_id"] == report["id"]
    # A second time into the same report adds widgets and no new claims.
    again = client.post(f"/reports/{report['id']}/widgets/from-chat", json={
        "chat_id": a_chat["id"], "message_id": reply["id"], "widget_ids": [reply["widgets"][2]["id"]]})
    assert again.status_code == 201 and len(client.get(f"/reports/{report['id']}").json()["claims"]) == 12


def test_a_widget_that_is_not_in_the_message_is_refused(client, a_chat):
    send(client, a_chat["id"], INFLATION + " from 2015 to 2020")
    reply = last(client, a_chat["id"])
    assert client.post("/reports/new/widgets/from-chat", json={"chat_id": a_chat["id"], "message_id": reply["id"],
                                                               "widget_ids": ["cw_nope"]}).status_code == 422


def test_a_document_is_uploaded_listed_searched_and_removed(client):
    text = b"Kenya real GDP growth stayed resilient in 2023 despite tight policy.\nInflation eased as food prices fell sharply."
    made = client.post("/documents", files={"file": ("notes.txt", text)})
    assert made.status_code == 201 and made.json()["status"] == "ready" and made.json()["type"] == "txt"
    doc = made.json()["id"]
    found = client.post("/documents/search", json={"document_ids": [doc], "query": "food prices inflation", "limit": 1}).json()
    assert found[0]["verdict"] == "verified" and "food prices" in found[0]["text"] and found[0]["text"] in text.decode()
    assert [d["id"] for d in client.get("/documents").json()] == [doc]
    assert client.delete(f"/documents/{doc}").status_code == 204 and client.get("/documents").json() == []


@pytest.mark.parametrize("name, data, code", [("a.exe", b"x", "unsupported_type"), ("a.txt", b"x" * (2 * 1024 * 1024 + 1), "too_large"),
                                              ("a.txt", b"  \n ", "unreadable"), ("a.pdf", b"not a pdf", "unreadable")])
def test_a_file_that_cannot_be_used_is_stored_as_failed_with_a_code(client, name, data, code):
    made = client.post("/documents", files={"file": (name, data)}).json()
    assert (made["status"], made["failure_code"]) == ("failed", code)


def test_a_chat_with_a_document_answers_with_quotes(client, a_chat):
    doc = client.post("/documents", files={"file": ("notes.txt", b"Food prices fell sharply and inflation eased across the year.")}).json()["id"]
    send(client, a_chat["id"], "what happened to food prices", document_id=doc)
    reply = last(client, a_chat["id"])
    assert reply["agent"] == "document-synthesis" and reply["quotes"][0]["verdict"] == "verified" and reply["question"] is None


def png(size=(2400, 1200)):
    from io import BytesIO

    from PIL import Image
    out = BytesIO()
    Image.new("RGB", size, (0, 103, 177)).save(out, "PNG")
    return out.getvalue()


def test_an_image_is_shrunk_stored_and_served(client):
    made = client.post("/images", files={"file": ("a.png", png())})
    assert made.status_code == 201 and (made.json()["width"], made.json()["height"]) == (1600, 800)
    served = client.get(f"/images/{made.json()['id']}")
    assert served.headers["content-type"] == "image/png" and "immutable" in served.headers["cache-control"]
    assert client.delete(f"/images/{made.json()['id']}").status_code == 204
    assert client.get(f"/images/{made.json()['id']}").status_code == 404


@pytest.mark.parametrize("data, code", [(b"hello", "image_unreadable"), (b"x" * (10 * 1024 * 1024 + 1), "image_too_large")])
def test_an_image_that_cannot_be_used_answers_422_with_a_code(client, data, code):
    reply = client.post("/images", files={"file": ("a.png", data)})
    assert (reply.status_code, reply.json()["code"]) == (422, code)


def test_numbers_of_a_reply_are_checked_against_their_claims(client, a_chat):
    send(client, a_chat["id"], INFLATION + " from 2015 to 2020")
    reply = last(client, a_chat["id"])

    def marks(node):
        if isinstance(node, dict):
            if "claim" in node:
                yield node["verified"]
            else:
                for value in node.values():
                    yield from marks(value)
        elif isinstance(node, list):
            for item in node:
                yield from marks(item)

    found = [mark for widget in reply["widgets"] for mark in marks(widget["content"])]
    assert found and all(found)


def test_chat_widgets_include_api_widget_fields(client, a_chat):
    send(client, a_chat["id"], INFLATION)
    send(client, a_chat["id"], "2015 to 2020")
    widgets = last(client, a_chat["id"])["widgets"]
    assert len(widgets) == 3
    for w in widgets:
        assert w["state"] == "draft"
        assert w["width"] in ("half", "full")
        assert w["row_version"] == 1
        assert isinstance(w["verified"], dict) and w["verified"]["m"] > 0
        assert "source_line" in w and "failure" in w and "insight" in w
