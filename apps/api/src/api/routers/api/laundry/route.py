from collections.abc import AsyncGenerator
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal, cast

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from db import get_session_maker
from db.accessors import basket as basket_store
from db.accessors import laundry_cycle as cycle_store
from db.accessors import list_option as option_store
from db.accessors import washer_state as washer_store
from db.models.basket import Basket
from db.models.laundry_cycle import LaundryCycle

OptionKind = Literal["washer_status", "basket_status", "location"]
Season = Literal["spring", "summer", "autumn", "winter"]
CollectionStatus = Literal["upcoming", "due", "overdue", "unknown"]
OVERDUE_AFTER = timedelta(hours=1)


class CleanModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


class WasherUpdate(CleanModel):
    status: str = Field(min_length=1, max_length=100)


class OptionCreate(CleanModel):
    kind: OptionKind
    name: str = Field(min_length=1, max_length=100)


class OptionResponse(BaseModel):
    id: int
    kind: OptionKind
    name: str


class BasketCreate(CleanModel):
    name: str = Field(min_length=1, max_length=100)
    status: str = Field(min_length=1, max_length=100)
    location: str = Field(min_length=1, max_length=100)


class BasketUpdate(CleanModel):
    status: str | None = Field(default=None, min_length=1, max_length=100)
    location: str | None = Field(default=None, min_length=1, max_length=100)


class CycleCreate(CleanModel):
    basket_id: int = Field(gt=0)
    season: Season
    hung_up_at: datetime


class CollectionCreate(CleanModel):
    collected_at: datetime


class CycleResponse(BaseModel):
    id: int
    basket_id: int
    season: Season
    hung_up_at: datetime
    collected_at: datetime | None = None


class ActiveCycleResponse(BaseModel):
    id: int
    basket_id: int
    season: Season
    hung_up_at: datetime
    estimated_collection_at: datetime | None
    collection_status: CollectionStatus


class BasketResponse(BaseModel):
    id: int
    name: str
    status: str
    location: str
    active_cycle: ActiveCycleResponse | None = None


class WasherResponse(BaseModel):
    status: str


class LaundryStateResponse(BaseModel):
    washer_status: str
    washer_status_options: list[str]
    basket_status_options: list[str]
    location_options: list[str]
    baskets: list[BasketResponse]


router = APIRouter()


async def get_session() -> AsyncGenerator[AsyncSession]:
    async with get_session_maker()() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _required_id(value: int | None) -> int:
    if value is None:
        raise RuntimeError("Persisted row has no id")
    return value


def _duration(cycle: LaundryCycle) -> timedelta:
    if cycle.collected_at is None:
        raise RuntimeError("Cycle has not been collected")
    return _utc(cycle.collected_at) - _utc(cycle.hung_up_at)


async def _require_option(session: AsyncSession, kind: OptionKind, name: str) -> None:
    if not await option_store.option_exists(session, kind, name):
        raise HTTPException(
            status_code=400,
            detail=f"Unknown {kind.replace('_', ' ')}: {name}",
        )


def _estimate(
    cycles: list[LaundryCycle],
    season: str,
    hung_up_at: datetime,
    now: datetime,
) -> tuple[datetime | None, CollectionStatus]:
    same_season = [cycle for cycle in cycles if cycle.season == season]
    pool = same_season or cycles
    durations = [
        _duration(cycle)
        for cycle in pool
        if cycle.collected_at is not None
    ]
    if not durations:
        return None, "unknown"
    average = sum(durations, timedelta()) / len(durations)
    estimated = hung_up_at + average
    if now < estimated:
        return estimated, "upcoming"
    if now <= estimated + OVERDUE_AFTER:
        return estimated, "due"
    return estimated, "overdue"


def _cycle_response(cycle: LaundryCycle) -> CycleResponse:
    return CycleResponse(
        id=_required_id(cycle.id),
        basket_id=cycle.basket_id,
        season=cast(Season, cycle.season),
        hung_up_at=_utc(cycle.hung_up_at),
        collected_at=_utc(cycle.collected_at) if cycle.collected_at is not None else None,
    )


def _active_cycle_response(
    cycle: LaundryCycle,
    cycles: list[LaundryCycle],
    now: datetime,
) -> ActiveCycleResponse:
    estimated, status = _estimate(cycles, cycle.season, _utc(cycle.hung_up_at), now)
    return ActiveCycleResponse(
        id=_required_id(cycle.id),
        basket_id=cycle.basket_id,
        season=cast(Season, cycle.season),
        hung_up_at=_utc(cycle.hung_up_at),
        estimated_collection_at=estimated,
        collection_status=status,
    )


def _basket_response(
    basket: Basket,
    active_cycle: LaundryCycle | None,
    cycles: list[LaundryCycle],
    now: datetime,
) -> BasketResponse:
    return BasketResponse(
        id=_required_id(basket.id),
        name=basket.name,
        status=basket.status,
        location=basket.location,
        active_cycle=(
            _active_cycle_response(active_cycle, cycles, now)
            if active_cycle is not None
            else None
        ),
    )


