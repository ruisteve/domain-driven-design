from pydantic import BaseModel

class Command(BaseModel):
    pass

class Allocate(Command):
    order_id: str
    sku: str
    qty: int

class CreateBatch(Command):
    ref: str
    sku: str
    qty: int
    eta: str | None = None