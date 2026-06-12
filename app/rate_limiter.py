import time
import redis
import logging
from collections import defaultdict, deque
from fastapi import HTTPException
from app.config import settings

logger = logging.getLogger(__name__)

# Redis Client connection setup
_redis = None
try:
    if settings.redis_url:
        _redis = redis.from_url(settings.redis_url, decode_responses=True)
        _redis.ping()
        logger.info("Rate limiter connected to Redis")
except Exception as e:
    logger.warning(f"Rate limiter failed to connect to Redis, falling back to memory: {e}")
    _redis = None

# In-memory store fallback
_rate_windows: dict[str, deque] = defaultdict(deque)

def check_rate_limit(key: str):
    now = time.time()

    # Attempt Redis sliding window first
    if _redis:
        try:
            redis_key = f"rate_limit:{key}"
            pipe = _redis.pipeline()
            # Remove keys older than 1 minute (60s)
            pipe.zremrangebyscore(redis_key, 0, now - 60)
            # Count remaining items in the sorted set
            pipe.zcard(redis_key)
            # Add current request with timestamp as member and score
            # We use string of now as member to ensure uniqueness
            pipe.zadd(redis_key, {f"{now}-{key}": now})
            # Set expiry for this key to prevent memory leaks
            pipe.expire(redis_key, 60)
            
            _, count, _, _ = pipe.execute()
            
            if count >= settings.rate_limit_per_minute:
                raise HTTPException(
                    status_code=429,
                    detail=f"Rate limit exceeded: {settings.rate_limit_per_minute} req/min",
                    headers={"Retry-After": "60"},
                )
            return
        except Exception as e:
            logger.warning(f"Redis rate limiting error: {e}. Falling back to memory.")

    # Memory-based fallback sliding window
    window = _rate_windows[key]
    while window and window[0] < now - 60:
        window.popleft()
    if len(window) >= settings.rate_limit_per_minute:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded: {settings.rate_limit_per_minute} req/min",
            headers={"Retry-After": "60"},
        )
    window.append(now)
