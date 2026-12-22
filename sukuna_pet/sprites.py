"""Anime sprite & Malevolent Shrine loader with clean chroma-key matting & green-despill."""

from __future__ import annotations

import os
from collections import deque
from PIL import Image

CHROMA_KEY_RGB = (1, 2, 3)
CHROMA_KEY_HEX = "#010203"

ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


def _remove_green_bg(img: Image.Image) -> Image.Image:
    """Remove #00FF00 chroma-key background cleanly via border flood-fill + green despill."""
    rgba = img.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()

    def is_bg_green(r: int, g: int, b: int) -> bool:
        return g > 110 and (g - max(r, b)) > 42

    # 1. Flood-fill from all 4 borders to remove exterior chroma green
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

    # 2. Also clear any enclosed interior chroma-green pockets (e.g. between arm & flame bow)
    #    and despill green halo on remaining edge pixels
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            excess = g - max(r, b)
            if g > 140 and excess > 65:
                px[x, y] = (0, 0, 0, 0)
            elif excess > 12:
                # Despill green fringe while preserving warm orange/red/skin tones
                new_g = max(r, b)
                px[x, y] = (r, new_g, b, a)

    return rgba


def _to_chroma(rgba: Image.Image, alpha_threshold: int = 128) -> Image.Image:
    """Convert RGBA image to RGB keyed against CHROMA_KEY_RGB with crisp silhouette."""
    bg = Image.new("RGB", rgba.size, CHROMA_KEY_RGB)
    dark = Image.new("RGBA", rgba.size, (18, 12, 16, 255))
    comp = Image.alpha_composite(dark, rgba).convert("RGB")
    alpha = rgba.split()[3]
    mask = alpha.point(lambda a: 255 if a >= alpha_threshold else 0)
    bg.paste(comp, mask=mask)
    return bg


def _fit_bottom_center(rgba: Image.Image, target_w: int, target_h: int) -> Image.Image:
    """Tight-crop an RGBA sprite and scale/place it bottom-centered into (target_w, target_h)."""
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


def load_sukuna_sprites(size: int = 185) -> dict[str, Image.Image]:
    """Load, cut, clean, and size all Sukuna anime chibi poses from assets/sukuna_sheet.jpg."""
    sheet_path = os.path.join(ASSETS_DIR, "sukuna_sheet.jpg")
    sheet = Image.open(sheet_path).convert("RGB")
    w, h = sheet.size
    hw, hh = w // 2, h // 2

    # 2x2 grid:
    #   TL = idle (smug crossed arms)
    #   TR = attack (slashing/clawing)
    #   BL = domain (伏魔御廚子 mudra)
    #   BR = fuga (竈・開 fire arrow)
    raw_quads = {
        "idle": sheet.crop((0, 0, hw, hh)),
        "attack": sheet.crop((hw, 0, w, hh)),
        "domain": sheet.crop((0, hh, hw, h)),
        "fuga": sheet.crop((hw, hh, w, h)),
    }

    target_w = int(size * 1.15)
    target_h = size

    cleaned_rgba = {
        k: _fit_bottom_center(_remove_green_bg(img), target_w, target_h)
        for k, img in raw_quads.items()
    }

    idle_rgba = cleaned_rgba["idle"]
    attack_rgba = cleaned_rgba["attack"]
    domain_rgba = cleaned_rgba["domain"]
    fuga_rgba = cleaned_rgba["fuga"]

    # Create crisp pixel-art walk frames + mirrored cleave pose for variety
    walk_1_rgba = idle_rgba.rotate(4, resample=Image.Resampling.NEAREST, expand=False)
    walk_2_rgba = idle_rgba.rotate(-4, resample=Image.Resampling.NEAREST, expand=False)
    cleave_rgba = attack_rgba.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    # Load canonical one-eyed Sukuna Blob (宿坨) from assets/sukuna_blob.jpg (fallback: sukuna_defeat.jpg)
    blob_path = os.path.join(ASSETS_DIR, "sukuna_blob.jpg")
    defeat_path = os.path.join(ASSETS_DIR, "sukuna_defeat.jpg")
    if os.path.exists(blob_path):
        bs = Image.open(blob_path).convert("RGB")
        blob_rgba = _fit_bottom_center(_remove_green_bg(bs), target_w, int(target_h * 0.80))
        blob_full = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
        blob_full.paste(blob_rgba, (0, target_h - blob_rgba.height), blob_rgba)
    elif os.path.exists(defeat_path):
        ds = Image.open(defeat_path).convert("RGB")
        dw, dh = ds.size
        blob_rgba = _fit_bottom_center(_remove_green_bg(ds.crop((0, 0, dw // 2, dh))), target_w, int(target_h * 0.78))
        blob_full = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
        blob_full.paste(blob_rgba, (0, target_h - blob_rgba.height), blob_rgba)
    else:
        blob_full = idle_rgba

    # Load Ten Shadows Mahoraga summoning pose (vertical stacked fists)
    summon_path = os.path.join(ASSETS_DIR, "sukuna_summon.jpg")
    if os.path.exists(summon_path):
        sm = Image.open(summon_path).convert("RGB")
        summon_rgba = _fit_bottom_center(_remove_green_bg(sm), target_w, target_h)
    else:
        summon_rgba = domain_rgba

    # Load idle emotes: Maniacal Laugh (left) & Know your place, fool (right) from assets/sukuna_emotes.jpg
    emotes_path = os.path.join(ASSETS_DIR, "sukuna_emotes.jpg")
    if os.path.exists(emotes_path):
        es = Image.open(emotes_path).convert("RGB")
        ew, eh = es.size
        laugh_rgba = _fit_bottom_center(_remove_green_bg(es.crop((0, 0, ew // 2, eh))), target_w, target_h)
        know_rgba = _fit_bottom_center(_remove_green_bg(es.crop((ew // 2, 0, ew, eh))), target_w, target_h)
    else:
        laugh_rgba = attack_rgba
        know_rgba = idle_rgba

    return {
        "idle": _to_chroma(idle_rgba),
        "walk_1": _to_chroma(walk_1_rgba),
        "walk_2": _to_chroma(walk_2_rgba),
        "dismantle": _to_chroma(attack_rgba),
        "cleave": _to_chroma(cleave_rgba),
        "charge": _to_chroma(domain_rgba),
        "domain": _to_chroma(domain_rgba),
        "fuga": _to_chroma(fuga_rgba),
        "blob": _to_chroma(blob_full),
        "summon": _to_chroma(summon_rgba),
        "laugh": _to_chroma(laugh_rgba),
        "know_place": _to_chroma(know_rgba),
    }


def load_finger_image(size: int = 68) -> Image.Image:
    """Load the 32-bit pixel-art Sukuna's Cursed Finger from right half of assets/sukuna_defeat.jpg."""
    defeat_path = os.path.join(ASSETS_DIR, "sukuna_defeat.jpg")
    ds = Image.open(defeat_path).convert("RGB")
    dw, dh = ds.size
    finger_rgba = _fit_bottom_center(_remove_green_bg(ds.crop((dw // 2, 0, dw, dh))), size, size)
    return _to_chroma(finger_rgba, alpha_threshold=100)


def load_shrine_image(width: int = 460, height: int = 420) -> Image.Image:
    """Load and chroma-clean the Malevolent Shrine (伏魔御廚子) artwork."""
    shrine_path = os.path.join(ASSETS_DIR, "shrine.jpg")
    raw = Image.open(shrine_path).convert("RGB")
    cleaned = _remove_green_bg(raw)
    fitted = _fit_bottom_center(cleaned, width, height)
    return _to_chroma(fitted, alpha_threshold=100)
