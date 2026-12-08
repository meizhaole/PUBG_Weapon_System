"""验证游戏武器目录、库存关联和旧状态恢复。"""

import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch

from openpyxl import Workbook

from backend.weapon_manager import Weapon, WeaponManager


class CatalogChecks(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        (self.root / "config").mkdir()
        (self.root / "data").mkdir()
        self.label_path = self.root / "config" / "label_map.json"
        self.state_path = self.root / "data" / "state.json"
        self.catalog_path = self.root / "data" / "Arms.xlsx"
        self.label_path.write_text(json.dumps({"m4": 2, "extra": 9}), encoding="utf-8")
        with closing(Workbook()) as workbook:
            sheet = workbook.active
            sheet.append(("Number", "Name", "Damage"))
            titles = ("M249", "M416", "M16A4", "AUG", "AKM", "98K")
            for number, title in reversed(list(enumerate(titles, 1))):
                sheet.append((number, title, 40))
            workbook.save(self.catalog_path)

    def start_manager(self):
        manager = WeaponManager(self.root)
        manager.initialize_data()
        return manager

    def write_state(self, data):
        self.state_path.write_text(json.dumps(data), encoding="utf-8")

    def test_crud_restores_changes_and_returns_snapshots(self):
        manager = self.start_manager()
        self.assertEqual(
            [weapon.weapon_id for weapon in manager.list_weapons()],
            list(range(1, 7)),
        )
        source = Weapon(7, "目录示例", 32, "测试类别", 5.0)
        added = manager.add_weapon(source)
        source.weapon_name = "更改输入对象"
        added.damage = 99
        self.assertEqual(
            manager.get_weapon(7), Weapon(7, "目录示例", 32, "测试类别", 5.0)
        )

        changed = manager.update_weapon(7, weapon_name="修改名称", damage=None)
        self.assertEqual(changed, Weapon(7, "修改名称", None, "测试类别", 5.0))
        changed.category = "更改返回对象"
        manager.update_weapon(7, fire_rate=None, category=None)
        manager.delete_weapon(3)
        restarted = self.start_manager()
        self.assertEqual(restarted.get_weapon(7), Weapon(7, "修改名称", None))
        self.assertIsNone(restarted.get_weapon(3))
        self.assertEqual(restarted.get_weapon(2).weapon_name, "M416")

    def test_rejects_reserved_duplicate_referenced_and_invalid_ids(self):
        self.write_state(
            {
                "weapons": {"7": {"weapon_id": 7, "weapon_name": "Existing"}},
                "history": [
                    {"history_id": 1, "player_id": "20260001", "weapon_id": 10}
                ],
                "players": {"20260001": {"nickname": "旧玩家", "inventory": {"11": 0}}},
            }
        )
        manager = self.start_manager()
        disk_before = self.state_path.read_bytes()
        for number in (1, 6, 7, 9, 10, 11, 0, -1, True, 8.0):
            with self.subTest(number=number), self.assertRaises(ValueError):
                manager.add_weapon(Weapon(number, "新编号", None))
        for weapon in (
            Weapon(8, "   ", 10),
            Weapon(8, "负伤害", -1),
            Weapon(8, "非整数伤害", 1.5),
            Weapon(8, "非有限射速", None, fire_rate=float("nan")),
        ):
            with self.subTest(weapon=weapon), self.assertRaises(ValueError):
                manager.add_weapon(weapon)
        with self.assertRaises((TypeError, ValueError)):
            manager.update_weapon(7, weapon_id=8)
        with self.assertRaises(KeyError):
            manager.update_weapon(8, weapon_name="缺少目标")
        with self.assertRaises(KeyError):
            manager.delete_weapon(8)
        self.assertEqual(manager.get_weapon(7).weapon_name, "Existing")
        self.assertEqual(self.state_path.read_bytes(), disk_before)

    def test_catalog_sorting_preserves_ties_and_nulls(self):
        self.write_state(
            {
                "weapons": {
                    "12": {
                        "weapon_id": 12,
                        "weapon_name": "Alpha",
                        "damage": 20,
                        "fire_rate": 7.5,
                    },
                    "8": {
                        "weapon_id": 8,
                        "weapon_name": "alpha",
                        "damage": 20,
                        "fire_rate": 7.5,
                    },
                    "7": {
                        "weapon_id": 7,
                        "weapon_name": "Banana",
                        "damage": 0,
                        "fire_rate": 0,
                    },
                    "10": {"weapon_id": 10, "weapon_name": "Cherry"},
                    "9": {"weapon_id": 9, "weapon_name": "Zebra", "damage": None},
                }
            }
        )
        manager = self.start_manager()
        for field, ascending, descending in (
            ("weapon_id", [7, 8, 9, 10, 12], [12, 10, 9, 8, 7]),
            ("weapon_name", [8, 12, 7, 10, 9], [9, 10, 7, 8, 12]),
            ("damage", [7, 8, 12, 9, 10], [8, 12, 7, 9, 10]),
            ("fire_rate", [7, 8, 12, 9, 10], [8, 12, 7, 9, 10]),
        ):
            for reverse, expected in ((False, ascending), (True, descending)):
                with self.subTest(field=field, descending=reverse):
                    weapons = manager.list_weapons(sort_by=field, descending=reverse)
                    self.assertEqual([weapon.weapon_id for weapon in weapons], expected)
        with self.assertRaises(ValueError):
            manager.list_weapons(sort_by="unknown")

    def test_excel_invalid_damage_sorts_as_null_and_survives_catalog_write(self):
        with closing(Workbook()) as workbook:
            sheet = workbook.active
            sheet.append(("Number", "Name", "Damage"))
            sheet.append((1, "M249", "未录入"))
            sheet.append((2, "M416", 40))
            sheet.append((3, "M16A4", -1))
            sheet.append((4, "AUG", True))
            workbook.save(self.catalog_path)

        manager = self.start_manager()
        for descending in (False, True):
            with self.subTest(descending=descending):
                ordered = manager.list_weapons("damage", descending=descending)
                self.assertEqual(
                    [(weapon.weapon_id, weapon.damage) for weapon in ordered],
                    [(2, 40), (1, None), (3, None), (4, None)],
                )
        manager.add_weapon(Weapon(7, "新增目录项", 0))
        restarted = self.start_manager()
        self.assertEqual(restarted.list_weapons(), manager.list_weapons())

    def test_inventory_blocks_delete_and_history_keeps_original_reference(self):
        manager = self.start_manager()
        initial = manager.add_history("20260001", "first.mp3", "m4")
        self.assertEqual(initial["weapon_id"], 2)
        with self.assertRaises(ValueError):
            manager.delete_weapon(2)

        manager.set_inventory("20260001", 2, 0)
        with self.assertRaises(ValueError):
            manager.delete_weapon(2)
        manager.remove_inventory("20260001", 2)
        state_before = json.loads(self.state_path.read_text(encoding="utf-8"))
        state_before["custom_data"] = {"preserve": True}
        self.write_state(state_before)
        manager.load_data()
        manager.delete_weapon(2)
        state_after = json.loads(self.state_path.read_text(encoding="utf-8"))
        for key in (
            "players",
            "player_credentials",
            "history",
            "next_history_id",
            "custom_data",
        ):
            self.assertEqual(state_after[key], state_before[key])

        restarted = self.start_manager()
        self.assertIsNone(restarted.get_weapon_by_label("m4"))
        self.assertEqual(restarted.label_map["m4"], 2)
        self.assertEqual(restarted.get_history("20260001"), [initial])
        new_record = restarted.add_history("20260001", "next.mp3", "m4")
        self.assertEqual(new_record["dataset_label"], "m4")
        self.assertIsNone(new_record["weapon_id"])
        with self.assertRaises(KeyError):
            restarted.set_inventory("20260001", 2, 5)

    def test_empty_and_invalid_legacy_catalog_use_excel(self):
        for extra in (
            {},
            {"weapons": {}},
            {"weapons": []},
            {"weapons": {"2": {"weapon_id": 3, "weapon_name": "冲突编号"}}},
            {"weapons": {"02": {"weapon_id": 2, "weapon_name": "非标准编号"}}},
            {"weapons": {"2": {"weapon_name": "非法记录", "damage": True}}},
        ):
            with self.subTest(extra=extra):
                self.write_state(
                    {"players": {"20260009": {"nickname": "旧玩家"}}, **extra}
                )
                manager = self.start_manager()
                self.assertEqual(manager.get_weapon(2).weapon_name, "M416")
                self.assertEqual(manager.get_player("20260009").nickname, "旧玩家")

    def test_nonempty_legacy_catalog_without_optional_fields_takes_precedence(self):
        self.write_state(
            {
                "weapons": {
                    "2": {"weapon_id": 2, "weapon_name": "旧名称"},
                    "7": {"weapon_name": "只有外层编号"},
                }
            }
        )
        self.catalog_path.write_bytes(b"invalid workbook")
        self.assertEqual(
            self.start_manager().list_weapons(),
            [Weapon(2, "旧名称", None), Weapon(7, "只有外层编号", None)],
        )

    def test_first_write_without_excel_preserves_initialized_demo_players(self):
        self.catalog_path.unlink()
        manager = self.start_manager()
        self.assertEqual(manager.get_inventory("20260001"), {})
        self.assertFalse(self.state_path.exists())
        manager.add_weapon(Weapon(7, "手动录入", None))

        restarted = self.start_manager()
        self.assertEqual(restarted.get_weapon(7), Weapon(7, "手动录入", None))
        self.assertIsNotNone(restarted.authenticate_player("20260001", "666666"))
        self.assertIsNotNone(restarted.get_player("20260002"))
        self.assertEqual(restarted.add_player("第三位").player_id, "20260003")

    def test_saved_empty_catalog_survives_restart_with_excel_present(self):
        self.write_state(
            {"weapons": {"7": {"weapon_id": 7, "weapon_name": "最后一项"}}}
        )
        manager = self.start_manager()
        manager.delete_weapon(7)
        self.assertEqual(manager.list_weapons(), [])
        saved = json.loads(self.state_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["weapons"], {})
        self.assertIs(saved["weapons_initialized"], True)
        self.assertEqual(self.start_manager().list_weapons(), [])

    def test_failed_catalog_writes_keep_memory_and_disk_consistent(self):
        manager = self.start_manager()
        weapons_before = manager.list_weapons()
        disk_before = self.state_path.read_bytes()

        def fail_write(_state):
            self.assertEqual(manager.list_weapons(), weapons_before)
            raise OSError("模拟写盘失败")

        with patch.object(manager, "_write_state", side_effect=fail_write):
            for method, args, changes in (
                (manager.add_weapon, (Weapon(7, "新增", None),), {}),
                (manager.update_weapon, (2,), {"damage": 100}),
                (manager.delete_weapon, (3,), {}),
            ):
                with self.subTest(method=method.__name__), self.assertRaises(OSError):
                    method(*args, **changes)
                self.assertEqual(manager.list_weapons(), weapons_before)
                self.assertEqual(self.state_path.read_bytes(), disk_before)

        self.assertEqual(self.start_manager().list_weapons(), weapons_before)
        manager.add_weapon(Weapon(7, "重试", None))
        self.assertEqual(self.start_manager().get_weapon(7).weapon_name, "重试")

    def test_concurrent_delete_and_inventory_add_keep_reference_consistent(self):
        manager = self.start_manager()
        manager.add_weapon(Weapon(7, "并发目录项", None))
        barrier = Barrier(2, timeout=5)

        def add_inventory():
            barrier.wait()
            try:
                manager.set_inventory("20260002", 7, 0)
            except KeyError:
                return False
            return True

        def delete_weapon():
            barrier.wait()
            try:
                manager.delete_weapon(7)
            except ValueError:
                return False
            return True

        with ThreadPoolExecutor(max_workers=2) as executor:
            add_result = executor.submit(add_inventory)
            delete_result = executor.submit(delete_weapon)
            added = add_result.result(timeout=10)
            deleted = delete_result.result(timeout=10)
        self.assertNotEqual(added, deleted)
        restarted = self.start_manager()
        self.assertEqual(7 in restarted.get_inventory("20260002"), added)
        self.assertEqual(restarted.get_weapon(7) is None, deleted)


if __name__ == "__main__":
    unittest.main()
