# The Ultimate Guide to Domain-Driven Design in Python

This repository provides a comprehensive, production-ready guide to implementing Domain-Driven Design (DDD) in Python. It covers everything from the core tactical patterns to advanced architectural concepts, complete with a full-fledged FastAPI implementation.

This guide is opinionated and follows the principles of Clean Architecture and Event-Driven Design to create a system that is scalable, maintainable, and aligned with business goals.

## Table of Contents

1.  **Introduction to DDD**
    *   Why DDD?
    *   Core Concepts: Ubiquitous Language, Bounded Context
2.  **Part 1: The Building Blocks (Tactical DDD)**
    *   Value Objects
    *   Entities
    *   Aggregates & Aggregate Roots
    *   Domain Events
3.  **Part 2: Architectural Patterns**
    *   The Repository Pattern
    *   The Unit of Work Pattern
    *   Domain Services
4.  **Part 3: Event-Driven Architecture**
    *   Commands vs. Events
    *   The Message Bus
    *   Event Sourcing (Conceptual Overview)
5.  **Part 4: Advanced Integration Patterns**
    *   CQRS (Command-Query Responsibility Segregation)
    *   Communicating Between Bounded Contexts
6.  **Part 5: A Production-Ready FastAPI Implementation**
    *   Project Structure
    *   Domain Layer
    *   Adapter Layer (Infrastructure)
    *   Service Layer
    *   Entrypoint Layer (FastAPI)
    *   Bootstrapping and Dependency Injection
6.  **Part 6: Testing Strategy**
    *   Unit Tests
    *   Integration Tests
    *   Functional Tests
    *   End-to-End (E2E) Tests
7.  **Part 7: Configuration and Dependencies**
    *   Environment Variables
    *   Dependency Management
8.  **Part 8: How to Run the Application and Tests**
    *   Running the Application
    *   Running the Tests

---

## Introduction to DDD

### Why DDD?

Domain-Driven Design is not just a set of patterns; it's a philosophy that places the **business domain** at the heart of the software. Instead of focusing on technology (like databases or frameworks), we focus on modeling the real-world business processes and rules.

**Benefits:**
-   **Clearer Communication:** Developers and domain experts share a common language (the Ubiquitous Language).
-   **Reduced Complexity:** The domain model provides a clear, explicit representation of business logic.
-   **Increased Flexibility:** A well-designed domain is decoupled from infrastructure, making it easier to adapt to change.

### Core Concepts

#### Ubiquitous Language

This is a shared, rigorous language developed by the team (developers, domain experts, stakeholders) to talk about the domain. This language is used in all communication, from conversations to the code itself (class names, methods, variables).

#### Bounded Context

A Bounded Context is a clear boundary within which a specific domain model is defined and consistent. Different Bounded Contexts may have different models of the same concept (e.g., a "Product" in the Sales context is different from a "Product" in the Inventory context).

---

## Part 1: The Building Blocks (Tactical DDD)

These are the fundamental patterns used to build a rich, expressive domain model.

### 1. Value Objects

Immutable objects defined by their attributes, not an identity. They are used to measure, quantify, or describe things in the domain.

-   **Characteristics:** Immutable, no identity, compared by their attributes.
-   **Use Cases:** Money, Dates, Coordinates, Quantities.

```python
# Use Pydantic for robust, self-validating Value Objects
from pydantic import BaseModel, constr, conint

class Sku(BaseModel):
    value: constr(min_length=1, max_length=50)

    class Config:
        frozen = True

class Quantity(BaseModel):
    value: conint(ge=0)

    class Config:
        frozen = True

class OrderLine(BaseModel):
    order_id: str
    sku: Sku
    qty: Quantity

    class Config:
        frozen = True
```

### 2. Entities

Objects with a distinct identity that persists over time. Their attributes can change, but the identity remains the same.

-   **Characteristics:** Have a unique ID, are mutable, and equality is checked via ID.
-   **Use Cases:** Core business actors (Users, Products, Orders).

