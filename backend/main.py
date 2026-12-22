"""FastAPI 应用装配、生命周期和系统状态。"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from os import getenv
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

from fastapi import APIRouter, FastAPI

from algorithms.predict import is_prediction_available

from .audio import router as audio_router
from .errors import register_error_handlers
from .players import API_PREFIX
from .players import router as players_router
from .schemas import ErrorResponse, StatusData, Success
from .weapon_manager import PROJECT_DIR, WeaponManager
from .weapons import router as weapons_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    manager = WeaponManager(app.state.project_dir)
    manager.initialize_data()
    app.state.weapon_manager = manager
    app.state.sessions = {}
    configured_ids = getenv("PUBG_CATALOG_ADMIN_IDS", "").split(",")
    app.state.catalog_admin_ids = frozenset(
        player_id
        for configured_id in configured_ids
        if (player_id := configured_id.strip())
        and manager.get_player(player_id) is not None
    )
    with TemporaryDirectory(prefix="pubg-audio-") as upload_dir:
        app.state.upload_dir = Path(upload_dir)
        audio_index: dict[UUID, str] = {}
        app.state.audio_index = audio_index
        try:
            yield
        finally:
            audio_index.clear()


router = APIRouter(prefix=API_PREFIX, responses={422: {"model": ErrorResponse}})


@router.get("/status")
def system_status() -> Success[StatusData]:
    return Success(
        data=StatusData(
            api_version="2.0",
            capabilities={
                "upload": "available",
                "mock_prediction": "available",
                "prediction": "available" if is_prediction_available() else "pending",
                "distance_prediction": "available"
                if is_prediction_available("distance_label")
                else "pending",
                "audio_features": "available",
                "audio_charts": "available",
                "weapon_catalog": "available",
                "weapon_management": "available",
                "players": "available",
                "inventory": "available",
                "history": "available",
            },
        )
    )


router.include_router(audio_router)
router.include_router(weapons_router)
router.include_router(players_router)


def create_app(project_dir: Path = PROJECT_DIR) -> FastAPI:
    app = FastAPI(title="PUBG 音频识别 API", version="2.0", lifespan=lifespan)
    app.state.project_dir = project_dir
    register_error_handlers(app)
    app.include_router(router)
    return app


app = create_app()
