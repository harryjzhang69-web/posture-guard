"""Wrapper：捕获 main.py 启动期的任何异常，强制写到 utf-8 日志。"""
import io
import os
import sys
import traceback
from pathlib import Path

LOG = Path(__file__).resolve().parent.parent / "_trace.log"

# 把 stdout / stderr 都接到 utf-8 文件
f = open(LOG, "w", encoding="utf-8", buffering=1)
sys.stdout = f
sys.stderr = f

print(f"[wrapper] cwd={os.getcwd()}")
print(f"[wrapper] python={sys.executable}")
print(f"[wrapper] sys.path[0..3]={sys.path[:3]}")

try:
    # 确保 src 在 sys.path
    SRC = Path(__file__).resolve().parent
    if str(SRC) not in sys.path:
        sys.path.insert(0, str(SRC))
    print(f"[wrapper] importing main ...")
    import runpy
    runpy.run_path(str(SRC / "main.py"), run_name="__main__")
    print(f"[wrapper] main.py finished normally")
except SystemExit as e:
    print(f"[wrapper] SystemExit code={e.code}")
except BaseException:
    print(f"[wrapper] EXCEPTION:")
    traceback.print_exc()
finally:
    f.flush()
    f.close()
