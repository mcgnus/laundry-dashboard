from datetime import datetime

from sqlalchemy import Column, DateTime
from sqlmodel import Field, SQLModel


class LaundryCycle(SQLModel, table=True):
    __tablename__ = "laundry_cycles"

    id: int | None = Field(default=None, primary_key=True)
    basket_id: int = Field(foreign_key="baskets.id", index=True)
    season: str = Field(max_length=20, index=True)
    hung_up_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    collected_at: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )
