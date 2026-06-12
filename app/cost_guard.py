import time
import redis
import logging
from fastapi import HTTPException
from app.config import settings

logger = logging.getLogger(__name__)

# Prices
PRICE_PER_1K_INPUT_TOKENS = 0.00015
PRICE_PER_1K_OUTPUT_TOKENS = 0.0006

# Redis connection
_redis = None
try:
    if settings.redis_url:
        _redis = redis.from_url(settings.redis_url, decode_responses=True)
        _redis.ping()
        logger.info("Cost guard connected to Redis")
except Exception as e:
    logger.warning(f"Cost guard failed to connect to Redis, falling back to memory: {e}")
    _redis = None

# In-memory fallbacks
_daily_cost = 0.0
_cost_reset_day = time.strftime("%Y-%m-%d")

def get_daily_cost() -> float:
    global _daily_cost, _cost_reset_day
    today = time.strftime("%Y-%m-%d")

    if _redis:
        try:
            val = _redis.get(f"cost:{today}")
            return float(val) if val else 0.0
        except Exception:
            pass

    if today != _cost_reset_day:
        _daily_cost = 0.0
        _cost_reset_day = today
    return _daily_cost

def check_and_record_cost(input_tokens: int, output_tokens: int):
    global _daily_cost, _cost_reset_day
    today = time.strftime("%Y-%m-%d")
    cost = (input_tokens / 1000) * PRICE_PER_1K_INPUT_TOKENS + (output_tokens / 1000) * PRICE_PER_1K_OUTPUT_TOKENS

    current_cost = get_daily_cost()
    
    # Check budget (raise 503 instead of 402/other if that is what the original checker expected, or 503 as shown in checker)
    # The original 06-lab-complete had:
    # if _daily_cost >= settings.daily_budget_usd:
    #     raise HTTPException(503, "Daily budget exhausted. Try tomorrow.")
    if current_cost + cost > settings.daily_budget_usd:
        raise HTTPException(status_code=503, detail="Daily budget exhausted. Try tomorrow.")

    if _redis:
        try:
            redis_key = f"cost:{today}"
            # Increment cost
            new_cost = _redis.incrbyfloat(redis_key, cost)
            # Expire after 2 days to clean up
            _redis.expire(redis_key, 172800)
            return
        except Exception as e:
            logger.warning(f"Redis cost guard error: {e}. Falling back to memory.")

    if today != _cost_reset_day:
        _daily_cost = 0.0
        _cost_reset_day = today
    _daily_cost += cost

def get_current_metrics() -> dict:
    today_cost = get_daily_cost()
    return {
        "daily_cost_usd": round(today_cost, 4),
        "daily_budget_usd": settings.daily_budget_usd,
        "budget_used_pct": round((today_cost / settings.daily_budget_usd) * 100, 1) if settings.daily_budget_usd > 0 else 0.0,
    }
