from sqlmodel import Field, SQLModel


class WasherState(SQLModel, table=True):
    __tablename__ = "washer_states"

    id: int = Field(default=1, primary_key=True)
    status: str = Field(max_length=100)
