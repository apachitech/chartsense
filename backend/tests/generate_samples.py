"""Generates 3 realistic dark-mode trading chart PNGs for testing ChartSense."""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

SAMPLES_DIR = Path(__file__).resolve().parent / "samples"

BG_COLOR = (13, 17, 23)
GRID_COLOR = (30, 38, 52)
AXIS_BG = (17, 22, 31)
TEXT_COLOR = (180, 192, 210)
BULL_COLOR = (16, 185, 129)
BEAR_COLOR = (244, 63, 94)
EMA_COLOR = (56, 189, 248)
LEVEL_COLOR = (245, 158, 11)
RSI_COLOR = (168, 85, 247)


def _get_font(size: int = 13) -> ImageFont.ImageFont:
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


def _draw_candlestick_chart(
    output_path: Path,
    title: str,
    candles: list[tuple[float, float, float, float]],  # (open, high, low, close)
    price_min: float,
    price_max: float,
    decimals: int,
    show_axis: bool = True,
    ema_values: list[float] | None = None,
    support_line: float | None = None,
    resistance_line: float | None = None,
    rsi_values: list[float] | None = None,
    annotation: str = "",
) -> None:
    width, height = (1060, 660) if show_axis else (950, 660)
    img = Image.new("RGB", (width, height), BG_COLOR)
    draw = ImageDraw.Draw(img)
    font = _get_font(13)
    title_font = _get_font(16)

    axis_w = 105 if show_axis else 0
    plot_left = 24
    plot_right = width - axis_w - 8
    plot_top = 48
    plot_bottom = height - (155 if rsi_values else 45)

    def price_to_y(p: float) -> int:
        ratio = (p - price_min) / (price_max - price_min)
        return int(plot_bottom - ratio * (plot_bottom - plot_top))

    # Grid lines
    steps = 6
    for i in range(steps + 1):
        p = price_min + (price_max - price_min) * (i / steps)
        y = price_to_y(p)
        draw.line([(plot_left, y), (plot_right, y)], fill=GRID_COLOR, width=1)
        if show_axis:
            label = f"{p:,.{decimals}f}"
            draw.text((plot_right + 10, y - 7), label, fill=TEXT_COLOR, font=font)

    if show_axis:
        draw.line([(plot_right, plot_top), (plot_right, height - 30)], fill=(55, 65, 81), width=1)

    # Support / Resistance guides
    if support_line is not None:
        sy = price_to_y(support_line)
        draw.line([(plot_left, sy), (plot_right, sy)], fill=BULL_COLOR, width=1)
        draw.text((plot_left + 8, sy - 16), f"Support {support_line:.{decimals}f}", fill=BULL_COLOR, font=font)
    if resistance_line is not None:
        ry = price_to_y(resistance_line)
        draw.line([(plot_left, ry), (plot_right, ry)], fill=BEAR_COLOR, width=1)
        draw.text((plot_left + 8, ry - 16), f"Resistance {resistance_line:.{decimals}f}", fill=BEAR_COLOR, font=font)

    # Candles
    n = len(candles)
    slot_w = (plot_right - plot_left - 30) / max(n, 1)
    candle_w = max(8, int(slot_w * 0.56))
    ema_pts: list[tuple[int, int]] = []

    for i, (o, h, l, c) in enumerate(candles):
        cx = int(plot_left + 20 + i * slot_w + slot_w / 2)
        color = BULL_COLOR if c >= o else BEAR_COLOR
        yh = price_to_y(h)
        yl = price_to_y(l)
        yo = price_to_y(o)
        yc = price_to_y(c)
        draw.line([(cx, yh), (cx, yl)], fill=color, width=2)
        top_box = min(yo, yc)
        bot_box = max(yo, yc)
        if bot_box - top_box < 2:
            bot_box = top_box + 2
        draw.rectangle(
            [cx - candle_w // 2, top_box, cx + candle_w // 2, bot_box],
            fill=color,
            outline=color,
        )
        if ema_values and i < len(ema_values):
            ema_pts.append((cx, price_to_y(ema_values[i])))

    if len(ema_pts) >= 2:
        draw.line(ema_pts, fill=EMA_COLOR, width=2)

    # Optional RSI subpanel
    if rsi_values:
        rsi_top = plot_bottom + 24
        rsi_bottom = height - 28
        draw.line([(plot_left, rsi_top), (plot_right, rsi_top)], fill=(55, 65, 81), width=1)
        draw.text((plot_left + 6, rsi_top + 4), "RSI(14) 58.2", fill=RSI_COLOR, font=font)
        rsi_pts = []
        for i, val in enumerate(rsi_values):
            cx = int(plot_left + 20 + i * slot_w + slot_w / 2)
            ry = int(rsi_bottom - (val / 100.0) * (rsi_bottom - (rsi_top + 20)))
            rsi_pts.append((cx, ry))
        if len(rsi_pts) >= 2:
            draw.line(rsi_pts, fill=RSI_COLOR, width=2)

    # Header
    draw.rectangle([0, 0, width, 38], fill=AXIS_BG)
    draw.text((16, 10), title, fill=(235, 240, 248), font=title_font)
    if annotation:
        draw.text((plot_left + 8, plot_top + 6), annotation, fill=LEVEL_COLOR, font=font)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, format="PNG")


