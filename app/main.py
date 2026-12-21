"""The FastAPI app: routes, CORS, a correlation ID on every request, and errors as problem details."""
import logging
import secrets
import time
from http import HTTPStatus

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm.exc import StaleDataError
from starlette.exceptions import HTTPException

from app import catalog, checks, db, openapi_docs
from app.api import checks as check_runs
from app.api import canvas, chats, claims, config, data, documents, images, jobs, lookups, pages, plans, reports, usage, widgets
from app.auth import check_settings, current_user
from app.errors import Problem, invalid
from app.settings import settings

API = "/api/v1"
PROBLEM_TYPES = "https://atlas.example/problems/"
# The same format as the worker's log, so that one correlation ID can be followed from a request to its job.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
logging.getLogger("azure").setLevel(logging.WARNING)
log = logging.getLogger(__name__)
calls = logging.getLogger("app.requests")



def docs_urls(on: bool) -> dict:
    """Where Swagger UI and openapi.json are served, or nowhere when API_DOCS=off (an API that other people reach)."""
    return {"openapi_url": f"{API}/openapi.json", "docs_url": f"{API}/docs"} if on else {"openapi_url": None, "docs_url": None}


app = FastAPI(title="Development DataWorkBench API", version="0.1.0", redoc_url=None, **docs_urls(settings.api_docs == "on"))
def schema():
    if not app.openapi_schema:
        app.openapi_schema = openapi_docs.build(app)
    return app.openapi_schema


app.openapi = schema
for group in (config, data, documents, images, chats, canvas, lookups, reports, plans, pages, jobs, claims, widgets, usage, check_runs):
    app.include_router(group.router, prefix=API, dependencies=[Depends(current_user)])

check_settings()
if unknown := [rule.id for rule in catalog.CHECKS.rules if rule.id not in checks.RULES]:
    raise SystemExit(f"config/checks.json names rules that do not exist: {unknown}")

# Enough while no deployed database holds data. After that, schema changes go through migrations.
db.check(db.engine)
db.Base.metadata.create_all(db.engine)


@app.get(f"{API}/health", include_in_schema=False)
def health():
    return {"status": "ok"}


# What the front end maps to its own text: a code, never display text. A kind that is not here is its own code, with _ for -.
CODES = {"not-signed-in": "unauthenticated", "not-allowed": "access", "stale-write": "conflict", "wrong-state": "conflict",
         "validation": "validation", "source-unavailable": "data_source_unavailable", "ai-work-stopped": "kill_switch",
         "usage-cap-reached": "rate_limited"}
PHRASES = {401: "unauthenticated", 403: "access", 404: "not_found", 409: "conflict", 422: "validation", 429: "rate_limited"}


def problem(request: Request, status: int, title: str, detail: str, kind: str | None = None, headers=None, **extra):
    code = CODES.get(kind) or (kind or PHRASES.get(status, HTTPStatus(status).phrase.lower().replace(" ", "_"))).replace("-", "_")
    body = {"type": PROBLEM_TYPES + kind if kind else "about:blank", "title": title, "status": status, "code": code,
            "detail": detail, "correlation_id": request.state.correlation_id, **extra}
    request.state.problem = f"{title}: {detail}" + (f" {extra}" if extra else "")  # shown on the request's log line
    return JSONResponse(body, status, headers, media_type="application/problem+json")


@app.exception_handler(Problem)
async def on_problem(request: Request, exc: Problem):
    headers = {"WWW-Authenticate": "Bearer"} if exc.status == 401 else None
    return problem(request, exc.status, exc.title, exc.detail, exc.kind, headers, **exc.extra)


@app.exception_handler(RequestValidationError)
async def on_invalid_request(request: Request, exc: RequestValidationError):
    def field(error):
        # A location starts with where the value came from (body, query or path). The rest is the path to the field.
        return "body" if error["type"] == "json_invalid" else ".".join(map(str, error["loc"][1:]))

    return await on_problem(request, invalid([{"field": field(e), "message": e["msg"]} for e in exc.errors()]))


@app.exception_handler(StaleDataError)
async def on_two_writers(request: Request, exc: StaleDataError):
    return problem(request, 409, "The report changed while the request ran", "Load it again and repeat the request.",
                   "stale-write")


@app.exception_handler(HTTPException)
async def on_http_error(request: Request, exc: HTTPException):
    return problem(request, exc.status_code, HTTPStatus(exc.status_code).phrase, str(exc.detail), headers=exc.headers)


@app.middleware("http")
async def correlation_id(request: Request, call_next):
    request.state.correlation_id = secrets.token_hex(6)
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        # Caught here, inside the CORS layer, so the browser lets the front end read the reply.
        log.exception("unhandled error, correlation_id=%s", request.state.correlation_id)
        response = problem(request, 500, "Internal Server Error",
                           "The request failed. The correlation ID identifies it in the logs.")
    response.headers["X-Correlation-ID"] = request.state.correlation_id
    path = request.url.path + (f"?{request.url.query}" if request.url.query else "")
    note = getattr(request.state, "problem", None)
    calls.info("%s %s %s in %d ms, request %s%s", request.method, path, response.status_code,
               (time.perf_counter() - started) * 1000, request.state.correlation_id, f" -- {note[:300]}" if note else "")
    return response


# Added last, so it wraps everything above and error replies carry the CORS headers too.
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"],
                   expose_headers=["X-Correlation-ID"])
