# 坐姿监督员 · 运营状态存档

> 最后更新：2026-07-03

## 当前状态

- **形态**：Windows 桌面应用（摄像头AI坐姿识别 + 养成系桌宠），完全本地运行，不上传任何数据，**没有云端部署**
- **当前版本**：v3.0.5（个人baseline自适应 + 11类细分提醒），v4.0（养成系桌宠：猫/柯基/熊猫，HP/进化系统）在开发中
- **GitHub**：https://github.com/harryjzhang69-web/posture-guard （已同步，90个源码/素材文件，大文件如 `releases/*.zip`、`build/`、`dist/` 已被 `.gitignore` 排除）
- 用户数据存 `%APPDATA%/PostureGuard/`，不在项目目录里，也不在 GitHub 里（本来也不该在）

## 换电脑须知

纯本地软件，无云依赖。换电脑后 `git clone` 即可继续改源码；打包用 `scripts/build_exe.bat`，需要新电脑装好 Python 环境。历史版本在 `releases/legacy/`（这个目录如果体积大，可能也被 gitignore 排除了，需要的话本地备份留一份）。

## 路线图

- ✅ v3.0.5（当前线上/发行版）
- 🚧 v4.0（开发中）：养成系桌宠
- ⬜ v4.1：周报体检卡
- ⬜ v4.2：开机自启 + 系统托盘常驻
