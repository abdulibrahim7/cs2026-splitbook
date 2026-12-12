# AI-assisted development instructions

Abdullah Ibrahim • Splitbook • Part 1

The assignment asks an LLM to implement the design. These are the working instructions used with ChatGPT (Codex), organized by development pass. The inputs below are illustrative sector times, not recorded telemetry.

## 1. Baseline

Build a runnable Python function that compares three reference splits to a driver's splits, selects the biggest positive loss, and writes a debrief to SQLite. Keep this version in docs/before. Use Buttonwillow 13CW, reference 24/50/35 and driver 24.6/50.9/34.8. Support ranking in seconds or by percent of each reference split.

## 2. Design and refactor

Keep one process and one database. Separate the score calculation from I/O. Validate three positive times with millisecond precision and convert to integer milliseconds. Give the coach two ranking Strategies. Put a Facade in front of write Commands and let State govern review and reopen. Notify an Observer in the same transaction for the history. Support pasted CSV with an Adapter. Use a Template Method to export matching text and Markdown reports. Keep the baseline runnable and compare it to the new calculation in a regression test.

## 3. Interface and checks

Serve a local browser dashboard from FastAPI. Make the demo editable, show signed sector differences and history, and let a coach mark a debrief reviewed or reopen it. Handle gains, ties, bad input and repeated transitions explicitly. Write unit tests and user-level HTTP acceptance tests, exercise the real browser, and document the request path, UML, setup, compromises and exact pattern locations.
