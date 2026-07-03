# -*- coding: utf-8 -*-
"""批量调用 AI 出图脚本，串行（API 限流），失败重试 2 次。
每只动物用统一风格 prompt，保证 8 只视觉统一。
"""
from __future__ import annotations
import subprocess
import json
import os
import urllib.request
import time
from pathlib import Path

SCRIPT = r"C:\Users\Harryjzhang\AppData\Local\Programs\CodeBuddy CN\resources\app\extensions\genie\out\extension\builtin\buddy-multimodal-generation\scripts\buddy-cloud.py"
TOKEN = os.environ.get("BUDDY_TOKEN", "")
OUT_DIR = Path(__file__).resolve().parent.parent / "_ai_arts"
OUT_DIR.mkdir(exist_ok=True)

# 统一风格描述（写在每个 prompt 后面，保证 8 只一致）
STYLE_SUFFIX = "卡通贴纸风格，圆脸大眼，正面平视，白色描边贴纸边框，简洁干净的浅灰色背景，扁平化设计，柔和色彩，可爱治愈，1:1构图，居中"

# 7 只动物的核心描述（cat 已生成，跳过）
ANIMALS = {
    "corgi": "可爱的柯基犬头像，黄色和白色毛色，三角形立耳，吐着小舌头",
    "panda": "可爱的熊猫头像，黑白配色，黑色耳朵和黑眼圈",
    "fox": "可爱的小狐狸头像，橙红色毛色，白色腮部，尖耳朵",
    "rabbit": "可爱的小兔子头像，白色毛色，长长的粉色耳朵",
    "hamster": "可爱的仓鼠头像，米黄色毛色，圆圆的小耳朵，鼓鼓的腮帮",
    "koala": "可爱的考拉头像，灰色毛色，圆圆的大耳朵，黑色大鼻子",
    "penguin": "可爱的小企鹅头像，黑白配色，黄色尖嘴",
}


def gen_one(animal: str, prompt_core: str, retries: int = 2):
    out_path = OUT_DIR / f"{animal}_raw.png"
    if out_path.exists():
        print(f"[skip] {out_path.name} already exists")
        return True
    prompt = prompt_core + "，" + STYLE_SUFFIX
    for attempt in range(retries + 1):
        print(f"[gen] {animal} attempt={attempt+1} prompt_len={len(prompt)}")
        try:
            result = subprocess.run(
                ["py", SCRIPT, "image", prompt, "--token", TOKEN],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=120,
            )
            stdout = result.stdout
            # 用大括号深度匹配找到第一个完整 JSON
            data = None
            for i, ch in enumerate(stdout):
                if ch == '{':
                    depth = 0
                    for j in range(i, len(stdout)):
                        if stdout[j] == '{':
                            depth += 1
                        elif stdout[j] == '}':
                            depth -= 1
                            if depth == 0:
                                try:
                                    data = json.loads(stdout[i:j+1])
                                except Exception:
                                    data = None
                                break
                    if data is not None:
                        break
            if data is None:
                print(f"  no JSON in stdout: {stdout[-300:]}")
                continue
            if data.get("status") != "DONE":
                print(f"  not DONE: {data}")
                continue
            urls = data.get("result_url") or []
            if not urls:
                continue
            url = urls[0]
            print(f"  -> downloading {url[:80]}...")
            urllib.request.urlretrieve(url, out_path)
            print(f"  -> saved {out_path.name}")
            return True
        except subprocess.TimeoutExpired:
            print(f"  timeout, retrying...")
        except Exception as e:
            print(f"  error: {e}")
        time.sleep(2)
    print(f"[FAIL] {animal}")
    return False


def main():
    if not TOKEN:
        print("ERROR: set BUDDY_TOKEN environment variable first")
        return
    ok_count = 0
    for animal, core in ANIMALS.items():
        if gen_one(animal, core):
            ok_count += 1
    print(f"\nDone: {ok_count}/{len(ANIMALS)} succeeded")


if __name__ == "__main__":
    main()