```python
import uuid

class Batch:
    def __init__(self, ref: str, sku: Sku, qty: Quantity):
        self.reference = ref  # The Identity
        self.sku = sku
        self._purchased_quantity = qty
        self._allocations = set()

    @property
    def allocated_quantity(self) -> int:
        return sum(line.qty.value for line in self._allocations)

    @property
    def available_quantity(self) -> int:
        return self._purchased_quantity.value - self.allocated_quantity

    def can_allocate(self, line: OrderLine) -> bool:
        return self.sku == line.sku and self.available_quantity >= line.qty.value

    def allocate(self, line: OrderLine):
        if self.can_allocate(line):
            self._allocations.add(line)

    def __eq__(self, other):
        if not isinstance(other, Batch):
            return False
        return self.reference == other.reference

    def __hash__(self):
        return hash(self.reference)
```

### 3. Aggregates & Aggregate Roots

An Aggregate is a cluster of associated objects that we treat as a single unit for data changes. The **Aggregate Root** is a specific entity within the aggregate that acts as the sole entry point for any modifications.

-   **Rule:** External objects can only hold a reference to the Aggregate Root. Any operations must go through the Root, which enforces the business rules (invariants).

```python
from typing import List

# The Product is the Aggregate Root for a collection of Batches
class Product:
    def __init__(self, sku: Sku, batches: List[Batch], version: int = 0):
        self.sku = sku
        self.batches = batches
        self.version = version
        self.events = []  # To hold domain events

    def allocate(self, line: OrderLine) -> str:
        # The Aggregate Root enforces the business rules
        try:
            batch = next(
                b for b in sorted(self.batches) if b.can_allocate(line)
            )
            batch.allocate(line)
            self.version += 1
            # self.events.append(events.Allocated(...)) # Example event
            return batch.reference
        except StopIteration:
            # self.events.append(events.OutOfStock(line.sku))
            raise ValueError(f"Out of stock for SKU {line.sku.value}")

```

### 4. Domain Events

A Domain Event is an object that represents "something that happened" in the domain. They are always named in the past tense.

-   **Purpose:** To decouple different parts of the domain. When one part of the domain changes, it can raise an event, and other parts can react to it without being tightly coupled.

```python
from dataclasses import dataclass

class Event:
    pass

@dataclass
class OutOfStock(Event):
    sku: str

@dataclass
class Allocated(Event):
    order_id: str
    sku: str
    qty: int
    batch_ref: str
```
---

## Part 2: Architectural Patterns

These patterns provide a structure for organizing the application, ensuring a clean separation between the domain logic and infrastructure concerns.

### 1. The Repository Pattern

The Repository pattern provides an abstraction over the data store, giving the illusion of an in-memory collection of domain objects. This decouples the domain model from the persistence mechanism.

-   **Purpose:** To isolate the domain layer from the details of the database.
-   **Implementation:** An abstract base class defines the repository interface in the domain layer, while the concrete implementation (e.g., for SQLAlchemy) resides in the adapter layer.

```python
# In domain layer
import abc
from . import model

class AbstractProductRepository(abc.ABC):
    @abc.abstractmethod
    def add(self, product: model.Product):
        raise NotImplementedError

    @abc.abstractmethod
    def get(self, sku: str) -> model.Product:
        raise NotImplementedError

# In adapter layer
class SqlAlchemyProductRepository(AbstractProductRepository):
    def __init__(self, session):
        self.session = session

    def add(self, product):
        self.session.add(product)

    def get(self, sku):
        return self.session.query(model.Product).filter_by(sku=sku).first()
```

### 2. The Unit of Work Pattern

The Unit of Work pattern manages transactions. It keeps track of all the objects that have been modified during a business transaction and coordinates the writing out of these changes to the database.

-   **Purpose:** To ensure that all changes within a single business operation are either committed together or rolled back, maintaining data consistency.
-   **Implementation:** Often implemented as a context manager (`with` statement) in Python.

```python
# In service_layer/unit_of_work.py
import abc
from src.adapters import repository
from src import config

class AbstractUnitOfWork(abc.ABC):
    products: repository.AbstractProductRepository

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.rollback()

    @abc.abstractmethod
    def commit(self):
        raise NotImplementedError

    @abc.abstractmethod
    def rollback(self):
        raise NotImplementedError
```

### 3. Domain Services

When a piece of domain logic doesn't naturally fit within an Entity or Value Object, we can use a Domain Service.

