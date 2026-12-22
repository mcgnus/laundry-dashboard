from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


class ListOption(SQLModel, table=True):
    __tablename__ = "list_options"

    id: int | None = Field(default=None, primary_key=True)
    kind: str = Field(max_length=40, index=True)
    name: str = Field(max_length=100)

    __table_args__ = (
        UniqueConstraint("kind", "name", name="uq_list_options_kind_name"),
    )
