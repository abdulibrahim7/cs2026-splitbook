"""Original vertical slice. Run with python3 docs/before/prototype.py."""
import json
import sqlite3


def save(db, track, reference, driver, mode):
    db.execute("CREATE TABLE IF NOT EXISTS reports(payload TEXT)")
    rows = []
    best = 0
    focus = None
    for index in range(3):
        delta = round(driver[index] - reference[index], 3)
        if mode == "seconds":
            score = delta
        else:
            score = delta / reference[index] * 100
        if score > best:
            best = score
            focus = index + 1
        rows.append(delta)
    result = {"track": track, "deltas": rows, "focus": focus,
              "total": round(sum(rows), 3), "review": "open"}
    db.execute("INSERT INTO reports VALUES (?)", (json.dumps(result),))
    db.commit()
    return result


if __name__ == "__main__":
    print(save(sqlite3.connect(":memory:"), "Buttonwillow 13CW",
               [24, 50, 35], [24.6, 50.9, 34.8], "seconds"))