def generate_all_samples() -> list[Path]:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)

    # Sample 1: EURUSD 1H clean uptrend pullback to 20 EMA + support + RSI
    eurusd_candles = [
        (1.0785, 1.0802, 1.0778, 1.0798),
        (1.0798, 1.0815, 1.0790, 1.0810),
        (1.0810, 1.0830, 1.0804, 1.0824),
        (1.0824, 1.0835, 1.0812, 1.0818),
        (1.0818, 1.0846, 1.0815, 1.0842),
        (1.0842, 1.0865, 1.0838, 1.0860),
        (1.0860, 1.0885, 1.0856, 1.0879),
        (1.0879, 1.0894, 1.0868, 1.0872),
        (1.0872, 1.0908, 1.0869, 1.0902),
        (1.0902, 1.0914, 1.0885, 1.0889),
        (1.0889, 1.0892, 1.0862, 1.0866),
        (1.0866, 1.0870, 1.0838, 1.0843),
        (1.0843, 1.0852, 1.0824, 1.0839),
        (1.0839, 1.0858, 1.0828, 1.0852),
    ]
    eurusd_ema = [
        1.0788, 1.0793, 1.0800, 1.0806, 1.0814, 1.0823, 1.0834,
        1.0843, 1.0854, 1.0859, 1.0857, 1.0851, 1.0844, 1.0842,
    ]
    eurusd_rsi = [46, 49, 53, 51, 56, 60, 64, 61, 66, 62, 57, 54, 55, 58.2]
    p1 = SAMPLES_DIR / "sample_1_eurusd_uptrend_1h.png"
    _draw_candlestick_chart(
        output_path=p1,
        title="EURUSD · 1H · OANDA | EMA(20) 1.0842 | RSI(14) 58.2",
        candles=eurusd_candles,
        price_min=1.0760,
        price_max=1.0960,
        decimals=4,
        show_axis=True,
        ema_values=eurusd_ema,
        support_line=1.0825,
        resistance_line=1.0910,
        rsi_values=eurusd_rsi,
        annotation="Higher-low pullback to 20 EMA & 1.0825 support",
    )

    # Sample 2: BTCUSDT 4H downtrend breakdown with ATR(14)
    btc_candles = [
        (66800, 67200, 66100, 66300),
        (66300, 66700, 65600, 65850),
        (65850, 66100, 64900, 65100),
        (65100, 65750, 64800, 65500),
        (65500, 65600, 64300, 64500),
        (64500, 64850, 63400, 63650),
        (63650, 64400, 63300, 64250),
        (64250, 64700, 63900, 64500),
        (64500, 64650, 63600, 63800),
        (63800, 64100, 62900, 63100),
        (63100, 64050, 62950, 63850),
        (63850, 64350, 63500, 63750),
    ]
    btc_ema = [66500, 66250, 65950, 65750, 65450, 65100, 64850, 64700, 64550, 64450, 64420, 64400]
    p2 = SAMPLES_DIR / "sample_2_btcusdt_downtrend_4h.png"
    _draw_candlestick_chart(
        output_path=p2,
        title="BTCUSDT · 4H · BINANCE | EMA(20) 64,450 | ATR(14) 1,120",
        candles=btc_candles,
        price_min=58000,
        price_max=68000,
        decimals=0,
        show_axis=True,
        ema_values=btc_ema,
        resistance_line=64500,
        support_line=61000,
        annotation="Lower-high rejection at 64,500 resistance",
    )

    # Sample 3: AAPL 15M with price axis intentionally cropped off
    aapl_candles = [
        (220.5, 221.4, 220.1, 221.1),
        (221.1, 222.0, 220.8, 221.8),
        (221.8, 222.5, 221.3, 222.2),
        (222.2, 223.1, 221.9, 222.9),
        (222.9, 223.4, 222.0, 222.3),
        (222.3, 223.8, 222.1, 223.5),
        (223.5, 224.2, 223.1, 224.0),
        (224.0, 224.6, 223.6, 224.4),
    ]
    p3 = SAMPLES_DIR / "sample_3_cropped_axis_aapl.png"
    _draw_candlestick_chart(
        output_path=p3,
        title="AAPL · 15M · (Price Axis Cropped)",
        candles=aapl_candles,
        price_min=218.0,
        price_max=227.0,
        decimals=2,
        show_axis=False,
        annotation="Price scale intentionally omitted / cropped",
    )

    return [p1, p2, p3]


if __name__ == "__main__":
    paths = generate_all_samples()
    for p in paths:
        print(f"Generated: {p}")
