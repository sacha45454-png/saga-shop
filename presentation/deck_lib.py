"""Примитивы оформления презентации (python-pptx): тема, текст, карточки, код, схемы.

Используется только скриптом сборки презентации; рантайму сервисов не нужен.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable, Sequence

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Emu, Inches, Pt

# ---------------------------------------------------------------------------
# Палитра
# ---------------------------------------------------------------------------
NAVY = RGBColor.from_string("15304B")
NAVY_DARK = RGBColor.from_string("0F2235")
NAVY_LIGHT = RGBColor.from_string("22496E")
NAVY_SOFT = RGBColor.from_string("1B3B5B")
NAVY_LINE = RGBColor.from_string("2E5679")
CREAM = RGBColor.from_string("F4F1EA")
CARD = RGBColor.from_string("FFFEFC")
WHITE = RGBColor.from_string("FFFFFF")
INK = RGBColor.from_string("1A2530")
MUTED = RGBColor.from_string("68737F")
MUTED_LIGHT = RGBColor.from_string("A9B8C6")
LINE = RGBColor.from_string("E3DCD0")
ORANGE = RGBColor.from_string("E0783C")
ORANGE_DARK = RGBColor.from_string("C05A20")
ORANGE_LIGHT = RGBColor.from_string("FBE9DD")
ORANGE_PALE = RGBColor.from_string("FDF4EE")
GREEN = RGBColor.from_string("167A58")
GREEN_LIGHT = RGBColor.from_string("E5F4ED")
GREEN_LINE = RGBColor.from_string("BCE0CF")
AMBER = RGBColor.from_string("A35F0A")
AMBER_LIGHT = RGBColor.from_string("FBF2E2")
AMBER_LINE = RGBColor.from_string("EAD5B0")
RED = RGBColor.from_string("B93848")
RED_LIGHT = RGBColor.from_string("FBECEF")
RED_LINE = RGBColor.from_string("F0CCD2")
BLUE = RGBColor.from_string("2C6A9E")
BLUE_LIGHT = RGBColor.from_string("E9F1F8")
BLUE_LINE = RGBColor.from_string("C6DBEB")
CODE_BG = RGBColor.from_string("142435")
CODE_BG_2 = RGBColor.from_string("1D3148")
CODE_TEXT = RGBColor.from_string("DDE9F4")
CODE_MUTED = RGBColor.from_string("8CA3BA")
CODE_COMMENT = RGBColor.from_string("F2AE7C")
CODE_KEYWORD = RGBColor.from_string("F3C77B")
CODE_STRING = RGBColor.from_string("9AD6B2")
CODE_FUNC = RGBColor.from_string("8CC8F0")

FONT = "Segoe UI"
MONO = "Consolas"
SLIDE_W = 13.333
SLIDE_H = 7.5
TOTAL_SLIDES = 13

_ALIGN = {
    "left": PP_ALIGN.LEFT,
    "center": PP_ALIGN.CENTER,
    "right": PP_ALIGN.RIGHT,
    "justify": PP_ALIGN.JUSTIFY,
}
_ANCHOR = {
    "top": MSO_ANCHOR.TOP,
    "middle": MSO_ANCHOR.MIDDLE,
    "bottom": MSO_ANCHOR.BOTTOM,
}

DASH = MSO_LINE_DASH_STYLE.DASH
ROUND_DOT = MSO_LINE_DASH_STYLE.ROUND_DOT


# ---------------------------------------------------------------------------
# Документ и фоны
# ---------------------------------------------------------------------------
def new_presentation() -> Presentation:
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    return prs


def add_slide(prs: Presentation, bg: RGBColor = CREAM):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = bg
    return slide


def _drop_style(shape) -> None:
    """Убрать тему p:style (иначе PowerPoint добавляет тени/обводки из темы)."""
    element = shape._element
    style = element.find(qn("p:style"))
    if style is not None:
        element.remove(style)


def _soft_shadow(shape, blur_pt: float = 10, dist_pt: float = 2.2, alpha: int = 15000) -> None:
    """Мягкая тень под карточкой (эффект для autoshape)."""
    spPr = shape._element.spPr
    effect = parse_xml(
        f'<a:effectLst {nsdecls("a")}>'
        f'<a:outerShdw blurRad="{int(blur_pt * 12700)}" dist="{int(dist_pt * 12700)}" '
        f'dir="5400000" algn="ctr" rotWithShape="0">'
        f'<a:srgbClr val="0F2235"><a:alpha val="{alpha}"/></a:srgbClr>'
        f"</a:outerShdw></a:effectLst>"
    )
    old = spPr.find(qn("a:effectLst"))
    if old is not None:
        spPr.remove(old)
    spPr.append(effect)


def box(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    fill: RGBColor | None = None,
    line: RGBColor | None = None,
    line_w: float = 0.75,
    radius: float = 0.14,
    dash=None,
    shadow: bool = False,
    shape_type=None,
):
    """Прямоугольник/карточка с заливкой, рамкой и опциональной тенью."""
    if shape_type is None:
        shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius and radius > 0 else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    _drop_style(shp)
    if shape_type == MSO_SHAPE.ROUNDED_RECTANGLE and radius:
        shp.adjustments[0] = min(0.5, radius / max(0.01, min(w, h)))
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(line_w)
        if dash is not None:
            shp.line.dash_style = dash
    shp.shadow.inherit = False
    if shadow:
        _soft_shadow(shp)
    shp.text_frame.text = ""
    return shp


def card(slide, x, y, w, h, *, fill=CARD, line=LINE, radius=0.16, shadow=True, line_w=0.9):
    return box(
        slide,
        x,
        y,
        w,
        h,
        fill=fill,
        line=line,
        line_w=line_w,
        radius=radius,
        shadow=shadow,
    )


def oval(slide, x, y, d, *, fill, line=None, line_w=0.75):
    shp = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    _drop_style(shp)
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(line_w)
    shp.shadow.inherit = False
    shp.text_frame.text = ""
    return shp


def line(
    slide,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    *,
    color=LINE,
    width: float = 1.25,
    arrow: bool = False,
    start_arrow: bool = False,
    dash=None,
):
    conn = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)
    )
    _drop_style(conn)
    conn.line.color.rgb = color
    conn.line.width = Pt(width)
    if dash is not None:
        conn.line.dash_style = dash
    ln = conn.line._get_or_add_ln()
    if start_arrow:
        ln.append(parse_xml(f'<a:headEnd {nsdecls("a")} type="triangle" w="med" len="med"/>'))
    if arrow:
        ln.append(parse_xml(f'<a:tailEnd {nsdecls("a")} type="triangle" w="med" len="med"/>'))
    conn._element.spPr.append(parse_xml(f'<a:effectLst {nsdecls("a")}/>'))
    return conn


# ---------------------------------------------------------------------------
# Текст
# ---------------------------------------------------------------------------
def R(txt: str, **opts) -> tuple[str, dict]:
    """Короткая запись для run'а в rich-параграфе: R("текст", color=ORANGE)."""
    return (txt, opts)


