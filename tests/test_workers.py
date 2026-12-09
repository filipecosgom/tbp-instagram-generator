from PIL import Image

from tbp_generator.core.config import DEFAULT_CONFIG
from tbp_generator.core.renderer import ArtworkRenderer
from tbp_generator.core.workers import PreviewWorker, shared_renderer


def test_preview_workers_reuse_one_renderer_and_its_source_cache(tmp_path):
    photo = tmp_path / "photo.jpg"
    Image.new("RGB", (1600, 1200), (90, 40, 20)).save(photo)
    fonts_dir = tmp_path / "fonts"
    results = []

    for request_id in (1, 2):
        worker = PreviewWorker(request_id, fonts_dir, photo, "HEADLINE", "", "NEWS", DEFAULT_CONFIG)
        worker.signals.finished.connect(lambda rid, result: results.append(result))
        worker.signals.failed.connect(lambda rid, error: results.append(error))
        worker.run()

    renderer, _lock = shared_renderer(ArtworkRenderer, fonts_dir)
    assert renderer is shared_renderer(ArtworkRenderer, fonts_dir)[0]
    assert [r.image.size for r in results] == [DEFAULT_CONFIG.canvas_size] * 2
    assert len(renderer._source_cache) == 1  # second preview hit the cache instead of re-decoding


def test_superseded_preview_skips_rendering_but_still_reports(tmp_path):
    photo = tmp_path / "photo.jpg"
    Image.new("RGB", (800, 600)).save(photo)
    fonts_dir = tmp_path / "fonts"
    results = []
    worker = PreviewWorker(7, fonts_dir, photo, "HEADLINE", "", "NEWS", DEFAULT_CONFIG, is_stale=lambda: True)
    worker.signals.finished.connect(lambda rid, result: results.append((rid, result)))
    worker.run()

    assert results == [(7, None)]
    assert len(shared_renderer(ArtworkRenderer, fonts_dir)[0]._source_cache) == 0
