from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest
from api.routers.api.laundry import route as laundry_module
from api.routers.api.laundry.route import (
    BasketUpdate,
    CollectionCreate,
    CycleCreate,
    OptionCreate,
    WasherUpdate,
    _estimate,
    _utc,
    collect_cycle,
    create_option,
    start_cycle,
    update_basket,
    update_washer,
)
from db.models.basket import Basket
from db.models.laundry_cycle import LaundryCycle
from db.models.washer_state import WasherState
from fastapi import HTTPException

UTC = timezone.utc


def make_cycle(
    *,
    season: str,
    hung_up_at: datetime,
    collected_at: datetime | None,
) -> LaundryCycle:
    return LaundryCycle(
        id=1,
        basket_id=1,
        season=season,
        hung_up_at=hung_up_at,
        collected_at=collected_at,
    )


def test_same_season_history_drives_the_estimate() -> None:
    hung_up_at = datetime(2026, 1, 10, 10, tzinfo=UTC)
    cycles = [
        make_cycle(
            season="winter",
            hung_up_at=hung_up_at - timedelta(days=7),
            collected_at=hung_up_at - timedelta(days=7) + timedelta(hours=2),
        ),
        make_cycle(
            season="winter",
            hung_up_at=hung_up_at - timedelta(days=3),
            collected_at=hung_up_at - timedelta(days=3) + timedelta(hours=4),
        ),
        make_cycle(
            season="summer",
            hung_up_at=hung_up_at - timedelta(days=1),
            collected_at=hung_up_at - timedelta(days=1) + timedelta(hours=10),
        ),
    ]

    estimated, status = _estimate(cycles, "winter", hung_up_at, datetime(2026, 1, 10, 12, tzinfo=UTC))

    assert estimated == hung_up_at + timedelta(hours=3)
    assert status == "upcoming"


def test_overall_history_is_the_fallback() -> None:
    hung_up_at = datetime(2026, 1, 10, 10, tzinfo=UTC)
    cycles = [
        make_cycle(
            season="summer",
            hung_up_at=hung_up_at - timedelta(days=1),
            collected_at=hung_up_at - timedelta(days=1) + timedelta(hours=2),
        ),
        make_cycle(
            season="summer",
            hung_up_at=hung_up_at - timedelta(days=2),
            collected_at=hung_up_at - timedelta(days=2) + timedelta(hours=4),
        ),
    ]

    estimated, status = _estimate(cycles, "winter", hung_up_at, hung_up_at)

    assert estimated == hung_up_at + timedelta(hours=3)
    assert status == "upcoming"


def test_no_history_is_unknown() -> None:
    hung_up_at = datetime(2026, 1, 10, 10, tzinfo=UTC)

    assert _estimate([], "winter", hung_up_at, hung_up_at) == (None, "unknown")


@pytest.mark.parametrize(
    ("offset", "expected"),
    [
        (timedelta(0), "due"),
        (timedelta(minutes=30), "due"),
        (timedelta(hours=1), "due"),
        (timedelta(hours=1, seconds=1), "overdue"),
        (timedelta(hours=3), "overdue"),
    ],
)
def test_collection_status_thresholds(offset: timedelta, expected: str) -> None:
    hung_up_at = datetime(2026, 1, 10, 10, tzinfo=UTC)
    cycles = [
        make_cycle(
            season="winter",
            hung_up_at=hung_up_at - timedelta(days=1),
            collected_at=hung_up_at - timedelta(days=1) + timedelta(hours=3),
        )
    ]

    estimated, status = _estimate(cycles, "winter", hung_up_at, hung_up_at + timedelta(hours=3) + offset)

    assert estimated == hung_up_at + timedelta(hours=3)
    assert status == expected


def test_naive_datetimes_are_treated_as_utc() -> None:
    assert _utc(datetime(2026, 1, 10, 10)) == datetime(2026, 1, 10, 10, tzinfo=UTC)


@pytest.mark.asyncio
async def test_unknown_washer_status_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(laundry_module.option_store, "option_exists", AsyncMock(return_value=False))

    with pytest.raises(HTTPException) as error:
        await update_washer(WasherUpdate(status="unknown"), AsyncMock())

    assert error.value.status_code == 400


@pytest.mark.asyncio
async def test_washer_status_can_be_updated(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(laundry_module.option_store, "option_exists", AsyncMock(return_value=True))
    monkeypatch.setattr(
        laundry_module.washer_store,
        "set_washer_status",
        AsyncMock(return_value=WasherState(id=1, status="washing")),
    )

    response = await update_washer(WasherUpdate(status="washing"), AsyncMock())

    assert response.status == "washing"


@pytest.mark.asyncio
async def test_duplicate_option_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(laundry_module.option_store, "option_exists", AsyncMock(return_value=True))

    with pytest.raises(HTTPException) as error:
        await create_option(OptionCreate(kind="location", name="attic"), AsyncMock())

    assert error.value.status_code == 409


@pytest.mark.asyncio
async def test_basket_update_requires_a_change(monkeypatch: pytest.MonkeyPatch) -> None:
    basket = Basket(id=1, name="Main", status="dirty", location="attic")
    monkeypatch.setattr(laundry_module.basket_store, "get_basket", AsyncMock(return_value=basket))

    with pytest.raises(HTTPException) as error:
        await update_basket(1, BasketUpdate(), AsyncMock())

    assert error.value.status_code == 400


@pytest.mark.asyncio
async def test_second_active_cycle_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    basket = Basket(id=1, name="Main", status="dirty", location="attic")
    active = make_cycle(
        season="winter",
        hung_up_at=datetime(2026, 1, 10, 10, tzinfo=UTC),
        collected_at=None,
    )
    monkeypatch.setattr(laundry_module.basket_store, "get_basket", AsyncMock(return_value=basket))
    monkeypatch.setattr(laundry_module.cycle_store, "get_active_cycle", AsyncMock(return_value=active))

    with pytest.raises(HTTPException) as error:
        await start_cycle(
            CycleCreate(
                basket_id=1,
                season="winter",
                hung_up_at=datetime(2026, 1, 10, 11, tzinfo=UTC),
            ),
            AsyncMock(),
        )

    assert error.value.status_code == 409


@pytest.mark.asyncio
async def test_collection_cannot_precede_hang_up(monkeypatch: pytest.MonkeyPatch) -> None:
    cycle = make_cycle(
        season="winter",
        hung_up_at=datetime(2026, 1, 10, 12, tzinfo=UTC),
        collected_at=None,
    )
    monkeypatch.setattr(laundry_module.cycle_store, "get_cycle", AsyncMock(return_value=cycle))

    with pytest.raises(HTTPException) as error:
        await collect_cycle(
            1,
            CollectionCreate(collected_at=datetime(2026, 1, 10, 11, tzinfo=UTC)),
            AsyncMock(),
        )

    assert error.value.status_code == 400