def _apply_font(run, *, size, color, bold, italic, font, tracking=None) -> None:
    f = run.font
    f.size = Pt(size)
    f.bold = bold
    f.italic = italic
    f.name = font
    f.color.rgb = color
    if tracking:
        run._r.get_or_add_rPr().set("spc", str(int(tracking)))


def _style_paragraph(
    p,
    *,
    align: str = "left",
    spacing: float | None = None,
    before: float = 0,
    after: float = 0,
    bullet: str | None = None,
    bullet_color: RGBColor | None = None,
    indent: float = 0.0,
    level: int = 0,
) -> None:
    p.alignment = _ALIGN[align]
    if spacing is not None:
        p.line_spacing = spacing
    if before:
        p.space_before = Pt(before)
    if after:
        p.space_after = Pt(after)
    if bullet:
        pPr = p._p.get_or_add_pPr()
        base = 0.21 + 0.24 * level + indent
        pPr.set("marL", str(int(Inches(base))))
        pPr.set("indent", str(int(-Inches(0.21))))
        col = str(bullet_color or INK)
        wrapper = parse_xml(
            f'<a:pPr {nsdecls("a")}>'
            f'<a:buClr><a:srgbClr val="{col}"/></a:buClr>'
            f'<a:buFont typeface="Arial"/>'
            f'<a:buChar char="{bullet}"/>'
            f"</a:pPr>"
        )
        for child in list(wrapper):
            pPr.append(child)


