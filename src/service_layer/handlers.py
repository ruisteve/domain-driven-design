from sqlalchemy.orm import Session
from src.domain import model, events
from src.service_layer import unit_of_work
from src.adapters import repository, redis_event_publisher

class InvalidSku(Exception):
    pass

class ProductService:
    def __init__(self, uow: unit_of_work.AbstractUnitOfWork):
        self.uow = uow

    def allocate(self, order_id: str, sku: str, qty: int) -> str:
        line = model.OrderLine(order_id, sku, qty)
        with self.uow:
            product = self.uow.products.get(sku=line.sku)
            if product is None:
                raise InvalidSku(f"Invalid sku {line.sku}")
            batchref = product.allocate(line)
            self.uow.commit()
            return batchref

    def add_batch(self, ref: str, sku: str, qty: int, eta: str | None):
        with self.uow:
            product = self.uow.products.get(sku=sku)
            if product is None:
                product = model.Product(sku, batches=[])
                self.uow.products.add(product)
            product.batches.append(model.Batch(ref, sku, qty, eta))
            self.uow.commit()

def send_out_of_stock_notification(event: events.OutOfStock):
    redis_event_publisher.publish("out_of_stock", event)

def get_product_read_model(sku: str, session: Session) -> dict:
    repo = repository.SqlAlchemyProductRepository(session)
    product = repo.get(sku=sku)
    if not product:
        return None
    return {
        "sku": product.sku,
        "batches": [
            {"ref": b.reference, "qty": b.available_quantity}
            for b in product.batches
        ]
    }

EVENT_HANDLERS = {
    events.OutOfStock: [send_out_of_stock_notification],
}