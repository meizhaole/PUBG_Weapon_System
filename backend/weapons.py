"""武器目录查询与写入预留接口。"""

from fastapi import APIRouter, Request

from .errors import NOT_IMPLEMENTED, ApiError
from .schemas import ErrorResponse, Success, WeaponData

router = APIRouter()


@router.get("/weapons")
def list_weapons(request: Request) -> Success[list[WeaponData]]:
    return Success(
        data=[
            WeaponData.model_validate(weapon)
            for weapon in request.app.state.weapon_manager.list_weapons()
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