def text(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    content,
    *,
    size: float = 14,
    color: RGBColor = INK,
    bold: bool = False,
    font: str = FONT,
    italic: bool = False,
    align: str = "left",
    anchor: str = "top",
    spacing: float | None = 1.08,
    after: float = 0,
    before: float = 0,
    margin: float = 0.0,
    tracking: float | None = None,
    wrap: bool = True,
):
    """Текстбox с поддержкой абзацев-dict'ов и rich-runs.

    content: строка (разбивается по \\n), список строк/dict'ов.
    dict-параграф: {"text": ...} или {"runs": [(текст, {опции})], size=, color=, bold=,
    align=, bullet=, bullet_color=, after=, before=, spacing=, indent=, level=}.
    """
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = wrap
    tf.auto_size = MSO_AUTO_SIZE.NONE
    m = Inches(margin)
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = m
    tf.vertical_anchor = _ANCHOR[anchor]

    if isinstance(content, str):
        paragraphs: Sequence[Any] = content.split("\n")
    else:
        paragraphs = content

    first = True
    for raw in paragraphs:
        spec = raw if isinstance(raw, dict) else {"text": raw}
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        _style_paragraph(
            p,
            align=spec.get("align", align),
            spacing=spec.get("spacing", spacing),
            before=spec.get("before", before),
            after=spec.get("after", after),
            bullet=spec.get("bullet"),
            bullet_color=spec.get("bullet_color", color),
            indent=spec.get("indent", 0.0),
            level=spec.get("level", 0),
        )
        base = {
            "size": spec.get("size", size),
            "color": spec.get("color", color),
            "bold": spec.get("bold", bold),
            "italic": spec.get("italic", italic),
            "font": spec.get("font", font),
            "tracking": spec.get("tracking", tracking),
        }
        runs = spec.get("runs")
        if runs is None:
            runs = [(spec.get("text", ""), {})]
        for run_text, opts in runs:
            run = p.add_run()
            run.text = run_text
            merged = {**base, **opts}
            _apply_font(
                run,
                size=merged["size"],
                color=merged["color"],
                bold=merged["bold"],
                italic=merged["italic"],
                font=merged["font"],
                tracking=merged.get("tracking"),
            )
    return tb


def bullets(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    items: Iterable[Any],
    *,
    size: float = 13,
    color: RGBColor = INK,
    marker_color: RGBColor = ORANGE,
    marker: str = "•",
    spacing: float = 1.1,
    after: float = 5,
    font: str = FONT,
    anchor: str = "top",
):
    """Маркированный список. Элемент: str, (str, opts) или dict (поддерживает runs=)."""
    paras = []
    for item in items:
        if isinstance(item, str):
            spec: dict = {"text": item}
        elif isinstance(item, tuple):
            spec = dict(item[1])
            spec.setdefault("text", item[0])
        elif isinstance(item, dict):
            spec = dict(item)
        elif isinstance(item, list):
            # либо [{"runs": [...]}], либо просто список run'ов [(текст, опции), ...]
            if len(item) == 1 and isinstance(item[0], dict):
                spec = dict(item[0])
            else:
                spec = {"runs": item}
        else:
            raise TypeError(f"Неподдерживаемый элемент списка: {item!r}")
        spec.setdefault("bullet", spec.pop("marker_char", marker))
        spec.setdefault("bullet_color", spec.get("marker_color", marker_color))
        spec.setdefault("size", size)
        spec.setdefault("color", color)
        spec.setdefault("after", after)
        spec.setdefault("spacing", spacing)
        paras.append(spec)
    return text(
        slide,
        x,
        y,
        w,
        h,
        paras,
        size=size,
        color=color,
        spacing=spacing,
        after=after,
        font=font,
        anchor=anchor,
    )


