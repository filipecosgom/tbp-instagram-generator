from tbp_generator.core.app_paths import user_data_dir


def test_user_data_override(monkeypatch, tmp_path):
    target = tmp_path / "custom-data"
    monkeypatch.setenv("TBP_USER_DATA_DIR", str(target))
    assert user_data_dir() == target
    assert target.exists()
