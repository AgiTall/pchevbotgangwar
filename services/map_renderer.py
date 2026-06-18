import os
import io
import asyncio
import logging
from functools import partial
from PIL import Image, ImageDraw, ImageFont
from services.band_service import get_all_bands
from services.region_service import get_all_regions

logger = logging.getLogger(__name__)

ENABLE_LABELS = True
MAP_PATH = "assets/map.png"
REGIONS_DIR = "assets/regions"

# Scale factor applied before any processing.
# 9000×7004 at 0.3 → 2700×2101 — still crisp in Discord.
RENDER_SCALE = 0.3

# Path to the custom font bundled with the bot
_FONT_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "Transita Modern Semibold.ttf")

# ── In-memory caches (populated on first render, invalidated on file changes) ─
_font_cache: dict = {}                  # size -> ImageFont
_base_map_cache: "Image.Image | None" = None
_base_map_mtime: float = 0.0
# region_id -> {"alpha": Image (L-mode mask), "bbox": tuple | None}
_region_cache: dict = {}
_transparent_cache: "Image.Image | None" = None   # reusable blank RGBA layer


# ── Font helpers ──────────────────────────────────────────────────────────────

def hex_to_rgba(hex_color: str, alpha: int = 255) -> tuple:
    """Convert HEX color string to RGBA tuple."""
    hex_color = hex_color.lstrip('#')
    if len(hex_color) == 6:
        r, g, b = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
        return (r, g, b, alpha)
    elif len(hex_color) == 8:
        r, g, b, _ = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4, 6))
        return (r, g, b, alpha)
    return (255, 255, 255, alpha)


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load Transita Modern Semibold with fallbacks. Results are cached."""
    if size in _font_cache:
        return _font_cache[size]
    candidates = [_FONT_PATH, "arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"]
    font = None
    for name in candidates:
        try:
            font = ImageFont.truetype(name, size)
            break
        except (IOError, OSError):
            continue
    if font is None:
        font = ImageFont.load_default()
    _font_cache[size] = font
    return font


def _auto_font(draw: ImageDraw.ImageDraw, text: str, max_w: int, max_h: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Pick the largest font size whose rendered text still fits inside max_w × max_h."""
    for size in (22, 17, 14, 11, 9):
        font = _load_font(size)
        bb = draw.multiline_textbbox((0, 0), text, font=font, align="center")
        if (bb[2] - bb[0]) <= max_w and (bb[3] - bb[1]) <= max_h:
            return font
    return _load_font(9)


# ── Cache helpers ─────────────────────────────────────────────────────────────

def _get_base_map() -> "Image.Image":
    """
    Return a fresh copy of the cached downscaled base map.
    Reloads from disk only when the file's mtime changes.
    """
    global _base_map_cache, _base_map_mtime, _region_cache, _transparent_cache

    try:
        mtime = os.path.getmtime(MAP_PATH)
    except OSError:
        mtime = 0.0

    if _base_map_cache is None or mtime != _base_map_mtime:
        logger.info("(Re)loading base map from disk…")
        if not os.path.exists(MAP_PATH):
            logger.warning("Base map not found at %s, using blank canvas.", MAP_PATH)
            _base_map_cache = Image.new("RGBA", (1920, 1080), (30, 30, 30, 255))
        else:
            raw = Image.open(MAP_PATH).convert("RGBA")
            if RENDER_SCALE != 1.0:
                new_w = int(raw.width * RENDER_SCALE)
                new_h = int(raw.height * RENDER_SCALE)
                _base_map_cache = raw.resize((new_w, new_h), Image.LANCZOS)
                logger.info("Base map resized: %s → %s", raw.size, _base_map_cache.size)
            else:
                _base_map_cache = raw
        _base_map_mtime = mtime
        # Invalidate dependent caches when base map changes
        _region_cache.clear()
        _transparent_cache = None

    return _base_map_cache.copy()


def _get_transparent(size: tuple) -> "Image.Image":
    """Return a cached fully-transparent RGBA layer of the given size."""
    global _transparent_cache
    if _transparent_cache is None or _transparent_cache.size != size:
        _transparent_cache = Image.new("RGBA", size, (0, 0, 0, 0))
    return _transparent_cache


def _get_region_data(region_id: str, region_path: str, target_size: tuple) -> "dict | None":
    """
    Return cached region data: alpha mask (L-mode) and bounding box.
    Loads and resizes from disk only on first access per region.
    """
    if region_id in _region_cache:
        return _region_cache[region_id]

    try:
        img = Image.open(region_path).convert("RGBA")
    except Exception as exc:
        logger.error("Cannot open region %s: %s", region_path, exc)
        return None

    if img.size != target_size:
        img = img.resize(target_size, Image.LANCZOS)

    # Extract alpha channel as an L-mode image (smaller in memory, faster compositing)
    alpha = img.split()[3]
    bbox = img.getbbox()

    data = {"alpha": alpha, "bbox": bbox}
    _region_cache[region_id] = data
    logger.info("Cached region: %s", region_id)
    return data


# ── Core render ───────────────────────────────────────────────────────────────

