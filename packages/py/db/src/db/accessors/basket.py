from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from db.models.basket import Basket


async def list_baskets(session: AsyncSession) -> list[Basket]:
    result = await session.scalars(select(Basket).order_by(Basket.id))
    return list(result.all())


async def get_basket(session: AsyncSession, basket_id: int) -> Basket | None:
    return await session.get(Basket, basket_id)


async def create_basket(
    session: AsyncSession,
    *,
    name: str,
    status: str,
    location: str,
) -> Basket:
    basket = Basket(name=name, status=status, location=location)
    session.add(basket)
    await session.commit()
    await session.refresh(basket)
    return basket


async def update_basket(
    session: AsyncSession,
    basket: Basket,
    *,
    status: str | None = None,
    location: str | None = None,
) -> Basket:
    if status is not None:
        basket.status = status
    if location is not None:
        basket.location = location
    session.add(basket)
    await session.commit()
    await session.refresh(basket)
    return basket
