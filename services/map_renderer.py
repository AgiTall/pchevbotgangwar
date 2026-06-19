import os
import io
import asyncio
import logging
import colorsys
from functools import partial
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops, ImageEnhance
from services.band_service import get_all_bands
from services.region_service import get_all_regions

logger = logging.getLogger(__name__)

def _desaturate_rgba(r, g, b, a, factor=0.7):
    """Mute the color to fit the premium RDR2 style."""
    h, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
    s *= factor
    l = min(l, 0.6) # Prevent it from being too bright
    r_new, g_new, b_new = colorsys.hls_to_rgb(h, l, s)
    return (int(r_new * 255), int(g_new * 255), int(b_new * 255), a)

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
                
            # Dim and desaturate the base map
            _base_map_cache = ImageEnhance.Color(_base_map_cache).enhance(0.8)
            _base_map_cache = ImageEnhance.Brightness(_base_map_cache).enhance(0.7)
            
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

    alpha_cropped = None
    centroid = None
    if bbox:
        alpha_cropped = alpha.crop(bbox)
        
        # Calculate center of mass (centroid) of the alpha mask
        w, h = alpha_cropped.size
        data_bytes = alpha_cropped.tobytes()
        sx = 0
        sy = 0
        c = 0
        for i, val in enumerate(data_bytes):
            if val > 128:
                sx += i % w
                sy += i // w
                c += 1
        if c > 0:
            centroid = (bbox[0] + sx // c, bbox[1] + sy // c)
        else:
            centroid = ((bbox[0] + bbox[2]) // 2, (bbox[1] + bbox[3]) // 2)

        # Create border mask (11 filter gives 5px stroke)
        eroded_alpha = alpha_cropped.filter(ImageFilter.MinFilter(11))
        border_alpha = ImageChops.subtract(alpha_cropped, eroded_alpha)
        
        # Create feathered mask (soften the whole mask)
        feathered_alpha = alpha_cropped.filter(ImageFilter.GaussianBlur(3))

    data = {
        "alpha": alpha_cropped,
        "border_alpha": border_alpha,
        "feathered_alpha": feathered_alpha,
        "bbox": bbox,
        "centroid": centroid
    }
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
    draw = ImageDraw.Draw(base_map)
    placed_text_bboxes = []  # To keep track of placed labels and avoid overlap
    labels_to_draw = []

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

            alpha_cropped = region_data["alpha"]
            bbox  = region_data["bbox"]

            if bbox is None or alpha_cropped is None:
                continue

            reg_w = bbox[2] - bbox[0]
            reg_h = bbox[3] - bbox[1]
            region_size = (reg_w, reg_h)

            reg = region_dict.get(region_id)

            # Colour & label
            pattern_image = None
            border_image = None
            
            border_alpha = region_data.get("border_alpha")
            feathered_alpha = region_data.get("feathered_alpha")
            
            text_color = (255, 255, 255, 255)
            halo_color = (0, 0, 0, 255)
            
            if reg and reg.conflict_attacker_id and reg.conflict_defender_id:
                att_band = bands_dict.get(reg.conflict_attacker_id)
                def_band = bands_dict.get(reg.conflict_defender_id)
                
                if att_band and def_band:
                    c1_raw = hex_to_rgba(att_band.color, 255)
                    c2_raw = hex_to_rgba(def_band.color, 255)
                    
                    c1 = _desaturate_rgba(c1_raw[0], c1_raw[1], c1_raw[2], int(255 * 0.6))
                    c2 = _desaturate_rgba(c2_raw[0], c2_raw[1], c2_raw[2], int(255 * 0.6))
                    
                    label_text = f"{region_id}\nКонфликт\n{att_band.name} Vs. {def_band.name}"
                    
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
                    pattern_image = pattern.crop((left, top, left + reg_w, top + reg_h))
                    
                    border_color = (30, 30, 30, 180)
                    border_image = Image.new("RGBA", region_size, border_color)
                else:
                    border_color = (50, 50, 50, 150)
                    border_image = Image.new("RGBA", region_size, border_color)
                    pattern_image = Image.new("RGBA", region_size, (255, 255, 255, 10))
                    label_text = region_id if ENABLE_LABELS else None
                    text_color = (220, 220, 220, 255)
                    halo_color = (30, 30, 30, 255)

            elif reg and reg.owner_band_id and reg.owner_band_id in bands_dict:
                band = bands_dict[reg.owner_band_id]
                c_raw = hex_to_rgba(band.color, 255)
                color = _desaturate_rgba(c_raw[0], c_raw[1], c_raw[2], int(255 * 0.8)) # 80% opacity
                pattern_image = Image.new("RGBA", region_size, color)
                
                border_color = (20, 20, 20, 200)
                border_image = Image.new("RGBA", region_size, border_color)
                
                label_text = f"{region_id}\nПринадлежит: {band.name}"
            else:
                border_color = (50, 50, 50, 150)
                border_image = Image.new("RGBA", region_size, border_color)
                pattern_image = Image.new("RGBA", region_size, (255, 255, 255, 10)) # faint tint
                label_text = region_id if ENABLE_LABELS else None
                text_color = (220, 220, 220, 255)
                halo_color = (30, 30, 30, 255)

            base_crop = base_map.crop((bbox[0], bbox[1], bbox[2], bbox[3]))
            transparent_crop = Image.new("RGBA", region_size, (0, 0, 0, 0))
            
            # Apply feathered fill
            if pattern_image and feathered_alpha:
                colored_region = Image.composite(pattern_image, transparent_crop, feathered_alpha)
                base_crop = Image.alpha_composite(base_crop, colored_region)
                
            # Apply border
            if border_image and border_alpha:
                border_region = Image.composite(border_image, transparent_crop, border_alpha)
                base_crop = Image.alpha_composite(base_crop, border_region)

            base_map.paste(base_crop, (bbox[0], bbox[1]))

            # Save label info for second pass to ensure text is always on top
            if ENABLE_LABELS and label_text and bbox:
                labels_to_draw.append({
                    "label_text": label_text,
                    "bbox": bbox,
                    "region_data": region_data,
                    "text_color": text_color,
                    "halo_color": halo_color
                })

        # ── 3. Draw all labels (Pass 2) ───────────────────────────────────────
        for label_info in labels_to_draw:
            label_text = label_info["label_text"]
            bbox = label_info["bbox"]
            region_data = label_info["region_data"]
            text_color = label_info["text_color"]
            halo_color = label_info["halo_color"]

            reg_w = bbox[2] - bbox[0]
            reg_h = bbox[3] - bbox[1]

            # Skip tiny regions
            if reg_w < 40 or reg_h < 40:
                continue

            if "centroid" in region_data and region_data["centroid"]:
                cx, cy = region_data["centroid"]
            else:
                cx = (bbox[0] + bbox[2]) // 2
                cy = (bbox[1] + bbox[3]) // 2

            font = _auto_font(draw, label_text, int(reg_w * 0.85), int(reg_h * 0.6))

            tb = draw.multiline_textbbox((0, 0), label_text, font=font, align="center")
            text_w = tb[2] - tb[0]
            text_h = tb[3] - tb[1]

            # --- Spiral search to prevent text overlaps ---
            padding = 5
            dx, dy = 0, 1
            segment_length = 1
            segment_passed = 0
            step = 10
            cx_try, cy_try = cx, cy

            for _ in range(200):
                current_box = (
                    cx_try - text_w // 2 - padding,
                    cy_try - text_h // 2 - padding,
                    cx_try + text_w // 2 + padding,
                    cy_try + text_h // 2 + padding
                )
                overlap = False
                for pbox in placed_text_bboxes:
                    if not (current_box[2] <= pbox[0] or current_box[0] >= pbox[2] or 
                            current_box[3] <= pbox[1] or current_box[1] >= pbox[3]):
                        overlap = True
                        break
                if not overlap:
                    break
                
                cx_try += dx * step
                cy_try += dy * step
                segment_passed += 1
                if segment_passed == segment_length:
                    segment_passed = 0
                    dx, dy = -dy, dx  # Turn right
                    if dy == 0:
                        segment_length += 1

            placed_text_bboxes.append((
                cx_try - text_w // 2,
                cy_try - text_h // 2,
                cx_try + text_w // 2,
                cy_try + text_h // 2
            ))

            tx = cx_try - text_w // 2 - tb[0]
            ty = cy_try - text_h // 2 - tb[1]

            # Black outline (8 directions)
            for odx in (-1, 0, 1):
                for ody in (-1, 0, 1):
                    if odx or ody:
                        draw.multiline_text(
                            (tx + odx, ty + ody), label_text,
                            font=font, fill=halo_color, align="center"
                        )
            # White fill
            draw.multiline_text(
                (tx, ty), label_text,
                font=font, fill=text_color, align="center"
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
