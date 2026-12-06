"""HTTP 请求和响应模型。"""

from typing import Annotated, Generic, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from audio_features import FeatureSet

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


class WeaponData(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    weapon_id: int
    weapon_name: str
    damage: int | None
    category: str | None
    fire_rate: float | None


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
