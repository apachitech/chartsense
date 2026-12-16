"""Generate 5 high-visibility ChartSense illustrations and large-print HOW-TO-USE.pdf (accessible for low-vision readers)."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Image as RLImage,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
IMG_DIR = REPO_ROOT / "docs" / "images"
PDF_PATH = REPO_ROOT / "HOW-TO-USE.pdf"

# High-contrast dark palette for illustrations
BG = (2, 6, 23)
CARD = (15, 23, 42)
PANEL = (30, 41, 59)
BORDER = (100, 116, 139)
TEXT = (255, 255, 255)
MUTED = (226, 232, 240)
CYAN = (56, 232, 255)
CYAN_BG = (8, 51, 68)
GREEN = (52, 211, 153)
GREEN_LT = (167, 243, 208)
GREEN_BG = (6, 78, 59)
RED = (251, 113, 133)
RED_LT = (254, 205, 211)
RED_BG = (76, 5, 25)
AMBER = (251, 191, 36)
AMBER_LT = (254, 243, 199)
AMBER_BG = (69, 26, 3)


def _font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.ImageFont:
    candidates = []
    if mono:
        candidates = ["consolab.ttf" if bold else "consola.ttf", "courbd.ttf" if bold else "cour.ttf"]
    else:
        candidates = ["arialbd.ttf" if bold else "arial.ttf", "segoeui.ttf"]
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _wrap_text(
    draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_w: int
) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for w in words:
        trial = f"{current} {w}".strip()
        if draw.textlength(trial, font=font) <= max_w:
            current = trial
        else:
            if current:
                lines.append(current)
            current = w
    if current:
        lines.append(current)
    return lines


def _draw_pill(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    label: str,
    fill: tuple[int, int, int],
    outline: tuple[int, int, int],
    text_color: tuple[int, int, int],
    font: ImageFont.ImageFont,
    pad_x: int = 16,
    pad_y: int = 8,
) -> int:
    x, y = xy
    tw = int(draw.textlength(label, font=font))
    bbox = font.getbbox(label)
    th = bbox[3] - bbox[1]
    w = tw + pad_x * 2
    h = th + pad_y * 2
    draw.rounded_rectangle([x, y, x + w, y + h], radius=10, fill=fill, outline=outline, width=3)
    draw.text((x + pad_x, y + pad_y - 2), label, fill=text_color, font=font)
    return w


def _draw_arrow(
    draw: ImageDraw.ImageDraw,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    color: tuple[int, int, int] = CYAN,
) -> None:
    draw.line([(x1, y1), (x2, y2)], fill=color, width=5)
    draw.polygon([(x2, y2), (x2 - 16, y2 - 10), (x2 - 16, y2 + 10)], fill=color)


def generate_fig1_workflow() -> Path:
    # 2-row large-print layout (3 top + 2 bottom) so fonts can be 22-32px!
    w, h = 1400, 740
    img = Image.new("RGB", (w, h), BG)
    draw = ImageDraw.Draw(img)

    f_title = _font(32, bold=True)
    f_sub = _font(21)
    f_head = _font(24, bold=True)
    f_body = _font(20)
    f_badge = _font(19, bold=True, mono=True)

    draw.text((36, 24), "ChartSense + Deriv MT5 Workflow", fill=TEXT, font=f_title)
    draw.text(
        (36, 66),
        "5 clear safety steps from screenshot to journal",
        fill=MUTED,
        font=f_sub,
    )

    steps = [
        ("STEP 1", "Capture Chart", CYAN, CYAN_BG, ["Win+Shift+S then Ctrl+V", "Keep right price axis"]),
        ("STEP 2", "AI + Live Data", CYAN, CYAN_BG, ["Reads visible setup", "Checks ATR(14) & quote"]),
        ("STEP 3", "Guardrails & Lots", AMBER, AMBER_BG, ["SL < Entry < TP1, R:R>=1.5", "Deriv tick_value sizing"]),
        ("STEP 4", "Confirm Order", GREEN, GREEN_BG, ["BUY / SELL / WAIT verdict", "Manual confirm + SL lock"]),
        ("STEP 5", "Trade Journal", CYAN, CYAN_BG, ["Log WIN / LOSS / SKIP", "Track Win Rate & Avg R"]),
    ]

    box_w = 404
    box_h = 260
    gap_x = 58
    row1_y = 122
    row2_y = 432

    positions = [
        (36, row1_y),
        (36 + box_w + gap_x, row1_y),
        (36 + 2 * (box_w + gap_x), row1_y),
        (220, row2_y),
        (220 + box_w + 110, row2_y),
    ]

    for idx, ((tag, title, accent, accent_bg, bullets), (x, y)) in enumerate(zip(steps, positions)):
        draw.rounded_rectangle([x, y, x + box_w, y + box_h], radius=18, fill=CARD, outline=accent, width=3)
        _draw_pill(draw, (x + 20, y + 18), tag, accent_bg, accent, accent, f_badge, pad_x=14, pad_y=6)
        draw.text((x + 20, y + 72), title, fill=TEXT, font=f_head)
        draw.line([(x + 20, y + 112), (x + box_w - 20, y + 112)], fill=BORDER, width=2)

        by = y + 130
        for b in bullets:
            draw.ellipse([x + 22, by + 8, x + 32, by + 18], fill=accent)
            wrapped = _wrap_text(draw, b, f_body, box_w - 64)
            for line in wrapped:
                draw.text((x + 44, by), line, fill=MUTED, font=f_body)
                by += 28
            by += 10

    # Arrows: 1->2, 2->3, 3->4 (connector), 4->5
    _draw_arrow(draw, 36 + box_w + 8, row1_y + box_h // 2, 36 + box_w + gap_x - 8, row1_y + box_h // 2)
    _draw_arrow(draw, 36 + 2 * box_w + gap_x + 8, row1_y + box_h // 2, 36 + 2 * box_w + 2 * gap_x - 8, row1_y + box_h // 2)
    _draw_arrow(draw, 220 + box_w + 12, row2_y + box_h // 2, 220 + box_w + 110 - 12, row2_y + box_h // 2)

    out = IMG_DIR / "fig1_workflow_overview.png"
    img.save(out, format="PNG")
    return out


def _draw_mini_candles(
    draw: ImageDraw.ImageDraw,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    show_axis: bool,
    price_min: float,
    price_max: float,
) -> None:
    f_mono = _font(18, bold=True, mono=True)
    axis_w = 115 if show_axis else 0
    plot_r = x1 - axis_w
    draw.rectangle([x0, y0, x1, y1], fill=(10, 15, 28), outline=BORDER, width=2)

    def py(p: float) -> int:
        r = (p - price_min) / (price_max - price_min)
        return int((y1 - 24) - r * ((y1 - 24) - (y0 + 24)))

    for i in range(4):
        p = price_min + (price_max - price_min) * (i / 3)
        yy = py(p)
        draw.line([(x0 + 10, yy), (plot_r - 6, yy)], fill=(45, 58, 82), width=2)
        if show_axis:
            draw.text((plot_r + 10, yy - 10), f"{p:.4f}", fill=TEXT, font=f_mono)

    if show_axis:
        draw.line([(plot_r, y0), (plot_r, y1)], fill=BORDER, width=2)

    candles = [
        (1.0800, 1.0818, 1.0792, 1.0812),
        (1.0812, 1.0834, 1.0808, 1.0828),
        (1.0828, 1.0840, 1.0816, 1.0821),
        (1.0821, 1.0858, 1.0818, 1.0852),
        (1.0852, 1.0882, 1.0846, 1.0874),
        (1.0874, 1.0888, 1.0855, 1.0860),
        (1.0860, 1.0866, 1.0832, 1.0839),
        (1.0839, 1.0855, 1.0827, 1.0850),
    ]
    slot = (plot_r - x0 - 28) / len(candles)
    ema_pts = []
    for i, (o, h, l, c) in enumerate(candles):
        cx = int(x0 + 18 + i * slot + slot / 2)
        col = GREEN if c >= o else RED
        draw.line([(cx, py(h)), (cx, py(l))], fill=col, width=3)
        top_b, bot_b = min(py(o), py(c)), max(py(o), py(c))
        draw.rectangle([cx - 11, top_b, cx + 11, max(bot_b, top_b + 4)], fill=col)
        ema_pts.append((cx, py(min(o, c) - 0.0005)))
    draw.line(ema_pts, fill=CYAN, width=3)


def generate_fig2_screenshots() -> Path:
    w, h = 1400, 600
    img = Image.new("RGB", (w, h), BG)
    draw = ImageDraw.Draw(img)

    f_title = _font(30, bold=True)
    f_body = _font(20, bold=True)
    f_badge = _font(18, bold=True, mono=True)

    draw.text((36, 22), "Step 1: Good vs Bad Chart Screenshots", fill=TEXT, font=f_title)
    draw.text(
        (36, 64),
        "Price axis MUST be visible on the right edge (cropped scales force WAIT).",
        fill=MUTED,
        font=_font(20),
    )

    lx, ly, lw, lh = 36, 110, 646, 460
    draw.rounded_rectangle([lx, ly, lx + lw, ly + lh], radius=18, fill=CARD, outline=GREEN, width=3)
    _draw_pill(draw, (lx + 20, ly + 18), "GOOD -> BUY / SELL", GREEN_BG, GREEN, GREEN_LT, f_badge)
    _draw_mini_candles(draw, lx + 20, ly + 74, lx + lw - 20, ly + 356, True, 1.0780, 1.0900)
    draw.text((lx + 22, ly + 374), "+ Full price axis visible (4+ labels)", fill=GREEN_LT, font=f_body)
    draw.text((lx + 22, ly + 408), "+ Clear candles & 20 EMA", fill=TEXT, font=f_body)

    rx, ry = 718, 110
    draw.rounded_rectangle([rx, ry, rx + lw, ry + lh], radius=18, fill=CARD, outline=RED, width=3)
    _draw_pill(draw, (rx + 20, ry + 18), "CROPPED -> FORCES WAIT", RED_BG, RED, RED_LT, f_badge)
    _draw_mini_candles(draw, rx + 20, ry + 74, rx + lw - 20, ry + 356, False, 1.0780, 1.0900)
    draw.text((rx + 22, ry + 374), "x Right price axis is missing", fill=RED_LT, font=f_body)
    draw.text((rx + 22, ry + 408), "x Guardrail blocks guessing -> WAIT", fill=TEXT, font=f_body)

    out = IMG_DIR / "fig2_good_vs_bad_screenshot.png"
    img.save(out, format="PNG")
    return out


def generate_fig3_verdict_and_overlay() -> Path:
    w, h = 1400, 740
    img = Image.new("RGB", (w, h), BG)
    draw = ImageDraw.Draw(img)

    f_title = _font(28, bold=True)
    f_head = _font(22, bold=True)
    f_body = _font(19)
    f_mono = _font(22, bold=True, mono=True)
    f_small = _font(17, bold=True, mono=True)

    draw.text((36, 18), "Steps 3-4: Verdict Banner, Sizing & Annotated Chart", fill=TEXT, font=f_title)

    bx, by, bw, bh = 36, 64, 1328, 94
    draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=16, fill=GREEN_BG, outline=GREEN, width=3)
    _draw_pill(draw, (bx + 20, by + 20), "BUY", (16, 185, 129), GREEN_LT, (2, 6, 23), _font(24, bold=True, mono=True))
    draw.text((bx + 126, by + 16), "VERDICT: BUY - Long Setup", fill=GREEN_LT, font=f_head)
    draw.text((bx + 126, by + 50), "Entry 1.0850  |  SL 1.0820 (30p)  |  TP1 1.0910 (60p)  |  R:R 1:2.0", fill=TEXT, font=f_small)
    draw.text((bx + bw - 170, by + 16), "CONFIDENCE", fill=GREEN_LT, font=_font(15, bold=True))
    draw.text((bx + bw - 140, by + 40), "81%", fill=TEXT, font=_font(30, bold=True, mono=True))

    lx, ly, lw = 36, 178, 590
    levels = [
        ("ENTRY", "1.0850", CYAN),
        ("STOP LOSS", "1.0820", RED),
        ("TP1", "1.0910", GREEN),
        ("R : R", "1 : 2.00", TEXT),
    ]
    box_w = 140
    for i, (lbl, val, col) in enumerate(levels):
        cx = lx + i * (box_w + 10)
        draw.rounded_rectangle([cx, ly, cx + box_w, ly + 96], radius=12, fill=CARD, outline=BORDER, width=2)
        draw.text((cx + 12, ly + 14), lbl, fill=MUTED, font=_font(15, bold=True))
        draw.text((cx + 12, ly + 46), val, fill=col, font=f_mono)

    sy = ly + 114
    draw.rounded_rectangle([lx, sy, lx + lw, sy + 146], radius=14, fill=CARD, outline=BORDER, width=2)
    draw.text((lx + 18, sy + 16), "Position Sizing (Risk: $100 / 1%)", fill=TEXT, font=f_head)
    draw.text((lx + 18, sy + 58), "Size (Lots)", fill=MUTED, font=f_body)
    draw.text((lx + 18, sy + 88), "0.333 lots", fill=CYAN, font=_font(24, bold=True, mono=True))
    draw.text((lx + 240, sy + 58), "Units", fill=MUTED, font=f_body)
    draw.text((lx + 240, sy + 88), "33,300", fill=TEXT, font=_font(24, bold=True, mono=True))
    draw.text((lx + 410, sy + 58), "Pip Value", fill=MUTED, font=f_body)
    draw.text((lx + 410, sy + 88), "$10.00", fill=TEXT, font=_font(24, bold=True, mono=True))

    my = sy + 164
    draw.rounded_rectangle([lx, my, lx + lw, my + 260], radius=14, fill=CARD, outline=CYAN, width=2)
    draw.text((lx + 18, my + 16), "Live Market Context", fill=CYAN, font=f_head)
    draw.text((lx + 18, my + 56), "Live Price: 1.0852   |   Spread: 1.2 pips", fill=TEXT, font=f_small)
    draw.text((lx + 18, my + 88), "Real ATR(14): 0.0024 |   Real EMA(20): 1.0842", fill=TEXT, font=f_small)
    draw.text((lx + 18, my + 120), "Next News: USD Core CPI in 4h 15m", fill=AMBER_LT, font=f_small)
    draw.line([(lx + 18, my + 158), (lx + lw - 18, my + 158)], fill=BORDER, width=2)
    draw.text((lx + 18, my + 174), "Reason: Pullback to rising 20 EMA & support.", fill=TEXT, font=f_body)
    draw.text((lx + 18, my + 210), "Invalidation: Close below 1.0820 swing low.", fill=RED_LT, font=f_body)

    rx, ry, rw, rh = 650, 178, 714, 538
    draw.rounded_rectangle([rx, ry, rx + rw, ry + rh], radius=14, fill=CARD, outline=BORDER, width=2)
    draw.text((rx + 18, ry + 16), "Annotated Chart Overlay", fill=TEXT, font=f_head)
    _draw_pill(draw, (rx + rw - 235, ry + 12), "Prepare MT5 Order...", CYAN_BG, CYAN, CYAN, _font(16, bold=True))

    _draw_mini_candles(draw, rx + 18, ry + 68, rx + rw - 18, ry + rh - 22, True, 1.0780, 1.0950)
    overlay_lines = [
        (ry + 140, "TP1 1.0910", GREEN),
        (ry + 258, "CURRENT 1.0852", AMBER),
        (ry + 298, "ENTRY 1.0850", CYAN),
        (ry + 398, "SL 1.0820", RED),
    ]
    for ly_line, label, col in overlay_lines:
        draw.line([(rx + 22, ly_line), (rx + rw - 140, ly_line)], fill=col, width=3)
        draw.rounded_rectangle([rx + 30, ly_line - 15, rx + 218, ly_line + 15], radius=6, fill=BG, outline=col, width=2)
        draw.text((rx + 40, ly_line - 10), label, fill=col, font=_font(16, bold=True, mono=True))

    out = IMG_DIR / "fig3_verdict_and_overlay.png"
    img.save(out, format="PNG")
    return out


def generate_fig4_order_ticket() -> Path:
    w, h = 1400, 680
    img = Image.new("RGB", (w, h), BG)
    draw = ImageDraw.Draw(img)

    f_title = _font(28, bold=True)
    f_head = _font(22, bold=True)
    f_body = _font(18)
    f_mono = _font(19, bold=True, mono=True)

    draw.text((36, 18), "Step 5: MT5 Order Ticket & 9 Safety Guardrails", fill=TEXT, font=f_title)

    mx, my, mw, mh = 36, 70, 650, 580
    draw.rounded_rectangle([mx, my, mx + mw, my + mh], radius=16, fill=CARD, outline=CYAN, width=3)
    draw.text((mx + 22, my + 20), "MT5 Ticket - Volatility 75 Index", fill=TEXT, font=f_head)
    _draw_pill(draw, (mx + mw - 115, my + 14), "BUY", GREEN_BG, GREEN, GREEN_LT, f_mono)

    draw.rounded_rectangle([mx + 22, my + 72, mx + mw - 22, my + 162], radius=10, fill=BG, outline=BORDER, width=2)
    draw.text((mx + 36, my + 84), "Mode: DEMO (Deriv-Demo)", fill=CYAN, font=f_mono)
    draw.text((mx + 36, my + 118), "Bid: 118200  |  Ask: 118245  |  Drift: 0.04%", fill=TEXT, font=_font(17, bold=True, mono=True))

    fields = [
        ("Order Type", "market", CYAN),
        ("Volume (lots)", "0.200", CYAN),
        ("Entry", "118245.00", CYAN),
        ("Stop Loss *", "117745.00", RED),
        ("Take Profit", "119245.00", GREEN),
    ]
    fw = 188
    for i, (lbl, val, col) in enumerate(fields):
        col_i = i % 3
        row_i = i // 3
        fx = mx + 22 + col_i * (fw + 18)
        fy = my + 184 + row_i * 98
        draw.text((fx, fy), lbl, fill=MUTED, font=f_body)
        draw.rounded_rectangle([fx, fy + 28, fx + fw, fy + 74], radius=8, fill=BG, outline=BORDER, width=2)
        draw.text((fx + 12, fy + 39), val, fill=col, font=f_mono)

    cb_y = my + 402
    draw.rounded_rectangle([mx + 22, cb_y, mx + 48, cb_y + 26], radius=5, fill=CYAN, outline=CYAN)
    draw.text((mx + 29, cb_y + 2), "v", fill=BG, font=_font(18, bold=True))
    draw.text((mx + 60, cb_y + 2), "Confirmed quote, SL & DEMO lot size.", fill=TEXT, font=f_body)

    draw.rounded_rectangle([mx + 22, my + 476, mx + mw - 22, my + 544], radius=12, fill=CYAN)
    draw.text((mx + 195, my + 497), "Confirm & Send Order", fill=BG, font=_font(22, bold=True))

    gx, gy, gw, gh = 716, 70, 648, 580
    draw.rounded_rectangle([gx, gy, gx + gw, gy + gh], radius=16, fill=CARD, outline=AMBER, width=3)
    draw.text((gx + 22, gy + 20), "9 Server-Side Safety Guardrails", fill=AMBER_LT, font=f_head)

    checks = [
        ("1. Demo-Only Lock", "Blocks LIVE (MT5_ALLOW_LIVE=false)"),
        ("2. Human Confirm", "Requires checkbox confirmation"),
        ("3. Mandatory SL", "Validates SL side; blocks WAIT"),
        ("4. Max Risk Cap", "Blocks > 2.0% risk per trade"),
        ("5. Max Positions", "Max 3 open positions allowed"),
        ("6. Daily Loss Cap", "Halts at 3.0% daily drawdown"),
        ("7. Slippage Guard", "Blocks > 0.5% market quote drift"),
        ("8. Chart vs Live", "Forces WAIT if drift > 3.0%"),
        ("9. Audit Log", "Idempotency key + SQLite log"),
    ]
    cy = gy + 66
    for title_c, desc_c in checks:
        draw.rounded_rectangle([gx + 20, cy, gx + gw - 20, cy + 48], radius=8, fill=BG, outline=PANEL, width=1)
        draw.text((gx + 32, cy + 12), title_c, fill=GREEN_LT, font=_font(17, bold=True))
        draw.text((gx + 236, cy + 12), desc_c, fill=MUTED, font=_font(17))
        cy += 55

    out = IMG_DIR / "fig4_order_ticket_guardrails.png"
    img.save(out, format="PNG")
    return out


def generate_fig5_deriv_and_journal() -> Path:
    w, h = 1400, 620
    img = Image.new("RGB", (w, h), BG)
    draw = ImageDraw.Draw(img)

    f_title = _font(28, bold=True)
    f_head = _font(22, bold=True)
    f_body = _font(18)
    f_mono = _font(17, bold=True, mono=True)

    draw.text((36, 18), "Deriv MT5 Synthetics & Trade Journal Analytics", fill=TEXT, font=f_title)

    dx, dy, dw, dh = 36, 70, 650, 520
    draw.rounded_rectangle([dx, dy, dx + dw, dy + dh], radius=16, fill=CARD, outline=BORDER, width=2)
    draw.text((dx + 22, dy + 20), "Deriv MT5 Smart Handling", fill=CYAN, font=f_head)

    rows = [
        ("Volatility 75 Index (v75)", "Min Lot 0.001 | Tick Sizing | MT5 ATR"),
        ("Volatility 100 (1s) Index", "Min Lot 0.50 | Auto FOK Filling"),
        ("Boom 1000 / Crash 1000", "Min Lot 0.20 | Spike Warning"),
        ("Step Index / Jump 25", "Case-Insensitive + Alias Resolver"),
        ("24/7 Synthetic News", "USD Macro Alerts Auto-Skipped"),
    ]
    ry = dy + 66
    for sym, info in rows:
        draw.rounded_rectangle([dx + 20, ry, dx + dw - 20, ry + 70], radius=10, fill=BG, outline=PANEL, width=2)
        draw.text((dx + 34, ry + 10), sym, fill=TEXT, font=_font(19, bold=True))
        draw.text((dx + 34, ry + 38), info, fill=MUTED, font=f_mono)
        ry += 80

    draw.rounded_rectangle([dx + 20, dy + 468, dx + dw - 20, dy + 506], radius=8, fill=AMBER_BG, outline=AMBER, width=2)
    draw.text((dx + 32, dy + 476), "Tip: Use 0.25%-0.5% risk on Boom/Crash!", fill=AMBER_LT, font=_font(17, bold=True))

    jx, jy, jw, jh = 716, 70, 648, 520
    draw.rounded_rectangle([jx, jy, jx + jw, jy + jh], radius=16, fill=CARD, outline=BORDER, width=2)
    draw.text((jx + 22, jy + 20), "Step 6: Trade Journal Stats", fill=TEXT, font=f_head)

    stats = [
        ("SAVED", "34", TEXT),
        ("WIN RATE", "62.5%", GREEN_LT),
        ("AVG R", "+1.42R", CYAN),
    ]
    sw = 190
    for i, (lbl, val, col) in enumerate(stats):
        sx = jx + 20 + i * (sw + 18)
        draw.rounded_rectangle([sx, jy + 66, sx + sw, jy + 166], radius=12, fill=BG, outline=BORDER, width=2)
        draw.text((sx + 16, jy + 82), lbl, fill=MUTED, font=_font(15, bold=True))
        draw.text((sx + 16, jy + 114), val, fill=col, font=_font(28, bold=True, mono=True))

    entries = [
        ("Volatility 75 Index", "BUY", "WIN", "+2.10R", GREEN_LT),
        ("EURUSD (4H + 1H)", "BUY", "WIN", "+1.85R", GREEN_LT),
        ("Boom 1000 Index", "SELL", "LOSS", "-1.00R", RED_LT),
        ("XAUUSD (1H)", "WAIT", "SKIP", "News <20m", AMBER_LT),
    ]
    ey = jy + 190
    for sym, sig, outc, r_txt, col in entries:
        draw.rounded_rectangle([jx + 20, ey, jx + jw - 20, ey + 66], radius=10, fill=BG, outline=PANEL, width=2)
        draw.text((jx + 32, ey + 20), sym, fill=TEXT, font=_font(18, bold=True))
        draw.text((jx + 282, ey + 20), sig, fill=CYAN if sig != "WAIT" else AMBER_LT, font=f_mono)
        draw.text((jx + 372, ey + 20), outc, fill=col, font=f_mono)
        draw.text((jx + 478, ey + 20), r_txt, fill=col, font=f_mono)
        ey += 78

    out = IMG_DIR / "fig5_deriv_and_journal.png"
    img.save(out, format="PNG")
    return out


def _add_footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor("#334155"))
    canvas.setLineWidth(1.0)
    canvas.line(0.65 * inch, 0.62 * inch, letter[0] - 0.65 * inch, 0.62 * inch)
    canvas.setFont("Helvetica-Bold", 11)
    canvas.setFillColor(colors.HexColor("#0F172A"))
    canvas.drawString(
        0.65 * inch,
        0.40 * inch,
        "ChartSense Large-Print Guide — Educational & Demo-First Only",
    )
    canvas.drawRightString(
        letter[0] - 0.65 * inch,
        0.40 * inch,
        f"Page {doc.page}",
    )
    canvas.restoreState()


def build_pdf(figures: list[Path]) -> None:
    styles = getSampleStyleSheet()
    body_style = ParagraphStyle(
        "LargeBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=15,
        leading=21.5,
        textColor=colors.HexColor("#000000"),
        spaceAfter=10,
    )
    h1_style = ParagraphStyle(
        "LargeH1",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=26,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=14,
        spaceAfter=8,
    )
    h2_style = ParagraphStyle(
        "LargeH2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=17,
        leading=22,
        textColor=colors.HexColor("#0B5C73"),
        spaceBefore=12,
        spaceAfter=6,
    )
    caption_style = ParagraphStyle(
        "LargeCaption",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=12.5,
        leading=17,
        alignment=1,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=6,
        spaceAfter=14,
    )
    callout_style = ParagraphStyle(
        "LargeCallout",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=14.5,
        leading=20.5,
        textColor=colors.HexColor("#451A03"),
    )
    cell_style = ParagraphStyle(
        "LargeCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=13,
        leading=17.5,
        textColor=colors.HexColor("#000000"),
    )
    cell_hdr_style = ParagraphStyle(
        "LargeCellHdr",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13.5,
        leading=18,
        textColor=colors.white,
    )
    banner_kicker = ParagraphStyle(
        "BannerKicker",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#38E8FF"),
        spaceAfter=6,
    )
    banner_title = ParagraphStyle(
        "BannerTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=23,
        leading=29,
        textColor=colors.white,
        spaceAfter=8,
    )
    banner_sub = ParagraphStyle(
        "BannerSub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=14,
        leading=19.5,
        textColor=colors.HexColor("#E2E8F0"),
    )

    doc = SimpleDocTemplate(
        str(PDF_PATH),
        pagesize=letter,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.82 * inch,
        title="ChartSense Large-Print User Guide — Beside Real MT5 & Deriv",
        author="ChartSense",
    )

    story = []
    avail_w = letter[0] - 1.3 * inch

    def fit_image(path: Path, max_h_inch: float) -> RLImage:
        with Image.open(path) as im:
            iw, ih = im.size
        aspect = ih / iw
        w_pt = avail_w
        h_pt = w_pt * aspect
        if h_pt > max_h_inch * inch:
            h_pt = max_h_inch * inch
            w_pt = h_pt / aspect
        return RLImage(str(path), width=w_pt, height=h_pt)

    def add_figure(path: Path, caption: str, max_h_inch: float = 4.5) -> None:
        story.append(
            KeepTogether(
                [
                    Spacer(1, 6),
                    fit_image(path, max_h_inch),
                    Paragraph(caption, caption_style),
                ]
            )
        )

    # Cover Header Banner
    banner_tbl = Table(
        [
            [
                [
                    Paragraph("CHARTSENSE · LARGE-PRINT ILLUSTRATED GUIDE", banner_kicker),
                    Paragraph(
                        "How to Use ChartSense Beside Your Real MT5 &amp; Deriv Account",
                        banner_title,
                    ),
                    Paragraph(
                        "Disciplined AI Chart Analysis, Live Market Context, Tick-Accurate Lot Sizing, and Guardrail-Protected MT5 Execution",
                        banner_sub,
                    ),
                ]
            ]
        ],
        colWidths=[avail_w],
    )
    banner_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#0F172A")),
                ("TOPPADDING", (0, 0), (-1, -1), 16),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 16),
                ("LEFTPADDING", (0, 0), (-1, -1), 18),
                ("RIGHTPADDING", (0, 0), (-1, -1), 18),
            ]
        )
    )
    story.append(banner_tbl)
    story.append(Spacer(1, 12))

    # Safety Disclaimer Box
    disc_tbl = Table(
        [
            [
                Paragraph(
                    "Important Safety Reminder: Treat ChartSense as a structured second opinion and risk calculator — "
                    "NEVER as a blind auto-trading bot. Always verify spreads, margin, and market conditions in MetaTrader 5 before risking real capital.",
                    callout_style,
                )
            ]
        ],
        colWidths=[avail_w],
    )
    disc_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FEF3C7")),
                ("BOX", (0, 0), (-1, -1), 2, colors.HexColor("#D97706")),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
            ]
        )
    )
    story.append(disc_tbl)

    # Section 1
    story.append(Paragraph("1. Choose How to Run ChartSense Beside MT5", h1_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#0F172A"), spaceAfter=10))

    modes_raw = [
        ("Mode", ".env / Settings", "How Orders Are Placed & Best For"),
        (
            "<b>1. Co-Pilot</b><br/>(Start Here)",
            "<b>MT5_ALLOW_LIVE=false</b>",
            "ChartSense analyzes &amp; sizes; <b>you place orders manually in MT5</b>. Zero risk of accidental live API fills.",
        ),
        (
            "<b>2. MT5 Demo</b><br/>(Connected)",
            "<b>BROKER_PROVIDER=mt5</b><br/>(Deriv-Demo)",
            "Sync MT5 Balance, live spread check &amp; 1-click Demo order ticket. Best for practicing spreads &amp; tick sizing.",
        ),
        (
            "<b>3. Live MT5</b><br/>(Advanced)",
            "<b>MT5_ALLOW_LIVE=true</b><br/>(Real MT5)",
            "Human-confirmed Order Ticket guarded by 9 server circuit breakers. Only after <b>30+ logged Demo trades</b>.",
        ),
    ]
    modes_data = [
        [Paragraph(c, cell_hdr_style if r_idx == 0 else cell_style) for c in row]
        for r_idx, row in enumerate(modes_raw)
    ]
    modes_tbl = Table(modes_data, colWidths=[1.42 * inch, 2.48 * inch, 3.30 * inch], repeatRows=1)
    modes_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#F8FAFC")),
                ("BACKGROUND", (0, 2), (-1, 2), colors.white),
                ("BACKGROUND", (0, 3), (-1, 3), colors.HexColor("#F8FAFC")),
                ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#334155")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(modes_tbl)
    add_figure(figures[0], "Figure 1: Complete 5-stage ChartSense + Deriv MT5 workflow from chart capture to trade journal.", 4.1)

    # Section 2
    story.append(Paragraph("2. Initial Setup (5 Minutes)", h1_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#0F172A"), spaceAfter=10))
    story.append(
        Paragraph(
            "<b>1) Configure .env:</b> Copy <b>.env.example</b> to <b>.env</b>, add your <b>GEMINI_API_KEY</b> (see <b>GEMINI-API-KEY.pdf</b>), "
            "keep <b>MT5_ALLOW_LIVE=false</b> initially, and keep safety caps enabled (<b>MAX_RISK_PERCENT_CAP=2.0</b>, <b>MAX_OPEN_POSITIONS=3</b>, <b>MAX_DAILY_LOSS_PERCENT=3.0</b>).",
            body_style,
        )
    )
    story.append(
        Paragraph(
            "<b>2) Launch servers:</b> Run the FastAPI backend (<b>uvicorn app.main:app --port 8000</b>) and React UI (<b>npm.cmd run dev</b>), then open <b>http://localhost:5173</b>.",
            body_style,
        )
    )
    story.append(
        Paragraph(
            "<b>3) Verify Broker / MT5 tab:</b> Open your Windows MT5 terminal (e.g., Deriv MT5 logged into <b>Deriv-Demo</b>), enable <b>Allow algorithmic trading</b> in MT5 Options if sending orders, and click <b>Refresh</b> in the <b>Broker / MT5</b> tab.",
            body_style,
        )
    )

    # Section 3
    story.append(Paragraph("3. Step-by-Step Daily Trading Routine", h1_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#0F172A"), spaceAfter=10))
    story.append(Paragraph("Step 1 — Capture Clean Screenshots", h2_style))
    story.append(
        Paragraph(
            "• Press <b>Win + Shift + S</b> on Windows to snip your MT5 chart. <b>Always include the right-hand price axis</b> with at least 3–5 clear price labels and 40–100 candles.<br/>"
            "• Click inside ChartSense's <b>Analyze</b> tab and press <b>Ctrl + V</b> to paste directly.<br/>"
            "• <b>Multi-Timeframe Mode (Recommended):</b> Switch to <b>Multi-Timeframe (2–3)</b> and paste <b>#1 Higher TF (4H/1D)</b> + <b>#2 Setup TF (1H)</b> + <b>#3 Entry TF (15M)</b>.",
            body_style,
        )
    )
    add_figure(figures[1], "Figure 2: Always keep the right-hand price axis visible. Cropped axes automatically force WAIT.", 3.6)

    story.append(Paragraph("Step 2 — Confirm Context, Balance &amp; Live Market Data", h2_style))
    story.append(
        Paragraph(
            "Select the <b>Asset Type</b> (Forex, Crypto, Stocks, Indices / Deriv, or Commodities), confirm the <b>Symbol</b>, "
            "click <b>Sync MT5 Balance</b> to pull your live balance, choose <b>Risk %</b> (0.5%–1.0% recommended), and keep <b>Live Market Context</b> checked.",
            body_style,
        )
    )
    story.append(Paragraph("Step 3 — Read the Verdict Banner &amp; Live Market Context First", h2_style))
    story.append(
        Paragraph(
            "• <b>WAIT (Amber):</b> Stand aside. Returned when structure is unclear, timeframes conflict, R:R is below 1:1.5, or the chart price differs &gt;3% from live market price.<br/>"
            "• <b>BUY (Green) / SELL (Red):</b> Verify Confidence %, compare <b>Stop Loss</b> distance against <b>Real ATR(14)</b> and <b>MT5 Spread</b>, and check for <b>High-Impact News &lt; 60m</b> on Financial pairs.",
            body_style,
        )
    )
    story.append(Paragraph("Step 4 — Inspect the Annotated Overlay &amp; Position Sizing", h2_style))
    story.append(
        Paragraph(
            "Confirm the overlaid <b>ENTRY</b>, <b>SL</b>, and <b>TP1/TP2</b> lines align with real swing highs/lows (use <b>Align</b> sliders if needed), read the <b>Invalidation Criteria</b>, and check the exact lot/unit sizing.",
            body_style,
        )
    )
    add_figure(figures[2], "Figure 3: Verdict Banner, Position Sizing, Live Market Context strip, and Annotated Chart Overlay.", 4.1)

    story.append(Paragraph("Step 5 — Execute Safely (Manual in MT5 or via Order Ticket)", h2_style))
    story.append(
        Paragraph(
            "<b>Option A — Manual in MT5 (Safest):</b> Press <b>F9</b> in MT5, verify live Bid/Ask spread, type the recommended <b>lots</b>, and enter Stop Loss &amp; TP1.<br/>"
            "<b>Option B — Prepare MT5 Order... Button:</b> Opens the human-in-the-loop <b>Order Ticket Modal</b>, checks live Bid/Ask &amp; price drift, and submits only after you tick the confirmation checkbox. Every order passes 9 server-side guardrails before reaching MT5.",
            body_style,
        )
    )
    add_figure(figures[3], "Figure 4: Order Ticket Modal with live quote drift check and 9 server-side safety guardrails.", 3.9)

    # Section 4
    story.append(Paragraph("4. Deriv MT5 Specific Features &amp; Tips", h1_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#0F172A"), spaceAfter=10))
    story.append(
        Paragraph(
            "• <b>Case-Insensitive Names &amp; Shorthand:</b> Select Deriv presets under <b>Indices / Deriv</b> (Volatility 75 Index, Volatility 100 (1s) Index, Boom 1000 Index, Crash 1000 Index, Step Index) or type shorthand like <b>v75</b>.<br/>"
            "• <b>Exact Tick Sizing &amp; Filling Modes:</b> ChartSense detects Deriv's <b>FOK/IOC</b> filling mode automatically (preventing retcode=10030), computes exact lots from <b>trade_tick_value / trade_tick_size</b>, and warns if your risk budget is smaller than <b>volume_min</b>.<br/>"
            "• <b>Boom &amp; Crash Spike Slippage:</b> Stops placed against a spike can gap past your SL. Keep Boom/Crash risk to <b>0.25%–0.5%</b>. USD economic news alerts are automatically skipped on 24/7 Synthetic Indices.",
            body_style,
        )
    )
    story.append(Paragraph("Step 6 — Log Outcomes in the Trade Journal", h2_style))
    story.append(
        Paragraph(
            "After closing (or skipping) a trade, open the <b>Trade Journal</b> tab, set <b>WIN / LOSS / BREAKEVEN / SKIPPED</b>, enter your <b>Actual Exit Price</b> (auto-computes Actual R), and review your Win Rate &amp; Average R every 20–30 trades.",
            body_style,
        )
    )
    add_figure(figures[4], "Figure 5: Deriv Synthetic contract handling and Trade Journal performance analytics.", 3.6)

    # Section 5
    story.append(Paragraph("5. Quick Troubleshooting", h1_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#0F172A"), spaceAfter=10))
    trouble_raw = [
        ("Symptom", "Cause &amp; Fix"),
        ("<b>Analysis returns WAIT</b>", "Price axis cropped, R:R &lt; 1:1.5, conflicting TFs, or screenshot price &gt;3% away from live price."),
        ("<b>Symbol not found in MT5</b>", "Open MT5 Market Watch (<b>Ctrl + U</b>) and enable the symbol (e.g. Volatility 75 Index)."),
        ("<b>Slippage guardrail rejected</b>", "Live market moved &gt;0.5% from planned entry. Click Refresh Quote or switch to a Limit order."),
        ("<b>LIVE Safety Lock (403)</b>", "<b>MT5_ALLOW_LIVE=false</b> protects real accounts. Use Deriv-Demo, or set <b>MT5_ALLOW_LIVE=true</b> in <b>.env</b> when ready."),
    ]
    trouble_data = [
        [Paragraph(c, cell_hdr_style if r_idx == 0 else cell_style) for c in row]
        for r_idx, row in enumerate(trouble_raw)
    ]
    tr_tbl = Table(trouble_data, colWidths=[2.3 * inch, 4.9 * inch], repeatRows=1)
    tr_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#F8FAFC")),
                ("BACKGROUND", (0, 2), (-1, 2), colors.white),
                ("BACKGROUND", (0, 3), (-1, 3), colors.HexColor("#F8FAFC")),
                ("BACKGROUND", (0, 4), (-1, 4), colors.white),
                ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#334155")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(tr_tbl)

    doc.build(story, onFirstPage=_add_footer, onLaterPages=_add_footer)


def main() -> None:
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    figures = [
        generate_fig1_workflow(),
        generate_fig2_screenshots(),
        generate_fig3_verdict_and_overlay(),
        generate_fig4_order_ticket(),
        generate_fig5_deriv_and_journal(),
    ]
    build_pdf(figures)
    for fig in figures:
        print(f"Generated illustration: {fig}")
    print(f"Generated PDF: {PDF_PATH} ({PDF_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
