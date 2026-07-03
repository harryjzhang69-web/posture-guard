# -*- coding: utf-8 -*-
"""
AI 出图后处理流水线:
1. 裁掉右下角"AI 生成"水印 (固定占图右下 15% 区域)
2. 去除灰色背景 -> 透明 (主体周围像素颜色 < 阈值则视为背景)
3. 自动裁剪到主体外接矩形
4. 缩放到 160x160 居中
5. 叠加 5 种情绪角标 -> 5 张表情 PNG

用法:
  py process_ai_art.py <animal> <raw_png_path>

输出: src/pet/assets/<animal>/{calm,happy,worried,sad,angry}.png
"""
from __future__ import annotations
import sys
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "src" / "pet" / "assets"
OUTPUT_SIZE = 160
EMOTION_BADGE_SIZE = 60

# 情绪角标 emoji 映射（与 gen_placeholder_arts.py 一致）
EMOTIONS = {
    "calm": None,        # 无角标
    "happy": ("😊", "#FFD93D"),
    "worried": ("❓", "#FF9F43"),
    "sad": ("💧", "#54A0FF"),
    "angry": ("💢", "#EE5253"),
}


def find_emoji_font():
    """寻找系统 emoji 字体"""
    candidates = [
        r"C:\Windows\Fonts\seguiemj.ttf",
        r"C:\Windows\Fonts\seguisym.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return None


def crop_watermark(img: Image.Image) -> Image.Image:
    """裁掉右下角的'AI 生成'水印——以 1024x1024 为例水印大约在右下 200x80
    通用做法：把整图右下 12% 高度区域用左侧像素填充 / 直接裁剪掉
    我们采用简单可靠方案：裁底部 8% 区域（猫脸已经在上 92%）
    """
    w, h = img.size
    # 底部 8% 是水印区
    crop_bottom = int(h * 0.92)
    return img.crop((0, 0, w, crop_bottom))


def remove_gray_background(img: Image.Image, tol: int = 25) -> Image.Image:
    """去除浅灰色背景 -> 透明
    策略：图像四个角的颜色平均 = 背景色，差值小于 tol 的像素变透明
    """
    img = img.convert("RGBA")
    w, h = img.size
    # 采样 4 个角各 20x20 区域作为背景色基准
    corners = []
    for x, y in [(0, 0), (w - 20, 0), (0, h - 20), (w - 20, h - 20)]:
        region = img.crop((x, y, x + 20, y + 20))
        pixels = list(region.getdata())
        avg_r = sum(p[0] for p in pixels) // len(pixels)
        avg_g = sum(p[1] for p in pixels) // len(pixels)
        avg_b = sum(p[2] for p in pixels) // len(pixels)
        corners.append((avg_r, avg_g, avg_b))
    # 取四角颜色平均作为背景色
    bg_r = sum(c[0] for c in corners) // 4
    bg_g = sum(c[1] for c in corners) // 4
    bg_b = sum(c[2] for c in corners) // 4

    data = list(img.getdata())
    new_data = []
    for r, g, b, a in data:
        if abs(r - bg_r) < tol and abs(g - bg_g) < tol and abs(b - bg_b) < tol:
            new_data.append((r, g, b, 0))
        else:
            new_data.append((r, g, b, a))
    img.putdata(new_data)
    return img


def auto_crop_alpha(img: Image.Image) -> Image.Image:
    """裁剪到非透明像素外接矩形"""
    img = img.convert("RGBA")
    bbox = img.getbbox()
    if bbox:
        return img.crop(bbox)
    return img


def fit_to_square(img: Image.Image, size: int, padding: int = 8) -> Image.Image:
    """在 size x size 透明画布上居中放置 img，等比缩放，留 padding"""
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    w, h = img.size
    inner = size - padding * 2
    scale = min(inner / w, inner / h)
    new_w = int(w * scale)
    new_h = int(h * scale)
    img_resized = img.resize((new_w, new_h), Image.LANCZOS)
    x = (size - new_w) // 2
    y = (size - new_h) // 2
    canvas.paste(img_resized, (x, y), img_resized)
    return canvas


def draw_badge(emoji: str, color_hex: str, size: int = EMOTION_BADGE_SIZE) -> Image.Image:
    """绘制情绪角标：圆形彩色底 + emoji"""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # 白色描边底
    pad = 2
    draw.ellipse((0, 0, size - 1, size - 1), fill="white")
    # 内圈彩色
    draw.ellipse(
        (pad + 2, pad + 2, size - pad - 3, size - pad - 3),
        fill=color_hex,
    )
    # emoji
    font_path = find_emoji_font()
    if font_path:
        try:
            font = ImageFont.truetype(font_path, int(size * 0.55))
            bbox = draw.textbbox((0, 0), emoji, font=font, embedded_color=True)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            x = (size - tw) // 2 - bbox[0]
            y = (size - th) // 2 - bbox[1]
            draw.text((x, y), emoji, font=font, embedded_color=True)
        except Exception as e:
            print(f"[warn] emoji font failed: {e}")
    return img


def compose_emotion(base: Image.Image, emotion: str) -> Image.Image:
    """主形象 + 情绪角标合成"""
    canvas = base.copy()
    cfg = EMOTIONS[emotion]
    if cfg is None:
        return canvas
    emoji, color = cfg
    badge = draw_badge(emoji, color)
    # 角标贴右下
    bw, bh = badge.size
    cw, ch = canvas.size
    canvas.paste(badge, (cw - bw - 2, ch - bh - 2), badge)
    return canvas


def process_one(animal: str, raw_path: str):
    raw = Image.open(raw_path).convert("RGBA")
    print(f"[{animal}] raw size: {raw.size}")

    # 1. 裁水印
    no_wm = crop_watermark(raw)
    print(f"[{animal}] after crop_watermark: {no_wm.size}")

    # 2. 去灰底
    no_bg = remove_gray_background(no_wm, tol=30)

    # 3. 裁剪主体外接矩形
    cropped = auto_crop_alpha(no_bg)
    print(f"[{animal}] after auto_crop: {cropped.size}")

    # 4. 缩到 160x160 居中
    base = fit_to_square(cropped, OUTPUT_SIZE, padding=6)

    # 5. 输出 5 张
    out_dir = ASSETS_DIR / animal
    out_dir.mkdir(parents=True, exist_ok=True)
    for emotion in EMOTIONS:
        result = compose_emotion(base, emotion)
        out_path = out_dir / f"{emotion}.png"
        result.save(out_path)
        print(f"  -> {out_path.relative_to(ROOT)}")


def main():
    if len(sys.argv) < 3:
        print("usage: py process_ai_art.py <animal> <raw_png_path>")
        sys.exit(1)
    animal = sys.argv[1]
    raw_path = sys.argv[2]
    if not os.path.exists(raw_path):
        print(f"[error] file not found: {raw_path}")
        sys.exit(1)
    process_one(animal, raw_path)


if __name__ == "__main__":
    main()
