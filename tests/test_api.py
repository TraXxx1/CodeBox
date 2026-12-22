import os
import sqlite3
import tempfile
import unittest
import uuid
from unittest.mock import patch

_test_directory = tempfile.TemporaryDirectory()
os.environ["CODESANDBOX_DB"] = os.path.join(_test_directory.name, "test.db")

from server import api
from server.database import Database
from server.submission_service import SubmissionService


class ApiSmokeTests(unittest.TestCase):
    def setUp(self):
        self.client = api.app.test_client()

    def test_pages_load(self):
        for path in ("/", "/challenges", "/editor"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_lists_seeded_problems(self):
        response = self.client.get("/api/problems")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.get_json()), 9)

    def test_missing_problem_returns_not_found(self):
        response = self.client.get("/api/problems/9999")

        self.assertEqual(response.status_code, 404)

    def test_invalid_submission_payload_is_rejected(self):
        response = self.client.post("/api/submit", json={"code": "print(1)"})

        self.assertEqual(response.status_code, 400)

    def test_submit_returns_service_unavailable_when_rabbitmq_is_down(self):
        before_count = api.db.fetchone("SELECT COUNT(*) AS count FROM submissions")["count"]
        payload = {
            "code": "print('hello')",
            "language": "python",
            "stdin": "",
            "problemId": 0,
        }

        with patch.object(api.Producer, "connect", side_effect=ConnectionError("offline")):
            response = self.client.post("/api/submit", json=payload)

        after_count = api.db.fetchone("SELECT COUNT(*) AS count FROM submissions")["count"]
        self.assertEqual(response.status_code, 503)
        self.assertEqual(before_count, after_count)

    def test_submission_result_survives_database_recreation(self):
        with patch.object(api.Producer, "connect"), patch.object(api.Producer, "publish"):
            response = self.client.post(
                "/api/submit",
                json={
                    "code": "print('hello')",
                    "language": "python",
                    "stdin": "",
                    "problemId": 0,
                },
            )

        self.assertEqual(response.status_code, 201)
        public_id = response.get_json()["submission_id"]

        reopened_service = SubmissionService(Database(os.environ["CODESANDBOX_DB"]))
        self.assertIsNotNone(reopened_service.getResult(public_id))

    def test_existing_database_is_migrated_without_losing_submissions(self):
        legacy_path = os.path.join(_test_directory.name, "legacy.db")
        connection = sqlite3.connect(legacy_path)
        connection.executescript(
            """
            CREATE TABLE problems (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                input TEXT NOT NULL,
                output TEXT NOT NULL,
                difficulty VARCHAR(20) NOT NULL
            );
            CREATE TABLE submissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                language VARCHAR(20) DEFAULT '',
                stdin TEXT DEFAULT '',
                status VARCHAR(20) NOT NULL,
                output TEXT DEFAULT '',
                error TEXT DEFAULT '',
                executionTime INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP,
                problem_id INTEGER
            );
            INSERT INTO submissions (code, language, status)
            VALUES ('print(1)', 'python', 'PENDING');
            """
        )
        connection.close()

        Database(legacy_path)

        connection = sqlite3.connect(legacy_path)
        columns = {row[1] for row in connection.execute("PRAGMA table_info(submissions)")}
        submission_count = connection.execute(
            "SELECT COUNT(*) FROM submissions"
        ).fetchone()[0]
        connection.close()

        self.assertIn("public_id", columns)
        self.assertEqual(submission_count, 1)

    def test_unknown_submission_returns_not_found(self):
        response = self.client.get(f"/api/result/{uuid.uuid4()}")

        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
