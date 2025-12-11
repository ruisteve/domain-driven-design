import json
import redis
from src import config
from src.domain import events

r = redis.Redis(**config.get_redis_host_and_port())

def main():
    pubsub = r.pubsub()
    pubsub.subscribe("out_of_stock")

    for message in pubsub.listen():
        if message["type"] == "message":
            event_data = json.loads(message["data"])
            event = events.OutOfStock(**event_data)
            handle_out_of_stock(event)

def handle_out_of_stock(event: events.OutOfStock):
    print(f"Out of stock event received for SKU: {event.sku}")
    # Here you would typically send an email, a notification, etc.

if __name__ == "__main__":
    main()