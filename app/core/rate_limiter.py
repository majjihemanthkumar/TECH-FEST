"""
Rate Limiting & Brute-Force Protection Module (In-Process Mode)
Enforces bounded login attempts, IP tracking, and temporary lockouts
for single-worker staging/production mode.

ARCHITECTURAL NOTE:
- Stores failure timestamps and lockout expirations in process memory.
- Unified and reliable under single-worker execution (UVICORN_WORKERS=1).
- For multi-worker distributed clusters, replace with Redis INCR/EXPIRE operations.
"""
import time
from typing import Dict, Tuple
from fastapi import HTTPException, status
from app.core.config import settings

# Thread-safe in-memory rate tracker: key -> (failure_count, first_attempt_time, lockout_until)
_login_failures: Dict[str, Tuple[int, float, float]] = {}
# Thread-safe in-memory public rate tracker: client_ip -> list of request timestamps
_public_requests: Dict[str, list[float]] = {}


class RateLimiter:
    @staticmethod
    def record_login_attempt(key: str, success: bool):
        now = time.time()
        if success:
            # Clear failure record on successful authentication
            _login_failures.pop(key, None)
            return

        failures, first_attempt, lockout_until = _login_failures.get(key, (0, now, 0.0))
        
        # If previous lockout has expired, reset window
        if lockout_until > 0 and now >= lockout_until:
            failures = 0
            first_attempt = now
            lockout_until = 0.0

        failures += 1
        lockout_duration = settings.LOGIN_LOCKOUT_MINUTES * 60

        if failures >= settings.MAX_LOGIN_ATTEMPTS:
            lockout_until = now + lockout_duration

        _login_failures[key] = (failures, first_attempt, lockout_until)

    @staticmethod
    def check_login_rate_limit(key: str):
        now = time.time()
        record = _login_failures.get(key)
        if not record:
            return

        failures, first_attempt, lockout_until = record
        if lockout_until > 0:
            if now < lockout_until:
                remaining_sec = int(lockout_until - now)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Too many failed login attempts. Account temporarily locked. Please try again in {remaining_sec} seconds.",
                    headers={"Retry-After": str(remaining_sec)},
                )
            else:
                # Lockout expired
                _login_failures.pop(key, None)

    @staticmethod
    def check_public_rate_limit(client_ip: str, limit: int = 60, window_seconds: int = 60):
        """
        Public endpoint anti-scraping rate limiter (Report v1.2 §9.3, DEC-018).
        Enforces maximum `limit` requests per `window_seconds` per IP address.
        """
        now = time.time()
        # Clean expired timestamps
        timestamps = _public_requests.get(client_ip, [])
        valid_timestamps = [t for t in timestamps if now - t < window_seconds]

        if len(valid_timestamps) >= limit:
            oldest = valid_timestamps[0]
            retry_after = max(1, int(window_seconds - (now - oldest)))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Public request rate limit exceeded (max {limit} req/min). Please try again in {retry_after} seconds.",
                headers={"Retry-After": str(retry_after)},
            )

        valid_timestamps.append(now)
        _public_requests[client_ip] = valid_timestamps

    @staticmethod
    def reset_rate_limits():
        """Reset rate limiter state (used in testing)."""
        _login_failures.clear()
        _public_requests.clear()
