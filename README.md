# Splitbook — Part 1, monolithic application

**Abdullah Ibrahim**  
CS 2026 final project

A race coach has a reference lap and a driver's lap for the same layout. The coach wants to know where to begin the video review. Splitbook compares three matching sectors, saves the decision and records whether the coach has discussed it with the driver. A time difference locates a loss. It cannot diagnose braking, throttle or line choice without more data.

## Run locally

Use one of the following from this repository's root. The web page is [localhost:8001](http://127.0.0.1:8001/). The [API explorer](http://127.0.0.1:8001/docs) lists the endpoints.

**Docker Desktop with Compose v2**

```sh
docker compose up -d --build
docker compose exec -T app python -m unittest discover -v
```

Stop with `docker compose down`. The named volume retains debriefs. This deployment contains one application container. No database server or separate UI deployment is needed.

**Python 3.12 without Docker**

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -v
python -m uvicorn app:app --host 127.0.0.1 --port 8001
```

Stop with Control-C. The default database is `splitbook.sqlite`. Set `SPLITBOOK_DB` to another writable file before startup if needed. The UI works offline after installation.

## Requirements and use cases

The actor is a coach working on one computer. The two laps must use the same track layout and sector boundaries. The example uses illustrative numbers.

| Requirement | Coach action | Expected outcome |
|---|---|---|
| SB1. Enter comparable laps | Enter a circuit and three positive times per lap, or paste a timing sheet. | Each time is at most 3,600 seconds with up to three decimal places. Invalid data returns 422 and saves nothing. |
| SB2. Identify a loss | Choose seconds or percentage, then save. | Each signed difference, net difference and largest positive loss appear. The earliest sector wins a tie. No positive losses means no focus. |
| SB3. Preserve a review | Mark a saved report reviewed, reload, then reopen it. | State and ordered activity survive a restart. Repeating an illegal action returns 409 without a new event. |
| SB4. Reuse an analysis | Select one of the 20 most recent reports or open a known ID. Export text or Markdown. | Both files show the saved values and focus, even if the input form has since changed. An unknown ID returns 404. |
| SB5. Maintain a consistent local record | Interrupt a write before the observer finishes. | The debrief and its activity are committed together or both are rolled back. |

## Reproduce the example

Choose **Load example**, **Seconds**, then **Compare & save**. Select **Percentage** and save again.

| Sector | Reference (s) | Driver (s) | Difference (s) | Relative loss |
|---|---:|---:|---:|---:|
| 1 | 24.000 | 24.600 | +0.600 | +2.50% |
| 2 | 50.000 | 50.900 | +0.900 | +1.80% |
| 3 | 35.000 | 34.800 | −0.200 | −0.57% |
| **Lap** | **109.000** | **110.300** | **+1.300** | |

Sector 2 costs the most seconds. Sector 1 loses a greater share of its reference time. Both charts keep seconds on the horizontal axis. For the import path, choose **Paste CSV**. The required header is `sector,reference,driver` followed by rows numbered 1, 2, 3 in order. The form includes a sample.

## Architecture and UML

![Local deployment and component dependencies](docs/uml/architecture.svg)

A single Uvicorn process serves the browser and Python routes. In-process calls keep the write path short, and a local SQLite transaction can cover both tables. The trade-off is that this deployment targets one coach and a small history. SQLite serializes writes, and a process failure affects the entire app. There is no authentication. Keep the server bound to the local machine.

| Component | Responsibility and data |
|---|---|
| [Web client](web/app.js) and [HTTP routes](app.py) | Gather input, display results, validate shapes and map errors to HTTP responses. |
| [Domain](domain.py) | Own the input schema, time comparison and legal state transitions. No network or SQL. |
| [Service](service.py) | Own transactions, the immutable comparison JSON and mutable status in `debriefs`, and the append-only `events` table. |
| [Formats](formats.py) | Translate a timing sheet into an Entry and render a saved report into either export format. |

Open the [use-case diagram](docs/uml/use-cases.svg), [class diagram](docs/uml/classes.svg) and [creation sequence](docs/uml/sequence.svg). Editable PlantUML files sit next to the four rendered diagrams in [docs/uml](docs/uml/).

## Seven design patterns

| Pattern | Implementation | Why it fits |
|---|---|---|
| Facade | [service.py](service.py), `Debriefs` | The routes need one point of contact for running a command, reading history and exporting. This keeps SQL out of handlers. |
| Command | [service.py](service.py), `Command`, `SaveComparison` and `ChangeReview` | Each write carries its input and an execute operation. Both reuse the same transaction and notification procedure. |
| Strategy | [domain.py](domain.py), `by_seconds`, `by_percent` and `RANKINGS` | A coach can ask two different ranking questions about the same splits. A callable can change without rewriting the loop. |
| State | [domain.py](domain.py), `Open.apply` and `Reviewed.apply` | The current state determines which action is legal, even if a stale browser submits a repeated action. |
| Observer | [service.py](service.py), `subscribe`, `run` and `record_activity` | Commands emit an event. Subscribed handlers decide what to record. Synchronous observers participate in the transaction. |
| Adapter | [formats.py](formats.py), `TimingCSV.parse` | A row-based timing sheet becomes the same validated Entry that the JSON form uses. |
| Template Method | [formats.py](formats.py), `Report.render`, `TextReport` and `MarkdownReport` | The order and arithmetic must stay consistent. Only heading and line formatting vary. |

## Request to response

1. `POST /api/debriefs` accepts an Entry. `POST /api/import` takes track, mode and CSV text and adapts it to the same Entry.
2. The route passes `SaveComparison(entry)` to `Debriefs.run`. It starts an immediate write transaction, executes the command and invokes registered observers.
3. `compare` converts seconds to integer milliseconds. It subtracts reference from driver and ranks positive losses by milliseconds or by the exact fraction of the reference. Display rounding happens after ranking.
4. The command inserts the report and returns its ID and event. The observer writes activity. The service reads the combined record and commits on normal exit. FastAPI returns 201 with JSON.
5. `PATCH /api/debriefs/{key}` accepts `{"action":"review"}` or `{"action":"reopen"}`. The command loads the existing state in a write transaction. A conflict unwinds that transaction.
6. `GET /api/debriefs` lists recent entries. `GET /api/debriefs/{key}` loads one with events. `GET /api/debriefs/{key}/export?kind=md` streams the formatted result as a download. Use `txt` for plain text.

## Refactoring evidence

Run `python docs/before/prototype.py` to inspect the [initial slice](docs/before/prototype.py) with an in-memory database. It is preserved for comparison and never imported by the running app.

| Before | After | Benefit |
|---|---|---|
| `save` created a table, chose a formula, calculated splits and committed a row. | `compare` is pure, commands express writes and the facade owns the transaction. | Arithmetic tests run without a database. Adding a write operation reuses rollback and event handling. |
| The loop rounded floating-point differences before ranking. | Validated decimal inputs become integer milliseconds and exact fractions. | A close percentage comparison avoids a false tie from display rounding. |
| One JSON payload held all data and a fixed open status. | The comparison stays intact. Status and dated activity are stored separately. | A review can change without recomputing the original lap or losing its history. |

## Tests and development record

The [10 unit and component checks](tests/test_unit.py) cover scoring, ties, numeric validation, CSV order, states, rollback and a comparison against the initial slice. The [four acceptance scenarios](tests/test_acceptance.py) use real routes and temporary SQLite databases. Use `python -m unittest tests.test_acceptance -v` to run the coach journeys separately.

See [test output](docs/test-output.txt) and [AI-assisted instructions](docs/PROMPTS.md). To check the browser, complete the two saves above, mark the second record reviewed, reload, reopen it and download Markdown. The total should stay +1.300 s and the timeline should show all three actions.