@router.get("", operation_id="laundry_state", response_model=LaundryStateResponse)
async def laundry_state(session: SessionDep) -> LaundryStateResponse:
    washer = await washer_store.get_washer_state(session)
    baskets = await basket_store.list_baskets(session)
    active_cycles = await cycle_store.list_active_cycles(session)
    collected_cycles = await cycle_store.list_collected_cycles(session)
    active_by_basket = {cycle.basket_id: cycle for cycle in active_cycles}
    now = datetime.now(timezone.utc)
    washer_options = await option_store.list_options(session, "washer_status")
    basket_options = await option_store.list_options(session, "basket_status")
    location_options = await option_store.list_options(session, "location")
    return LaundryStateResponse(
        washer_status=washer.status if washer is not None else "idle",
        washer_status_options=[option.name for option in washer_options],
        basket_status_options=[option.name for option in basket_options],
        location_options=[option.name for option in location_options],
        baskets=[
            _basket_response(
                basket,
                active_by_basket.get(basket.id) if basket.id is not None else None,
                collected_cycles,
                now,
            )
            for basket in baskets
        ],
    )


@router.patch("/washer", operation_id="update_washer", response_model=WasherResponse)
async def update_washer(payload: WasherUpdate, session: SessionDep) -> WasherResponse:
    await _require_option(session, "washer_status", payload.status)
    state = await washer_store.set_washer_status(session, payload.status)
    return WasherResponse(status=state.status)


@router.post(
    "/options",
    operation_id="create_laundry_option",
    response_model=OptionResponse,
    status_code=201,
)
async def create_option(payload: OptionCreate, session: SessionDep) -> OptionResponse:
    if await option_store.option_exists(session, payload.kind, payload.name):
        raise HTTPException(status_code=409, detail="Option already exists")
    option = await option_store.add_option(session, payload.kind, payload.name)
    return OptionResponse(
        id=_required_id(option.id),
        kind=cast(OptionKind, option.kind),
        name=option.name,
    )


@router.post(
    "/baskets",
    operation_id="create_basket",
    response_model=BasketResponse,
    status_code=201,
)
async def create_basket(payload: BasketCreate, session: SessionDep) -> BasketResponse:
    await _require_option(session, "basket_status", payload.status)
    await _require_option(session, "location", payload.location)
    try:
        basket = await basket_store.create_basket(
            session,
            name=payload.name,
            status=payload.status,
            location=payload.location,
        )
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Basket name already exists") from None
    return _basket_response(basket, None, [], datetime.now(timezone.utc))


@router.patch("/baskets/{basket_id}", operation_id="update_basket", response_model=BasketResponse)
async def update_basket(
    basket_id: Annotated[int, Path(gt=0)],
    payload: BasketUpdate,
    session: SessionDep,
) -> BasketResponse:
    basket = await basket_store.get_basket(session, basket_id)
    if basket is None:
        raise HTTPException(status_code=404, detail="Basket not found")
    if payload.status is None and payload.location is None:
        raise HTTPException(status_code=400, detail="No basket changes supplied")
    if payload.status is not None:
        await _require_option(session, "basket_status", payload.status)
    if payload.location is not None:
        await _require_option(session, "location", payload.location)
    basket = await basket_store.update_basket(
        session,
        basket,
        status=payload.status,
        location=payload.location,
    )
    active_cycle = await cycle_store.get_active_cycle(session, _required_id(basket.id))
    collected_cycles = await cycle_store.list_collected_cycles(session)
    return _basket_response(
        basket,
        active_cycle,
        collected_cycles,
        datetime.now(timezone.utc),
    )


@router.post(
    "/cycles",
    operation_id="start_laundry_cycle",
    response_model=CycleResponse,
    status_code=201,
)
async def start_cycle(payload: CycleCreate, session: SessionDep) -> CycleResponse:
    basket = await basket_store.get_basket(session, payload.basket_id)
    if basket is None:
        raise HTTPException(status_code=404, detail="Basket not found")
    if await cycle_store.get_active_cycle(session, payload.basket_id) is not None:
        raise HTTPException(status_code=409, detail="Basket already has an active cycle")
    cycle = await cycle_store.create_cycle(
        session,
        basket_id=payload.basket_id,
        season=payload.season,
        hung_up_at=_utc(payload.hung_up_at),
    )
    return _cycle_response(cycle)


@router.post(
    "/cycles/{cycle_id}/collect",
    operation_id="collect_laundry_cycle",
    response_model=CycleResponse,
)
async def collect_cycle(
    cycle_id: Annotated[int, Path(gt=0)],
    payload: CollectionCreate,
    session: SessionDep,
) -> CycleResponse:
    cycle = await cycle_store.get_cycle(session, cycle_id)
    if cycle is None:
        raise HTTPException(status_code=404, detail="Cycle not found")
    if cycle.collected_at is not None:
        raise HTTPException(status_code=409, detail="Cycle already collected")
    collected_at = _utc(payload.collected_at)
    if collected_at < _utc(cycle.hung_up_at):
        raise HTTPException(status_code=400, detail="Collection cannot precede hang-up")
    cycle = await cycle_store.collect_cycle(session, cycle, collected_at)
    return _cycle_response(cycle)
