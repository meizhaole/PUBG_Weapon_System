"""A 负责武器目录、玩家库存和识别历史。"""

import json
import os
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime
from hashlib import pbkdf2_hmac
from hmac import compare_digest
from pathlib import Path
from secrets import token_hex
from tempfile import NamedTemporaryFile
from threading import RLock
from typing import TypedDict

from openpyxl import load_workbook

PROJECT_DIR = Path(__file__).resolve().parents[1]
PLAYER_ID_PATTERN = r"^2026[0-9]{4}$"
COURSE_CATEGORIES = {
    (1, "M249"): "轻机枪",
    (2, "M416"): "突击步枪",
    (3, "M16A4"): "突击步枪",
    (4, "AUG"): "突击步枪",
    (5, "AKM"): "突击步枪",
    (6, "98K"): "栓动狙击步枪",
}
DEMO_STOCK = {1: 50, 2: 30, 6: 5}
DEMO_PASSWORD = "666666"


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
    """加载课程武器表并提供 A 内部的库存和历史入口。"""

    def __init__(self, project_dir: Path = PROJECT_DIR):
        self.label_map: dict[str, int] = json.loads(
            (project_dir / "config" / "label_map.json").read_text(encoding="utf-8")
        )
        self._weapons: dict[int, Weapon] = {}
        self.state_path = project_dir / "data" / "state.json"
        self._lock = RLock()
        self._state: dict = {}
        self._players: dict[str, Player] = {}
        self._credentials: dict[str, PlayerCredential] = {}
        self._next_player_seq = 1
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
                    category = COURSE_CATEGORIES.get((weapon_id, name))
                    self._weapons[weapon_id] = Weapon(weapon_id, name, damage, category)
        finally:
            workbook.close()

    def list_weapons(self) -> list[Weapon]:
        with self._lock:
            return [replace(weapon) for weapon in self._weapons.values()]

    def get_weapon(self, weapon_id: int) -> Weapon | None:
        with self._lock:
            weapon = self._weapons.get(weapon_id)
            return replace(weapon) if weapon is not None else None

    def get_weapon_by_label(self, label: str) -> Weapon | None:
        weapon_id = self.label_map.get(label)
        return self.get_weapon(weapon_id) if weapon_id is not None else None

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

    def _commit_players(
        self,
        players: dict[str, Player],
        credentials: dict[str, PlayerCredential],
        next_player_seq: int,
    ) -> None:
        state = {
            **self._state,
            "next_player_seq": next_player_seq,
            "players": {
                player_id: asdict(player) for player_id, player in players.items()
            },
            "player_credentials": credentials,
        }
        state.setdefault("next_history_id", 1)
        state.setdefault("history", [])
        if "weapons" not in state:
            state["weapons"] = {
                weapon_id: asdict(weapon) for weapon_id, weapon in self._weapons.items()
            }
        self._write_state(state)
        self._state = state
        self._players = players
        self._credentials = credentials
        self._next_player_seq = next_player_seq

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
