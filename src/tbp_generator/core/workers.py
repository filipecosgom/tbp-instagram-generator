from __future__ import annotations

import threading
import traceback
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Signal, Slot

from tbp_generator.core.config import RenderConfig, Slide2Config
from tbp_generator.core.exporter import save_png_srgb
from tbp_generator.core.filename_builder import next_available_slide_set, seed_from_content
from tbp_generator.core.renderer import ArtworkRenderer
from tbp_generator.core.slide2_renderer import Slide2Renderer
from tbp_generator.core.montage_renderer import MontageRenderer
from tbp_generator.models.montage_slide import MontageSlide


class _Superseded(Exception):
    """A newer preview request made this one pointless."""


_shared_renderers: dict[tuple[type, Path], tuple[object, threading.Lock]] = {}
_shared_guard = threading.Lock()


def shared_renderer(cls: type, fonts_dir: Path) -> tuple[object, threading.Lock]:
    """Long-lived preview renderer of `cls` (keeps its caches across previews) and the lock that must be held to use it.

    Renderers are not thread-safe and previews run in a Qt thread pool, so every use goes through the lock.
    """
    key = (cls, Path(fonts_dir))
    with _shared_guard:
        if key not in _shared_renderers:
            _shared_renderers[key] = (cls(fonts_dir), threading.Lock())
        return _shared_renderers[key]


class PreviewWorkerSignals(QObject):
    finished = Signal(int, object)
    failed = Signal(int, str)


class MontageBatchPreviewWorkerSignals(QObject):
    itemFinished = Signal(int, int, object)
    itemFailed = Signal(int, int, str)
    finished = Signal(int)


class MontageBatchPreviewWorker(QRunnable):
    """Render every generated gallery slide in one background task."""

    def __init__(
        self,
        request_id: int,
        fonts_dir: Path,
        slides: tuple[MontageSlide, ...],
        author_credit: str,
        config: RenderConfig,
        is_stale: Callable[[], bool] = lambda: False,
    ) -> None:
        super().__init__()
        self.request_id = request_id
        self.fonts_dir = fonts_dir
        self.is_stale = is_stale
        self.slides = slides
        self.author_credit = author_credit
        self.config = config
        self.signals = MontageBatchPreviewWorkerSignals()

    @Slot()
    def run(self) -> None:
        renderer, lock = shared_renderer(MontageRenderer, self.fonts_dir)
        for montage_index, slide in enumerate(self.slides):
            if self.is_stale():
                break  # a newer batch was requested; its results replace these anyway
            try:
                with lock:
                    result = renderer.render(slide, self.author_credit, self.config)
                self.signals.itemFinished.emit(self.request_id, montage_index, result)
            except Exception as exc:
                self.signals.itemFailed.emit(self.request_id, montage_index, str(exc))
        self.signals.finished.emit(self.request_id)


class PreviewWorker(QRunnable):
    def __init__(
        self,
        request_id: int,
        fonts_dir: Path,
        image_path: Path,
        headline: str,
        highlights: str,
        category: str,
        config: RenderConfig,
        slide_kind: str = "slide1",
        summary_text: str = "",
        article_url: str = "",
        author_credit: str = "",
        slide2_config: Slide2Config | None = None,
        montage_slide: MontageSlide | None = None,
        is_stale: Callable[[], bool] = lambda: False,
    ) -> None:
        super().__init__()
        self.request_id = request_id
        self.is_stale = is_stale
        self.fonts_dir = fonts_dir
        self.image_path = image_path
        self.headline = headline
        self.highlights = highlights
        self.category = category
        self.config = config
        self.slide_kind = slide_kind
        self.summary_text = summary_text
        self.article_url = article_url
        self.author_credit = author_credit
        self.slide2_config = slide2_config
        self.montage_slide = montage_slide
        self.signals = PreviewWorkerSignals()

    @Slot()
    def run(self) -> None:
        try:
            if self.slide_kind == "montage":
                if self.montage_slide is None:
                    raise ValueError("O slide de montagem não está definido.")
                renderer, lock = shared_renderer(MontageRenderer, self.fonts_dir)
                with lock:
                    if self.is_stale():
                        raise _Superseded
                    result = renderer.render(self.montage_slide, self.author_credit, self.config)
            elif self.slide_kind == "slide2":
                renderer, lock = shared_renderer(Slide2Renderer, self.fonts_dir)
                with lock:
                    if self.is_stale():
                        raise _Superseded
                    result = renderer.render(
                        self.image_path,
                        self.headline,
                        self.highlights,
                        self.summary_text,
                        self.article_url,
                        self.author_credit,
                        config=self.config,
                        slide2_config=self.slide2_config,
                    )
            else:
                renderer, lock = shared_renderer(ArtworkRenderer, self.fonts_dir)
                slide1_config = self.config
                if not slide1_config.left_watermark_text.strip() and self.author_credit.strip():
                    slide1_config = replace(slide1_config, left_watermark_text=self.author_credit.strip())
                with lock:
                    if self.is_stale():
                        raise _Superseded
                    result = renderer.render(
                        self.image_path,
                        self.headline,
                        self.highlights,
                        self.category,
                        config=slide1_config,
                    )
            self.signals.finished.emit(self.request_id, result)
        except _Superseded:
            # Still report back so the window pops its request context/cursor; it ignores stale ids.
            self.signals.finished.emit(self.request_id, None)
        except Exception as exc:
            self.signals.failed.emit(self.request_id, f"{exc}\n\n{traceback.format_exc()}")


