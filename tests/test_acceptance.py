"""Actor-level scenarios against the real routes and temporary SQLite files."""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app import create_app
from tests.test_unit import SAMPLE


class CoachJourney(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "coach.sqlite"
        self.client = TestClient(create_app(self.path))
        self.addCleanup(self.client.close)

    def create(self):
        response = self.client.post("/api/debriefs", json=SAMPLE)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["focus"], 2)
        return "/api/debriefs/" + str(response.json()["id"])

    def test_save_review_restart_reopen(self):
        self.assertIn("Lap debrief", self.client.get("/").text)
        url = self.create()
        review = self.client.patch(url, json={"action": "review"})
        self.assertEqual(review.json()["status"], "reviewed")
        with TestClient(create_app(self.path)) as fresh:
            self.assertEqual(fresh.get("/api/debriefs").json()[0]["status"], "reviewed")
            self.assertEqual(fresh.patch(url, json={"action": "review"}).status_code, 409)
            result = fresh.patch(url, json={"action": "reopen"}).json()
            self.assertEqual(result["status"], "open")
            self.assertEqual([x["action"] for x in result["history"]],
                             ["created", "reviewed", "reopened"])

    def test_import_and_export(self):
        form = dict(track="Example", mode="percent",
                    text="sector,reference,driver\n1,24,24.6\n2,50,50.9\n3,35,34.8")
        result = self.client.post("/api/import", json=form)
        self.assertEqual(result.status_code, 201)
        self.assertEqual(result.json()["focus"], 1)
        for kind in ("txt", "md"):
            report = self.client.get("/api/debriefs/1/export?kind=" + kind)
            self.assertIn("Review focus: Sector 1", report.text)
            self.assertIn("+1.300 s", report.text)
            self.assertEqual(report.text.startswith("# "), kind == "md")

    def test_invalid_form_and_sheet_leave_no_records(self):
        for field, value in (("track", "  "), ("reference", [0, 1, 2]),
                             ("driver", [40, 50]), ("mode", "unknown")):
            response = self.client.post("/api/debriefs", json={**SAMPLE, field: value})
            self.assertEqual(response.status_code, 422)
        bad = self.client.post("/api/import", json=dict(track="A", mode="seconds", text="wrong"))
        self.assertEqual(bad.status_code, 422)
        self.assertEqual(self.client.get("/api/debriefs").json(), [])

    def test_missing_record_and_bad_transition(self):
        self.assertEqual(self.client.get("/api/debriefs/42").status_code, 404)
        url = self.create()
        self.assertEqual(self.client.patch(url, json={"action": "reopen"}).status_code, 409)
        self.assertEqual(len(self.client.get(url).json()["history"]), 1)