-   **Purpose:** To encapsulate domain logic that involves multiple entities or is not a direct responsibility of a single object.
-   **Characteristics:** Services are stateless and their methods should focus on domain operations, not technical ones.

```python
# Example: A service to calculate the total price of an order
from . import model

class PricingService:
    def calculate_total_price(self, order: model.Order) -> float:
        # Complex pricing logic that involves multiple products
        ...
```
---
## Part 3: Event-Driven Architecture

An event-driven architecture allows us to build more decoupled, responsive, and scalable systems.

### 1. Commands vs. Events

-   **Commands:** A message that represents a request to perform an action. It is named with an imperative verb (e.g., `AllocateStock`). A command should have exactly one handler.
-   **Events:** A message that represents something that has happened. It is named with a past-tense verb (e.g., `StockAllocated`). An event can have zero or many handlers.

### 2. The Message Bus

The Message Bus is the central component that dispatches messages (Commands and Events) to their respective handlers.

-   **Purpose:** To decouple the sender of a message from its receiver.
-   **Implementation:** The bus takes a message, looks up the appropriate handler(s), and invokes them.

```python
# In service_layer/messagebus.py
from typing import Dict, Type, List, Callable

class MessageBus:
    def __init__(
        self,
        uow: AbstractUnitOfWork,
        event_handlers: Dict[Type[Event], List[Callable]],
        command_handlers: Dict[Type[Command], Callable],
    ):
        self.uow = uow
        self.event_handlers = event_handlers
        self.command_handlers = command_handlers

    def handle(self, message: Message):
        self.queue = [message]
        while self.queue:
            message = self.queue.pop(0)
            if isinstance(message, Event):
                self.handle_event(message)
            elif isinstance(message, Command):
                self.handle_command(message)

    def handle_event(self, event: Event):
        for handler in self.event_handlers[type(event)]:
            handler(event)
            self.queue.extend(self.uow.collect_new_events())

    def handle_command(self, command: Command):
        handler = self.command_handlers[type(command)]
        handler(command)
        self.queue.extend(self.uow.collect_new_events())

```

### 3. Event Sourcing (Conceptual Overview)

Event Sourcing is a more advanced pattern where we store the full series of events that have happened to an aggregate, rather than just its current state.

-   **Benefits:** Provides a full audit log, allows for replaying events to reconstruct state, and can be a powerful tool for debugging and analytics.
-   **Note:** This is a complex pattern and is not implemented in the example, but it's a key concept in advanced DDD.
---
## Part 4: Advanced Integration Patterns

### 1. CQRS (Command-Query Responsibility Segregation)

CQRS is a pattern that separates the model for writing data (the "write model") from the model for reading data (the "read model").

-   **Write Model:** The rich domain model with aggregates, entities, and business logic. Used for handling commands and ensuring data consistency.
-   **Read Model:** A simplified, denormalized model optimized for querying. Often, this can be as simple as raw SQL queries against the database.

```python
# Write side (using the domain model)
def allocate_stock(command: AllocateStock, uow: AbstractUnitOfWork):
    with uow:
        product = uow.products.get(command.sku)
        product.allocate(command.qty)
        uow.commit()

# Read side (optimized for querying)
def get_product_availability(sku: str, db_session) -> dict:
    # Raw SQL for performance
    result = db_session.execute(
        "SELECT available_quantity FROM stock WHERE sku = :sku",
        dict(sku=sku)
    ).first()
    return dict(result)
```

### 2. Communicating Between Bounded Contexts

When different parts of the system (Bounded Contexts) need to communicate, we can use events.

-   **Pattern:** One context publishes an event (e.g., `OrderPlaced`), and another context subscribes to this event to perform its own actions (e.g., `ShipOrder`).
-   **Implementation:** This is often done using a message broker like RabbitMQ or Kafka.

---
## Part 5: A Production-Ready FastAPI Implementation

This section provides a complete, working example of the "Allocation" service, following the principles discussed.

### 1. Project Structure

We organize the code by architectural layers to enforce separation of concerns.

