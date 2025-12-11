from typing import Annotated
from fastapi import Depends
from sqlalchemy.orm import Session
from src.service_layer import unit_of_work, handlers
from src.adapters import orm

def get_session():
    # This dependency can be used for read-only operations
    session = unit_of_work.DEFAULT_SESSION_FACTORY()
    try:
        yield session
    finally:
        session.close()

def get_uow():
    uow = bootstrap.bootstrap()
    try:
        yield uow
    finally:
        uow.session.close()

def get_product_service(uow: "Uow"):
    return handlers.ProductService(uow)

DBSession = Annotated[Session, Depends(get_session)]
Uow = Annotated[unit_of_work.AbstractUnitOfWork, Depends(get_uow)]
ProductService = Annotated[handlers.ProductService, Depends(get_product_service)]