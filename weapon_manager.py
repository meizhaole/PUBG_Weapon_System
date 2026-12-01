"""A 负责武器目录、玩家库存和识别历史。"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypedDict

from openpyxl import load_workbook

PROJECT_DIR = Path(__file__).resolve().parent


@dataclass
class Weapon:
    weapon_id: int
    weapon_name: str
    damage: int | None
    category: str | None = None
    fire_rate: float | None = None


@dataclass
class Player:
    player_id: str
    nickname: str
    inventory: dict[int, int] = field(default_factory=dict)


class HistoryRecord(TypedDict):
    history_id: int
    player_id: str
    audio_file: str
    dataset_label: str
    weapon_id: int | None
    recognized_at: str


class WeaponManager:
    """加载课程武器表并提供 A 内部的库存和历史入口。"""

    def __init__(self, project_dir: Path = PROJECT_DIR):
        self.label_map: dict[str, int] = json.loads(
            (project_dir / "config" / "label_map.json").read_text(encoding="utf-8")
        )
        self.weapons: dict[int, Weapon] = {}
        self.state_path = project_dir / "data" / "state.json"
        catalog = project_dir / "data" / "Arms.xlsx"
        if catalog.is_file():
            self._load_catalog(catalog)

    def _load_catalog(self, path: Path) -> None:
        workbook = load_workbook(path, read_only=True, data_only=True)
        try:
            for weapon_id, name, damage, *_ in workbook.active.iter_rows(
                min_row=2, values_only=True
            ):
                if (
                    isinstance(weapon_id, int)
                    and isinstance(name, str)
                    and name.strip()
                ):
                    self.weapons[weapon_id] = Weapon(weapon_id, name, damage)
        finally:
            workbook.close()

    def get_weapon(self, weapon_id: int) -> Weapon | None:
        return self.weapons.get(weapon_id)

    def get_weapon_by_label(self, label: str) -> Weapon | None:
        weapon_id = self.label_map.get(label)
        return self.get_weapon(weapon_id) if weapon_id is not None else None

    def load_data(self) -> None:
        raise NotImplementedError("A 的状态读取尚未接入。")

    def save_data(self) -> None:
        raise NotImplementedError("A 的状态保存尚未接入。")

    def add_player(self, nickname: str) -> Player:
        """由系统分配 2026 开头的玩家 ID。"""
        raise NotImplementedError("A 的玩家创建尚未接入。")

    def get_player(self, player_id: str) -> Player | None:
        raise NotImplementedError("A 的玩家查询尚未接入。")

    def set_inventory(self, player_id: str, weapon_id: int, ammo: int) -> None:
        raise NotImplementedError("A 的库存管理尚未接入。")

    def add_history(
        self, player_id: str, audio_file: str, dataset_label: str
    ) -> HistoryRecord:
        """由系统分配记录 ID、记录时间并查询可选的武器 ID。"""
        raise NotImplementedError("A 的历史写入尚未接入。")

    def get_history(self, player_id: str) -> list[HistoryRecord]:
        raise NotImplementedError("A 的历史查询尚未接入。")
