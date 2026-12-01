"""验证 V2 模拟联调、上传引用及明确的待接入状态。"""

import unittest
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.main import app


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(
            TestClient(app, base_url="http://localhost/api/v2/")
        )

    def assert_api_error(self, response, status, code):
        self.assertEqual(response.status_code, status, response.text)
        self.assertEqual(response.json()["error"]["code"], code)

    def test_status_catalog_and_mock(self):
        status = self.client.get("status").json()["data"]
        self.assertEqual(status["api_version"], "2.0")
        self.assertEqual(status["capabilities"]["mock_prediction"], "available")
        self.assertEqual(status["capabilities"]["prediction"], "pending")

        catalog = self.client.get("weapons").json()["data"]
        self.assertEqual(len(catalog), 6)
        weapon = self.client.get("weapons/2").json()["data"]
        self.assertEqual(weapon["weapon_name"], "M416")
        self.assertEqual(
            self.client.get("weapons/6").json()["data"]["weapon_name"], "98K"
        )
        self.assert_api_error(self.client.get("weapons/99"), 404, "WEAPON_NOT_FOUND")

        response = self.client.post("predictions/mock")
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()["data"]
        self.assertEqual(
            result["prediction"],
            {
                "ok": True,
                "label": "m4",
                "confidence": None,
                "model_name": "mock",
                "error": None,
            },
        )
        self.assertEqual(result["weapon"], weapon)

    def test_upload_reference_and_pending_integrations(self):
        payload = b"fixture for file transport only"
        response = self.client.post("audio", files={"file": ("example.mp3", payload)})
        self.assertEqual(response.status_code, 201, response.text)
        audio = response.json()["data"]
        self.assertEqual(audio["filename"], "example.mp3")
        self.assertEqual(audio["size_bytes"], len(payload))
        audio_id = audio["audio_id"]

        self.assert_api_error(
            self.client.post("predictions", json={"audio_id": audio_id}),
            501,
            "NOT_IMPLEMENTED",
        )
        self.assert_api_error(
            self.client.post(f"audio/{audio_id}/features", json={}),
            501,
            "NOT_IMPLEMENTED",
        )
        self.assert_api_error(
            self.client.get(f"audio/{audio_id}/charts"), 501, "NOT_IMPLEMENTED"
        )
        for route in (
            "players",
            "players/20260001/inventory",
            "players/20260001/history",
        ):
            with self.subTest(route=route):
                self.assert_api_error(self.client.get(route), 501, "NOT_IMPLEMENTED")

    def test_invalid_uploads_and_references(self):
        self.assert_api_error(
            self.client.post("audio", files={"file": ("sample.wav", b"fixture")}),
            415,
            "UNSUPPORTED_AUDIO_FORMAT",
        )
        self.assert_api_error(
            self.client.post("audio", files={"file": ("sample.mp3", b"")}),
            422,
            "EMPTY_AUDIO",
        )
        self.assert_api_error(
            self.client.post("predictions", json={"audio_id": "not-a-uuid"}),
            422,
            "VALIDATION_ERROR",
        )
        self.assert_api_error(
            self.client.post("predictions", json={"audio_id": str(uuid4())}),
            404,
            "AUDIO_NOT_FOUND",
        )


if __name__ == "__main__":
    unittest.main()
