"""PowerPoint (.pptx) presentation builder with embedded Pillow visual diagrams."""

import io
import json
import math
from pathlib import Path
import textwrap
import uuid

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

NAVY = RGBColor(0x0F, 0x17, 0x2A)
PRIMARY_BLUE = RGBColor(0x19, 0x76, 0xD2)
LIGHT_BLUE = RGBColor(0xDB, 0xEA, 0xFE)
SOFT_BLUE_BG = RGBColor(0xEF, 0xF6, 0xFF)
SLATE_BG = RGBColor(0xF8, 0xFA, 0xFC)
BODY_TEXT = RGBColor(0x1E, 0x29, 0x3B)
SUBTLE_TEXT = RGBColor(0x33, 0x41, 0x55)
MUTED_TEXT = RGBColor(0x64, 0x74, 0x8B)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

# Pillow RGBA palette matching the LMS theme
PIL_NAVY = (15, 23, 42, 255)
PIL_BLUE = (25, 118, 210, 255)
PIL_SKY = (56, 189, 248, 255)
PIL_TEAL = (13, 148, 136, 255)
PIL_INDIGO = (79, 70, 229, 255)
PIL_CARD_BG = (255, 255, 255, 255)
PIL_PANEL_BG = (241, 245, 249, 255)
PIL_BORDER = (203, 213, 225, 255)
PIL_TEXT = (30, 41, 59, 255)
PIL_MUTED = (71, 85, 105, 255)
PIL_WHITE = (255, 255, 255, 255)

ACCENT_CYCLE = [
    (25, 118, 210, 255),
    (13, 148, 136, 255),
    (79, 70, 229, 255),
    (2, 132, 199, 255),
    (15, 118, 110, 255),
]


def _load_font(size: int, bold: bool = False):
    """Load a crisp TrueType font with safe cross-platform fallbacks."""
    candidates = (
        ["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"]
        if bold
        else ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"]
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def _draw_wrapped_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    x: int,
    y: int,
    max_chars: int,
    font,
    fill,
    line_height: int,
    max_lines: int = 3,
    center: bool = False,
):
    """Draw wrapped text within a bounding width and return ending y coordinate."""
    lines = textwrap.wrap(text or "", width=max_chars)[:max_lines]
    cur_y = y
    for line in lines:
        if center:
            bbox = draw.textbbox((0, 0), line, font=font)
            text_w = bbox[2] - bbox[0]
            draw.text((x - text_w // 2, cur_y), line, font=font, fill=fill)
        else:
            draw.text((x, cur_y), line, font=font, fill=fill)
        cur_y += line_height
    return cur_y


def _render_title_graphic() -> io.BytesIO:
    """Render a clean network/knowledge graphic PNG for the title slide."""
    width, height = 720, 720
    img = Image.new("RGBA", (width, height), (15, 23, 42, 255))
    draw = ImageDraw.Draw(img)

    cx, cy = width // 2, height // 2
    for radius, color in [
        (290, (30, 41, 59, 255)),
        (220, (23, 37, 84, 255)),
        (145, (25, 118, 210, 80)),
    ]:
        draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), outline=color, width=3)

    # Neural-style layered nodes
    layers = [
        [(150, 210), (150, 360), (150, 510)],
        [(360, 150), (360, 290), (360, 430), (360, 570)],
        [(570, 260), (570, 460)],
    ]
    for l_idx in range(len(layers) - 1):
        for x1, y1 in layers[l_idx]:
            for x2, y2 in layers[l_idx + 1]:
                draw.line((x1, y1, x2, y2), fill=(56, 189, 248, 140), width=3)

    node_colors = [PIL_SKY, PIL_BLUE, (34, 197, 94, 255)]
    for l_idx, layer in enumerate(layers):
        for nx, ny in layer:
            r = 26
            draw.ellipse((nx - r, ny - r, nx + r, ny + r), fill=node_colors[l_idx], outline=PIL_WHITE, width=4)

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


