from __future__ import annotations
from typing import List, Set
from pydantic import BaseModel, constr, conint
from src.domain import events

# Value Objects using Pydantic for validation
class Sku(BaseModel):
    value: constr(min_length=1, max_length=50)

    class Config:
        frozen = True

class Quantity(BaseModel):
    value: conint(ge=1) # Quantity should be at least 1

    class Config:
        frozen = True

class OrderLine(BaseModel):
    order_id: str
    sku: str
    qty: int

    class Config:
        frozen = True # Value objects are immutable

# Entity
class Batch:
    def __init__(self, ref: str, sku: str, qty: int, eta: date | None = None):
        self.reference = ref
        self.sku = sku
        self.eta = eta
        self._purchased_quantity = qty
        self._allocations: Set[OrderLine] = set()

    def allocate(self, line: OrderLine):
        if self.can_allocate(line):
            self._allocations.add(line)

    def deallocate(self, line: OrderLine):
        if line in self._allocations:
            self._allocations.remove(line)

    @property
    def allocated_quantity(self) -> int:
        return sum(line.qty for line in self._allocations)

    @property
    def available_quantity(self) -> int:
        return self._purchased_quantity - self.allocated_quantity

    def can_allocate(self, line: OrderLine) -> bool:
        return self.sku == line.sku and self.available_quantity >= line.qty

    def __eq__(self, other):
        if not isinstance(other, Batch):
            return False
        return other.reference == self.reference

    def __hash__(self):
        return hash(self.reference)

    def __gt__(self, other):
        if self.eta is None:
            return False
        if other.eta is None:
            return True
        return self.eta > other.eta

# Aggregate Root
class Product:
    def __init__(self, sku: str, batches: List[Batch], version_number: int = 0):
        self.sku = sku
        self.batches = batches
        self.version_number = version_number
        self.events = []

    def allocate(self, line: OrderLine) -> str:
        try:
            batch = next(
                b for b in sorted(self.batches) if b.can_allocate(line)
            )
            batch.allocate(line)
            self.version_number += 1
            self.events.append(
                events.Allocated(
                    order_id=line.order_id,
                    sku=line.sku,
                    qty=line.qty,
                    batch_ref=batch.reference,
                )
            )
            return batch.reference
        except StopIteration:
            self.events.append(events.OutOfStock(sku=line.sku))
            return None