"""Errors as problem details (RFC 9457)."""


class Problem(Exception):
    """Raise anywhere in a request. main.py turns it into an application/problem+json reply.

    kind is the last part of the type URL, for example "stale-write". Extra keyword arguments become extra fields.
    """

    def __init__(self, status: int, kind: str, title: str, detail: str, **extra):
        self.status, self.kind, self.title, self.detail, self.extra = status, kind, title, detail, extra


COUNT = ("One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine")


def invalid(errors: list[dict]) -> Problem:
    """A 422 that names every field to change. Each error is {"field": ..., "message": ...}."""
    n = len(errors)
    count = COUNT[n - 1] if n <= len(COUNT) else str(n)
    detail = f"{count} field needs a change." if n == 1 else f"{count} fields need a change."
    return Problem(422, "validation", "The request is not valid", detail, errors=errors)


class Failure(Exception):
    """Something a job cannot get past. The worker stores the code and the message on the job."""

    def __init__(self, code: str, message: str):
        self.code, self.message = code, message
