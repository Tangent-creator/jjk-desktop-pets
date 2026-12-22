"""32-bit pixel-art Mahoraga & rotating Eight-Handled Dharma Wheel sprite loader."""

from __future__ import annotations

import os
from collections import deque
from PIL import Image

CHROMA_KEY_RGB = (1, 2, 3)
CHROMA_KEY_HEX = "#010203"

ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


def _remove_green_bg(img: Image.Image) -> Image.Image:
    rgba = img.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()

    def is_bg_green(r: int, g: int, b: int) -> bool:
        return g > 110 and (g - max(r, b)) > 42

    visited = bytearray(w * h)
    q: deque[tuple[int, int]] = deque()
    for x in range(w):
        for y in (0, h - 1):
            r, g, b, _ = px[x, y]
            if is_bg_green(r, g, b):
                idx = y * w + x
                if not visited[idx]:
                    visited[idx] = 1
                    q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            r, g, b, _ = px[x, y]
            if is_bg_green(r, g, b):
                idx = y * w + x
                if not visited[idx]:
                    visited[idx] = 1
                    q.append((x, y))

    while q:
        cx, cy = q.popleft()
        px[cx, cy] = (0, 0, 0, 0)
        for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
            if 0 <= nx < w and 0 <= ny < h:
                idx = ny * w + nx
                if not visited[idx]:
                    r, g, b, _ = px[nx, ny]
                    if is_bg_green(r, g, b):
                        visited[idx] = 1
                        q.append((nx, ny))

    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            excess = g - max(r, b)
            if g > 140 and excess > 65:
                px[x, y] = (0, 0, 0, 0)
            elif excess > 14:
                px[x, y] = (r, max(r, b), b, a)
    return rgba


def _to_chroma(rgba: Image.Image, alpha_threshold: int = 128) -> Image.Image:
    bg = Image.new("RGB", rgba.size, CHROMA_KEY_RGB)
    dark = Image.new("RGBA", rgba.size, (18, 16, 12, 255))
    comp = Image.alpha_composite(dark, rgba).convert("RGB")
    alpha = rgba.split()[3]
    mask = alpha.point(lambda a: 255 if a >= alpha_threshold else 0)
    bg.paste(comp, mask=mask)
    return bg


def _fit_bottom_center(rgba: Image.Image, target_w: int, target_h: int) -> Image.Image:
    bbox = rgba.getbbox()
    if bbox:
        rgba = rgba.crop(bbox)
    sw, sh = rgba.size
    if sw == 0 or sh == 0:
        return Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
    scale = min((target_w - 8) / sw, (target_h - 8) / sh)
    nw = max(1, int(sw * scale))
    nh = max(1, int(sh * scale))
    resized = rgba.resize((nw, nh), Image.Resampling.NEAREST)
    canvas = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
    ox = (target_w - nw) // 2
    oy = target_h - nh - 2
    canvas.paste(resized, (ox, oy), resized)
    return canvas


def _fit_center_square(rgba: Image.Image, size: int) -> Image.Image:
    bbox = rgba.getbbox()
    if bbox:
        rgba = rgba.crop(bbox)
    sw, sh = rgba.size
    if sw == 0 or sh == 0:
        return Image.new("RGBA", (size, size), (0, 0, 0, 0))
    scale = min((size - 6) / sw, (size - 6) / sh)
    nw = max(1, int(sw * scale))
    nh = max(1, int(sh * scale))
    resized = rgba.resize((nw, nh), Image.Resampling.NEAREST)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(resized, ((size - nw) // 2, (size - nh) // 2), resized)
    return canvas


_RAW_CACHE: tuple[Image.Image, Image.Image, Image.Image, Image.Image] | None = None


def _crop_tight(rgba: Image.Image) -> Image.Image:
    bbox = rgba.getbbox()
    return rgba.crop(bbox) if bbox else rgba


def _get_raw_sprites() -> tuple[Image.Image, Image.Image, Image.Image, Image.Image]:
    """Load and chroma-key the sprite sheet ONCE and cache tight RGBA cutouts in memory."""
    global _RAW_CACHE
    if _RAW_CACHE is None:
        sheet_path = os.path.join(ASSETS_DIR, "mahoraga_sheet.jpg")
        sheet = Image.open(sheet_path).convert("RGB")
        w, h = sheet.size
        hw, hh = w // 2, h // 2
        idle_raw = _crop_tight(_remove_green_bg(sheet.crop((0, 0, hw, hh))))
        slash_raw = _crop_tight(_remove_green_bg(sheet.crop((hw, 0, w, hh))))
        swim_raw = _crop_tight(_remove_green_bg(sheet.crop((0, hh, hw, h))))
        wheel_raw = _crop_tight(_remove_green_bg(sheet.crop((hw, hh, w, h))))
        _RAW_CACHE = (idle_raw, slash_raw, swim_raw, wheel_raw)
    return _RAW_CACHE


def load_mahoraga_sprites(size: int = 195) -> tuple[dict[str, Image.Image], list[Image.Image]]:
    """Return (body_sprites_dict, 6_rotated_wheel_frames) scaled to `size` (fast cached resize)."""
    idle_raw, slash_raw, swim_raw, wheel_raw = _get_raw_sprites()

    tw = int(size * 1.18)
    th = size

    idle_r = _fit_bottom_center(idle_raw, tw, th)
    slash_r = _fit_bottom_center(slash_raw, tw, th)
    swim_r = _fit_bottom_center(swim_raw, tw, th)

    walk_1 = idle_r.rotate(4, resample=Image.Resampling.NEAREST, expand=False)
    walk_2 = idle_r.rotate(-4, resample=Image.Resampling.NEAREST, expand=False)
    slash_l = slash_r.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    swim_l = swim_r.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    bodies = {
        "idle": _to_chroma(idle_r),
        "walk_1": _to_chroma(walk_1),
        "walk_2": _to_chroma(walk_2),
        "slash_r": _to_chroma(slash_r),
        "slash_l": _to_chroma(slash_l),
        "swim_r": _to_chroma(swim_r),
        "swim_l": _to_chroma(swim_l),
    }

    # Dharma Wheel has 8-fold (45 deg) symmetry: 6 frames across 0..45 deg (every 7.5 deg)
    # is 2x smoother AND 4x faster to rebuild when growing!
    wheel_sz = max(44, int(size * 0.42))
    wheel_sq = _fit_center_square(wheel_raw, wheel_sz)
    wheel_frames = [
        _to_chroma(wheel_sq.rotate(-deg, resample=Image.Resampling.NEAREST, expand=False), alpha_threshold=100)
        for deg in (0.0, 7.5, 15.0, 22.5, 30.0, 37.5)
    ]

    return bodies, wheel_frames


def load_death_wheel_frames(size: int = 92) -> list[Image.Image]:
    """Load 24 rotated Dharma Wheel frames for Mahoraga's rolling-wheel death animation."""
    _, _, _, wheel_raw = _get_raw_sprites()
    wheel_sq = _fit_center_square(wheel_raw, size)
    return [
        _to_chroma(wheel_sq.rotate(-deg, resample=Image.Resampling.NEAREST, expand=False), alpha_threshold=100)
        for deg in range(0, 360, 15)
    ]
