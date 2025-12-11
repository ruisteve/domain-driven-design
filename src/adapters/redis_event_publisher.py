import json
import logging
import redis
from src import config
from src.domain import events

logger = logging.getLogger(__name__)

r = redis.Redis(**config.get_redis_host_and_port())

def publish(channel: str, event: events.Event):
    logging.debug(f"publishing: channel={channel}, event={event}")
    r.publish(channel, json.dumps(event.dict()))