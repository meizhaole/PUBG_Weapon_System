"""公开的武器目录查询与授权写入。"""

from fastapi import APIRouter, Depends, Request

from .errors import ApiError
from .players import OWNER_ERRORS, CurrentPlayer
from .schemas import (
    ErrorResponse,
    Success,
    WeaponCreateRequest,
    WeaponData,
    WeaponPatchRequest,
)
from .weapon_manager import Weapon, WeaponSortField

MISSING_WEAPON = {404: {"model": ErrorResponse}}
WEAPON_CONFLICT = {409: {"model": ErrorResponse}}
router = APIRouter()


def require_catalog_admin(request: Request, player: CurrentPlayer) -> None:
    if player.player_id not in request.app.state.catalog_admin_ids:
        raise ApiError(403, "FORBIDDEN", "只有授权的目录管理员可以修改武器目录。")


def _weapon_not_found() -> ApiError:
    return ApiError(404, "WEAPON_NOT_FOUND", "找不到该武器。")


@router.get("/weapons")
def list_weapons(
    request: Request, sort_by: WeaponSortField = "weapon_id", descending: bool = False
) -> Success[list[WeaponData]]:
    weapons = request.app.state.weapon_manager.list_weapons(sort_by, descending)
    return Success(data=[WeaponData.model_validate(weapon) for weapon in weapons])


@router.get("/weapons/{weapon_id}", responses=MISSING_WEAPON)
def get_weapon(request: Request, weapon_id: int) -> Success[WeaponData]:
    weapon = request.app.state.weapon_manager.get_weapon(weapon_id)
    if weapon is None:
        raise _weapon_not_found()
    return Success(data=WeaponData.model_validate(weapon))


@router.post(
    "/weapons",
    status_code=201,
    dependencies=[Depends(require_catalog_admin)],
    responses={**OWNER_ERRORS, **WEAPON_CONFLICT},
)
def create_weapon(request: Request, body: WeaponCreateRequest) -> Success[WeaponData]:
    try:
        weapon = request.app.state.weapon_manager.add_weapon(
            Weapon(**body.model_dump())
        )
    except ValueError as error:
        raise ApiError(409, "WEAPON_ID_CONFLICT", str(error)) from error
    return Success(data=WeaponData.model_validate(weapon))


@router.patch(
    "/weapons/{weapon_id}",
    dependencies=[Depends(require_catalog_admin)],
    responses={**OWNER_ERRORS, **MISSING_WEAPON},
)
def update_weapon(
    request: Request, weapon_id: int, body: WeaponPatchRequest
) -> Success[WeaponData]:
    try:
        weapon = request.app.state.weapon_manager.update_weapon(
            weapon_id, **body.model_dump(exclude_unset=True)
        )
    except KeyError as error:
        raise _weapon_not_found() from error
    return Success(data=WeaponData.model_validate(weapon))


@router.delete(
    "/weapons/{weapon_id}",
    dependencies=[Depends(require_catalog_admin)],
    responses={**OWNER_ERRORS, **MISSING_WEAPON, **WEAPON_CONFLICT},
)
def delete_weapon(request: Request, weapon_id: int) -> Success[None]:
    try:
        request.app.state.weapon_manager.delete_weapon(weapon_id)
    except KeyError as error:
        raise _weapon_not_found() from error
    except ValueError as error:
        raise ApiError(409, "WEAPON_IN_INVENTORY", str(error)) from error
    return Success(data=None)
