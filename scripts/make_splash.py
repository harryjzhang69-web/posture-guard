# -*- coding: utf-8 -*-
"""生成 splash 启动图，给 PyInstaller --splash 用。
PyInstaller 在 exe 解压最早期就会显示这张图，避免用户面对黑屏怀疑死机。
"""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

W, H = 480, 240
BG  = (76, 175, 80)        # 应用主绿
DARK= (40, 90, 42)
WHITE = (255, 255, 255)

def _font(size, bold=False):
    # 优先用雅黑，失败回退默认
    candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
    ]
    for f in candidates:
        try:
            return ImageFont.truetype(f, size)
        except Exception:
            continue
    return ImageFont.load_default()

def make():
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    # 顶部白色色带模拟"屏幕"
    d.rectangle([0, 0, W, 6], fill=DARK)

    # 应用名
    f_title = _font(34, bold=True)
    title = "坐姿监督员 v3.0"
    tw = d.textlength(title, font=f_title)
    d.text(((W-tw)//2, 38), title, font=f_title, fill=WHITE)

    # 副标题
    f_sub = _font(16)
    sub = "Posture Guard"
    sw = d.textlength(sub, font=f_sub)
    d.text(((W-sw)//2, 84), sub, font=f_sub, fill=(220, 240, 220))

    # 分隔线
    d.line([60, 120, W-60, 120], fill=(200, 230, 200), width=1)

    # 加载提示（重点）
    f_load = _font(18, bold=True)
    msg1 = "首次启动加载中，请稍候…"
    m1w = d.textlength(msg1, font=f_load)
    d.text(((W-m1w)//2, 138), msg1, font=f_load, fill=WHITE)

    f_tip = _font(14)
    msg2 = "依赖较多（约 366MB），首次需 15~30 秒"
    m2w = d.textlength(msg2, font=f_tip)
    d.text(((W-m2w)//2, 172), msg2, font=f_tip, fill=(230, 250, 230))

    msg3 = "之后启动会快很多 ✓"
    m3w = d.textlength(msg3, font=f_tip)
    d.text(((W-m3w)//2, 196), msg3, font=f_tip, fill=(230, 250, 230))

    out = Path(__file__).parent / "splash.png"
    img.save(out, format="PNG")
    print(f"splash saved: {out}  ({W}x{H})")

if __name__ == "__main__":
    make()