def _render_map_sync(bands_dict: dict, region_dict: dict) -> io.BytesIO:
    """
    Heavy synchronous image rendering — runs in a thread pool executor.
    bands_dict : {band_id: Band}
    region_dict: {region_id: Region}

    Hot path: base map and region data are loaded once and cached in module globals.
    Subsequent renders only do compositing and text drawing.
    """
    # ── 1. Get cached base map (copy so we can draw on it) ────────────────────
    base_map = _get_base_map()
    target_size = base_map.size
    transparent = _get_transparent(target_size)
    draw = ImageDraw.Draw(base_map)

    # ── 2. Process regions ────────────────────────────────────────────────────
    if not os.path.exists(REGIONS_DIR):
        logger.warning("Regions directory not found: %s", REGIONS_DIR)
    else:
        for filename in sorted(os.listdir(REGIONS_DIR)):
            if not filename.lower().endswith(".png"):
                continue

            region_id = filename[:-4]
            region_path = os.path.join(REGIONS_DIR, filename)

            region_data = _get_region_data(region_id, region_path, target_size)
            if region_data is None:
                continue

            alpha = region_data["alpha"]
            bbox  = region_data["bbox"]

            reg = region_dict.get(region_id)

            # Colour & label
            if reg and reg.conflict_attacker_id and reg.conflict_defender_id:
                att_band = bands_dict.get(reg.conflict_attacker_id)
                def_band = bands_dict.get(reg.conflict_defender_id)
                
                if att_band and def_band:
                    c1 = hex_to_rgba(att_band.color, int(255 * 0.5))
                    c2 = hex_to_rgba(def_band.color, int(255 * 0.5))
                    label_text = f"Конфликт\n{att_band.name} Vs. {def_band.name}"
                    
                    if bbox:
                        reg_w = bbox[2] - bbox[0]
                        reg_h = bbox[3] - bbox[1]
                        import math
                        D = int(math.hypot(reg_w, reg_h)) + 40
                        pattern = Image.new("RGBA", (D, D), c1)
                        p_draw = ImageDraw.Draw(pattern)
                        stripe_width = 15
                        for px in range(0, D, stripe_width * 2):
                            p_draw.rectangle([px, 0, px + stripe_width - 1, D], fill=c2)
                        
                        pattern = pattern.rotate(30, resample=Image.NEAREST, expand=False)
                        left = (D - reg_w) // 2
                        top = (D - reg_h) // 2
                        cropped_pattern = pattern.crop((left, top, left + reg_w, top + reg_h))
                        
                        color_layer = Image.new("RGBA", target_size, (0, 0, 0, 0))
                        color_layer.paste(cropped_pattern, (bbox[0], bbox[1]))
                    else:
                        color_layer = Image.new("RGBA", target_size, c1)
                else:
                    color = hex_to_rgba("#808080", int(255 * 0.3))
                    color_layer = Image.new("RGBA", target_size, color)
                    label_text = region_id if ENABLE_LABELS else None

            elif reg and reg.owner_band_id and reg.owner_band_id in bands_dict:
                band = bands_dict[reg.owner_band_id]
                color = hex_to_rgba(band.color, int(255 * 0.5))   # 50 % opacity
                color_layer = Image.new("RGBA", target_size, color)
                label_text = f"{region_id}\nПринадлежит: {band.name}"
            else:
                color = hex_to_rgba("#808080", int(255 * 0.3))    # 30 % grey for neutral
                color_layer = Image.new("RGBA", target_size, color)
                label_text = region_id if ENABLE_LABELS else None

            # Apply colour mask using the cached alpha channel
            colored_region = Image.composite(color_layer, transparent, alpha)
            base_map = Image.alpha_composite(base_map, colored_region)
            # Re-bind draw to the new composite image
            draw = ImageDraw.Draw(base_map)

            # ── 3. Draw label ─────────────────────────────────────────────────
            if ENABLE_LABELS and label_text and bbox:
                reg_w = bbox[2] - bbox[0]
                reg_h = bbox[3] - bbox[1]

                # Skip tiny regions
                if reg_w < 40 or reg_h < 40:
                    continue

                cx = (bbox[0] + bbox[2]) // 2
                cy = (bbox[1] + bbox[3]) // 2

                font = _auto_font(draw, label_text, int(reg_w * 0.85), int(reg_h * 0.6))

                tb = draw.multiline_textbbox((0, 0), label_text, font=font, align="center")
                tx = cx - (tb[2] - tb[0]) // 2
                ty = cy - (tb[3] - tb[1]) // 2

                # Black outline (8 directions)
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        if dx or dy:
                            draw.multiline_text(
                                (tx + dx, ty + dy), label_text,
                                font=font, fill=(0, 0, 0, 255), align="center"
                            )
                # White fill
                draw.multiline_text(
                    (tx, ty), label_text,
                    font=font, fill=(255, 255, 255, 255), align="center"
                )

    # ── 4. Encode to PNG in memory ────────────────────────────────────────────
    output = io.BytesIO()
    base_map.save(output, format="PNG")
    output.seek(0)
    return output


async def generate_map(guild_id: int) -> io.BytesIO:
    """Async entry-point: fetch DB data, then render in a thread executor."""
    bands_list = await get_all_bands(guild_id)
    regions_list = await get_all_regions(guild_id)

    bands_dict = {b.id: b for b in bands_list}
    region_dict = {r.region_id: r for r in regions_list}

    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(
        None,
        partial(_render_map_sync, bands_dict, region_dict)
    )
