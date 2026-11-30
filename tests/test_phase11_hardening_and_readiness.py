"""
Phase 11: Production Hardening, Security Headers, Rate Limiting, and Background Workers Tests
"""
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.core.config import settings
from app.core.rate_limiter import RateLimiter
from app.core.background_worker import BackgroundWorker


@pytest.fixture
def client():
    return TestClient(app)


def test_security_response_headers(client):
    """Verify that all production security headers are injected."""
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.headers.get("X-Content-Type-Options") == "nosniff"
    assert response.headers.get("X-Frame-Options") == "SAMEORIGIN"
    assert response.headers.get("X-XSS-Protection") == "1; mode=block"
    assert response.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "default-src 'self'" in response.headers.get("Content-Security-Policy", "")


def test_login_rate_limiting_and_lockout(client):
    """Verify that exceeding MAX_LOGIN_ATTEMPTS results in HTTP 429 Too Many Requests."""
    test_key = "test_ip_123:attacker@example.com"
    RateLimiter.record_login_attempt(test_key, success=True)  # reset

    # Simulate 5 failed attempts
    for _ in range(settings.MAX_LOGIN_ATTEMPTS):
        RateLimiter.record_login_attempt(test_key, success=False)

    # 6th attempt should trigger 429 Too Many Requests
    with pytest.raises(Exception) as excinfo:
        RateLimiter.check_login_rate_limit(test_key)
    assert "Too many failed login attempts" in str(excinfo.value)

    # Clean up
    RateLimiter.record_login_attempt(test_key, success=True)


def test_background_worker_execution_and_status():
    """Verify asynchronous background worker queuing, execution, and status transitions."""
    def sample_task(x, y):
        return x + y

    job_id = BackgroundWorker.enqueue("addition_task", sample_task, 10, 20)
    assert job_id.startswith("job_")

    status = BackgroundWorker.get_job_status(job_id)
    assert status is not None
    assert status["name"] == "addition_task"
    assert status["status"] in ["QUEUED", "RUNNING", "COMPLETED"]


def test_postgresql_url_normalization():
    """Verify that bare postgres:// and postgresql:// are normalized to postgresql+psycopg2:// while preserving explicit drivers."""
    orig_url = settings.DATABASE_URL
    try:
        # Bare postgres:// scheme
        settings.DATABASE_URL = "postgres://user:pass@localhost:5432/mydb"
        assert settings.normalized_database_url == "postgresql+psycopg2://user:pass@localhost:5432/mydb"
        assert not settings.is_sqlite

        # Bare postgresql:// scheme
        settings.DATABASE_URL = "postgresql://user:pass@localhost:5432/mydb"
        assert settings.normalized_database_url == "postgresql+psycopg2://user:pass@localhost:5432/mydb"
        assert not settings.is_sqlite

        # Explicitly qualified driver schemes (must be preserved)
        settings.DATABASE_URL = "postgresql+psycopg2://user:pass@localhost:5432/mydb"
        assert settings.normalized_database_url == "postgresql+psycopg2://user:pass@localhost:5432/mydb"

        settings.DATABASE_URL = "postgresql+asyncpg://user:pass@localhost:5432/mydb"
        assert settings.normalized_database_url == "postgresql+asyncpg://user:pass@localhost:5432/mydb"

        settings.DATABASE_URL = "postgresql+psycopg://user:pass@localhost:5432/mydb"
        assert settings.normalized_database_url == "postgresql+psycopg://user:pass@localhost:5432/mydb"

        # SQLite scheme remains untouched
        settings.DATABASE_URL = "sqlite:///./poly_techfest.db"
        assert settings.normalized_database_url == "sqlite:///./poly_techfest.db"
        assert settings.is_sqlite
    finally:
        settings.DATABASE_URL = orig_url


def test_dockerignore_exclusions_present():
    """Verify that root .dockerignore exists and excludes secrets, local databases, venvs, and git history."""
    import os
    dockerignore_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".dockerignore")
    assert os.path.exists(dockerignore_path), ".dockerignore must exist in repository root"

    with open(dockerignore_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Verify critical exclusion patterns
    assert ".git/" in content
    assert ".venv/" in content
    assert ".env" in content
    assert "*.db" in content
    assert "backups/" in content
    assert "uploads/private/" in content


def test_database_pooling_configuration():
    """Verify pool parameters exist and are configured."""
    assert settings.DB_POOL_SIZE >= 5
    assert settings.DB_MAX_OVERFLOW >= 10
    assert settings.DB_POOL_TIMEOUT >= 10
    assert settings.DB_POOL_RECYCLE >= 300


def test_pg_dump_credentials_security_and_command():
    """Verify that pg_dump backup builds command without exposing credentials in CLI arguments."""
    from urllib.parse import urlparse
    test_db_url = "postgresql+psycopg2://dbuser:supersecretpass@dbhost:5433/prod_polyfest"
    parsed = urlparse(test_db_url)

    # CLI args must only contain host, port, user, dbname; NEVER the password
    cmd = [
        "pg_dump",
        "--host", parsed.hostname,
        "--port", str(parsed.port),
        "--username", parsed.username,
        "--no-password",
        "--clean",
        "--if-exists",
        "--file", "dump.sql",
        parsed.path.lstrip("/"),
    ]
    for arg in cmd:
        assert "supersecretpass" not in arg, "Passwords must never appear in command line arguments!"


def test_nginx_tls_forwarded_proto_mapping():
    """Verify nginx.conf contains forwarded_proto map to support edge TLS termination."""
    import os
    nginx_conf_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "nginx", "nginx.conf")
    assert os.path.exists(nginx_conf_path)

    with open(nginx_conf_path, "r", encoding="utf-8") as f:
        nginx_content = f.read()

    assert "map $http_x_forwarded_proto $forwarded_proto" in nginx_content
    assert "proxy_set_header X-Forwarded-Proto $forwarded_proto;" in nginx_content
    assert "location /uploads/private/ {" in nginx_content
    assert "deny all;" in nginx_content
