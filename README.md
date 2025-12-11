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
-   **Characteristics:** Services are stateless and their methods should focus on domain operations, not technical ones. In our implementation, we use a `ProductService` class to group related use cases.

```python
# In src/service_layer/handlers.py
class ProductService:
    def __init__(self, uow: unit_of_work.AbstractUnitOfWork):
        self.uow = uow

    def allocate(self, order_id: str, sku: str, qty: int) -> str:
        # ... implementation ...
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
├── domain/
│   ├── model.py             # Aggregates, Entities, Value Objects
│   ├── events.py            # Domain Events
│   └── commands.py          # Command objects (data-only)
│
├── adapters/
│   ├── repository.py        # Repository pattern implementation
│   ├── orm.py               # SQLAlchemy ORM mapping
│   └── redis_event_publisher.py # Publishes events to Redis
│
├── service_layer/
│   ├── handlers.py          # Use case implementations & event handlers
│   ├── unit_of_work.py      # Unit of Work pattern for transactions
│   └── messagebus.py        # Dispatches events to handlers
│
├── entrypoints/
│   ├── fastapi_app.py       # FastAPI application
│   └── consumer.py          # Listens for and handles events from Redis
│
├── bootstrap.py             # Wires up the application dependencies
└── config.py                # Configuration settings
```

### 2. Implementation Highlights

Here is a simplified look at the key structural components of our refined architecture.

#### Service Layer (`src/service_layer/handlers.py`)
The `ProductService` orchestrates the use cases. It uses the Unit of Work to manage transactions and does not know about the message bus.

```python
# src/service_layer/handlers.py

class ProductService:
    def __init__(self, uow: unit_of_work.AbstractUnitOfWork):
        self.uow = uow

    def allocate(self, order_id: str, sku: str, qty: int) -> str:
        line = model.OrderLine(order_id, sku, qty)
        with self.uow:
            product = self.uow.products.get(sku=line.sku)
            batchref = product.allocate(line) # This creates domain events
            self.uow.commit() # UoW publishes events on commit
            return batchref
```

#### Unit of Work (`src/service_layer/unit_of_work.py`)
The Unit of Work is now responsible for publishing events to the message bus *after* a successful commit, ensuring transactional integrity.

```python
# src/service_layer/unit_of_work.py

class SqlAlchemyUnitOfWork(AbstractUnitOfWork):
    def __init__(self, session_factory, bus: messagebus.MessageBus):
        self.session_factory = session_factory
        self.bus = bus

    def commit(self):
        self.session.commit()
        self.publish_events()

    def publish_events(self):
        for product in self.products.seen:
            while product.events:
                self.bus.handle(product.events.pop(0))
```

#### Message Bus (`src/service_layer/messagebus.py`)
The message bus is now simpler. It only handles events and dispatches them to the appropriate handlers.

```python
# src/service_layer/messagebus.py

class MessageBus:
    def __init__(self, uow, event_handlers):
        self.uow = uow
        self.event_handlers = event_handlers

    def handle(self, event: events.Event):
        for handler in self.event_handlers[type(event)]:
            handler(event)
```

#### Entrypoints (`fastapi_app.py` and `consumer.py`)
The API (`fastapi_app.py`) interacts with the `ProductService`, while the `consumer.py` runs in a separate process, listening for events published to Redis.

```python
# src/entrypoints/fastapi_app.py
@app.post("/allocate", status_code=202)
def allocate_endpoint(line: OrderLine, service: ProductService):
    batchref = service.allocate(line.order_id, line.sku, line.qty)
    return {"batchref": batchref}

# src/entrypoints/consumer.py
def handle_out_of_stock(event: events.OutOfStock):
    print(f"Out of stock event received for SKU: {event.sku}")
```