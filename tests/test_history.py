from dataclasses import replace

from tbp_generator.core.config import DEFAULT_CONFIG, DEFAULT_SLIDE2_CONFIG
from tbp_generator.core.history import ItemSnapshot, SnapshotHistory


def snap(text: str, x: int = 0):
    return ItemSnapshot(
        "NEWS",
        text,
        "",
        True,
        replace(DEFAULT_CONFIG, image_offset_x=x),
        slide2_config=DEFAULT_SLIDE2_CONFIG,
    )


def test_snapshot_history_undo_redo():
    history = SnapshotHistory()
    history.reset(snap("A"))
    history.push(snap("B", 10))
    history.push(snap("C", 20))
    assert history.undo().headline == "B"
    assert history.undo().headline == "A"
    assert history.redo().headline == "B"


def test_new_push_discards_redo_branch():
    history = SnapshotHistory()
    history.reset(snap("A"))
    history.push(snap("B"))
    history.undo()
    history.push(snap("C"))
    assert not history.can_redo()
