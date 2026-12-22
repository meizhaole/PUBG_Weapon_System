"""玩家登录、创建及本人库存与识别历史接口。"""

from secrets import token_urlsafe
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi import Path as PathParam

from . import schemas
from .errors import MISSING_WEAPON, NOT_IMPLEMENTED, ApiError, weapon_not_found
from .schemas import ErrorResponse, Success
from .weapon_manager import PLAYER_ID_PATTERN, Player

SESSION_COOKIE = "pubg_session"
API_PREFIX = "/api/v2"
AUTH_ERRORS = {401: {"model": ErrorResponse}}
OWNER_ERRORS = {**AUTH_ERRORS, 403: {"model": ErrorResponse}}
INVENTORY_ERRORS = {**OWNER_ERRORS, **MISSING_WEAPON}

router = APIRouter()
PlayerId = Annotated[str, PathParam(pattern=PLAYER_ID_PATTERN)]


def session_player(request: Request) -> Player | None:
    """解析现有会话，允许访客调用的接口可直接使用。"""
    session_id = request.cookies.get(SESSION_COOKIE)
    player_id = request.app.state.sessions.get(session_id)
    if player_id is not None:
        return request.app.state.weapon_manager.get_player(player_id)
    return None


def current_player(request: Request) -> Player:
    player = session_player(request)
    if player is not None:
        return player
    raise ApiError(401, "UNAUTHENTICATED", "请先登录玩家账号。")


CurrentPlayer = Annotated[Player, Depends(current_player)]


def owned_player(player_id: PlayerId, player: CurrentPlayer) -> Player:
    if player.player_id != player_id:
        raise ApiError(403, "FORBIDDEN", "只能访问当前登录玩家的数据。")
    return player


OwnedPlayer = Annotated[Player, Depends(owned_player)]


def known_weapon(request: Request, weapon_id: int) -> int:
    if request.app.state.weapon_manager.get_weapon(weapon_id) is None:
        raise weapon_not_found()
    return weapon_id


KnownWeaponId = Annotated[int, Depends(known_weapon)]


@router.post("/auth/login", responses=AUTH_ERRORS)
def login(
    request: Request, response: Response, body: schemas.LoginRequest
) -> Success[schemas.PlayerData]:
    player = request.app.state.weapon_manager.authenticate_player(
        body.player_id, body.password
    )
    if player is None:
        raise ApiError(401, "INVALID_CREDENTIALS", "玩家编号或密码错误。")

    sessions = request.app.state.sessions
    sessions.pop(request.cookies.get(SESSION_COOKIE), None)
    session_id = token_urlsafe(32)
    sessions[session_id] = player.player_id
    response.set_cookie(
        SESSION_COOKIE, session_id, path=API_PREFIX, httponly=True, samesite="strict"
    )
    return Success(data=schemas.PlayerData.model_validate(player))


@router.get("/auth/me", responses=AUTH_ERRORS)
def get_current_player(player: CurrentPlayer) -> Success[schemas.PlayerData]:
    return Success(data=schemas.PlayerData.model_validate(player))


@router.post("/auth/logout")
def logout(request: Request, response: Response) -> Success[None]:
    request.app.state.sessions.pop(request.cookies.get(SESSION_COOKIE), None)
    response.delete_cookie(
        SESSION_COOKIE, path=API_PREFIX, httponly=True, samesite="strict"
    )
    return Success(data=None)


@router.get("/players", status_code=501, responses=NOT_IMPLEMENTED)
def players() -> None:
    raise ApiError(501, "NOT_IMPLEMENTED", "玩家列表尚未接入。")


@router.post("/players", status_code=201, responses={409: {"model": ErrorResponse}})
def create_player(
    request: Request, body: schemas.PlayerCreateRequest
) -> Success[schemas.PlayerData]:
    try:
        player = request.app.state.weapon_manager.register_player(
            body.nickname, body.password
        )
    except OverflowError as error:
        raise ApiError(409, "PLAYER_ID_EXHAUSTED", str(error)) from error
    return Success(data=schemas.PlayerData.model_validate(player))


@router.get("/players/{player_id}", responses=OWNER_ERRORS)
def get_player(player: OwnedPlayer) -> Success[schemas.PlayerData]:
    return Success(data=schemas.PlayerData.model_validate(player))


@router.get("/players/{player_id}/inventory", responses=OWNER_ERRORS)
def get_inventory(player: OwnedPlayer) -> Success[schemas.Inventory]:
    return Success(data=player.inventory)


@router.put("/players/{player_id}/inventory/{weapon_id}", responses=INVENTORY_ERRORS)
def set_inventory(
    request: Request,
    player: OwnedPlayer,
    weapon_id: KnownWeaponId,
    body: schemas.InventoryRequest,
) -> Success[schemas.Inventory]:
    manager = request.app.state.weapon_manager
    try:
        inventory = manager.set_inventory(player.player_id, weapon_id, body.ammo)
    except KeyError as error:
        if error.args != (weapon_id,):
            raise
        raise weapon_not_found() from error
    return Success(data=inventory)


@router.delete("/players/{player_id}/inventory/{weapon_id}", responses=OWNER_ERRORS)
def remove_inventory(
    request: Request, player: OwnedPlayer, weapon_id: int
) -> Success[schemas.Inventory]:
    manager = request.app.state.weapon_manager
    return Success(data=manager.remove_inventory(player.player_id, weapon_id))


@router.get("/players/{player_id}/history", responses=OWNER_ERRORS)
def get_history(
    request: Request, player: OwnedPlayer
) -> Success[list[schemas.HistoryData]]:
    records = request.app.state.weapon_manager.get_history(player.player_id)
    return Success(
        data=[schemas.HistoryData.model_validate(record) for record in records]
    )
