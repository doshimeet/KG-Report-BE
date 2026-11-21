"""The data sources a report can draw on. Each one is a module named in config/sources.json.

A source module has four functions:

    economies(text)                         economies that match what was typed, best match first
    indicators(text, economy)               indicators that match, each with whether the economy has values
    indicator(database, id)                 what one indicator is: name, measurement_unit and periodicity
    claims(about, economies, first, last)   its values as claims, oldest first. about is what indicator() gave

A function that cannot answer raises Failure. generate.FINAL lists the codes that another try will not change.
"""
from importlib import import_module

from app import catalog
from app.errors import Failure

NEEDS = ("economies", "indicators", "indicator", "claims")


def load(path: str):
    module = import_module(path)
    if missing := [name for name in NEEDS if not callable(getattr(module, name, None))]:
        raise RuntimeError(f"The source module {path} has no {', '.join(missing)}.")
    return module


# A module that is missing, or lacks a function, stops the app at start.
MODULES = {source.id: load(source.module) for source in catalog.SOURCES}


def get(id: str | None = None):
    """The module of one source. With no ID, the first source of the file that is switched on."""
    on = [source.id for source in catalog.SOURCES if source.enabled]
    if id is None and on:
        id = on[0]
    if id not in on:
        raise Failure("source-not-found", f"No data source is named {id}.")
    return MODULES[id]


def of(indicator: dict):
    """The source of an indicator. One stored before sources had names has none, and is from the first source."""
    return get(indicator.get("source"))
