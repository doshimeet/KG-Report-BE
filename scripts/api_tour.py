"""One walk through every route of the API, in the order a person would use them.

tour(call, wait_job) is run by three callers: the tests (in-process, saved Data360 replies), scripts/check_live.py (a running server)
and scripts/make_docs.py (in-process against the live Data360, to record the examples of the API reference).

call(method, path, **options) sends one request, with the options of httpx (json, params, files) and returns the reply.
wait_job(job_id) returns when the job has finished.
"""
import json

INFLATION = {"database_id": "WB_WDI", "indicator_id": "WB_WDI_FP_CPI_TOTL_ZG"}
REPORT = {"title": "Inflation in Kenya and Uganda", "intake": {
    "request": "Compare inflation in Kenya and Uganda", "report_type": "comparative-analysis",
    "persona": {"id": "researcher", "version": 1}, "audience": "Economists and analysts", "tone": "Analytical", "length": "Medium",
    "economies": ["KEN", "UGA"], "indicators": [{"source": "data360", "database": "WB_WDI", "id": "WB_WDI_FP_CPI_TOTL_ZG"}],
    "period": {"from": 2015, "to": 2020}, "sources": ["data360", "wdi"], "external_publishing": False,
    "pages": [{"template": "header-charts", "layout": "two-columns"}, {"template": "data-table", "layout": "one-column"},
              {"template": "text-diagram", "layout": "two-columns"}]}}


def png() -> bytes:
    from io import BytesIO

    from PIL import Image
    out = BytesIO()
    Image.new("RGB", (1200, 600), (0, 103, 177)).save(out, "PNG")
    return out.getvalue()


