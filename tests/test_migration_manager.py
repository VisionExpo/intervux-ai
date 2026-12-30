"""Startup migrations on a database that has tables but no Alembic history."""

import pytest

from backend.infrastructure.database import migration_manager


@pytest.fixture
def start(monkeypatch):
    """Run the startup migrations for a database state; returns the Alembic commands used."""
    commands = []

    class _Done:
        returncode = 0

        async def communicate(self):
            return b"", b""

    async def record(*args, **_kwargs):
        commands.append(args[3:])
        return _Done()

    monkeypatch.setattr(migration_manager.asyncio, "create_subprocess_exec", record)
    monkeypatch.setenv("RUN_DB_MIGRATIONS", "true")

    async def _start(*, auto_stamp, matches):
        async def state():
            return False, True, matches

        monkeypatch.setattr(migration_manager, "check_db_state", state)
        monkeypatch.setenv("AUTO_STAMP_DB", auto_stamp)
        await migration_manager.run_migrations()

    return _start, commands


@pytest.mark.asyncio
async def test_matching_database_is_stamped(start):
    run, commands = start
    await run(auto_stamp="true", matches=True)
    assert commands == [("stamp", "head"), ("upgrade", "head")]


@pytest.mark.asyncio
@pytest.mark.parametrize("auto_stamp, matches", [("true", False), ("false", True)])
async def test_startup_stops_instead_of_guessing(start, auto_stamp, matches):
    run, commands = start
    with pytest.raises(SystemExit) as stopped:
        await run(auto_stamp=auto_stamp, matches=matches)
    assert stopped.value.code == migration_manager.EXIT_UNSAFE
    assert commands == []
