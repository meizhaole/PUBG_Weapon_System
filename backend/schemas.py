"""HTTP 请求和响应模型。"""

from typing import Annotated, Generic, Literal, Self, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from pydantic.json_schema import SkipJsonSchema

from algorithms.audio_features import FeatureSet

from .weapon_manager import PLAYER_ID_PATTERN

Data = TypeVar("Data")


class Success(BaseModel, Generic[Data]):
    data: Data


class FieldError(BaseModel):
    location: list[str | int]
    message: str
    type: str


class ErrorInfo(BaseModel):
    code: str
    message: str
    details: list[FieldError] | None = None


class ErrorResponse(BaseModel):
    error: ErrorInfo


class StatusData(BaseModel):
    api_version: Literal["2.0"]
    capabilities: dict[str, Literal["available", "pending"]]


class AudioUploadData(BaseModel):
    audio_id: UUID
    filename: str
    size_bytes: int


class PredictionRequest(BaseModel):
    audio_id: UUID


class PredictionData(BaseModel):
    ok: bool
    label: str | None
    confidence: float | None
    model_name: str | None
    error: str | None
    distance_label: str | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    distance_text: str | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


class WeaponData(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    weapon_id: int
    weapon_name: str
    damage: int | None
    category: str | None
    fire_rate: float | None
    firing_mode: str | None = None


WeaponName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
WeaponDamage = Annotated[int, Field(strict=True, ge=0)]
WeaponFireRate = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]


class WeaponCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    weapon_id: Annotated[int, Field(strict=True, gt=0)]
    weapon_name: WeaponName
    damage: WeaponDamage | None = None
    category: str | None = None
    fire_rate: WeaponFireRate | None = None


class WeaponPatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"minProperties": 1})

    weapon_name: WeaponName | SkipJsonSchema[None] = Field(default_factory=lambda: None)
    damage: WeaponDamage | None = None
    category: str | None = None
    fire_rate: WeaponFireRate | None = None

    @model_validator(mode="after")
    def validate_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("请至少提供一个要修改的武器属性。")
        if "weapon_name" in self.model_fields_set and self.weapon_name is None:
            raise ValueError("武器名称不能为空。")
        return self


class HistoryData(BaseModel):
    history_id: int
    player_id: str
    # 旧存档可能只有编号及所属玩家。
    audio_file: str = ""
    dataset_label: str = ""
    distance_label: str | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    weapon_id: int | None = None
    recognized_at: str = ""


Inventory = dict[int, int]
PlayerPassword = Annotated[str, StringConstraints(min_length=1, max_length=128)]


class LoginRequest(BaseModel):
    player_id: Annotated[str, StringConstraints(pattern=PLAYER_ID_PATTERN)]
    password: PlayerPassword


class PlayerCreateRequest(BaseModel):
    nickname: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)
    ]
    password: PlayerPassword


class PlayerData(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    player_id: str
    nickname: str
    inventory: Inventory


class InventoryRequest(BaseModel):
    ammo: Annotated[int, Field(strict=True, ge=0, le=2**53 - 1)]


class PredictionResponse(BaseModel):
    prediction: PredictionData
    weapon: WeaponData | None


class FeatureRequest(BaseModel):
    feature_set: FeatureSet = "basic"


class FeatureData(BaseModel):
    feature_set: FeatureSet
    features: dict[str, float]


class ChartData(BaseModel):
    waveform: list[tuple[float, float]]
    spectrum: list[tuple[float, float]]
