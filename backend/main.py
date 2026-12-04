"""复用现有 Python 接口的 FastAPI 入口。"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path, PureWindowsPath
from shutil import copyfileobj
from tempfile import TemporaryDirectory
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, FastAPI, Request, UploadFile

from audio_features import extract_features, get_audio_chart_points
from predict import (
    PREDICTION_PENDING,
    PredictionResult,
    is_prediction_available,
    mock_prediction,
    predict_mp3,
)
from weapon_manager import PROJECT_DIR, WeaponManager

from .errors import ApiError, register_error_handlers
from .players import API_PREFIX, PlayerId
from .players import router as players_router
from .schemas import (
    AudioUploadData,
    ChartData,
    ErrorResponse,
    FeatureData,
    FeatureRequest,
    PredictionData,
    PredictionRequest,
    PredictionResponse,
    StatusData,
    Success,
    WeaponData,
)

MAX_AUDIO_BYTES = 20 * 1024 * 1024
MAX_AUDIO_CHART_POINTS = 4096
NOT_IMPLEMENTED = {501: {"model": ErrorResponse, "description": "功能待接入"}}
MISSING_AUDIO = {404: {"model": ErrorResponse, "description": "上传记录不存在"}}


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    manager = WeaponManager(app.state.project_dir)
    manager.initialize_data()
    app.state.weapon_manager = manager
    app.state.sessions = {}
    with TemporaryDirectory(prefix="pubg-audio-") as upload_dir:
        app.state.upload_dir = Path(upload_dir)
        yield


router = APIRouter(prefix=API_PREFIX, responses={422: {"model": ErrorResponse}})


def locate_audio(request: Request, audio_id: UUID) -> Path:
    path = request.app.state.upload_dir / f"{audio_id}.mp3"
    if not path.is_file():
        raise ApiError(404, "AUDIO_NOT_FOUND", "音频不存在或上传编号已失效。")
    return path


AudioPath = Annotated[Path, Depends(locate_audio)]


def prediction_response(
    result: PredictionResult, manager: WeaponManager
) -> Success[PredictionResponse]:
    label = result["label"]
    weapon = manager.get_weapon_by_label(label) if label is not None else None
    return Success(
        data=PredictionResponse(prediction=PredictionData(**result), weapon=weapon)
    )


@router.get("/status")
def system_status() -> Success[StatusData]:
    return Success(
        data=StatusData(
            api_version="2.0",
            capabilities={
                "upload": "available",
                "mock_prediction": "available",
                "prediction": "available" if is_prediction_available() else "pending",
                "audio_features": "available",
                "audio_charts": "available",
                "weapon_catalog": "available",
                "weapon_management": "pending",
                "players": "available",
                "inventory": "available",
                "history": "pending",
            },
        )
    )


@router.post(
    "/audio",
    status_code=201,
    responses={413: {"model": ErrorResponse}, 415: {"model": ErrorResponse}},
)
def upload_audio(request: Request, file: UploadFile) -> Success[AudioUploadData]:
    filename = PureWindowsPath(file.filename or "").name
    if Path(filename).suffix.lower() != ".mp3":
        raise ApiError(415, "UNSUPPORTED_AUDIO_FORMAT", "请选择 MP3 文件。")
    if not file.size:
        raise ApiError(422, "EMPTY_AUDIO", "音频文件为空。")
    if file.size > MAX_AUDIO_BYTES:
        raise ApiError(413, "AUDIO_TOO_LARGE", "音频文件不能超过 20 MiB。")

    audio_id = uuid4()
    path = request.app.state.upload_dir / f"{audio_id}.mp3"
    try:
        with path.open("wb") as destination:
            copyfileobj(file.file, destination)
    except OSError:
        path.unlink(missing_ok=True)
        raise
    return Success(
        data=AudioUploadData(audio_id=audio_id, filename=filename, size_bytes=file.size)
    )


@router.post("/predictions/mock")
def predict_mock(request: Request) -> Success[PredictionResponse]:
    return prediction_response(mock_prediction(), request.app.state.weapon_manager)


@router.post("/predictions", responses={**MISSING_AUDIO, **NOT_IMPLEMENTED})
def predict_audio(
    request: Request, body: PredictionRequest
) -> Success[PredictionResponse]:
    path = locate_audio(request, body.audio_id)
    try:
        result = predict_mp3(str(path))
    except NotImplementedError as error:
        raise ApiError(501, "NOT_IMPLEMENTED", PREDICTION_PENDING) from error

    if not result["ok"]:
        if result["error"] == PREDICTION_PENDING:
            raise ApiError(501, "NOT_IMPLEMENTED", PREDICTION_PENDING)
        raise ApiError(422, "PREDICTION_FAILED", result["error"] or "正式预测失败。")
    return prediction_response(result, request.app.state.weapon_manager)


@router.post(
    "/audio/{audio_id}/features", responses={**MISSING_AUDIO, **NOT_IMPLEMENTED}
)
def analyze_audio(
    path: AudioPath, body: FeatureRequest | None = None
) -> Success[FeatureData]:
    body = body or FeatureRequest()
    try:
        features = extract_features(str(path), body.feature_set)
    except NotImplementedError as error:
        raise ApiError(501, "NOT_IMPLEMENTED", "B 的音频特征提取尚未接入。") from error
    except OSError as error:
        raise ApiError(422, "AUDIO_READ_FAILED", "无法读取上传的音频。") from error
    except ValueError as error:
        raise ApiError(
            422, "INVALID_AUDIO", str(error) or "无法分析此音频。"
        ) from error
    return Success(data=FeatureData(feature_set=body.feature_set, features=features))


@router.get("/audio/{audio_id}/charts", responses=MISSING_AUDIO)
def audio_charts(path: AudioPath) -> Success[ChartData]:
    try:
        waveform, spectrum = get_audio_chart_points(
            str(path), max_points=MAX_AUDIO_CHART_POINTS
        )
    except OSError as error:
        raise ApiError(422, "AUDIO_READ_FAILED", "无法读取上传的音频。") from error
    except ValueError as error:
        raise ApiError(
            422, "INVALID_AUDIO", str(error) or "无法生成音频图表。"
        ) from error
    return Success(data=ChartData(waveform=waveform, spectrum=spectrum))


@router.get("/weapons")
def list_weapons(request: Request) -> Success[list[WeaponData]]:
    return Success(
        data=[
            WeaponData.model_validate(weapon)
            for weapon in request.app.state.weapon_manager.weapons.values()
        ]
    )


@router.get("/weapons/{weapon_id}", responses={404: {"model": ErrorResponse}})
def get_weapon(request: Request, weapon_id: int) -> Success[WeaponData]:
    weapon = request.app.state.weapon_manager.get_weapon(weapon_id)
    if weapon is None:
        raise ApiError(404, "WEAPON_NOT_FOUND", "找不到该武器。")
    return Success(data=WeaponData.model_validate(weapon))


@router.post("/weapons", status_code=501, responses=NOT_IMPLEMENTED)
def create_weapon() -> None:
    raise ApiError(501, "NOT_IMPLEMENTED", "武器管理尚未接入。")


@router.patch("/weapons/{weapon_id}", status_code=501, responses=NOT_IMPLEMENTED)
@router.delete("/weapons/{weapon_id}", status_code=501, responses=NOT_IMPLEMENTED)
def change_weapon(weapon_id: int) -> None:
    raise ApiError(501, "NOT_IMPLEMENTED", "武器管理尚未接入。")


@router.get("/players", status_code=501, responses=NOT_IMPLEMENTED)
def players() -> None:
    raise ApiError(501, "NOT_IMPLEMENTED", "玩家列表尚未接入。")


@router.get("/players/{player_id}/history", status_code=501, responses=NOT_IMPLEMENTED)
def get_history(player_id: PlayerId) -> None:
    raise ApiError(501, "NOT_IMPLEMENTED", "历史记录尚未接入。")


def create_app(project_dir: Path = PROJECT_DIR) -> FastAPI:
    app = FastAPI(title="PUBG 音频识别 API", version="2.0", lifespan=lifespan)
    app.state.project_dir = project_dir
    register_error_handlers(app)
    app.include_router(router)
    app.include_router(players_router)
    return app


app = create_app()
