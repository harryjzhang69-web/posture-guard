# -*- coding: utf-8 -*-
"""
首启选宠界面（v4.2.2 精简版）
==============================
3 张动物卡片任选其一（柯基/熊猫/橘猫），选定后绑定到 PetState。

外部接口：
    animal, name = show_pet_picker()
        animal: "cat" / "corgi" / "panda" 或 None（用户关闭）
        name:   自定义名 或 None（用默认名）

v4.2.2 改动：
- 8 只 → 3 只（柯基、熊猫、橘猫，根据用户反馈精简）
- 卡片统一白底 + 灰边框，hover/选中只改边框颜色（解决 Windows Tk emoji 背景色块 bug）
- 卡片放大（160×200），3 卡横排
- 未选时"确定"按钮显示禁用样式（灰+默认光标），点击会闪烁标题提示去选
- 用户改过名字后切换动物不会覆盖输入框
- 关闭/取消 返回 (None, None)
"""
from __future__ import annotations
import os
import sys
import tkinter as tk
from pathlib import Path
from typing import Optional, Tuple, Dict

# 兼容两种启动方式
try:
    from pet.pet_state import ANIMALS
except ModuleNotFoundError:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from pet.pet_state import ANIMALS

UI_FONT = "Microsoft YaHei UI"
ASSETS_DIR = Path(__file__).parent / "assets"

# 精简到 3 只（v4.2.2）
ANIMAL_ORDER = ["corgi", "panda", "cat"]

# 选中边框色（按动物主题色，未选/hover 只用灰色）
CARD_ACCENT: Dict[str, str] = {
    "corgi": "#E07856",   # 暖橙
    "panda": "#555555",   # 黑白
    "cat":   "#F0A04B",   # 橘黄
}

# 统一配色（白卡片 + 灰边）
BG_PAGE      = "#FAFAFA"
BG_CARD      = "#FFFFFF"
BORDER_IDLE  = "#E0E0E0"
BORDER_HOVER = "#BDBDBD"
TEXT_TITLE   = "#222222"
TEXT_SUB     = "#888888"
TEXT_BODY    = "#333333"
TEXT_DESC    = "#777777"


def _try_load_card_image(animal: str) -> Optional[tk.PhotoImage]:
    """优先加载 assets/<animal>/calm.png，没有就回退 emoji"""
    p = ASSETS_DIR / animal / "calm.png"
    if not p.exists():
        return None
    try:
        return tk.PhotoImage(file=str(p))
    except Exception:
        return None


