"""32-bit pixel-art Gojo Satoru & Unlimited Void sprite loader with crisp NEAREST scaling."""

from __future__ import annotations

import os
from collections import deque
from PIL import Image, ImageDraw

CHROMA_KEY_RGB = (1, 2, 3)
CHROMA_KEY_HEX = "#010203"

ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


def _remove_green_bg(img: Image.Image) -> Image.Image:
    """Remove #00FF00 chroma-key background via border flood-fill + green despill."""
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
            elif excess > 14 and b < 180:
                # Despill green fringe while preserving bright cyan Six Eyes / Blue aura
                px[x, y] = (r, max(r, b), b, a)

    return rgba


def _to_chroma(rgba: Image.Image, alpha_threshold: int = 128) -> Image.Image:
    bg = Image.new("RGB", rgba.size, CHROMA_KEY_RGB)
    dark = Image.new("RGBA", rgba.size, (12, 16, 26, 255))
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


def load_gojo_sprites(size: int = 185) -> dict[str, Image.Image]:
    """Load all 4 pixel-art Gojo poses from assets/gojo_sheet.jpg."""
    sheet_path = os.path.join(ASSETS_DIR, "gojo_sheet.jpg")
    sheet = Image.open(sheet_path).convert("RGB")
    w, h = sheet.size
    hw, hh = w // 2, h // 2

    raw_quads = {
        "idle": sheet.crop((0, 0, hw, hh)),
        "point": sheet.crop((hw, 0, w, hh)),
        "void": sheet.crop((0, hh, hw, h)),
        "purple": sheet.crop((hw, hh, w, h)),
    }

    target_w = int(size * 1.15)
    target_h = size

    cleaned = {
        k: _fit_bottom_center(_remove_green_bg(img), target_w, target_h)
        for k, img in raw_quads.items()
    }

    idle_rgba = cleaned["idle"]
    point_rgba = cleaned["point"]
    void_rgba = cleaned["void"]
    purple_rgba = cleaned["purple"]

    walk_1 = idle_rgba.rotate(4, resample=Image.Resampling.NEAREST, expand=False)
    walk_2 = idle_rgba.rotate(-4, resample=Image.Resampling.NEAREST, expand=False)
    red_rgba = point_rgba.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    # Create comical "Gojo 2.5" top-half and bottom-half pixel sprites with red pixel blood edge!
    iw, ih = idle_rgba.size
    cut_y = int(ih * 0.63)

    # Top half (slumped at bottom of canvas)
    top_crop = idle_rgba.crop((0, 0, iw, cut_y))
    td = ImageDraw.Draw(top_crop)
    for bx in range(int(iw * 0.34), int(iw * 0.66), 5):
        td.rectangle([bx, cut_y - 5, bx + 4, cut_y - 1], fill=(220, 20, 45, 255))
    top_rot = top_crop.rotate(16, resample=Image.Resampling.NEAREST, expand=True)
    defeat_top = _fit_bottom_center(top_rot, target_w, target_h)

    # Bottom half (standing upright!)
    bot_crop = idle_rgba.crop((0, cut_y - 4, iw, ih))
    bd = ImageDraw.Draw(bot_crop)
    for bx in range(int(iw * 0.35), int(iw * 0.65), 5):
        bd.rectangle([bx, 0, bx + 4, 4], fill=(220, 20, 45, 255))
    defeat_bottom = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
    defeat_bottom.paste(bot_crop, (0, target_h - bot_crop.height - 2), bot_crop)

    # Load idle emotes: Honored One (left) & Hisashiburi wave (right) from assets/gojo_emotes.jpg
    emotes_path = os.path.join(ASSETS_DIR, "gojo_emotes.jpg")
    if os.path.exists(emotes_path):
        es = Image.open(emotes_path).convert("RGB")
        ew, eh = es.size
        honored_rgba = _fit_bottom_center(_remove_green_bg(es.crop((0, 0, ew // 2, eh))), target_w, target_h)
        hisashiburi_rgba = _fit_bottom_center(_remove_green_bg(es.crop((ew // 2, 0, ew, eh))), target_w, target_h)
    else:
        honored_rgba = void_rgba
        hisashiburi_rgba = idle_rgba

    return {
        "idle": _to_chroma(idle_rgba),
        "walk_1": _to_chroma(walk_1),
        "walk_2": _to_chroma(walk_2),
        "blue": _to_chroma(point_rgba),
        "red": _to_chroma(red_rgba),
        "charge": _to_chroma(void_rgba),
        "void": _to_chroma(void_rgba),
        "purple": _to_chroma(purple_rgba),
        "defeat_top": _to_chroma(defeat_top),
        "defeat_bottom": _to_chroma(defeat_bottom),
        "honored": _to_chroma(honored_rgba),
        "hisashiburi": _to_chroma(hisashiburi_rgba),
    }


def load_void_image(size: int = 540) -> Image.Image:
    """Load and chroma-clean the pixel-art Unlimited Void (無量空處) black-hole emblem."""
    void_path = os.path.join(ASSETS_DIR, "void.jpg")
    raw = Image.open(void_path).convert("RGB")
    cleaned = _remove_green_bg(raw)
    fitted = _fit_bottom_center(cleaned, size, size)
    return _to_chroma(fitted, alpha_threshold=95)
