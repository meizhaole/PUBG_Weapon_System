"""公开的武器目录查询与授权写入。"""

from fastapi import APIRouter, Depends, Request

from . import schemas
from .errors import MISSING_WEAPON, ApiError, weapon_not_found
from .players import OWNER_ERRORS, CurrentPlayer
from .schemas import ErrorResponse, Success
from .weapon_manager import Weapon, WeaponSortField

WEAPON_CONFLICT = {409: {"model": ErrorResponse}}
router = APIRouter()


def require_catalog_admin(request: Request, player: CurrentPlayer) -> None:
    if player.player_id not in request.app.state.catalog_admin_ids:
        raise ApiError(403, "FORBIDDEN", "只有授权的目录管理员可以修改武器目录。")


@router.get("/weapons")
def list_weapons(
    request: Request, sort_by: WeaponSortField = "weapon_id", descending: bool = False
) -> Success[list[schemas.WeaponData]]:
    weapons = request.app.state.weapon_manager.list_weapons(sort_by, descending)
    return Success(
        data=[schemas.WeaponData.model_validate(weapon) for weapon in weapons]
    )


@router.get("/weapons/{weapon_id}", responses=MISSING_WEAPON)
def get_weapon(request: Request, weapon_id: int) -> Success[schemas.WeaponData]:
    weapon = request.app.state.weapon_manager.get_weapon(weapon_id)
    if weapon is None:
        raise weapon_not_found()
    return Success(data=schemas.WeaponData.model_validate(weapon))


admin_router = APIRouter(
    prefix="/weapons",
    dependencies=[Depends(require_catalog_admin)],
    responses=OWNER_ERRORS,
)


@admin_router.post("", status_code=201, responses=WEAPON_CONFLICT)
def create_weapon(
    request: Request, body: schemas.WeaponCreateRequest
) -> Success[schemas.WeaponData]:
    try:
        weapon = request.app.state.weapon_manager.add_weapon(
            Weapon(**body.model_dump())
        )
    except ValueError as error:
        raise ApiError(409, "WEAPON_ID_CONFLICT", str(error)) from error
    return Success(data=schemas.WeaponData.model_validate(weapon))


@admin_router.patch("/{weapon_id}", responses=MISSING_WEAPON)
def update_weapon(
    request: Request, weapon_id: int, body: schemas.WeaponPatchRequest
) -> Success[schemas.WeaponData]:
    try:
        weapon = request.app.state.weapon_manager.update_weapon(
            weapon_id, **body.model_dump(exclude_unset=True)
        )
    except KeyError as error:
        raise weapon_not_found() from error
    return Success(data=schemas.WeaponData.model_validate(weapon))


@admin_router.delete("/{weapon_id}", responses={**MISSING_WEAPON, **WEAPON_CONFLICT})
def delete_weapon(request: Request, weapon_id: int) -> Success[None]:
    try:
        request.app.state.weapon_manager.delete_weapon(weapon_id)
    except KeyError as error:
        raise weapon_not_found() from error
    except ValueError as error:
        raise ApiError(409, "WEAPON_IN_INVENTORY", str(error)) from error
    return Success(data=None)


router.include_router(admin_router)
