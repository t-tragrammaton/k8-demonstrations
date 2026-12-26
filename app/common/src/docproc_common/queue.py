import json
import logging
import uuid
from typing import Any

from redis.asyncio import Redis
from redis.exceptions import RedisError

from docproc_common.config import Settings
from docproc_common.metrics import QUEUE_DEPTH

logger = logging.getLogger(__name__)


class QueueError(Exception):
    pass


class JobQueue:
    def __init__(self, redis: Redis, settings: Settings) -> None:
        self.redis = redis
        self.settings = settings

    async def ping(self) -> None:
        try:
            pong = await self.redis.ping()
        except RedisError as exc:
            raise QueueError("redis ping failed") from exc
        if pong is not True:
            raise QueueError("redis ping returned an unexpected response")

    async def enqueue(self, job_id: uuid.UUID) -> None:
        payload = json.dumps({"job_id": str(job_id)})
        try:
            await self.redis.lpush(self.settings.job_queue_name, payload)
            await self.refresh_depth()
        except RedisError as exc:
            raise QueueError("failed to enqueue job") from exc

    async def dequeue(self, timeout: int) -> str | None:
        try:
            item = await self.redis.brpop(self.settings.job_queue_name, timeout=timeout)
            await self.refresh_depth()
        except RedisError as exc:
            raise QueueError("failed to dequeue job") from exc
        if item is None:
            return None
        _, payload = item
        if isinstance(payload, bytes):
            return payload.decode("utf-8")
        return str(payload)

    async def mark_processing(self, job_id: uuid.UUID) -> None:
        try:
            await self.redis.sadd(self.settings.job_processing_set, str(job_id))
        except RedisError as exc:
            raise QueueError("failed to mark job processing") from exc

    async def clear_processing(self, job_id: uuid.UUID) -> None:
        try:
            await self.redis.srem(self.settings.job_processing_set, str(job_id))
        except RedisError as exc:
            raise QueueError("failed to clear processing marker") from exc

    async def acquire_lock(self, job_id: uuid.UUID, owner: str) -> bool:
        key = self._lock_key(job_id)
        try:
            acquired = await self.redis.set(
                key,
                owner,
                nx=True,
                ex=self.settings.job_lock_ttl_seconds,
            )
        except RedisError as exc:
            raise QueueError("failed to acquire job lock") from exc
        return bool(acquired)

    async def release_lock(self, job_id: uuid.UUID, owner: str) -> None:
        key = self._lock_key(job_id)
        script = """
        if redis.call('GET', KEYS[1]) == ARGV[1] then
            return redis.call('DEL', KEYS[1])
        end
        return 0
        """
        try:
            await self.redis.eval(script, 1, key, owner)
        except RedisError as exc:
            raise QueueError("failed to release job lock") from exc

    async def depth(self) -> int:
        try:
            value = await self.redis.llen(self.settings.job_queue_name)
        except RedisError as exc:
            raise QueueError("failed to read queue depth") from exc
        return int(value)

    async def refresh_depth(self) -> None:
        try:
            QUEUE_DEPTH.set(await self.depth())
        except QueueError:
            logger.warning("unable to refresh queue depth metric")

    async def processing_members(self) -> set[str]:
        try:
            members = await self.redis.smembers(self.settings.job_processing_set)
        except RedisError as exc:
            raise QueueError("failed to list processing jobs") from exc
        return {m.decode("utf-8") if isinstance(m, bytes) else str(m) for m in members}

    def parse_message(self, payload: str) -> uuid.UUID:
        try:
            data: Any = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise ValueError("queue message is not valid JSON") from exc
        if not isinstance(data, dict) or "job_id" not in data:
            raise ValueError("queue message is missing job_id")
        try:
            return uuid.UUID(str(data["job_id"]))
        except ValueError as exc:
            raise ValueError("queue message job_id is not a UUID") from exc

    @staticmethod
    def _lock_key(job_id: uuid.UUID) -> str:
        return f"docproc:lock:{job_id}"


def create_redis(settings: Settings) -> Redis:
    return Redis.from_url(
        settings.redis_url,
        decode_responses=False,
        socket_connect_timeout=2,
        socket_timeout=5,
        health_check_interval=15,
        retry_on_timeout=True,
    )
