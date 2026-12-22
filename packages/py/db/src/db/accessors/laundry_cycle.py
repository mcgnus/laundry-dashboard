from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from db.models.laundry_cycle import LaundryCycle


async def list_active_cycles(session: AsyncSession) -> list[LaundryCycle]:
    result = await session.scalars(
        select(LaundryCycle).where(LaundryCycle.collected_at.is_(None))
    )
    return list(result.all())


async def list_collected_cycles(session: AsyncSession) -> list[LaundryCycle]:
    result = await session.scalars(
        select(LaundryCycle).where(LaundryCycle.collected_at.is_not(None))
    )
    return list(result.all())


async def get_active_cycle(session: AsyncSession, basket_id: int) -> LaundryCycle | None:
    result = await session.scalars(
        select(LaundryCycle)
        .where(
            LaundryCycle.basket_id == basket_id,
            LaundryCycle.collected_at.is_(None),
        )
        .order_by(LaundryCycle.hung_up_at)
    )
    return result.first()


async def get_cycle(session: AsyncSession, cycle_id: int) -> LaundryCycle | None:
    return await session.get(LaundryCycle, cycle_id)


async def create_cycle(
    session: AsyncSession,
    *,
    basket_id: int,
    season: str,
    hung_up_at: datetime,
) -> LaundryCycle:
    cycle = LaundryCycle(
        basket_id=basket_id,
        season=season,
        hung_up_at=hung_up_at,
    )
    session.add(cycle)
    await session.commit()
    await session.refresh(cycle)
    return cycle


async def collect_cycle(
    session: AsyncSession,
    cycle: LaundryCycle,
    collected_at: datetime,
) -> LaundryCycle:
    cycle.collected_at = collected_at
    session.add(cycle)
    await session.commit()
    await session.refresh(cycle)
    return cycle