def tour(call, wait_job) -> None:
    def json_of(reply):
        return reply.json() if reply.headers.get("content-type", "").startswith(("application/json", "application/problem")) else {}

    # Account and configuration
    for path in ("/me", "/config/report-types", "/config/personas", "/config/report-sections", "/config/sources", "/config/page-templates", "/sources"):
        call("GET", path)
    call("GET", "/lookup/economies", params={"q": "kenya"})
    call("GET", "/lookup/indicators", params={"q": "inflation", "economy": "KEN"})
    base = "/indicators/WB_WDI/WB_WDI_FP_CPI_TOTL_ZG"
    call("GET", base)
    call("GET", base + "/dimensions")
    call("GET", base + "/coverage", params={"economies": "KEN,UGA"})

    # The request, and the data
    call("POST", "/requests/correct", json={"texts": {"request": "Compair inflation in Kenya and Uganda", "audience": "Policy peers"}})
    call("POST", "/requests/widgets", json={"text": "Add a map of inflation", "request": "Inflation in Kenya and Uganda",
                                            "economies": [{"code": "KEN", "name": "Kenya"}, {"code": "UGA", "name": "Uganda"}],
                                            "indicators": ["Inflation"], "period": {"from": 2015, "to": 2020},
                                            "widgets": [{"id": "a", "title": "", "elements": [{"type": "chart", "chart_type": "line", "indicator": "Inflation"}]}]})
    call("POST", "/requests/suggestions", json={"request": "Inflation in Kenya and Uganda", "audience": "Policy peers", "economies": ["Kenya", "Uganda"],
                                                "period": {"from": 2015, "to": 2020},
                                                "data": [{"indicator": "Inflation", "values": 12, "economies": 2, "years": 6}]})
    call("POST", "/requests/parse", json={"messages": [{"role": "user", "text": "Compare inflation in Kenya and Uganda"}]})
    call("POST", "/requests/parse", json={"messages": [{"role": "user", "text": "Compare inflation in Kenya and Uganda"},
                                                      {"role": "user", "text": "2015 to 2020"}]})
    call("POST", "/data/estimate", json={"indicators": [INFLATION], "economies": ["KEN", "UGA"], "period": {"from": 2015, "to": 2020}})
    queried = json_of(call("POST", "/data/query", json={"indicators": [INFLATION], "economies": ["KEN", "UGA"],
                                                        "period": {"from": 2015, "to": 2020}}))
    if queried.get("series"):
        call("GET", f"/claims/{queried['series'][0]['points'][0]['claim_id']}")
        found = [point["claim_id"] for one in queried["series"] for point in one["points"]]
        worked = json_of(call("POST", "/data/compute", json={"operation": "average", "claim_ids": found}))
        call("GET", f"/claims/{worked['series'][0]['points'][0]['claim']}")

    # Documents and images
    doc = json_of(call("POST", "/documents", files={"file": ("kenya-notes.txt", b"Kenya real GDP growth stayed resilient in 2023. "
                                                                             b"Inflation eased as food prices fell during the year.")}))
    call("GET", "/documents")
    call("GET", f"/documents/{doc['id']}")
    call("POST", "/documents/search", json={"document_ids": [doc["id"]], "query": "inflation and food prices", "limit": 2})
    image = json_of(call("POST", "/images", files={"file": ("port.png", png())}))
    call("GET", f"/images/{image['id']}")

    # A report: create, request, plan, generate
    created = json_of(call("POST", "/reports", json=REPORT))
    rid = created["id"]
    call("GET", "/reports")
    call("PATCH", f"/reports/{rid}", json={"title": "Inflation in Kenya"})
    created = json_of(call("GET", f"/reports/{rid}"))
    call("PATCH", f"/reports/{rid}/request", json={"tone": "Neutral", "row_version": created["row_version"]})
    wait_job(json_of(call("POST", f"/reports/{rid}/plan"))["job_id"])
    outline = json_of(call("GET", f"/reports/{rid}"))
    call("PUT", f"/reports/{rid}/outline", json={"row_version": outline["row_version"], "pages": [
        {"id": page["id"], "widgets": [{"id": w["id"]} for w in page["widgets"]]} for page in outline["pages"]]})
    wait_job(json_of(call("POST", f"/reports/{rid}/generate"))["job_id"])
    report = json_of(call("GET", f"/reports/{rid}"))
    pages = report["pages"]
    by_type = {w["type"]: w for page in pages for w in page["widgets"]}
    call("GET", f"/reports/{rid}/versions")

    # The canvas
    chart, text, picture = by_type["chart"], by_type["narrative"], by_type["image"]
    call("GET", f"/widgets/{text['id']}/draft")
    call("PATCH", f"/widgets/{text['id']}/draft", json={"row_version": text["row_version"], "title": "Summary"})
    text = json_of(call("GET", f"/widgets/{text['id']}/draft"))
    call("PUT", f"/widgets/{text['id']}/draft", json={"row_version": text["row_version"], "title": "Summary of the findings"})
    figures = [point["claim"] for one in chart["content"]["series"] for point in one["points"]]
    call("PUT", f"/widgets/{chart['id']}/computation", json={"computation": {"operation": "average", "across": "periods", "claim_ids": figures}})
    call("PATCH", f"/widgets/{chart['id']}", json={"layout": {"width_px": 468, "height_px": 240, "page_break_before": False}})
    call("PATCH", f"/widgets/{picture['id']}/draft", json={"row_version": picture["row_version"], "state": "draft"})
    call("GET", f"/widgets/{chart['id']}/claims")
    call("GET", f"/widgets/{chart['id']}/versions")
    call("GET", f"/widgets/{chart['id']}/proposals")
    call("GET", f"/reports/{rid}/proposals")
    wait_job(json_of(call("PUT", f"/reports/{rid}/sections", json={"sections": [{"id": "introduction"}, {"id": "findings"}, {"id": "conclusion"}]}))["job_id"])
    call("GET", f"/reports/{rid}/suggestions")
    call("POST", f"/reports/{rid}/suggestions")        # needs the AI model: 503 while none is set up
    call("POST", f"/widgets/{chart['id']}/assist", json={"instruction": "Make it a bar chart."})
    # A proposal is made by the AI model only, so with none set up these two answer 404.
    call("POST", "/proposals/prp_000000000000/accept")
    call("POST", "/proposals/prp_000000000000/reject")
    wait_job(json_of(call("POST", f"/widgets/{chart['id']}/regenerate"))["job_id"])
    added = json_of(call("POST", "/widgets", json={"page_id": pages[0]["id"], "type": "narrative", "by_hand": True, "title": "Notes"}))
    # A text dropped beside the text: one widget of two elements, side by side.
    call("PUT", f"/widgets/{added['widget']['id']}/elements", json={"row_version": added["widget"]["row_version"], "elements": [
        {"index": 0, "type": "narrative"}, {"type": "narrative", "beside": True}]})
    call("POST", "/widgets", json={"page_id": pages[0]["id"], "type": "image", "content": {"alt": "The port of Mombasa", "fit": "cover"}})
    extra = json_of(call("POST", f"/reports/{rid}/pages", json={"title": "Annex", "columns": 2}))
    call("PATCH", f"/pages/{extra['id']}", json={"title": "Annex A"})
    call("PATCH", f"/pages/{pages[0]['id']}/layout", json={"title": pages[0]["title"], "columns": 2, "widgets": [
        {"id": w["id"], "width": w["width"]} for w in json_of(call("GET", f"/reports/{rid}"))["pages"][0]["widgets"]]})
    call("PATCH", f"/reports/{rid}/layout", json={"pages": [{"id": extra["id"]}] + [{"id": p["id"]} for p in pages]})
    call("PUT", f"/reports/{rid}/places", json={"places": {chart["id"]: {"page_id": "pag_3f2a9c1b7d40", "section_id": "sec_3f2a9c1b7d40"}},
                                                   "page_paths": {"pag_3f2a9c1b7d40": "/gdp-per-capita"}})
    call("PUT", f"/reports/{rid}/settings", json={"theme": {"name": "forest", "mode": "light"},
                                                     "start_page": "pag_3f2a9c1b7d40"})
    call("DELETE", f"/pages/{pages[0]['id']}/widgets/{added['widget']['id']}")
    call("POST", f"/pages/{pages[0]['id']}/widgets/{added['widget']['id']}/restore")

    # Finalise, versions, checks, exports
    version = json_of(call("POST", f"/reports/{rid}/finalise"))
    call("GET", f"/versions/{version['id']}")
    call("POST", f"/versions/{version['id']}/open")
    call("GET", f"/versions/{version['id']}/cost")
    run = json_of(call("POST", f"/versions/{version['id']}/grace"))
    if run.get("id"):
        call("GET", f"/grace-runs/{run['id']}")
    for kind in ("pdf", "html", "docx", "pptx"):
        made = json_of(call("POST", f"/versions/{version['id']}/exports", json={"format": kind}))
        wait_job(made["job_id"])
        call("GET", f"/exports/{made['export_id']}")
        call("GET", f"/exports/{made['export_id']}/download")

    # Jobs: read one, stream one, cancel one
    spare = json_of(call("POST", "/reports", json=REPORT))
    waiting = json_of(call("POST", f"/reports/{spare['id']}/outline"))["job_id"]
    call("GET", f"/jobs/{waiting}")
    call("POST", f"/jobs/{waiting}/cancel")
    wait_job(waiting)
    done = json_of(call("POST", f"/reports/{spare['id']}/plan"))["job_id"]
    wait_job(done)
    call("GET", f"/jobs/{done}/events")
    call("DELETE", f"/reports/{spare['id']}")
    call("POST", f"/reports/{spare['id']}/restore")

    # Usage and the AI switch
    call("GET", "/usage/me")
    call("GET", f"/reports/{rid}/usage")
    call("GET", "/admin/ai-work")
    call("PUT", "/admin/ai-work", json={"stopped": False, "reason": "Checked by the tour"})

    # A chat: ask, answer the question, stream, add to a report, export, stop, clear, delete
    chat = json_of(call("POST", "/chats", json={}))
    cid = chat["id"]
    first = json_of(call("POST", f"/chats/{cid}/messages", json={"text": "Compare inflation in Kenya and Uganda"}))
    call("GET", f"/chats/{cid}/messages/{first['message_id']}/events")
    second = json_of(call("POST", f"/chats/{cid}/messages", json={"text": "2015 to 2020"}))
    call("GET", f"/chats/{cid}/messages/{second['message_id']}/events")
    call("GET", "/chats")
    call("GET", f"/chats/{cid}/messages")
    messages = json_of(call("GET", f"/chats/{cid}/messages"))
    widgets = messages[-1]["widgets"] if messages else []
    if widgets:
        call("POST", "/reports/new/widgets/from-chat", json={"chat_id": cid, "message_id": messages[-1]["id"],
                                                              "widget_ids": [w["id"] for w in widgets]})
    call("PATCH", f"/chats/{cid}", json={"title": "Inflation in East Africa"})
    call("GET", f"/chats/{cid}/export", params={"format": "md"})
    third = json_of(call("POST", f"/chats/{cid}/messages", json={"text": "Show me inflation in Kenya"}))
    call("POST", f"/chats/{cid}/messages/{third['message_id']}/stop")
    call("DELETE", f"/chats/{cid}/messages")
    call("DELETE", f"/chats/{cid}")
    call("POST", f"/chats/{cid}/restore")

    # What is left over
    call("POST", "/documents/search", json={"document_ids": [doc["id"]], "query": "growth", "limit": 1})
    call("DELETE", f"/documents/{doc['id']}")
    call("DELETE", f"/images/{image['id']}")
    call("DELETE", f"/reports/{rid}")