def chip_width(label: str, *, size: float = 10.5, pad: float = 0.14, mono: bool = False, bold: bool = True) -> float:
    factor = 0.0087 if mono else (0.0082 if bold else 0.0079)
    return round(pad * 2 + len(label) * size * factor, 3)


def chip(
    slide,
    x: float,
    y: float,
    label: str,
    *,
    fill: RGBColor,
    color: RGBColor,
    line_color: RGBColor | None = None,
    size: float = 10.5,
    h: float = 0.32,
    pad: float = 0.14,
    bold: bool = True,
    font: str = FONT,
    mono: bool = False,
    width: float | None = None,
) -> float:
    """Плашка-пилюля. Возвращает вычисленную ширину."""
    w = width if width is not None else chip_width(label, size=size, pad=pad, mono=mono, bold=bold)
    box(
        slide,
        x,
        y,
        w,
        h,
        fill=fill,
        line=line_color,
        line_w=0.8 if line_color else 0.0,
        radius=h / 2,
    )
    text(
        slide,
        x,
        y,
        w,
        h,
        label,
        size=size,
        color=color,
        bold=bold,
        font=font,
        align="center",
        anchor="middle",
        spacing=None,
    )
    return w


def badge(slide, x: float, y: float, d: float, label: str, *, fill, color, size: float = 12, font: str = FONT, bold: bool = True, line_color=None):
    """Круглый бейдж с цифрой/символом по центру."""
    oval(slide, x, y, d, fill=fill, line=line_color)
    text(slide, x, y, d, d, label, size=size, color=color, bold=bold, font=font, align="center", anchor="middle", spacing=None)


# ---------------------------------------------------------------------------
# Каркас слайда
# ---------------------------------------------------------------------------
def header(
    slide,
    number: int,
    kicker: str,
    title: str,
    subtitle: str | None = None,
    *,
    total: int = TOTAL_SLIDES,
) -> None:
    text(slide, 0.62, 0.34, 10.5, 0.28, kicker, size=10.5, color=ORANGE, bold=True, tracking=140, spacing=None)
    text(slide, 0.62, 0.6, 11.0, 0.58, title, size=25.5, color=NAVY, bold=True, spacing=0.98)
    if subtitle:
        text(slide, 0.62, 1.17, 11.2, 0.3, subtitle, size=12.5, color=MUTED, spacing=1.0)
    text(
        slide,
        11.3,
        0.38,
        1.42,
        0.26,
        [{"runs": [R(f"{number:02d}", color=NAVY, bold=True, size=11.5), R(f" / {total}", color=MUTED, size=10.5, bold=False)]}],
        align="right",
        spacing=None,
    )
    line(slide, 0.62, 1.56, 12.71, 1.56, color=LINE, width=1.0)


def footer(slide, *, dark: bool = False, number: int | None = None) -> None:
    col = MUTED_LIGHT if dark else MUTED
    text(
        slide,
        0.62,
        7.13,
        7.0,
        0.22,
        "SagaShop · паттерн Saga (оркестрация) · PROG-5",
        size=8.5,
        color=col,
        spacing=None,
    )
    text(
        slide,
        7.1,
        7.13,
        5.61,
        0.22,
        [{"runs": [R("github.com/sacha45454-png/prog5-saga-orchestration", color=ORANGE if not dark else CODE_COMMENT, bold=True)]}],
        size=8.5,
        color=col,
        align="right",
        spacing=None,
    )


# ---------------------------------------------------------------------------
# Изображения и код
# ---------------------------------------------------------------------------
def _fit(iw: int, ih: int, w: float, h: float) -> tuple[float, float]:
    src = iw / ih
    target = w / h
    if src > target:
        return w, w / src
    return h * src, h