@dataclass(frozen=True, slots=True)
class ExportJob:
    index: int
    image_path: Path
    headline: str
    highlights: str
    category: str
    config: RenderConfig
    article_url: str = ""
    summary_text: str = ""
    slide2_enabled: bool = True
    author_credit: str = ""
    slide2_config: Slide2Config | None = None
    montage_slides: tuple[MontageSlide, ...] = ()
    slide2_headline: str = ""


class ExportWorkerSignals(QObject):
    progress = Signal(int, int, str)
    itemFinished = Signal(int, object)
    itemFailed = Signal(int, str)
    finished = Signal(object, object, object)


class ExportWorker(QRunnable):
    def __init__(self, fonts_dir: Path, output_dir: Path, jobs: list[ExportJob]) -> None:
        super().__init__()
        self.fonts_dir = fonts_dir
        self.output_dir = output_dir
        self.jobs = jobs
        self.cancelled = False
        self.signals = ExportWorkerSignals()

    def cancel(self) -> None:
        self.cancelled = True

    @Slot()
    def run(self) -> None:
        slide1_renderer = ArtworkRenderer(self.fonts_dir)
        slide2_renderer = Slide2Renderer(self.fonts_dir)
        montage_renderer = MontageRenderer(self.fonts_dir)
        exported: list[str] = []
        warnings: list[str] = []
        failures: list[str] = []
        total = len(self.jobs)
        for position, job in enumerate(self.jobs, start=1):
            if self.cancelled:
                break
            self.signals.progress.emit(position - 1, total, job.image_path.name)
            try:
                slide1_config = job.config
                if not slide1_config.left_watermark_text.strip() and job.author_credit.strip():
                    slide1_config = replace(slide1_config, left_watermark_text=job.author_credit.strip())
                slide1_result = slide1_renderer.render(
                    job.image_path,
                    job.headline,
                    job.highlights,
                    job.category,
                    config=slide1_config,
                )
                job_warnings = list(slide1_result.warnings)
                slide2_result = None
                if job.slide2_enabled:
                    slide2_result = slide2_renderer.render(
                        job.image_path,
                        job.slide2_headline or job.headline,
                        job.highlights,
                        job.summary_text,
                        job.article_url,
                        job.author_credit,
                        config=job.config,
                        slide2_config=job.slide2_config,
                    )
                    job_warnings.extend(slide2_result.warnings)
                montage_results = []
                for montage_slide in job.montage_slides:
                    montage_result = montage_renderer.render(montage_slide, job.author_credit, job.config)
                    montage_results.append(montage_result)
                    job_warnings.extend(montage_result.warnings)

                # Render everything first, write last: a failure never leaves a partial set on disk.
                images = [slide1_result.image]
                if slide2_result is not None:
                    images.append(slide2_result.image)
                images.extend(result.image for result in montage_results)
                seed = seed_from_content(job.headline, job.highlights)
                slide_paths = next_available_slide_set(self.output_dir, job.category, seed, len(images))
                for image, path in zip(images, slide_paths):
                    save_png_srgb(image, path)
                    exported.append(str(path))
                slide1_path = slide_paths[0]
                slide2_path = slide_paths[1] if slide2_result is not None else None
                if job_warnings:
                    warnings.append(f"{slide1_path.stem}: {'; '.join(dict.fromkeys(job_warnings))}")
                self.signals.itemFinished.emit(job.index, {
                    "slide1_path": str(slide1_path),
                    "slide1_result": slide1_result,
                    "slide2_path": str(slide2_path) if slide2_path else None,
                    "slide2_result": slide2_result,
                    "montage_results": montage_results,
                })
            except Exception as exc:
                failure = f"{job.image_path.name}: {exc}"
                failures.append(failure)
                self.signals.itemFailed.emit(job.index, str(exc))
        self.signals.progress.emit(total, total, "")
        self.signals.finished.emit(exported, warnings, failures)
