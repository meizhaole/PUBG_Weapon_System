"""验证 V2 联调、玩家登录、库存隔离与持久化。"""

import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from io import BytesIO
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch
from uuid import UUID, uuid4

import numpy as np
import soundfile as sf
from fastapi import Request
from fastapi.testclient import TestClient
from openpyxl import Workbook

from audio_features import BASIC_FEATURE_COLUMNS
from backend.audio import get_audio_filename
from backend.errors import ApiError
from backend.main import create_app
from backend.weapon_manager import WeaponManager


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.project_dir = Path(self.enterContext(TemporaryDirectory()))
        (self.project_dir / "config").mkdir()
        (self.project_dir / "data").mkdir()
        copyfile(
            Path(__file__).resolve().parents[1] / "config" / "label_map.json",
            self.project_dir / "config" / "label_map.json",
        )
        workbook = Workbook()
        workbook.active.append(("Number", "Name", "Damage"))
        for index, name in enumerate(("M249", "M416", "M16A4", "AUG", "AKM", "98K"), 1):
            workbook.active.append((index, name, 40))
        workbook.save(self.project_dir / "data" / "Arms.xlsx")
        workbook.close()
        self.enterContext(patch("predict.ROOT", self.project_dir))
        self.app = create_app(self.project_dir)
        self.client = self.enterContext(
            TestClient(self.app, base_url="http://localhost/api/v2/")
        )

    def assert_api_error(self, response, status, code):
        self.assertEqual(response.status_code, status, response.text)
        self.assertEqual(response.json()["error"]["code"], code)

    def test_status_catalog_and_mock(self):
        status = self.client.get("status").json()["data"]
        self.assertEqual(status["api_version"], "2.0")
        self.assertEqual(status["capabilities"]["mock_prediction"], "available")
        self.assertEqual(status["capabilities"]["players"], "available")
        self.assertEqual(status["capabilities"]["inventory"], "available")
        self.assertEqual(status["capabilities"]["prediction"], "pending")
        self.assertEqual(status["capabilities"]["audio_features"], "available")
        self.assertEqual(status["capabilities"]["audio_charts"], "available")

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

    def test_status_reports_available_formal_prediction(self):
        with patch("backend.main.is_prediction_available", return_value=True):
            response = self.client.get("status")

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(
            response.json()["data"]["capabilities"]["prediction"], "available"
        )

    def test_formal_prediction_with_only_metadata_returns_pending(self):
        models = self.project_dir / "models"
        models.mkdir()
        (models / "feature_columns.json").write_text(
            json.dumps(
                {
                    "model_name": "fixture",
                    "feature_set": "basic",
                    "feature_columns": list(BASIC_FEATURE_COLUMNS),
                    "source": "audio_reextracted",
                }
            ),
            encoding="utf-8",
        )
        with BytesIO() as payload:
            sf.write(payload, np.zeros(4410, dtype=np.float32), 44100, format="MP3")
            upload = self.client.post(
                "audio", files={"file": ("silence.mp3", payload.getvalue())}
            )
        self.assertEqual(upload.status_code, 201, upload.text)
        response = self.client.post(
            "predictions", json={"audio_id": upload.json()["data"]["audio_id"]}
        )

        self.assert_api_error(response, 501, "NOT_IMPLEMENTED")
        self.assertEqual(response.json()["error"]["message"], "C 的正式预测尚未接入。")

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
            422,
            "INVALID_AUDIO",
        )
        self.assert_api_error(
            self.client.get(f"audio/{audio_id}/charts"), 422, "INVALID_AUDIO"
        )
        for route in (
            "players",
            "players/20260001/history",
        ):
            with self.subTest(route=route):
                self.assert_api_error(self.client.get(route), 501, "NOT_IMPLEMENTED")

    def test_upload_indexes_cleaned_filename_for_each_uuid(self):
        request = Request({"type": "http", "app": self.app})
        filenames = {}
        for payload in (b"first recording", b"second recording"):
            uploaded = self.client.post(
                "audio", files={"file": ("incoming/sample.mp3", payload)}
            )
            self.assertEqual(uploaded.status_code, 201, uploaded.text)
            data = uploaded.json()["data"]
            audio_id = UUID(data["audio_id"])
            self.assertNotIn(audio_id, filenames)
            self.assertEqual(data["filename"], "sample.mp3")
            self.assertEqual(data["size_bytes"], len(payload))
            self.assertEqual(get_audio_filename(request, audio_id), data["filename"])
            self.assertEqual(
                (self.app.state.upload_dir / f"{audio_id}.mp3").read_bytes(), payload
            )
            filenames[audio_id] = data["filename"]

        self.assertEqual(self.app.state.audio_index, filenames)

    def test_upload_copy_failure_leaves_no_index_or_partial_file(self):
        def fail_copy(_source, destination):
            destination.write(b"partial")
            raise OSError("disk write failed")

        with (
            patch("backend.audio.copyfileobj", side_effect=fail_copy),
            self.assertRaisesRegex(OSError, "disk write failed"),
        ):
            self.client.post("audio", files={"file": ("sample.mp3", b"fixture")})

        self.assertEqual(self.app.state.audio_index, {})
        self.assertEqual(list(self.app.state.upload_dir.iterdir()), [])

    def test_audio_filename_index_expires_on_app_restart(self):
        app = create_app(self.project_dir)
        request = Request({"type": "http", "app": app})
        base_url = "http://localhost/api/v2/"
        with TestClient(app, base_url=base_url) as client:
            uploaded = client.post("audio", files={"file": ("sample.mp3", b"fixture")})
            self.assertEqual(uploaded.status_code, 201, uploaded.text)
            audio_id = UUID(uploaded.json()["data"]["audio_id"])
            self.assertEqual(get_audio_filename(request, audio_id), "sample.mp3")
            upload_dir = app.state.upload_dir

        self.assertFalse(upload_dir.exists())
        self.assertEqual(app.state.audio_index, {})
        with TestClient(app, base_url=base_url) as restarted:
            self.assertEqual(app.state.audio_index, {})
            with self.assertRaises(ApiError) as missing:
                get_audio_filename(request, audio_id)
            self.assertEqual(missing.exception.status_code, 404)
            self.assertEqual(missing.exception.code, "AUDIO_NOT_FOUND")
            response = restarted.get(f"audio/{audio_id}/charts")
            self.assert_api_error(response, 404, "AUDIO_NOT_FOUND")
            self.assertEqual(
                missing.exception.detail, response.json()["error"]["message"]
            )

    def test_valid_mp3_returns_basic_features(self):
        with BytesIO() as payload:
            sf.write(payload, np.zeros(4410, dtype=np.float32), 44100, format="MP3")
            upload = self.client.post(
                "audio", files={"file": ("silence.mp3", payload.getvalue())}
            )
        self.assertEqual(upload.status_code, 201, upload.text)
        audio_id = upload.json()["data"]["audio_id"]

        response = self.client.post(f"audio/{audio_id}/features")
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()["data"]
        self.assertEqual(data["feature_set"], "basic")
        self.assertEqual(tuple(data["features"]), BASIC_FEATURE_COLUMNS)
        self.assertTrue(np.isfinite(list(data["features"].values())).all())

    def test_valid_mp3_returns_bounded_chart_points(self):
        sample_rate = 44100
        tone_hz = 1000
        time_axis = np.arange(sample_rate) / sample_rate
        samples = 0.5 * np.sin(2 * np.pi * tone_hz * time_axis)
        with BytesIO() as payload:
            sf.write(payload, samples, sample_rate, format="MP3")
            upload = self.client.post(
                "audio", files={"file": ("tone.mp3", payload.getvalue())}
            )
            payload.seek(0)
            decoded, _ = sf.read(payload, dtype="float32")
        self.assertEqual(upload.status_code, 201, upload.text)
        audio_id = upload.json()["data"]["audio_id"]

        response = self.client.get(f"audio/{audio_id}/charts")
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()["data"]
        for name in ("waveform", "spectrum"):
            with self.subTest(chart=name):
                points = np.asarray(data[name])
                self.assertGreaterEqual(len(points), 2)
                self.assertLessEqual(len(points), 4096)
                self.assertEqual(points.shape, (len(points), 2))
                self.assertTrue(np.isfinite(points).all())
                self.assertTrue((np.diff(points[:, 0]) > 0).all())

        waveform = data["waveform"]
        np.testing.assert_allclose(waveform[0], [0, decoded[0]])
        np.testing.assert_allclose(
            waveform[-1], [(len(decoded) - 1) / sample_rate, decoded[-1]]
        )
        amplitudes = np.asarray(waveform)[:, 1]
        np.testing.assert_allclose(
            [amplitudes.min(), amplitudes.max()], [decoded.min(), decoded.max()]
        )
        peak_hz, peak_magnitude = max(data["spectrum"], key=lambda point: point[1])
        self.assertAlmostEqual(peak_hz, tone_hz, delta=1)
        np.testing.assert_allclose(peak_magnitude, np.abs(np.fft.rfft(decoded)).max())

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
        self.assertEqual(self.app.state.audio_index, {})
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
        self.assert_api_error(
            self.client.get(f"audio/{uuid4()}/charts"), 404, "AUDIO_NOT_FOUND"
        )

    def test_demo_player_login_switch_and_inventory_isolation(self):
        first = "players/20260001/inventory"
        second = "players/20260002/inventory"
        self.assert_api_error(self.client.get(first), 401, "UNAUTHENTICATED")
        self.assert_api_error(
            self.client.post(
                "auth/login", json={"player_id": "20260001", "password": "错误密码"}
            ),
            401,
            "INVALID_CREDENTIALS",
        )
        first_login = self.client.post(
            "auth/login", json={"player_id": "20260001", "password": "666666"}
        )
        self.assertEqual(first_login.status_code, 200, first_login.text)
        self.assertIn("HttpOnly", first_login.headers["set-cookie"])
        self.assertEqual(
            first_login.json()["data"]["inventory"], {"1": 50, "2": 30, "6": 5}
        )
        catalog = self.client.get("weapons").json()["data"]
        stocked_categories = {
            weapon["category"]
            for weapon in catalog
            if str(weapon["weapon_id"]) in first_login.json()["data"]["inventory"]
        }
        self.assertEqual(stocked_categories, {"轻机枪", "突击步枪", "栓动狙击步枪"})
        self.assertEqual(self.client.get("auth/me").json(), first_login.json())
        self.assert_api_error(self.client.get(second), 403, "FORBIDDEN")

        self.assertEqual(self.client.post("auth/logout").json(), {"data": None})
        self.assert_api_error(self.client.get("auth/me"), 401, "UNAUTHENTICATED")
        second_login = self.client.post(
            "auth/login", json={"player_id": "20260002", "password": "666666"}
        )
        self.assertEqual(second_login.json()["data"]["inventory"], {})
        self.assert_api_error(
            self.client.put(f"{first}/2", json={"ammo": 5}), 403, "FORBIDDEN"
        )
        for bad_ammo in (-1, True, 0.5, "12", 2**53):
            with self.subTest(bad_ammo=bad_ammo):
                self.assert_api_error(
                    self.client.put(f"{second}/2", json={"ammo": bad_ammo}),
                    422,
                    "VALIDATION_ERROR",
                )
        self.assert_api_error(
            self.client.put(f"{second}/99", json={"ammo": 8}), 404, "WEAPON_NOT_FOUND"
        )
        self.assertEqual(
            self.client.put(f"{second}/2", json={"ammo": 0}).json(), {"data": {"2": 0}}
        )
        self.assertEqual(self.client.get(second).json(), {"data": {"2": 0}})
        self.assertEqual(self.client.delete(f"{second}/2").json(), {"data": {}})
        self.assertEqual(self.client.delete(f"{second}/2").json(), {"data": {}})
        self.assertEqual(self.client.delete(f"{second}/99").json(), {"data": {}})

    def test_player_and_inventory_survive_restart(self):
        body = {"nickname": " 测试玩家 ", "password": "我的密码"}
        registration = self.client.post("players", json=body)
        self.assertEqual(registration.status_code, 201, registration.text)
        self.assertEqual(
            registration.json()["data"],
            {"player_id": "20260003", "nickname": "测试玩家", "inventory": {}},
        )
        login = {"player_id": "20260003", "password": body["password"]}
        self.assertEqual(self.client.post("auth/login", json=login).status_code, 200)
        inventory_path = "players/20260003/inventory"
        self.assertEqual(
            self.client.put(f"{inventory_path}/6", json={"ammo": 12}).json(),
            {"data": {"6": 12}},
        )
        state = json.loads(
            (self.project_dir / "data" / "state.json").read_text(encoding="utf-8")
        )
        self.assertNotIn("password", state["players"]["20260003"])
        self.assertNotEqual(
            state["player_credentials"]["20260003"]["digest"], body["password"]
        )
        self.assertNotEqual(
            state["player_credentials"]["20260001"],
            state["player_credentials"]["20260002"],
        )
        session_id = self.client.cookies.get("pubg_session")
        with TestClient(
            create_app(self.project_dir), base_url="http://localhost/api/v2/"
        ) as restarted:
            self.assert_api_error(
                restarted.get(
                    "auth/me", headers={"Cookie": f"pubg_session={session_id}"}
                ),
                401,
                "UNAUTHENTICATED",
            )
            self.assertEqual(restarted.post("auth/login", json=login).status_code, 200)
            self.assertEqual(restarted.get(inventory_path).json(), {"data": {"6": 12}})

    def test_weapon_catalog_returns_isolated_snapshots(self):
        manager = self.app.state.weapon_manager
        weapons = manager.list_weapons()
        self.assertEqual([weapon.weapon_id for weapon in weapons], list(range(1, 7)))
        weapons[1].weapon_name = "已修改列表中的快照"
        weapons.clear()

        weapon = manager.get_weapon(2)
        self.assertEqual(weapon.weapon_name, "M416")
        weapon.weapon_name = "已修改单条快照"
        self.assertEqual(manager.get_weapon_by_label("m4").weapon_name, "M416")
        self.assertEqual(len(manager.list_weapons()), 6)

    def test_inventory_mutations_return_their_own_commit(self):
        player_id = "20260002"
        self.assertEqual(
            self.client.post(
                "auth/login", json={"player_id": player_id, "password": "666666"}
            ).status_code,
            200,
        )
        manager = self.app.state.weapon_manager
        store = manager.set_inventory
        url = f"players/{player_id}/inventory/2"

        def check_response(method, send_request, expected):
            first_committed = Event()
            resume_first = Event()
            mutate = getattr(manager, method)

            def pause_after_commit(*args):
                inventory = mutate(*args)
                first_committed.set()
                self.assertTrue(resume_first.wait(timeout=10))
                return inventory

            with (
                patch.object(manager, method, side_effect=pause_after_commit),
                ThreadPoolExecutor(max_workers=1) as executor,
            ):
                response_future = executor.submit(send_request)
                try:
                    self.assertTrue(first_committed.wait(timeout=10))
                    inventory = store(player_id, 2, 11)
                    inventory.clear()
                finally:
                    resume_first.set()
                response = response_future.result(timeout=10)

            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json(), {"data": expected})
            self.assertEqual(manager.get_inventory(player_id), {2: 11})

        with self.subTest(method="PUT"):
            check_response(
                "set_inventory",
                lambda: self.client.put(url, json={"ammo": 7}),
                {"2": 7},
            )
        with self.subTest(method="DELETE"):
            check_response("remove_inventory", lambda: self.client.delete(url), {})

    def test_failed_save_keeps_previous_inventory(self):
        manager = self.app.state.weapon_manager
        state_before = manager.state_path.read_bytes()
        with (
            patch.object(manager, "_write_state", side_effect=OSError("无法写盘")),
            self.assertRaises(OSError),
        ):
            manager.set_inventory("20260002", 2, 9)
        self.assertEqual(manager.get_inventory("20260002"), {})
        self.assertEqual(manager.state_path.read_bytes(), state_before)

    def test_history_preserves_records_and_isolates_players(self):
        manager = self.app.state.weapon_manager
        first = manager.add_history("20260001", "same.mp3", "m4")
        second = manager.add_history("20260001", "same.mp3", "m4")
        other_player = manager.add_history("20260002", "silence.mp3", "nogun")
        unknown_weapon = manager.add_history("20260001", "outside.mp3", "dbs")

        self.assertEqual(
            [
                first["history_id"],
                second["history_id"],
                other_player["history_id"],
                unknown_weapon["history_id"],
            ],
            [1, 2, 3, 4],
        )
        self.assertEqual(
            set(first),
            {
                "history_id",
                "player_id",
                "audio_file",
                "dataset_label",
                "weapon_id",
                "recognized_at",
            },
        )
        self.assertEqual(first["audio_file"], "same.mp3")
        self.assertEqual(first["dataset_label"], "m4")
        self.assertEqual(first["weapon_id"], 2)
        datetime.strptime(first["recognized_at"], "%Y-%m-%d %H:%M:%S")
        self.assertIsNone(other_player["weapon_id"])
        self.assertIsNone(unknown_weapon["weapon_id"])

        first_player_history = manager.get_history("20260001")
        self.assertEqual(
            [record["history_id"] for record in first_player_history], [4, 2, 1]
        )
        self.assertEqual(
            [record["history_id"] for record in manager.get_history("20260002")],
            [3],
        )
        first_player_history[0]["dataset_label"] = "changed"
        first_player_history.clear()
        self.assertEqual(manager.get_history("20260001")[0]["dataset_label"], "dbs")

    def test_history_ids_are_unique_when_added_concurrently(self):
        manager = self.app.state.weapon_manager
        with ThreadPoolExecutor(max_workers=8) as executor:
            records = list(
                executor.map(
                    lambda index: manager.add_history(
                        "20260001", f"record-{index}.mp3", "m4"
                    ),
                    range(24),
                )
            )

        self.assertEqual(
            sorted(record["history_id"] for record in records), list(range(1, 25))
        )
        self.assertEqual(
            len({record["history_id"] for record in manager.get_history("20260001")}),
            24,
        )

    def test_history_ids_resume_after_restart_and_reconcile_old_counter(self):
        manager = self.app.state.weapon_manager
        first = manager.add_history("20260001", "first.mp3", "m4")
        state = json.loads(manager.state_path.read_text(encoding="utf-8"))
        state["next_history_id"] = 1
        manager.state_path.write_text(
            json.dumps(state, ensure_ascii=False), encoding="utf-8"
        )

        restarted = WeaponManager(self.project_dir)
        restarted.load_data()
        second = restarted.add_history("20260002", "second.mp3", "nogun")
        restarted_again = WeaponManager(self.project_dir)
        restarted_again.load_data()
        third = restarted_again.add_history("20260001", "third.mp3", "m4")

        self.assertEqual(
            [first["history_id"], second["history_id"], third["history_id"]],
            [1, 2, 3],
        )

    def test_failed_history_save_keeps_history_counter_and_inventory(self):
        manager = self.app.state.weapon_manager
        manager.set_inventory("20260002", 2, 9)
        state_before = manager.state_path.read_bytes()
        history_before = manager.get_history("20260002")
        inventory_before = manager.get_inventory("20260002")
        next_history_id_before = manager._state["next_history_id"]

        with (
            patch.object(manager, "_write_state", side_effect=OSError("无法写盘")),
            self.assertRaises(OSError),
        ):
            manager.add_history("20260002", "failed.mp3", "m4")

        self.assertEqual(manager.get_history("20260002"), history_before)
        self.assertEqual(manager._state["next_history_id"], next_history_id_before)
        self.assertEqual(manager.get_inventory("20260002"), inventory_before)
        self.assertEqual(manager.state_path.read_bytes(), state_before)
        self.assertEqual(
            manager.add_history("20260002", "retry.mp3", "m4")["history_id"],
            next_history_id_before,
        )

    def test_history_add_handles_old_state_without_history_fields(self):
        manager = self.app.state.weapon_manager
        old_state = {
            "next_player_seq": 2,
            "weapons": {"2": {"weapon_id": 2, "weapon_name": "旧目录数据"}},
            "players": {
                "20260001": {
                    "player_id": "20260001",
                    "nickname": "已有玩家",
                    "inventory": {"2": 8},
                }
            },
            "player_credentials": {
                "20260001": {"salt": "保留盐值", "digest": "保留摘要"}
            },
            "custom_data": {"preserve": True},
        }
        manager.state_path.write_text(
            json.dumps(old_state, ensure_ascii=False), encoding="utf-8"
        )
        manager.load_data()

        record = manager.add_history("20260001", "legacy.mp3", "m4")
        state = json.loads(manager.state_path.read_text(encoding="utf-8"))

        self.assertEqual(record["history_id"], 1)
        self.assertEqual(state["history"], [record])
        self.assertEqual(state["next_history_id"], 2)
        self.assertEqual(state["weapons"], old_state["weapons"])
        self.assertEqual(state["players"], old_state["players"])
        self.assertEqual(state["player_credentials"], old_state["player_credentials"])
        self.assertEqual(state["custom_data"], old_state["custom_data"])
        self.assertEqual(manager.get_inventory("20260001"), {2: 8})

    def test_old_state_keeps_existing_players_and_other_data(self):
        manager = WeaponManager(self.project_dir)
        old_state = {
            "next_player_seq": 2,
            "next_history_id": 5,
            "weapons": {"2": {"weapon_id": 2, "weapon_name": "M416"}},
            "players": {"20260009": {"nickname": "已有玩家", "inventory": {"2": 0}}},
            "history": [{"history_id": 4, "player_id": "20260009"}],
        }
        manager.state_path.write_text(
            json.dumps(old_state, ensure_ascii=False), encoding="utf-8"
        )
        manager.initialize_data()
        self.assertIsNone(manager.get_player("20260001"))
        self.assertEqual(manager.get_inventory("20260009"), {2: 0})
        self.assertEqual(
            manager.register_player("下一位", "test").player_id, "20260010"
        )
        state = json.loads(manager.state_path.read_text(encoding="utf-8"))
        self.assertEqual(state["weapons"], old_state["weapons"])
        self.assertEqual(state["history"], old_state["history"])
        self.assertEqual(state["next_history_id"], 5)


if __name__ == "__main__":
    unittest.main()
