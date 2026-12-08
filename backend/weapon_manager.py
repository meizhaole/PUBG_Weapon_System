"""A 负责武器目录、玩家库存和识别历史。"""

import json
import os
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime
from hashlib import pbkdf2_hmac
from hmac import compare_digest
from math import isfinite
from pathlib import Path
from secrets import token_hex
from tempfile import NamedTemporaryFile
from threading import RLock
from typing import Literal, TypedDict, Unpack

from openpyxl import load_workbook

PROJECT_DIR = Path(__file__).resolve().parents[1]
PLAYER_ID_PATTERN = r"^2026[0-9]{4}$"
WeaponSortField = Literal["weapon_id", "weapon_name", "damage", "fire_rate"]
COURSE_CATEGORIES = {
    (1, "M249"): "轻机枪",
    (2, "M416"): "突击步枪",
    (3, "M16A4"): "突击步枪",
    (4, "AUG"): "突击步枪",
    (5, "AKM"): "突击步枪",
    (6, "98K"): "栓动狙击步枪",
}
COURSE_WEAPON_IDS = frozenset(weapon_id for weapon_id, _ in COURSE_CATEGORIES)
DEMO_STOCK = {1: 50, 2: 30, 6: 5}
DEMO_PASSWORD = "666666"


@dataclass
class Weapon:
    weapon_id: int
    weapon_name: str
    damage: int | None
    category: str | None = None
    fire_rate: float | None = None


class _WeaponChanges(TypedDict, total=False):
    weapon_name: str
    damage: int | None
    category: str | None
    fire_rate: float | None


def _validate_weapon(weapon: Weapon) -> None:
    if type(weapon.weapon_id) is not int or weapon.weapon_id < 1:
        raise ValueError("武器编号必须是正整数。")
    if not isinstance(weapon.weapon_name, str) or not weapon.weapon_name.strip():
        raise ValueError("武器名称不能为空。")
    if weapon.damage is not None and (
        type(weapon.damage) is not int or weapon.damage < 0
    ):
        raise ValueError("伤害必须是非负整数或空值。")
    if weapon.category is not None and not isinstance(weapon.category, str):
        raise ValueError("武器分类必须是字符串或空值。")
    fire_rate = weapon.fire_rate
    if fire_rate is not None and (
        type(fire_rate) not in (int, float)
        or fire_rate < 0
        or (isinstance(fire_rate, float) and not isfinite(fire_rate))
    ):
        raise ValueError("射速必须是非负有限数值或空值。")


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


class PlayerCredential(TypedDict):
    salt: str
    digest: str


def _password_digest(password: str, salt: str) -> str:
    return pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), 600_000
    ).hex()


def _make_credential(password: str) -> PlayerCredential:
    salt = token_hex(16)
    return {"salt": salt, "digest": _password_digest(password, salt)}


