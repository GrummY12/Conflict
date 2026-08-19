from conflict_bot.domain import ConflictSession, Stage
from conflict_bot.storage import Storage


def test_storage_round_trip(tmp_path) -> None:
    storage = Storage(str(tmp_path / "data.sqlite3"))
    session = ConflictSession(42, Stage.SITUATION, situation="test")
    storage.save(session)
    loaded = storage.get(42)
    assert loaded is not None
    assert loaded.situation == "test"


def test_no_history_does_not_persist(tmp_path) -> None:
    storage = Storage(str(tmp_path / "data.sqlite3"))
    storage.set_no_history(42, True)
    storage.save(ConflictSession(42, no_history=True, situation="secret"))
    assert storage.get(42) is None