```
src/
├── domain/                  # PURE LOGIC (No database, no API imports)
│   ├── model.py             # Aggregates, Entities, Value Objects
│   └── events.py            # Domain Events
│
├── adapters/                # INFRASTRUCTURE (The "plumbing")
│   ├── repository.py        # Abstract & SQL/ORM Implementation
│   ├── orm.py               # SQLAlchemy mapping configuration
│   └── redis_event_publisher.py # Example of an external event publisher
│
├── service_layer/           # ORCHESTRATION (The "glue")
│   ├── unit_of_work.py      # Transaction management
│   ├── messagebus.py        # Routes Commands/Events to Handlers
│   └── handlers.py          # The use case implementations
│
├── entrypoints/             # THE EDGE (Inputs)
│   ├── fastapi_app.py       # FastAPI Application
│   └── consumer.py          # Example external event consumer
│
├── bootstrap.py             # CONFIGURATION (Dependency Injection)
└── config.py                # Environment variables
```

### 2. Full Implementation Example

Here is a more detailed look at the key files in the implementation.

#### `src/domain/model.py`

```python
# (Includes the Product, Batch, and OrderLine classes from Part 1)
# The domain model is pure and has no external dependencies.
```

#### `src/adapters/repository.py`

```python
import abc
from src.domain import model

class AbstractProductRepository(abc.ABC):
    @abc.abstractmethod
    def add(self, product: model.Product):
        raise NotImplementedError

    @abc.abstractmethod
    def get(self, sku: str) -> model.Product:
        raise NotImplementedError

class SqlAlchemyProductRepository(AbstractProductRepository):
    def __init__(self, session):
        self.session = session

    def add(self, product):
        self.session.add(product)

    def get(self, sku):
        return self.session.query(model.Product).filter_by(sku=sku).first()
```

#### `src/service_layer/unit_of_work.py`

```python
import abc
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.adapters import repository
from src import config

class AbstractUnitOfWork(abc.ABC):
    products: repository.AbstractProductRepository

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.rollback()

    def collect_new_events(self):
        for product in self.products.seen:
            while product.events:
                yield product.events.pop(0)

    @abc.abstractmethod
    def commit(self):
        raise NotImplementedError

    @abc.abstractmethod
    def rollback(self):
        raise NotImplementedError

class SqlAlchemyUnitOfWork(AbstractUnitOfWork):
    def __init__(self, session_factory=None):
        self.session_factory = session_factory or sessionmaker(bind=create_engine(config.get_postgres_uri()))

    def __enter__(self):
        self.session = self.session_factory()
        self.products = repository.SqlAlchemyProductRepository(self.session)
        return super().__enter__()

    def __exit__(self, *args):
        super().__exit__(*args)
        self.session.close()

    def commit(self):
        self.session.commit()

    def rollback(self):
        self.session.rollback()
```

#### `src/service_layer/handlers.py`

```python
from src.domain import model, events
from src.service_layer import unit_of_work

class InvalidSku(Exception):
    pass

def allocate(
    order_id: str, sku: str, qty: int,
    uow: unit_of_work.AbstractUnitOfWork,
) -> str:
    line = model.OrderLine(order_id, sku, qty)
    with uow:
        product = uow.products.get(sku=line.sku)
        if product is None:
            raise InvalidSku(f"Invalid sku {line.sku}")
        batchref = product.allocate(line)
        uow.commit()
        return batchref

# Example of an event handler
def send_out_of_stock_notification(
    event: events.OutOfStock,
    # In a real app, this would be an abstract email/notification service
    notifications: "AbstractNotifications",
):
    notifications.send("stock@made.com", f"Out of stock for {event.sku}")
```

#### `src/entrypoints/fastapi_app.py`

```python
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from src.service_layer import handlers, unit_of_work
from src.domain import model

app = FastAPI()

class OrderLine(BaseModel):
    order_id: str
    sku: str
    qty: int

@app.post("/allocate", status_code=202)
def allocate_endpoint(line: OrderLine):
    try:
        uow = unit_of_work.SqlAlchemyUnitOfWork()
        batchref = handlers.allocate(line.order_id, line.sku, line.qty, uow)
        return {"batchref": batchref}
    except (model.OutOfStock, handlers.InvalidSku) as e:
        raise HTTPException(status_code=400, detail=str(e))
---

## Part 6: Testing Strategy

Testing is a critical part of a DDD application. The layered architecture makes the system highly testable.

### 1. Unit Tests

-   **Target:** The Domain Layer (`domain/`).
-   **Characteristics:** These tests are fast, isolated, and have no external dependencies (no database, no network). They verify that the core business logic in your entities and value objects is correct.

```python
# tests/unit/test_product.py
from src.domain import model

