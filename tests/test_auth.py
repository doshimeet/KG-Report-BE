

def test_the_swagger_page_and_openapi_json_are_not_served_when_api_docs_is_off():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.main import API, docs_urls
    served = TestClient(FastAPI(**docs_urls(True)))
    hidden = TestClient(FastAPI(**docs_urls(False)))
    assert [served.get(f"{API}/docs").status_code, served.get(f"{API}/openapi.json").status_code] == [200, 200]
    assert [hidden.get(f"{API}/docs").status_code, hidden.get(f"{API}/openapi.json").status_code] == [404, 404]
