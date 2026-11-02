from engine import config


def test_data_lives_where_the_setting_says(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert config.warehouse() == tmp_path / "warehouse.duckdb"
    assert config.raw_dir("sec") == tmp_path / "raw" / "sec"


def test_the_warehouse_opens_and_answers(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    with config.connect() as con:
        assert con.execute("select 1").fetchone() == (1,)
