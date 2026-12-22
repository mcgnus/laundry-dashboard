from sqlalchemy.ext.asyncio import AsyncSession

from db.models.washer_state import WasherState


async def get_washer_state(session: AsyncSession) -> WasherState | None:
    return await session.get(WasherState, 1)


async def set_washer_status(session: AsyncSession, status: str) -> WasherState:
    state = await session.get(WasherState, 1)
    if state is None:
        state = WasherState(id=1, status=status)
    else:
        state.status = status
    session.add(state)
    await session.commit()
    await session.refresh(state)
    return state