def _draw_arrow_down(draw: ImageDraw.ImageDraw, cx: int, y1: int, y2: int):
    """Draw a vertical connector arrow between diagram cards."""
    draw.line((cx, y1, cx, y2 - 8), fill=PIL_BLUE, width=5)
    draw.polygon([(cx - 10, y2 - 14), (cx + 10, y2 - 14), (cx, y2)], fill=PIL_BLUE)


def _render_slide_visual(visual: dict) -> io.BytesIO:
    """Render a topic-specific diagram PNG image for a content slide."""
    width, height = 920, 980
    img = Image.new("RGBA", (width, height), PIL_PANEL_BG)
    draw = ImageDraw.Draw(img)

    # Outer frame
    draw.rounded_rectangle((12, 12, width - 12, height - 12), radius=24, fill=PIL_PANEL_BG, outline=PIL_BORDER, width=3)

    title_font = _load_font(30, bold=True)
    label_font = _load_font(25, bold=True)
    detail_font = _load_font(20, bold=False)
    badge_font = _load_font(20, bold=True)

    # Header pill
    draw.rounded_rectangle((36, 32, width - 36, 102), radius=14, fill=PIL_NAVY)
    v_title = visual.get("title") or "Visual Breakdown"
    _draw_wrapped_text(draw, v_title, width // 2, 50, max_chars=36, font=title_font, fill=PIL_WHITE, line_height=34, max_lines=1, center=True)

    v_type = visual.get("type", "flow")
    items = (visual.get("items") or [])[:5]
    if not items:
        items = [{"label": "Core Concept", "detail": "Structured overview"}]

    if v_type == "concept_map" and len(items) >= 3:
        # Central hub + radiating nodes
        cx, cy = width // 2, 535
        hub_r = 95
        outer_nodes = items[:4]
        angles = [-135, -45, 135, 45]
        radius_x, radius_y = 245, 255

        for idx, node in enumerate(outer_nodes):
            rad = math.radians(angles[idx % len(angles)])
            nx = int(cx + radius_x * math.cos(rad))
            ny = int(cy + radius_y * math.sin(rad))
            draw.line((cx, cy, nx, ny), fill=PIL_BLUE, width=5)

            card_w, card_h = 330, 175
            x0 = max(36, min(width - 36 - card_w, nx - card_w // 2))
            y0 = max(130, min(height - 36 - card_h, ny - card_h // 2))
            accent = ACCENT_CYCLE[idx % len(ACCENT_CYCLE)]
            draw.rounded_rectangle((x0, y0, x0 + card_w, y0 + card_h), radius=16, fill=PIL_CARD_BG, outline=accent, width=4)
            draw.rounded_rectangle((x0, y0, x0 + card_w, y0 + 14), radius=8, fill=accent)
            _draw_wrapped_text(draw, node["label"], x0 + 18, y0 + 28, max_chars=22, font=label_font, fill=PIL_NAVY, line_height=28, max_lines=2)
            _draw_wrapped_text(draw, node.get("detail", ""), x0 + 18, y0 + 92, max_chars=28, font=detail_font, fill=PIL_MUTED, line_height=24, max_lines=3)

        draw.ellipse((cx - hub_r, cy - hub_r, cx + hub_r, cy + hub_r), fill=PIL_BLUE, outline=PIL_WHITE, width=6)
        _draw_wrapped_text(draw, v_title, cx, cy - 28, max_chars=14, font=badge_font, fill=PIL_WHITE, line_height=26, max_lines=2, center=True)

    elif v_type == "comparison" and len(items) >= 2:
        # Two-column comparison grid
        col_w = 400
        start_y = 140
        row_h = 230 if len(items) <= 4 else 185
        gap_y = 26
        for idx, node in enumerate(items[:4]):
            col = idx % 2
            row = idx // 2
            x0 = 42 + col * (col_w + 36)
            y0 = start_y + row * (row_h + gap_y)
            accent = ACCENT_CYCLE[idx % len(ACCENT_CYCLE)]
            draw.rounded_rectangle((x0, y0, x0 + col_w, y0 + row_h), radius=18, fill=PIL_CARD_BG, outline=PIL_BORDER, width=2)
            draw.rounded_rectangle((x0, y0, x0 + col_w, y0 + 54), radius=14, fill=accent)
            _draw_wrapped_text(draw, node["label"], x0 + 18, y0 + 14, max_chars=24, font=label_font, fill=PIL_WHITE, line_height=26, max_lines=1)
            _draw_wrapped_text(draw, node.get("detail", ""), x0 + 20, y0 + 76, max_chars=30, font=detail_font, fill=PIL_TEXT, line_height=28, max_lines=4)
    else:
        # "flow" or "layers" vertical stack
        n = len(items)
        top_y = 132
        avail_h = height - top_y - 36
        gap = 34 if v_type == "flow" else 20
        card_h = min(160, (avail_h - gap * max(0, n - 1)) // n)

        for idx, node in enumerate(items):
            y0 = top_y + idx * (card_h + gap)
            x0 = 48 if v_type == "flow" else 48 + idx * 14
            x1 = width - 48 if v_type == "flow" else width - 48 - idx * 14
            accent = ACCENT_CYCLE[idx % len(ACCENT_CYCLE)]

            draw.rounded_rectangle((x0, y0, x1, y0 + card_h), radius=16, fill=PIL_CARD_BG, outline=PIL_BORDER, width=2)
            draw.rounded_rectangle((x0, y0, x0 + 16, y0 + card_h), radius=8, fill=accent)

            # Number badge
            bx, by = x0 + 52, y0 + card_h // 2
            draw.ellipse((bx - 22, by - 22, bx + 22, by + 22), fill=accent)
            draw.text((bx - 7, by - 13), str(idx + 1), font=badge_font, fill=PIL_WHITE)

            text_x = x0 + 96
            _draw_wrapped_text(draw, node["label"], text_x, y0 + 18, max_chars=36, font=label_font, fill=PIL_NAVY, line_height=28, max_lines=1)
            if node.get("detail"):
                _draw_wrapped_text(draw, node["detail"], text_x, y0 + 58, max_chars=46, font=detail_font, fill=PIL_MUTED, line_height=25, max_lines=3)

            if v_type == "flow" and idx < n - 1:
                _draw_arrow_down(draw, width // 2, y0 + card_h + 2, y0 + card_h + gap - 2)

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


def _add_rect(slide, left, top, width, height, fill_color):
    """Add a borderless solid-fill rectangle shape to a slide."""
    shape = slide.shapes.add_shape(1, left, top, width, height)  # 1 = MSO_SHAPE.RECTANGLE
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    shape.line.fill.background()
    return shape


def build_pptx_deck(outline: dict, output_dir: str, author_name: str = "") -> tuple[str, int]:
    """Build a styled widescreen .pptx file with explanations and embedded PNG diagrams."""
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    # 1. Title Slide with network graphic
    title_slide = prs.slides.add_slide(blank_layout)
    _add_rect(title_slide, Inches(0), Inches(0), Inches(13.333), Inches(7.5), NAVY)
    _add_rect(title_slide, Inches(0), Inches(0), Inches(0.32), Inches(7.5), PRIMARY_BLUE)

    title_graphic = _render_title_graphic()
    title_slide.shapes.add_picture(title_graphic, Inches(8.1), Inches(1.4), width=Inches(4.6))

    title_box = title_slide.shapes.add_textbox(Inches(0.95), Inches(1.8), Inches(6.9), Inches(2.2))
    title_tf = title_box.text_frame
    title_tf.word_wrap = True
    p_title = title_tf.paragraphs[0]
    p_title.text = outline["deck_title"]
    p_title.font.size = Pt(38)
    p_title.font.bold = True
    p_title.font.color.rgb = WHITE

    sub_box = title_slide.shapes.add_textbox(Inches(0.95), Inches(4.15), Inches(6.8), Inches(1.4))
    sub_tf = sub_box.text_frame
    sub_tf.word_wrap = True
    p_sub = sub_tf.paragraphs[0]
    p_sub.text = outline.get("subtitle", "")
    p_sub.font.size = Pt(18)
    p_sub.font.color.rgb = LIGHT_BLUE

    footer_box = title_slide.shapes.add_textbox(Inches(0.95), Inches(6.45), Inches(7.5), Inches(0.5))
    footer_tf = footer_box.text_frame
    p_foot = footer_tf.paragraphs[0]
    p_foot.text = (
        f"Prepared by {author_name} | AI-LMS-Advanced"
        if author_name
        else "AI-LMS-Advanced Academic Deck"
    )
    p_foot.font.size = Pt(13)
    p_foot.font.color.rgb = MUTED_TEXT

    # 2. Content Slides (Left: detailed teaching points; Right: embedded diagram PNG)
    slides_data = outline.get("slides", [])
    total_slides = 1 + len(slides_data)

    for idx, slide_data in enumerate(slides_data, start=2):
        slide = prs.slides.add_slide(blank_layout)
        _add_rect(slide, Inches(0), Inches(0), Inches(13.333), Inches(7.5), SLATE_BG)
        _add_rect(slide, Inches(0), Inches(0), Inches(13.333), Inches(1.25), NAVY)
        _add_rect(slide, Inches(0), Inches(1.25), Inches(13.333), Inches(0.08), PRIMARY_BLUE)

        # Section label
        sec_box = slide.shapes.add_textbox(Inches(0.65), Inches(0.18), Inches(11.8), Inches(0.32))
        sec_tf = sec_box.text_frame
        p_sec = sec_tf.paragraphs[0]
        p_sec.text = str(slide_data.get("section", "Topic")).upper()
        p_sec.font.size = Pt(11)
        p_sec.font.bold = True
        p_sec.font.color.rgb = LIGHT_BLUE

        # Slide title
        head_box = slide.shapes.add_textbox(Inches(0.65), Inches(0.48), Inches(12.0), Inches(0.65))
        head_tf = head_box.text_frame
        head_tf.word_wrap = True
        p_head = head_tf.paragraphs[0]
        p_head.text = slide_data["title"]
        p_head.font.size = Pt(24)
        p_head.font.bold = True
        p_head.font.color.rgb = WHITE

        # Left column card: detailed explanations
        has_takeaway = bool(slide_data.get("takeaway"))
        left_card_h = Inches(4.25) if has_takeaway else Inches(5.3)
        _add_rect(slide, Inches(0.65), Inches(1.6), Inches(7.15), left_card_h, WHITE)

        body_box = slide.shapes.add_textbox(Inches(0.9), Inches(1.75), Inches(6.65), left_card_h - Inches(0.25))
        body_tf = body_box.text_frame
        body_tf.word_wrap = True

        first_para = True
        if slide_data.get("summary"):
            p_sum = body_tf.paragraphs[0]
            first_para = False
            p_sum.text = slide_data["summary"]
            p_sum.font.size = Pt(14)
            p_sum.font.bold = True
            p_sum.font.color.rgb = PRIMARY_BLUE
            p_sum.space_after = Pt(10)

        points = slide_data.get("points") or [
            {"heading": "", "detail": b} for b in slide_data.get("bullets", [])
        ]
        for pt in points:
            p = body_tf.paragraphs[0] if first_para else body_tf.add_paragraph()
            first_para = False
            p.space_after = Pt(9)
            if pt.get("heading"):
                r_head = p.add_run()
                r_head.text = f"• {pt['heading']}: "
                r_head.font.size = Pt(13.5)
                r_head.font.bold = True
                r_head.font.color.rgb = NAVY

                r_det = p.add_run()
                r_det.text = pt["detail"]
                r_det.font.size = Pt(13)
                r_det.font.color.rgb = BODY_TEXT
            else:
                r_det = p.add_run()
                r_det.text = f"• {pt['detail']}"
                r_det.font.size = Pt(13.5)
                r_det.font.color.rgb = BODY_TEXT

        # Key Takeaway callout box at bottom left
        if has_takeaway:
            _add_rect(slide, Inches(0.65), Inches(6.02), Inches(7.15), Inches(0.92), SOFT_BLUE_BG)
            _add_rect(slide, Inches(0.65), Inches(6.02), Inches(0.1), Inches(0.92), PRIMARY_BLUE)
            tk_box = slide.shapes.add_textbox(Inches(0.9), Inches(6.12), Inches(6.7), Inches(0.75))
            tk_tf = tk_box.text_frame
            tk_tf.word_wrap = True
            p_tk = tk_tf.paragraphs[0]
            r_lbl = p_tk.add_run()
            r_lbl.text = "Key Insight: "
            r_lbl.font.size = Pt(12.5)
            r_lbl.font.bold = True
            r_lbl.font.color.rgb = PRIMARY_BLUE
            r_val = p_tk.add_run()
            r_val.text = slide_data["takeaway"]
            r_val.font.size = Pt(12.5)
            r_val.font.color.rgb = SUBTLE_TEXT

        # Right column: embedded visual diagram PNG
        visual_meta = slide_data.get("visual") or {
            "type": "flow",
            "title": slide_data["title"],
            "items": [{"label": p.get("heading") or "Concept", "detail": p.get("detail", "")[:70]} for p in points],
        }
        visual_img = _render_slide_visual(visual_meta)
        slide.shapes.add_picture(visual_img, Inches(8.05), Inches(1.6), width=Inches(4.65))

        # Slide number footer
        num_box = slide.shapes.add_textbox(Inches(11.3), Inches(7.02), Inches(1.4), Inches(0.35))
        num_tf = num_box.text_frame
        p_num = num_tf.paragraphs[0]
        p_num.alignment = PP_ALIGN.RIGHT
        p_num.text = f"{idx} / {total_slides}"
        p_num.font.size = Pt(11.5)
        p_num.font.color.rgb = MUTED_TEXT

    filename = f"ppt_{uuid.uuid4().hex}.pptx"
    output_dir_path = Path(output_dir)
    target_path = output_dir_path / filename
    prs.save(str(target_path))

    # Save structured outline sidecar JSON for crisp in-browser slide viewing
    sidecar_path = output_dir_path / f"{filename}.json"
    sidecar_payload = {
        "deck_title": outline.get("deck_title", ""),
        "subtitle": outline.get("subtitle", ""),
        "author_name": author_name,
        "slides": slides_data,
    }
    sidecar_path.write_text(json.dumps(sidecar_payload, ensure_ascii=False), encoding="utf-8")

    return filename, total_slides


def get_ppt_preview_data(filename: str, output_dir: str) -> dict:
    """Load structured slide preview data from sidecar JSON or extract from .pptx."""
    output_dir_path = Path(output_dir)
    sidecar_path = output_dir_path / f"{filename}.json"
    if sidecar_path.exists():
        return json.loads(sidecar_path.read_text(encoding="utf-8"))

    ppt_path = output_dir_path / filename
    if not ppt_path.exists():
        raise FileNotFoundError("Presentation file missing on server.")

    prs = Presentation(str(ppt_path))
    slides = []
    deck_title = "Presentation"
    subtitle = ""

    for idx, slide in enumerate(prs.slides):
        texts = [
            shape.text.strip()
            for shape in slide.shapes
            if shape.has_text_frame and shape.text.strip()
        ]
        if idx == 0:
            if texts:
                deck_title = texts[0]
            if len(texts) > 1:
                subtitle = texts[1]
        else:
            slides.append({
                "section": texts[0] if len(texts) > 0 else "Slide",
                "title": texts[1] if len(texts) > 1 else f"Slide {idx + 1}",
                "summary": "",
                "points": [{"heading": "", "detail": t} for t in texts[2:-1]],
                "takeaway": "",
                "visual": None,
            })

    return {
        "deck_title": deck_title,
        "subtitle": subtitle,
        "author_name": "",
        "slides": slides,
    }
