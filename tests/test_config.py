
from collector.config import Config


def test_defaults():
    cfg = Config()
    assert cfg.db_host == "localhost"
    assert cfg.db_port == 5432
    assert cfg.db_name == "romanecho"
    assert "postgresql+psycopg" in cfg.db_url


def test_from_env(monkeypatch):
    monkeypatch.setenv("DB_HOST", "dbhost")
    monkeypatch.setenv("DB_PORT", "5433")
    monkeypatch.setenv("CALIB_LEVELS", "1,2,3")
    cfg = Config()
    assert cfg.db_host == "dbhost"
    assert cfg.db_port == 5433
    assert cfg.calib_levels == [1, 2, 3]
