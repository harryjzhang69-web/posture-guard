# -*- coding: utf-8 -*-
"""生成 .ico 图标，给 PyInstaller 用"""
from PIL import Image, ImageDraw
from pathlib import Path

def make():
    sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    imgs = []
    for w, h in sizes:
        img = Image.new("RGBA", (w, h), (255, 255, 255, 0))
        d = ImageDraw.Draw(img)
        s = w / 64.0  # 缩放
        def rect(x1, y1, x2, y2):
            d.rectangle([x1*s, y1*s, x2*s, y2*s], fill=(76, 175, 80, 255))
        rect(18, 12, 46, 22)
        rect(14, 30, 50, 38)
        rect(18, 38, 22, 56)
        rect(42, 38, 46, 56)
        rect(20, 22, 24, 30)
        rect(40, 22, 44, 30)
        imgs.append(img)
    out = Path(__file__).parent / "icon.ico"
    imgs[0].save(out, format="ICO", sizes=sizes, append_images=imgs[1:])
    print(f"icon saved: {out}")

if __name__ == "__main__":
    make()
