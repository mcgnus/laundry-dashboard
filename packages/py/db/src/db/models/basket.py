from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


class Basket(SQLModel, table=True):
    __tablename__ = "baskets"

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=100)
    status: str = Field(max_length=100)
    location: str = Field(max_length=100)

    __table_args__ = (
        UniqueConstraint("name", name="uq_baskets_name"),
    )
