from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from db.models.list_option import ListOption


async def list_options(session: AsyncSession, kind: str) -> list[ListOption]:
    result = await session.scalars(
        select(ListOption).where(ListOption.kind == kind).order_by(ListOption.name)
    )
    return list(result.all())


async def option_exists(session: AsyncSession, kind: str, name: str) -> bool:
    option_id = await session.scalar(
        select(ListOption.id).where(ListOption.kind == kind, ListOption.name == name)
    )
    return option_id is not None


async def add_option(session: AsyncSession, kind: str, name: str) -> ListOption:
    option = ListOption(kind=kind, name=name)
    session.add(option)
    await session.commit()
    await session.refresh(option)
    return option
