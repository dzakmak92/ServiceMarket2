"""Pool sizing from the environment and the acquire timeout. No database.

Run with: python -m pytest -q backend/tests/test_pg_pool.py
"""
import asyncio
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db import pg  # noqa: E402


def test_defaults(monkeypatch):
    for k in ("DB_POOL_MIN", "DB_POOL_MAX", "DB_ACQUIRE_TIMEOUT"):
        monkeypatch.delenv(k, raising=False)
    assert pg.serverless_pool_size() == (0, 3)
    assert pg._acquire_timeout() == 10.0


@pytest.mark.parametrize("env,expected", [
    ({"DB_POOL_MAX": "5"}, (0, 5)),
    ({"DB_POOL_MIN": "2", "DB_POOL_MAX": "4"}, (2, 4)),
    ({"DB_POOL_MIN": "9", "DB_POOL_MAX": "4"}, (4, 4)),    # min never above max
    ({"DB_POOL_MAX": "0"}, (0, 1)),                        # at least one
    ({"DB_POOL_MAX": "lots"}, (0, 3)),                     # nonsense → default
    ({"DB_POOL_MAX": "-2"}, (0, 3)),
])
def test_env_sizes(monkeypatch, env, expected):
    monkeypatch.delenv("DB_POOL_MIN", raising=False)
    monkeypatch.delenv("DB_POOL_MAX", raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    assert pg.serverless_pool_size() == expected


class _BusyPool:
    def __init__(self):
        self.timeouts = []

    async def acquire(self, timeout=None):
        self.timeouts.append(timeout)
        raise asyncio.TimeoutError

    async def release(self, con):
        raise AssertionError("nothing was acquired")


def test_acquire_times_out_as_pool_timeout(monkeypatch):
    busy = _BusyPool()
    monkeypatch.setattr(pg, "_pool", busy)
    monkeypatch.setenv("DB_ACQUIRE_TIMEOUT", "0.5")
    with pytest.raises(pg.PoolTimeout):
        asyncio.run(pg.fetchval("select 1"))
    with pytest.raises(pg.PoolTimeout):
        async def tx():
            async with pg.transaction():
                pass
        asyncio.run(tx())
    assert busy.timeouts == [0.5, 0.5]
