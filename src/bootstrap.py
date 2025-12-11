from __future__ import annotations
from src.adapters import orm
from src.service_layer import unit_of_work, messagebus, handlers

def bootstrap(
    start_orm: bool = True,
) -> unit_of_work.AbstractUnitOfWork:

    if start_orm:
        orm.start_mappers()

    bus = messagebus.MessageBus(
        uow=None,  # The UoW is now responsible for the bus
        event_handlers=handlers.EVENT_HANDLERS,
        command_handlers={}, # No commands in this simplified architecture
    )
    uow = unit_of_work.SqlAlchemyUnitOfWork(bus=bus)
    return uow