def show_pet_picker(parent: Optional[tk.Tk] = None) -> Tuple[Optional[str], Optional[str]]:
    """弹出选宠界面（模态）。返回 (animal_key, custom_name) 或 (None, None)。"""
    if parent is None:
        root = tk.Tk()
        owns_root = True
    else:
        root = tk.Toplevel(parent)
        owns_root = False

    root.title("选一只陪伴你的小宠物")
    root.geometry("600x520")
    root.resizable(False, False)
    root.configure(bg=BG_PAGE)
    root.option_add("*Font", (UI_FONT, 10))

    result = {"animal": None, "name": None}
    selected_key: Dict[str, Optional[str]] = {"k": None}
    name_touched = {"v": False}   # 用户是否主动改过名字

    # ---- 顶部标题区 ----
    head = tk.Frame(root, bg=BG_PAGE)
    head.pack(fill="x", pady=(22, 6))
    lbl_title = tk.Label(head, text="🐾  选一只陪伴你的小宠物",
                          bg=BG_PAGE, fg=TEXT_TITLE,
                          font=(UI_FONT, 17, "bold"))
    lbl_title.pack()
    lbl_sub = tk.Label(head,
                       text="它会在你坐姿不正时提醒你，姿势越好它越开心",
                       bg=BG_PAGE, fg=TEXT_SUB,
                       font=(UI_FONT, 10))
    lbl_sub.pack(pady=(6, 0))

    # ---- 卡片横排区 ----
    grid_frm = tk.Frame(root, bg=BG_PAGE)
    grid_frm.pack(padx=24, pady=(20, 12))

    card_widgets: Dict[str, Dict[str, tk.Widget]] = {}
    card_images: Dict[str, tk.PhotoImage] = {}

    def _refresh_select_visual():
        for k, parts in card_widgets.items():
            if k == selected_key["k"]:
                parts["frame"].configure(
                    highlightbackground=CARD_ACCENT[k],
                    highlightthickness=3,
                )
                parts["check"].configure(text="✓ 已选中", fg=CARD_ACCENT[k])
            else:
                parts["frame"].configure(
                    highlightbackground=BORDER_IDLE,
                    highlightthickness=2,
                )
                parts["check"].configure(text="", fg=TEXT_SUB)

        # 按钮状态
        if selected_key["k"]:
            name_default = ANIMALS[selected_key["k"]]["name_default"]
            btn_ok.configure(
                bg="#4CAF50",
                activebackground="#43A047",
                fg="white",
                cursor="hand2",
                text=f"选「{name_default}」陪我",
            )
        else:
            btn_ok.configure(
                bg="#CCCCCC",
                activebackground="#BBBBBB",
                fg="white",
                cursor="arrow",      # 未选时鼠标变默认，提示不可点
                text="先选一只",
            )

    def _flash_title():
        """未选直接点确定时，标题闪一下提示用户去选"""
        orig_fg = lbl_title.cget("fg")
        lbl_title.configure(fg="#E07856", text="👇  先点一张卡片选一只哦")
        root.after(1200, lambda: lbl_title.configure(fg=orig_fg, text="🐾  选一只陪伴你的小宠物"))

    def _on_pick(animal_key):
        selected_key["k"] = animal_key
        # 用户没主动改过名字 → 自动填默认名
        if not name_touched["v"]:
            name_var.set(ANIMALS[animal_key]["name_default"])
        _refresh_select_visual()

    def _on_hover_in(k):
        if selected_key["k"] != k:
            card_widgets[k]["frame"].configure(highlightbackground=BORDER_HOVER)

    def _on_hover_out(k):
        if selected_key["k"] != k:
            card_widgets[k]["frame"].configure(highlightbackground=BORDER_IDLE)

    # 3 张横排卡片（每张 160×210）
    for idx, key in enumerate(ANIMAL_ORDER):
        meta = ANIMALS[key]

        card = tk.Frame(grid_frm, width=160, height=210,
                        bg=BG_CARD, cursor="hand2",
                        highlightbackground=BORDER_IDLE,
                        highlightthickness=2, bd=0)
        card.grid(row=0, column=idx, padx=10, pady=8)
        card.grid_propagate(False)

        img = _try_load_card_image(key)
        if img is not None:
            card_images[key] = img
            lbl_img = tk.Label(card, image=img, bg=BG_CARD)
            lbl_img.pack(pady=(18, 4))
        else:
            lbl_img = tk.Label(card, text=meta["emoji"], bg=BG_CARD,
                               font=("Segoe UI Emoji", 56))
            lbl_img.pack(pady=(14, 0))

        lbl_name = tk.Label(card, text=meta["label"].split(" ", 1)[-1],
                            bg=BG_CARD, fg=TEXT_BODY,
                            font=(UI_FONT, 13, "bold"))
        lbl_name.pack(pady=(4, 0))

        lbl_desc = tk.Label(card, text=meta["desc"],
                            bg=BG_CARD, fg=TEXT_DESC,
                            font=(UI_FONT, 9), wraplength=140)
        lbl_desc.pack(pady=(2, 0))

        lbl_check = tk.Label(card, text="", bg=BG_CARD,
                             font=(UI_FONT, 10, "bold"))
        lbl_check.pack(pady=(4, 0))

        # 绑事件
        def _bind_card(w, k=key):
            w.bind("<Button-1>", lambda e: _on_pick(k))
            w.bind("<Enter>", lambda e: _on_hover_in(k))
            w.bind("<Leave>", lambda e: _on_hover_out(k))
        for w in (card, lbl_img, lbl_name, lbl_desc, lbl_check):
            _bind_card(w)

        card_widgets[key] = {
            "frame": card,
            "check": lbl_check,
        }

    # ---- 自定义名字 ----
    name_frm = tk.Frame(root, bg=BG_PAGE)
    name_frm.pack(pady=(14, 6))
    tk.Label(name_frm, text="给它起个名字：",
             bg=BG_PAGE, fg="#555",
             font=(UI_FONT, 10)).pack(side="left")
    name_var = tk.StringVar(value="")
    name_entry = tk.Entry(name_frm, textvariable=name_var,
                          width=18, font=(UI_FONT, 11),
                          relief="solid", bd=1)
    name_entry.pack(side="left", padx=(6, 0), ipady=4)
    tk.Label(name_frm, text="（留空用默认名）",
             bg=BG_PAGE, fg="#AAA",
             font=(UI_FONT, 9)).pack(side="left", padx=(6, 0))

    def _on_name_key(e):
        # 用户敲了一下键 → 标记 touched，之后切换动物不再覆盖
        name_touched["v"] = True
    name_entry.bind("<Key>", _on_name_key)

    # ---- 底部按钮 ----
    btn_frm = tk.Frame(root, bg=BG_PAGE)
    btn_frm.pack(pady=(18, 16))

    def _on_ok():
        if not selected_key["k"]:
            _flash_title()
            return
        result["animal"] = selected_key["k"]
        # 留空 / 等于当前动物默认名 → 用默认（None 由调用方决定回填）
        raw = name_var.get().strip()
        default = ANIMALS[selected_key["k"]]["name_default"]
        result["name"] = None if (not raw or raw == default) else raw
        root.destroy()

    def _on_close():
        result["animal"] = None
        result["name"] = None
        root.destroy()

    btn_ok = tk.Button(btn_frm, text="先选一只", width=18, height=2,
                       bg="#CCCCCC", fg="white",
                       activebackground="#BBBBBB",
                       font=(UI_FONT, 11, "bold"),
                       relief="flat", cursor="arrow",
                       command=_on_ok)
    btn_ok.pack(side="left", padx=8)

    tk.Button(btn_frm, text="以后再说", width=10, height=2,
              bg="#EEE", fg="#666",
              font=(UI_FONT, 10),
              relief="flat", cursor="hand2",
              command=_on_close).pack(side="left", padx=8)

    root.protocol("WM_DELETE_WINDOW", _on_close)

    # 居中
    root.update_idletasks()
    x = (root.winfo_screenwidth() - root.winfo_width()) // 2
    y = (root.winfo_screenheight() - root.winfo_height()) // 2
    root.geometry(f"+{x}+{y}")

    if owns_root:
        root.mainloop()
    else:
        root.transient(parent)
        root.grab_set()
        root.wait_window()

    return result["animal"], result["name"]


# ---- 自测 ----
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    animal, name = show_pet_picker()
    print(f"选中：{animal}, 名字：{name}")
