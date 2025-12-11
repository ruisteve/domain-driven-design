from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from src.service_layer import handlers
from src.domain import model
from src.adapters import orm
from src.dependencies import ProductService, DBSession

@asynccontextmanager
async def lifespan(app: FastAPI):
    orm.start_mappers()
    yield

app = FastAPI(lifespan=lifespan)

class OrderLine(BaseModel):
    order_id: str
    sku: str
    qty: int

class Batch(BaseModel):
    ref: str
    sku: str
    qty: int
    eta: str | None = None

@app.get("/products/{sku}")
def get_product(sku: str, session: DBSession):
    product = handlers.get_product_read_model(sku, session)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product

@app.post("/allocate", status_code=202)
def allocate_endpoint(line: OrderLine, service: ProductService):
    try:
        batchref = service.allocate(line.order_id, line.sku, line.qty)
        return {"batchref": batchref}
    except (model.OutOfStock, handlers.InvalidSku) as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/batches", status_code=201)
def add_batch_endpoint(batch: Batch, service: ProductService):
    service.add_batch(batch.ref, batch.sku, batch.qty, batch.eta)
    return {"message": "Batch added"}