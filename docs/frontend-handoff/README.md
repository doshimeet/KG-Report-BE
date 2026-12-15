# Front-end handoff

Screens and API contract for the Development DataWorkBench front end.

| Path | What it is |
|---|---|
| `screens/screens.html` | All screens on one page. Each one lists its route, the API calls behind it and the example files it shows. Open it in a browser. |
| `screens/*.png` | The same screens as images, one per state. |
| `api-endpoints.md` | Endpoint list, conventions and status values. |
| `examples/` | Example request and response bodies as JSON. |
| `client-alignment.md` | What changes in the API client of the front-end repository so that it matches the API: every call, the request form, the order of calls, widgets, what is left out, and the look. |
| `brand/` | The World Bank Group mark for the navy bar. |

## How to use it

1. Read `screens/screens.html` from the top, then skim `api-endpoints.md`.
2. Copy `examples/*.json` into the front-end repo as mock data and build against it. The values on the screens are the values in these files, so a screen built on the mocks should match its picture.
3. Point the app at `http://localhost:8000/api/v1` once the back end is running. Field names and status values are the same as in the examples.

## What is in the first build

Screens 01 to 10: the report list, the new-report form, the workspace in each of its states, and the two error cases (422 and 409). Part 1 of `api-endpoints.md` has the 14 endpoints behind them. The Retry button on screen 05 needs one more, from part 2.

`screens/phase-1/` walks through the whole Phase 1 flow from the product spec, including the assistant, finalise and PDF export. Those screens are older and rougher: the report on them has two pages and six widgets, and the counts are placeholders. Where they disagree with screens 01 to 10, go with 01 to 10.

## Changes

A change to a path, a field or a status value has to be agreed before either side codes against it. `api-endpoints.md` and the example files are updated in the same commit as the back-end change.
