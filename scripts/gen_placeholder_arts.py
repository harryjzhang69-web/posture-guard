# -*- coding: utf-8 -*-
"""
养成系 · 占位图批量生成器（v3.1）
=================================
用途：在用户还没拿到正式 AI 出图前，先生成 40 张"能看"的占位 PNG，
     让软件立刻有图可显示，避免桌宠永远是 emoji。

生成规则：
    8 只动物 × 5 表情 = 40 张 160×160 透明 PNG
    每张图 = 圆形动物色背景 + 动物 emoji（用系统字体渲染）+ 表情角标
    保证软件 immediately 加载到 PNG，体验比纯 emoji 好。

正式美术资源到位后，覆盖同名文件即可，无须改代码。

依赖：Pillow（pip install pillow）

用法：
    python gen_placeholder_arts.py
    # 或强制覆盖已有 PNG：
    python gen_placeholder_arts.py --force
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("[ERROR] 缺少 Pillow，请先安装：pip install pillow")
    sys.exit(1)


# ---- 配置（与 pet_state.py / pet_window.py 保持一致）---------------
ASSETS_DIR = Path(__file__).parent.parent / "src" / "pet" / "assets"

# 8 只动物：emoji + 主色（背景圆环色）+ 浅色（高光）
ANIMALS = {
    "cat":     {"emoji": "🐱", "color": (255, 178, 102), "light": (255, 220, 180)},   # 橘
    "corgi":   {"emoji": "🐶", "color": (230, 170,  90), "light": (250, 220, 170)},   # 黄橘
    "panda":   {"emoji": "🐼", "color": (240, 240, 240), "light": (255, 255, 255)},   # 白
    "fox":     {"emoji": "🦊", "color": (255, 140,  80), "light": (255, 200, 150)},   # 红橘
    "rabbit":  {"emoji": "🐰", "color": (250, 220, 220), "light": (255, 240, 240)},   # 粉白
    "hamster": {"emoji": "🐹", "color": (240, 200, 130), "light": (255, 230, 180)},   # 米黄
    "koala":   {"emoji": "🐨", "color": (180, 190, 200), "light": (220, 225, 230)},   # 灰
    "penguin": {"emoji": "🐧", "color": (120, 150, 200), "light": (180, 200, 230)},   # 冷蓝
}

# 5 表情：emoji 角标 + 角标背景色
EMOTIONS = {
    "happy":   {"badge": "😊", "tint": (255, 220,  80)},   # 金色
    "calm":    {"badge": "",   "tint": (200, 230, 255)},   # 无角标
    "worried": {"badge": "❓", "tint": (255, 200,  80)},   # 橙
    "sad":     {"badge": "💧", "tint": (130, 180, 255)},   # 蓝
    "angry":   {"badge": "💢", "tint": (255, 100, 100)},   # 红
}

SIZE = 160  # 输出 PNG 尺寸


# ---- 字体加载 ----------------------------------------------------
def _load_emoji_font(size: int) -> ImageFont.FreeTypeFont:
    """
    Windows 下尝试加载彩色 emoji 字体。
    seguiemj.ttf = Segoe UI Emoji（Win10/11 自带），是少数能渲染彩色 emoji 的字体。
    退而求其次用 seguisym（黑白符号）或默认。
    """
    candidates = [
        r"C:\Windows\Fonts\seguiemj.ttf",   # 彩色 emoji
        r"C:\Windows\Fonts\segoeuisl.ttf",
        r"C:\Windows\Fonts\seguisym.ttf",
        r"C:\Windows\Fonts\msyh.ttc",       # 微软雅黑（兜底）
    ]
    for fp in candidates:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                continue
    return ImageFont.load_default()


# ---- 单张图生成 --------------------------------------------------
def render_one(animal: str, emotion: str) -> Image.Image:
    """生成单张 160×160 透明 PNG"""
    a = ANIMALS[animal]
    e = EMOTIONS[emotion]

    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 1) 画背景圆（带 emotion 着色）—— 把动物主色和情绪色按 7:3 混合
    mix = tuple(
        int(a["color"][i] * 0.7 + e["tint"][i] * 0.3) for i in range(3)
    )
    # 外圆
    draw.ellipse(
        [6, 6, SIZE - 6, SIZE - 6],
        fill=mix + (235,),
        outline=(80, 80, 80, 200),
        width=2,
    )
    # 内圈高光（左上 1/4）
    draw.ellipse(
        [16, 16, SIZE // 2 + 8, SIZE // 2 + 8],
        fill=a["light"] + (110,),
    )

    # 2) 画动物 emoji（居中、大字号）
    font_big = _load_emoji_font(110)
    txt = a["emoji"]
    try:
        bbox = draw.textbbox((0, 0), txt, font=font_big, embedded_color=True)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        x = (SIZE - tw) // 2 - bbox[0]
        y = (SIZE - th) // 2 - bbox[1] - 4
        # embedded_color=True 让 seguiemj.ttf 输出彩色 emoji
        draw.text((x, y), txt, font=font_big, embedded_color=True)
    except Exception:
        # 老版 Pillow 不支持 embedded_color
        draw.text((SIZE // 2 - 40, SIZE // 2 - 50), txt, font=font_big, fill=(40, 40, 40, 255))

    # 3) 画表情角标（右下角，calm 不画）
    if e["badge"]:
        # 角标白底圆
        bd_r = 28
        bd_cx, bd_cy = SIZE - bd_r - 6, SIZE - bd_r - 6
        draw.ellipse(
            [bd_cx - bd_r, bd_cy - bd_r, bd_cx + bd_r, bd_cy + bd_r],
            fill=(255, 255, 255, 240),
            outline=e["tint"] + (255,),
            width=3,
        )
        font_badge = _load_emoji_font(36)
        try:
            bbox = draw.textbbox((0, 0), e["badge"], font=font_badge, embedded_color=True)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            draw.text(
                (bd_cx - tw // 2 - bbox[0], bd_cy - th // 2 - bbox[1] - 2),
                e["badge"],
                font=font_badge,
                embedded_color=True,
            )
        except Exception:
            draw.text(
                (bd_cx - 16, bd_cy - 18),
                e["badge"],
                font=font_badge,
                fill=(60, 60, 60, 255),
            )

    return img


# ---- 主流程 ------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="批量生成桌宠占位图 PNG")
    ap.add_argument("--force", action="store_true", help="即使 PNG 已存在也强制覆盖")
    args = ap.parse_args()

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    total = 0
    skipped = 0
    written = 0
    for animal in ANIMALS:
        d = ASSETS_DIR / animal
        d.mkdir(parents=True, exist_ok=True)
        for emotion in EMOTIONS:
            total += 1
            out = d / f"{emotion}.png"
            if out.exists() and not args.force:
                skipped += 1
                continue
            img = render_one(animal, emotion)
            img.save(out, "PNG")
            written += 1
            print(f"  [OK] {animal}/{emotion}.png")

    print()
    print(f"完成：共 {total} 张，新写 {written} 张，跳过 {skipped} 张（已存在）")
    print(f"输出目录：{ASSETS_DIR}")
    print()
    print("下一步：用 AI 出正式图（参考 docs/AI出图Prompt指南.md）后")
    print("覆盖同名 PNG 即可，无需改代码。")


if __name__ == "__main__":
    main()
