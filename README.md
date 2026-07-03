# 坐姿监督员 Posture Guard

> 笔记本党专属的本地 AI 坐姿监督员 —— 养只小动物，陪你坐好这一天 🐱🐶🐼

打开摄像头实时识别坐姿，连续不正会在右下角弹通知。**完全本地运行**，画面不出本机、不上传任何数据。

---

## 📁 目录结构

```
posture_guard/
├── README.md              # 你正在看的这个
├── CHANGELOG.md           # 每个版本改了啥
├── requirements.txt       # Python 依赖
│
├── src/                   # 源码
│   ├── main.py            # 主入口
│   ├── detector/          # 摄像头 + 姿态识别
│   ├── pet/               # ★ 养成系小动物
│   │   ├── pet_state.py   # HP/经验/进化状态机
│   │   ├── pet_render.py  # 渲染
│   │   └── assets/        # 三只动物美术资源
│   ├── ui/                # 主窗口/桌宠悬浮窗
│   └── storage/           # 本地数据（HP、历史、设置）
│
├── scripts/               # 构建/打包工具
│   ├── build_exe.bat
│   ├── pack_zip.py
│   ├── make_icon.py
│   ├── make_splash.py
│   ├── icon.ico
│   └── splash.png
│
├── tests/                 # 自测脚本
├── docs/                  # 文档（竞品分析、设计稿、使用说明）
└── releases/              # 发布产物归档
    ├── 坐姿监督员_v3.0.5.zip
    └── legacy/            # 历史源码备份
```

---

## 🚀 快速开始

### 开发（在源码里跑）

```powershell
cd c:\Users\Harryjzhang\CodeBuddy\Claw\posture_guard
pip install -r requirements.txt
python src\main.py
```

### 打包成 exe 给用户

```powershell
cd scripts
.\build_exe.bat
```

构建产物会出现在 `dist/`，最终 zip 在 `releases/` 下。

---

## 🎯 产品定位（v4.0 目标）

**笔电党专属本地 AI 坐姿监督员 + 养成系桌宠**

| | 我们 | 主流竞品 |
|---|---|---|
| 平台 | Windows 笔电首发 | 大多 Mac/iOS |
| 识别 | 摄像头 AI 实时 | 定时器 / 手机 / 硬件夹 |
| 数据 | 100% 本地 | 部分上云 |
| 反馈 | 养成系小动物（猫/柯基/熊猫）| 弹窗 |
| 价格 | 一次买断 ¥X | 多为订阅制 |

完整竞品分析见 `docs/竞品分析与差异化故事_v1.md`。

---

## 📅 版本路线

- ✅ v3.0.5（当前）：个人 baseline 自适应 + 11 类细分提醒
- 🚧 v4.0（开发中）：养成系桌宠（3 种动物 + HP/进化系统）
- ⬜ v4.1：周报体检卡（宠物健康报告）
- ⬜ v4.2：开机自启 + 系统托盘常驻

详见 `CHANGELOG.md`。

---

## 📝 维护说明（给我自己看）

- **源码** 在 `src/`，**改完跑 `scripts/build_exe.bat` 打 exe**
- **历史版本** 都在 `releases/legacy/`，想回溯随时翻
- **发给用户** 的只有 `releases/坐姿监督员_vX.X.X.zip`
- **本地数据**（用户 HP、统计）存在 `%APPDATA%/PostureGuard/`，不在本目录里