def picture_fit(
    slide,
    path: Path | str,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    frame: RGBColor = LINE,
    frame_fill: RGBColor = WHITE,
    pad: float = 0.06,
    shadow: bool = True,
):
    """Вписать изображение целиком в рамку (contain), центрируя; вернуть (x, y, w, h)."""
    iw, ih = Image.open(path).size
    fw, fh = _fit(iw, ih, w - 2 * pad, h - 2 * pad)
    if shadow:
        card(slide, x, y, w, h, fill=frame_fill, line=frame, radius=0.12, shadow=True)
    else:
        box(slide, x, y, w, h, fill=frame_fill, line=frame, radius=0.12, line_w=0.8)
    px = x + (w - fw) / 2
    py = y + (h - fh) / 2
    slide.shapes.add_picture(str(path), Inches(px), Inches(py), Inches(fw), Inches(fh))
    return px, py, fw, fh


def crop_picture(
    slide,
    path: Path | str,
    crop_px: tuple[int, int, int, int],
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    frame: RGBColor = LINE,
    pad: float = 0.035,
    shadow: bool = False,
):
    """Показать фрагмент изображения (left, top, right, bottom в пикселях), вписанный в рамку."""
    left, top, right, bottom = crop_px
    iw, ih = right - left, bottom - top
    image = Image.open(path).convert("RGB").crop((left, top, right, bottom))
    # временный файл рядом с исходником не создаём: обрезаем через crop у picture
    fw, fh = _fit(iw, ih, w - 2 * pad, h - 2 * pad)
    if shadow:
        card(slide, x, y, w, h, fill=WHITE, line=frame, radius=0.1, shadow=True)
    else:
        box(slide, x, y, w, h, fill=WHITE, line=frame, radius=0.1, line_w=0.8)
    px = x + (w - fw) / 2
    py = y + (h - fh) / 2
    pic = slide.shapes.add_picture(str(path), Inches(px), Inches(py), Inches(fw), Inches(fh))
    full_w, full_h = Image.open(path).size
    pic.crop_left = left / full_w
    pic.crop_top = top / full_h
    pic.crop_right = (full_w - right) / full_w
    pic.crop_bottom = (full_h - bottom) / full_h
    return px, py, fw, fh


def code_block(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    lines: Sequence[Any],
    *,
    title: str | None = None,
    size: float = 11.2,
    radius: float = 0.14,
    dots: bool = True,
):
    """Тёмная панель с моноширинным кодом. Строка — str или список (текст, цвет) / (текст, цвет, bold)."""
    box(slide, x, y, w, h, fill=CODE_BG, line=RGBColor.from_string("243B52"), line_w=0.8, radius=radius, shadow=True)
    top = y + 0.16
    if title:
        text(slide, x + 0.26, top - 0.01, w - 1.2, 0.24, title, size=8.8, color=CODE_MUTED, font=MONO, bold=True, tracking=70, spacing=None)
    if dots:
        for i, col in enumerate((RGBColor.from_string("E0783C"), RGBColor.from_string("E4B44C"), RGBColor.from_string("5FAE8B"))):
            oval(slide, x + w - 0.74 + i * 0.19, y + 0.22, 0.095, fill=col)
    code_top = y + (0.52 if title else 0.28)
    paras = []
    for raw in lines:
        if isinstance(raw, str):
            paras.append({"runs": [(raw, {})], "color": CODE_TEXT})
            continue
        runs = []
        for item in raw:
            if len(item) == 2:
                t, col = item
                runs.append(R(t, color=col))
            else:
                t, col, b = item
                runs.append(R(t, color=col, bold=b))
        paras.append({"runs": runs})
    text(
        slide,
        x + 0.26,
        code_top,
        w - 0.44,
        h - (code_top - y) - 0.12,
        paras,
        size=size,
        color=CODE_TEXT,
        font=MONO,
        spacing=1.12,
        wrap=True,
    )