class WeaponManager:
    """提供 A 内部的武器目录、库存和历史入口。"""

    def __init__(self, project_dir: Path = PROJECT_DIR):
        self.label_map: dict[str, int] = json.loads(
            (project_dir / "config" / "label_map.json").read_text(encoding="utf-8")
        )
        self._weapons: dict[int, Weapon] = {}
        self.state_path = project_dir / "data" / "state.json"
        self._catalog_path = project_dir / "data" / "Arms.xlsx"
        self._lock = RLock()
        self._state: dict = {}
        self._players: dict[str, Player] = {}
        self._credentials: dict[str, PlayerCredential] = {}
        self._next_player_seq = 1
        if self.state_path.exists():
            self.load_data()
        else:
            self._weapons = self._load_catalog()

    def _load_catalog(self) -> dict[int, Weapon]:
        weapons: dict[int, Weapon] = {}
        if not self._catalog_path.is_file():
            return weapons
        workbook = load_workbook(self._catalog_path, read_only=True, data_only=True)
        try:
            for weapon_id, name, damage in workbook.active.iter_rows(
                min_row=2, max_col=3, values_only=True
            ):
                if (
                    type(weapon_id) is int
                    and weapon_id > 0
                    and isinstance(name, str)
                    and name.strip()
                ):
                    category = COURSE_CATEGORIES.get((weapon_id, name))
                    damage = damage if type(damage) is int and damage >= 0 else None
                    weapons[weapon_id] = Weapon(weapon_id, name, damage, category)
        finally:
            workbook.close()
        return weapons

    def list_weapons(
        self,
        sort_by: WeaponSortField = "weapon_id",
        descending: bool = False,
    ) -> list[Weapon]:
        """返回排序后的目录快照，并列按编号升序，数值空项最后。"""
        with self._lock:
            weapons = [replace(self._weapons[key]) for key in sorted(self._weapons)]
        if sort_by == "weapon_id":
            return weapons[::-1] if descending else weapons
        if sort_by == "weapon_name":
            return sorted(
                weapons,
                key=lambda weapon: weapon.weapon_name.casefold(),
                reverse=descending,
            )
        if sort_by in ("damage", "fire_rate"):
            direction = -1 if descending else 1

            def numeric_key(weapon: Weapon) -> tuple[bool, int | float]:
                value = weapon.damage if sort_by == "damage" else weapon.fire_rate
                return value is None, (value or 0) * direction

            return sorted(weapons, key=numeric_key)
        raise ValueError(f"不支持的武器排序字段：{sort_by}")

    def get_weapon(self, weapon_id: int) -> Weapon | None:
        with self._lock:
            weapon = self._weapons.get(weapon_id)
            return replace(weapon) if weapon is not None else None

    def get_weapon_by_label(self, label: str) -> Weapon | None:
        """目录项删除后，保留映射并返回 None。"""
        weapon_id = self.label_map.get(label)
        return self.get_weapon(weapon_id) if weapon_id is not None else None

    def add_weapon(self, weapon: Weapon) -> Weapon:
        weapon = replace(weapon)
        _validate_weapon(weapon)
        weapon_id = weapon.weapon_id
        with self._lock:
            if (
                weapon_id in COURSE_WEAPON_IDS
                or weapon_id in self._weapons
                or weapon_id in self.label_map.values()
                or any(
                    weapon_id in player.inventory for player in self._players.values()
                )
                or any(
                    record.get("weapon_id") == weapon_id
                    for record in self._state.get("history", [])
                )
            ):
                raise ValueError(f"武器编号 {weapon_id} 已使用或保留。")
            self._commit_weapons({**self._weapons, weapon_id: weapon})
            return replace(weapon)

    def update_weapon(
        self, weapon_id: int, **changes: Unpack[_WeaponChanges]
    ) -> Weapon:
        if type(weapon_id) is not int:
            raise KeyError(weapon_id)
        with self._lock:
            weapon = replace(self._weapons[weapon_id], **changes)
            _validate_weapon(weapon)
            self._commit_weapons({**self._weapons, weapon_id: weapon})
            return replace(weapon)

    def delete_weapon(self, weapon_id: int) -> None:
        if type(weapon_id) is not int:
            raise KeyError(weapon_id)
        with self._lock:
            weapons = self._weapons.copy()
            del weapons[weapon_id]
            if any(weapon_id in player.inventory for player in self._players.values()):
                raise ValueError("仍有玩家持有该武器。")
            self._commit_weapons(weapons)

    @staticmethod
    def _restore_weapons(state: dict) -> dict[int, Weapon] | None:
        records = state.get("weapons")
        if not isinstance(records, dict):
            return None
        if not records and state.get("weapons_initialized") is not True:
            # 旧版本在缺少 Excel 时也可能写出空目录。
            return None

        weapons = {}
        for key, record in records.items():
            if not isinstance(record, dict):
                return None
            try:
                weapon_id = int(key)
                stored_id = record.get("weapon_id", weapon_id)
                if (
                    str(weapon_id) != key
                    or type(stored_id) is not int
                    or stored_id != weapon_id
                ):
                    return None
                weapon = Weapon(
                    weapon_id,
                    record.get("weapon_name"),
                    record.get("damage"),
                    record.get("category"),
                    record.get("fire_rate"),
                )
                _validate_weapon(weapon)
            except ValueError:
                return None
            weapons[weapon_id] = weapon
        return weapons

    def load_data(self) -> None:
        with self._lock:
            if not self.state_path.exists():
                return
            state = json.loads(self.state_path.read_text(encoding="utf-8"))
            players = {
                player_id: Player(
                    player_id,
                    player["nickname"],
                    {
                        int(key): value
                        for key, value in player.get("inventory", {}).items()
                    },
                )
                for player_id, player in state.get("players", {}).items()
            }
            latest_seq = max((int(player_id[4:]) for player_id in players), default=0)
            weapons = self._restore_weapons(state)
            self._weapons = self._load_catalog() if weapons is None else weapons
            self._state = state
            self._players = players
            self._credentials = state.get("player_credentials", {})
            self._next_player_seq = max(state.get("next_player_seq", 1), latest_seq + 1)

    def save_data(self) -> None:
        with self._lock:
            self._commit_players(
                self._players, self._credentials, self._next_player_seq
            )

    def initialize_data(self) -> None:
        """读取已有记录，或在首次启动时准备演示玩家。"""
        with self._lock:
            if self.state_path.exists():
                self.load_data()
                return

            stocked = {
                weapon_id: ammo
                for weapon_id, ammo in DEMO_STOCK.items()
                if (weapon := self._weapons.get(weapon_id)) and weapon.category
            }
            players = {
                "20260001": Player("20260001", "配备库存玩家", stocked),
                "20260002": Player("20260002", "空库存玩家"),
            }
            credentials = {
                player_id: _make_credential(DEMO_PASSWORD) for player_id in players
            }
            if len(stocked) == len(DEMO_STOCK):
                self._commit_players(players, credentials, 3)
            else:
                # 缺少课程表时，留待素材就位后完成首次演示初始化。
                self._players = players
                self._credentials = credentials
                self._next_player_seq = 3

    @staticmethod
    def _player_state(
        players: dict[str, Player],
        credentials: dict[str, PlayerCredential],
        next_player_seq: int,
    ) -> dict:
        return {
            "next_player_seq": next_player_seq,
            "players": {
                player_id: asdict(player) for player_id, player in players.items()
            },
            "player_credentials": credentials,
        }

    def _commit_players(
        self,
        players: dict[str, Player],
        credentials: dict[str, PlayerCredential],
        next_player_seq: int,
    ) -> None:
        state = {
            **self._state,
            **self._player_state(players, credentials, next_player_seq),
        }
        state.setdefault("next_history_id", 1)
        state.setdefault("history", [])
        if "weapons" not in state and self._weapons:
            state["weapons"] = {
                weapon_id: asdict(weapon) for weapon_id, weapon in self._weapons.items()
            }
        self._write_state(state)
        self._state = state
        self._players = players
        self._credentials = credentials
        self._next_player_seq = next_player_seq

    def _commit_weapons(self, weapons: dict[int, Weapon]) -> None:
        state = {
            **self._state,
            "weapons": {
                weapon_id: asdict(weapon) for weapon_id, weapon in weapons.items()
            },
            "weapons_initialized": True,
        }
        if self._players and "players" not in state:
            state.update(
                self._player_state(
                    self._players, self._credentials, self._next_player_seq
                )
            )
        self._write_state(state)
        self._state = state
        self._weapons = weapons

    def _write_state(self, state: dict) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = None
        try:
            with NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.state_path.parent, delete=False
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                json.dump(state, temporary_file, ensure_ascii=False, indent=2)
                temporary_file.flush()
                os.fsync(temporary_file.fileno())
            temporary_path.replace(self.state_path)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    def add_player(self, nickname: str) -> Player:
        """由系统分配 2026 开头的玩家 ID。"""
        return self._create_player(nickname, None)

    def register_player(self, nickname: str, password: str) -> Player:
        return self._create_player(nickname, _make_credential(password))

    def _create_player(
        self, nickname: str, credential: PlayerCredential | None
    ) -> Player:
        nickname = nickname.strip()
        if not nickname:
            raise ValueError("玩家昵称不能为空。")
        with self._lock:
            if self._next_player_seq > 9999:
                raise OverflowError("玩家编号已用完。")
            player_id = f"2026{self._next_player_seq:04d}"
            player = Player(player_id, nickname)
            players = {**self._players, player_id: player}
            credentials = self._credentials.copy()
            if credential is not None:
                credentials[player_id] = credential
            self._commit_players(players, credentials, self._next_player_seq + 1)
            return replace(player, inventory={})

    def authenticate_player(self, player_id: str, password: str) -> Player | None:
        with self._lock:
            credential = self._credentials.get(player_id)
        if credential is None:
            return None
        digest = _password_digest(password, credential["salt"])
        if not compare_digest(digest, credential["digest"]):
            return None
        return self.get_player(player_id)

    def get_player(self, player_id: str) -> Player | None:
        with self._lock:
            player = self._players.get(player_id)
            if player is None:
                return None
            return replace(player, inventory=player.inventory.copy())

    def get_inventory(self, player_id: str) -> dict[int, int]:
        with self._lock:
            return self._players[player_id].inventory.copy()

    def set_inventory(
        self, player_id: str, weapon_id: int, ammo: int
    ) -> dict[int, int]:
        if type(ammo) is not int or ammo < 0:
            raise ValueError("弹药数必须是非负整数。")
        with self._lock:
            if weapon_id not in self._weapons:
                raise KeyError(weapon_id)
            player = self._players[player_id]
            inventory = {**player.inventory, weapon_id: ammo}
            self._save_inventory(player, inventory)
            return inventory.copy()

    def remove_inventory(self, player_id: str, weapon_id: int) -> dict[int, int]:
        with self._lock:
            player = self._players[player_id]
            inventory = player.inventory.copy()
            if weapon_id in inventory:
                del inventory[weapon_id]
                self._save_inventory(player, inventory)
            return inventory.copy()

    def _save_inventory(self, player: Player, inventory: dict[int, int]) -> None:
        players = {
            **self._players,
            player.player_id: replace(player, inventory=inventory),
        }
        self._commit_players(players, self._credentials, self._next_player_seq)

    def add_history(
        self, player_id: str, audio_file: str, dataset_label: str
    ) -> HistoryRecord:
        """由系统分配记录 ID、记录时间并查询可选的武器 ID。"""
        with self._lock:
            history = self._state.get("history", [])
            next_history_id = self._state.get("next_history_id", 1)
            latest_history_id = max(
                (record.get("history_id", 0) for record in history), default=0
            )
            history_id = max(next_history_id, latest_history_id + 1)
            weapon = (
                self.get_weapon_by_label(dataset_label)
                if dataset_label != "nogun"
                else None
            )
            record: HistoryRecord = {
                "history_id": history_id,
                "player_id": player_id,
                "audio_file": audio_file,
                "dataset_label": dataset_label,
                "weapon_id": weapon.weapon_id if weapon is not None else None,
                "recognized_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
            state = {
                **self._state,
                "history": [*history, record],
                "next_history_id": history_id + 1,
            }
            self._write_state(state)
            self._state = state
            return record.copy()

    def get_history(self, player_id: str) -> list[HistoryRecord]:
        with self._lock:
            history = self._state.get("history", [])
            records = (record for record in history if record["player_id"] == player_id)
            return [
                record.copy()
                for record in sorted(
                    records, key=lambda record: record["history_id"], reverse=True
                )
            ]
