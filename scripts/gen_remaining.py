# -*- coding: utf-8 -*-
"""串行调剩余动物的 AI 图，每只之间等 60 秒让 slot 释放。"""
import os, sys, subprocess, json, time, urllib.request, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "_ai_arts"
RAW_DIR.mkdir(exist_ok=True)

BUDDY_SCRIPT = r"c:\Users\Harryjzhang\AppData\Local\Programs\CodeBuddy CN\resources\app\extensions\genie\out\extension\builtin\buddy-multimodal-generation\scripts\buddy-cloud.py"

ANIMALS = [
    ("rabbit", "可爱的白色小兔子头像，长长的耳朵竖立，粉色鼻子，粉色脸颊，卡通贴纸风格，圆脸大眼，正面平视，白色描边贴纸边框，浅灰色背景，扁平化设计，可爱治愈"),
    ("hamster", "可爱的米黄色小仓鼠头像，圆圆的脸颊鼓起，小圆耳朵，黑色小眼睛，卡通贴纸风格，正面平视，白色描边贴纸边框，浅灰色背景，扁平化设计，可爱治愈"),
    ("koala", "可爱的灰色考拉头像，大大的圆耳朵蓬松毛茸茸，黑色大鼻子，卡通贴纸风格，圆脸大眼，正面平视，白色描边贴纸边框，浅灰色背景，扁平化设计，可爱治愈"),
    ("penguin", "可爱的小企鹅头像，黑色头部和背部，白色脸和肚子，橙色尖嘴，卡通贴纸风格，圆脸大眼，正面平视，白色描边贴纸边框，浅灰色背景，扁平化设计，可爱治愈"),
]

def extract_json(stdout):
    for i, ch in enumerate(stdout):
        if ch == '{':
            depth = 0
            for j in range(i, len(stdout)):
                if stdout[j] == '{': depth += 1
                elif stdout[j] == '}':
                    depth -= 1
                    if depth == 0:
                        try: return json.loads(stdout[i:j+1])
                        except: return None
    return None

def gen_one(name, prompt, token, max_retry=4):
    out_path = RAW_DIR / f"{name}_raw.png"
    if out_path.exists():
        print(f"[skip] {name} 已存在")
        return True
    for attempt in range(max_retry):
        print(f"[{name}] 第 {attempt+1} 次尝试")
        try:
            result = subprocess.run(
                ["py", BUDDY_SCRIPT, "image", prompt, "--token", token],
                capture_output=True, text=True, timeout=180, encoding='utf-8', errors='ignore'
            )
            data = extract_json(result.stdout)
            if not data:
                print(f"  无法解析 JSON")
                time.sleep(60); continue
            if data.get("status") == "DONE" and data.get("result_url"):
                url = data["result_url"][0]
                urllib.request.urlretrieve(url, str(out_path))
                print(f"  ✓ {name} 下载完成")
                return True
            # 检查错误
            err = data.get("raw_result", {}).get("error", "") if isinstance(data.get("raw_result"), dict) else str(data)
            if "concurrent" in err or "slot" in err:
                print(f"  并发限制，等 75 秒后重试")
                time.sleep(75)
            else:
                print(f"  未知错误: {err}, 等 60 秒")
                time.sleep(60)
        except subprocess.TimeoutExpired:
            print(f"  超时，等 60 秒")
            time.sleep(60)
        except Exception as e:
            print(f"  异常: {e}")
            time.sleep(30)
    print(f"[{name}] ✗ 多次重试失败")
    return False

def main():
    token = os.environ.get("BUDDY_TOKEN")
    if not token:
        print("BUDDY_TOKEN 未设置")
        sys.exit(1)
    success = []
    failed = []
    for i, (name, prompt) in enumerate(ANIMALS):
        if gen_one(name, prompt, token):
            success.append(name)
        else:
            failed.append(name)
        if i < len(ANIMALS) - 1:
            print(f"--- 间隔 30 秒 ---")
            time.sleep(30)
    print(f"\n==== 完成 ====")
    print(f"成功: {success}")
    print(f"失败: {failed}")

if __name__ == "__main__":
    main()
