from pathlib import Path

from tbp_generator.core.config import DEFAULT_CONFIG, DEFAULT_SLIDE2_CONFIG
from tbp_generator.core.project_store import ProjectStore
from tbp_generator.models.image_item import ImageItem


def test_project_round_trip(tmp_path):
    image = tmp_path / "image.jpg"
    image.write_bytes(b"placeholder")
    item = ImageItem(path=image, headline="TEST", highlights="TEST", category="REPORT")
    store = ProjectStore(tmp_path / "autosave")
    project = tmp_path / "work.tbp.json"
    store.save(project, [item], tmp_path / "output", 0, DEFAULT_CONFIG, DEFAULT_SLIDE2_CONFIG)

    payload = store.load(project)
    assert payload["items"][0]["headline"] == "TEST"
    assert payload["items"][0]["category"] == "REPORT"
    assert payload["output_dir"] == tmp_path / "output"


def test_autosave_detection_and_clear(tmp_path):
    item = ImageItem(path=tmp_path / "image.jpg")
    store = ProjectStore(tmp_path / "autosave")
    store.save_autosave([item], tmp_path / "output", 0, DEFAULT_CONFIG, DEFAULT_SLIDE2_CONFIG, None)
    assert store.has_recoverable_autosave()
    store.clear_autosave()
    assert not store.has_recoverable_autosave()


def test_project_round_trip_restores_colour_tuples_and_hashability(tmp_path):
    image = tmp_path / "image.jpg"
    image.write_bytes(b"placeholder")
    item = ImageItem(path=image, headline="TEST")
    store = ProjectStore(tmp_path / "autosave")
    project = tmp_path / "colour-test.tbp.json"
    store.save(project, [item], tmp_path / "output", 0, DEFAULT_CONFIG, DEFAULT_SLIDE2_CONFIG)

    payload = store.load(project)
    loaded_config = payload["items"][0]["render_config"]
    assert isinstance(loaded_config.white, tuple)
    assert isinstance(loaded_config.highlight_orange, tuple)
    assert hash(loaded_config)


def test_project_round_trip_preserves_slide2_default_and_item_config(tmp_path):
    image = tmp_path / "image.jpg"
    image.write_bytes(b"placeholder")
    item = ImageItem(path=image)
    store = ProjectStore(tmp_path / "autosave")
    project = tmp_path / "slide2-config.tbp.json"
    store.save(project, [item], tmp_path / "output", 0, DEFAULT_CONFIG, DEFAULT_SLIDE2_CONFIG)

    payload = store.load(project)
    assert payload["default_slide2_config"].qr_size == DEFAULT_SLIDE2_CONFIG.qr_size
    assert payload["items"][0]["slide2_config"].summary_justify is True


def test_project_round_trip_preserves_asset_roles_and_montages(tmp_path):
    from tbp_generator.models.montage_slide import MontageSlide

    base_path = tmp_path / "base.jpg"
    gallery_path = tmp_path / "gallery.jpg"
    base_path.write_bytes(b"placeholder")
    gallery_path.write_bytes(b"placeholder")
    base = ImageItem(path=base_path, asset_role="base")
    base.slide2_use_slide1_headline = False
    base.slide2_headline = "CUSTOM SLIDE TWO"
    base.montage_slides = [MontageSlide([gallery_path], "single_portrait", False, "Photographer", image_gap=36, image_border_px=6)]
    gallery = ImageItem(path=gallery_path, asset_role="gallery")
    store = ProjectStore(tmp_path / "autosave")
    project = tmp_path / "roles.tbp.json"
    store.save(project, [base, gallery], tmp_path / "output", 0, DEFAULT_CONFIG, DEFAULT_SLIDE2_CONFIG)

    payload = store.load(project)
    loaded_base = payload["items"][0]
    loaded_gallery = payload["items"][1]
    assert loaded_base["asset_role"] == "base"
    assert loaded_gallery["asset_role"] == "gallery"
    assert loaded_base["slide2_use_slide1_headline"] is False
    assert loaded_base["slide2_headline"] == "CUSTOM SLIDE TWO"
    assert loaded_base["montage_slides"][0].image_paths == [gallery_path]
    assert loaded_base["montage_slides"][0].left_watermark_enabled is False
    assert loaded_base["montage_slides"][0].image_gap == 36
    assert loaded_base["montage_slides"][0].image_border_px == 6


def test_project_round_trip_preserves_per_image_gallery_controls(tmp_path):
    from tbp_generator.models.montage_slide import MontageSlide

    base_path = tmp_path / "base.jpg"
    gallery_path = tmp_path / "gallery.jpg"
    base_path.write_bytes(b"base")
    gallery_path.write_bytes(b"gallery")
    base = ImageItem(path=base_path, asset_role="base")
    base.montage_slides = [
        MontageSlide(
            [gallery_path],
            "single_portrait",
            image_scale_percent=[145],
            image_offset_x=[80],
            image_offset_y=[-35],
            selected_image_index=0,
        )
    ]
    store = ProjectStore(tmp_path / "autosave")
    project = tmp_path / "gallery-controls.tbp.json"
    store.save(project, [base], tmp_path / "output", 0, DEFAULT_CONFIG, DEFAULT_SLIDE2_CONFIG)
    payload = store.load(project)
    slide = payload["items"][0]["montage_slides"][0]
    assert slide.image_scale_percent == [145]
    assert slide.image_offset_x == [80]
    assert slide.image_offset_y == [-35]
