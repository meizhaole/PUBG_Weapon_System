"""音频上传、预测与分析接口。"""

from pathlib import Path, PureWindowsPath
from shutil import copyfileobj
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request, UploadFile

from algorithms.audio_features import extract_features, get_audio_chart_points
from algorithms.predict import (
    PREDICTION_PENDING,
    PredictionResult,
    mock_prediction,
    predict_mp3,
)

from .errors import NOT_IMPLEMENTED, ApiError
from .players import session_player
from .schemas import (
    AudioUploadData,
    ChartData,
    ErrorResponse,
    FeatureData,
    FeatureRequest,
    PredictionData,
    PredictionRequest,
    PredictionResponse,
    Success,
)
from .weapon_manager import WeaponManager

MAX_AUDIO_BYTES = 20 * 1024 * 1024
MAX_AUDIO_CHART_POINTS = 4096
MISSING_AUDIO = {404: {"model": ErrorResponse, "description": "上传记录不存在"}}

router = APIRouter()


def _audio_not_found() -> ApiError:
    return ApiError(404, "AUDIO_NOT_FOUND", "音频不存在或上传编号已失效。")


def _audio_analysis_error(error: OSError | ValueError, fallback: str) -> ApiError:
    if isinstance(error, OSError):
        return ApiError(422, "AUDIO_READ_FAILED", "无法读取上传的音频。")
    return ApiError(422, "INVALID_AUDIO", str(error) or fallback)


def get_audio_filename(request: Request, audio_id: UUID) -> str:
    try:
        return request.app.state.audio_index[audio_id]
    except KeyError as error:
        raise _audio_not_found() from error


def locate_audio(request: Request, audio_id: UUID) -> Path:
    path = request.app.state.upload_dir / f"{audio_id}.mp3"
    if not path.is_file():
        raise _audio_not_found()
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
    request.app.state.audio_index[audio_id] = filename
    return Success(
        data=AudioUploadData(audio_id=audio_id, filename=filename, size_bytes=file.size)
    )


@router.post("/predictions/mock")
def predict_mock(request: Request) -> Success[PredictionResponse]:
    return prediction_response(mock_prediction(), request.app.state.weapon_manager)


@router.post(
    "/predictions",
    responses={**MISSING_AUDIO, **NOT_IMPLEMENTED, 500: {"model": ErrorResponse}},
)
def predict_audio(
    request: Request, body: PredictionRequest
) -> Success[PredictionResponse]:
    player = session_player(request)
    path = locate_audio(request, body.audio_id)
    result = predict_mp3(str(path))

    if not result["ok"]:
        if result["error"] == PREDICTION_PENDING:
            raise ApiError(501, "NOT_IMPLEMENTED", PREDICTION_PENDING)
        raise ApiError(422, "PREDICTION_FAILED", result["error"] or "正式预测失败。")
    manager = request.app.state.weapon_manager
    response = prediction_response(result, manager)
    label = result["label"]
    if player is not None and label:
        filename = get_audio_filename(request, body.audio_id)
        manager.add_history(
            player.player_id,
            filename,
            label,
            distance_label=result.get("distance_label"),
        )
    return response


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
    except (OSError, ValueError) as error:
        raise _audio_analysis_error(error, "无法分析此音频。") from error
    return Success(data=FeatureData(feature_set=body.feature_set, features=features))


@router.get("/audio/{audio_id}/charts", responses=MISSING_AUDIO)
def audio_charts(path: AudioPath) -> Success[ChartData]:
    try:
        waveform, spectrum = get_audio_chart_points(
            str(path), max_points=MAX_AUDIO_CHART_POINTS
        )
    except (OSError, ValueError) as error:
        raise _audio_analysis_error(error, "无法生成音频图表。") from error
    return Success(data=ChartData(waveform=waveform, spectrum=spectrum))