def test_product_allocation_reduces_availability():
    batch = model.Batch("batch-001", "SMALL-TABLE", qty=20)
    product = model.Product(sku="SMALL-TABLE", batches=[batch])
    line = model.OrderLine("order-ref", "SMALL-TABLE", 2)

    product.allocate(line)

    assert batch.available_quantity == 18
```

### 2. Integration Tests

-   **Target:** The Service Layer and Adapter Layer (`service_layer/` and `adapters/`).
-   **Characteristics:** These tests verify that our application services work correctly with the infrastructure, like the database. They are slower than unit tests as they involve real infrastructure components.

```python
# tests/integration/test_repository.py
def test_repository_can_save_a_batch(session):
    batch = model.Batch("batch-001", "GENERIC-SOFA", 100)

    repo = repository.SqlAlchemyProductRepository(session)
    repo.add(batch)
    session.commit()

    rows = list(session.execute('SELECT reference, sku, _purchased_quantity FROM "batches"'))
    assert rows == [("batch-001", "GENERIC-SOFA", 100)]
```

### 3. Functional Tests

-   **Target:** The Service Layer handlers (`service_layer/handlers.py`).
-   **Characteristics:** These tests are designed to check the behavior of our application's features or use cases. They test the service layer in isolation from the web entrypoint but with a real database. This gives us high confidence that our business logic is correct without the overhead of HTTP requests.

```python
# tests/functional/test_services.py
def test_allocate_returns_allocation(session):
    uow = unit_of_work.SqlAlchemyUnitOfWork(session)
    handlers.add_batch("batch-001", "LARGE-MIRROR", 100, uow)
    result = handlers.allocate("order-001", "LARGE-MIRROR", 10, uow)
    assert result == "batch-001"
```

### 4. End-to-End (E2E) Tests

-   **Target:** The Entrypoint Layer (`entrypoints/`).
-   **Characteristics:** These tests drive the application through its UI (in this case, the FastAPI HTTP endpoints). They are the slowest and most brittle but provide the highest confidence that the system works as a whole. **Crucially, E2E tests should run against a real, isolated test database, not a mock.** This ensures that we are testing the full integration of our application with its infrastructure.

```python
# tests/e2e/test_api.py
import pytest
from fastapi.testclient import TestClient
from src.entrypoints.fastapi_app import app

client = TestClient(app)

def test_happy_path_returns_202_and_batch_ref():
    response = client.post(
        "/allocate",
        json={"order_id": "order-123", "sku": "GENERIC-SOFA", "qty": 10},
    )
    assert response.status_code == 202
    assert "batchref" in response.json()
```
---
## Part 7: Configuration and Dependencies

### 1. Environment Variables

We use a `config.py` module to fetch configuration from environment variables. This is a best practice for separating configuration from code. For local development, you can use a `.env` file.

**`.env` file example:**
```
POSTGRES_USER=user
POSTGRES_PASSWORD=password
POSTGRES_DB=allocations
POSTGRES_HOST=localhost
```

### 2. Dependency Management

All Python dependencies should be listed in a `requirements.txt` file.

**`requirements.txt`:**
```
fastapi
uvicorn
sqlalchemy
psycopg2-binary
python-dotenv
pydantic
```
---
## Part 8: How to Run the Application and Tests

### 1. Running the Application

1.  **Set up the environment:**
    ```bash
    python3 -m venv .venv
    source .venv/bin/activate
    ```
2.  **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```
3.  **Run the FastAPI server:**
    ```bash
    uvicorn src.entrypoints.fastapi_app:app --reload
    ```

### 2. Running the Tests

We use `pytest` to run our tests.

1.  **Install testing dependencies:**
    ```bash
    pip install pytest
    ```
2.  **Run the test suite:**
    ```bash
    pytest
    ```