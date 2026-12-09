from dataclasses import replace

from tbp_generator.core.config import DEFAULT_CONFIG
from tbp_generator.core.settings_store import SettingsStore


def test_user_preset_round_trip(tmp_path):
    store = SettingsStore(tmp_path)
    config = replace(DEFAULT_CONFIG, headline_tracking=4, headline_scale_x_percent=88)
    store.save_user_preset('Meu preset', config)

    loaded = store.load_preset('Meu preset')
    assert loaded is not None
    assert loaded.headline_tracking == 4
    assert loaded.headline_scale_x_percent == 88
    assert 'Meu preset' in store.list_presets()


def test_session_and_startup_default_round_trip(tmp_path):
    store = SettingsStore(tmp_path)
    session_cfg = replace(DEFAULT_CONFIG, cta_font_size=41)
    startup_cfg = replace(DEFAULT_CONFIG, watermark_top=55)
    store.save_last_used(session_cfg)
    store.save_startup_default(startup_cfg)

    assert store.load_last_used().cta_font_size == 41
    assert store.load_startup_default().watermark_top == 55


def test_builtin_presets_cannot_be_deleted_or_overwritten(tmp_path):
    store = SettingsStore(tmp_path)
    assert store.is_builtin_preset('Predefinição padrão')
    assert store.delete_user_preset('Predefinição padrão') is False
    try:
        store.save_user_preset('Predefinição padrão', DEFAULT_CONFIG)
    except ValueError:
        pass
    else:
        raise AssertionError('Expected ValueError when overwriting builtin preset')


def test_json_round_trip_restores_colour_tuples_and_hashability(tmp_path):
    store = SettingsStore(tmp_path)
    store.save_last_used(DEFAULT_CONFIG)

    loaded = store.load_last_used()
    assert loaded is not None
    assert isinstance(loaded.white, tuple)
    assert isinstance(loaded.highlight_orange, tuple)
    assert hash(loaded)
