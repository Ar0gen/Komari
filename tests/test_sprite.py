"""PR-9 Sprite 加载契约：PNG → GIF → emoji，单状态独立降级。"""

from __future__ import annotations

import base64
import importlib.util
import json
import os
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_HAS_QT = True
try:
    from PyQt6.QtGui import QColor, QImage
    from PyQt6.QtWidgets import QApplication
except ImportError:
    _HAS_QT = False

pytestmark = pytest.mark.skipif(not _HAS_QT, reason="PyQt6 未装，跳过 Sprite UI 测试")

GIF_1X1 = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==")
ROOT = Path(__file__).parent.parent
EXPECTED_STATES = {
    "idle",
    "talking",
    "greeting",
    "reading",
    "coding",
    "waiting",
    "success",
    "error",
    "deep_night",
}


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv or ["test"])
    assert isinstance(app, QApplication)
    return app


@pytest.fixture
def sprite_dir(tmp_path: Path) -> Iterator[Path]:
    path = tmp_path / "sprites"
    path.mkdir()
    yield path


def write_png(path: Path) -> None:
    image = QImage(8, 12, QImage.Format.Format_ARGB32)
    image.fill(QColor(130, 45, 70, 255))
    assert image.save(str(path))


def write_gif(path: Path) -> None:
    path.write_bytes(GIF_1X1)


def test_png_has_priority_over_gif(qapp: QApplication, sprite_dir: Path) -> None:
    assert importlib.util.find_spec("komari.ui.sprite") is not None, "komari/ui/sprite.py 尚未实现"
    from komari.ui.sprite import Sprite, SpriteSource

    write_png(sprite_dir / "idle.png")
    write_gif(sprite_dir / "idle.gif")

    widget = Sprite(sprite_dir=sprite_dir, emoji_frames=("🌸", "😳"))
    try:
        assert widget.source == SpriteSource.PNG
        assert widget.pixmap() is not None
        assert not widget.pixmap().isNull()
        assert widget.movie() is None
    finally:
        widget.close()


def test_invalid_png_degrades_to_valid_gif(qapp: QApplication, sprite_dir: Path) -> None:
    from komari.ui.sprite import Sprite, SpriteSource

    (sprite_dir / "idle.png").write_bytes(b"not a png")
    write_gif(sprite_dir / "idle.gif")

    widget = Sprite(sprite_dir=sprite_dir, emoji_frames=("🌸", "😳"))
    try:
        assert widget.source == SpriteSource.GIF
        movie = widget.movie()
        assert movie is not None
        assert movie.isValid()
    finally:
        widget.close()


def test_missing_or_invalid_assets_degrade_to_emoji(qapp: QApplication, sprite_dir: Path) -> None:
    from komari.ui.sprite import Sprite, SpriteSource

    (sprite_dir / "idle.gif").write_bytes(b"not a gif")

    widget = Sprite(sprite_dir=sprite_dir, emoji_frames=("🌸", "😳"))
    try:
        assert widget.source == SpriteSource.EMOJI
        assert widget.text() == "🌸"
        assert widget.pixmap() is None or widget.pixmap().isNull()
        assert widget.movie() is None
    finally:
        widget.close()


def test_emoji_fallback_cycles_but_png_does_not(qapp: QApplication, sprite_dir: Path) -> None:
    from komari.ui.sprite import Sprite, SpriteSource

    widget = Sprite(sprite_dir=sprite_dir, emoji_frames=("🌸", "😳"))
    try:
        widget.advance_fallback_frame()
        assert widget.text() == "😳"

        write_png(sprite_dir / "idle.png")
        widget.set_state("idle")
        assert widget.source == SpriteSource.PNG
        before = widget.pixmap().cacheKey()
        widget.advance_fallback_frame()
        assert widget.pixmap().cacheKey() == before
    finally:
        widget.close()


def test_each_state_degrades_independently(qapp: QApplication, sprite_dir: Path) -> None:
    from komari.ui.sprite import Sprite, SpriteSource

    write_png(sprite_dir / "idle.png")
    widget = Sprite(sprite_dir=sprite_dir, emoji_frames=("🌸", "😳"))
    try:
        assert widget.source == SpriteSource.PNG

        widget.set_state("talking", fallback_text="💬")
        assert widget.source == SpriteSource.EMOJI
        assert widget.text() == "💬"

        widget.set_state("idle")
        assert widget.source == SpriteSource.PNG
    finally:
        widget.close()


def test_runtime_manifest_and_all_static_assets_match_contract() -> None:
    sprite_dir = ROOT / "assets" / "sprites"
    manifest_path = sprite_dir / "sprite-states.json"
    assert manifest_path.exists(), "sprite-states.json 尚未交付"

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["canvas"] == {"width": 320, "height": 480}
    assert manifest["anchor"] == {"x": 160, "y": 480}
    assert set(manifest["states"]) == EXPECTED_STATES

    for state in EXPECTED_STATES:
        filename = manifest["states"][state]["file"]
        assert filename == f"{state}.png"
        image = QImage(str(sprite_dir / filename))
        assert not image.isNull(), f"{filename} 缺失或损坏"
        assert image.width() == 320
        assert image.height() == 480
        assert image.hasAlphaChannel()
        for x, y in ((0, 0), (319, 0), (0, 479), (319, 479)):
            assert image.pixelColor(x, y).alpha() == 0
