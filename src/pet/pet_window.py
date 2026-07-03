# -*- coding: utf-8 -*-
"""
养成系 · 桌宠悬浮窗（v4.3 升级版）
==================================
特性：
- 8 只动物 × 5 表情（happy/calm/worried/sad/angry）
- 美术加载器：assets/<animal>/<emotion>.png 存在则加载真图，否则回退到 emoji
- 对话气泡：主程序触发 11 类不良姿态时，调用 show_alert(cat_key, title, msg)
  → 桌宠头上冒出气泡显示原详细文案，5-8s 后淡出
  → 同时切换"难过"表情；用户姿势恢复后自动切回"开心"
- 阶段、连续摸头交互（点击宠物 → 撒娇）
- 右键拖动；× 隐藏；托盘可重新打开
- v4.3 移除 HP 条/HP 数字展示（不良姿态用表情和气泡反馈即可，不再用 HP 给压迫感）

外部接口：
    win = PetWindow(pet_state)
    win.start()
    win.show_alert(cat_key, title, msg)   # 主程序检测到不良姿态时调
    win.update_from_state()               # 主程序每秒调一次（自动）
    win.stop()
"""
from __future__ import annotations
import math
import random
import threading
import time
import tkinter as tk
from pathlib import Path
from typing import Optional, Dict, Tuple

# emoji 兜底表：8 只动物 × 5 表情
# 美术资源不可用时使用，让软件在无 PNG 资源时也能跑
EMOJI_MAP: Dict[str, Dict[str, str]] = {
    "cat":     {"happy": "😸", "calm": "🐱", "worried": "😿", "sad": "😢", "angry": "😾"},
    "corgi":   {"happy": "🐶", "calm": "🐕", "worried": "🙁", "sad": "😢", "angry": "😠"},
    "panda":   {"happy": "🐼", "calm": "🐼", "worried": "😟", "sad": "😭", "angry": "😤"},
    "fox":     {"happy": "🦊", "calm": "🦊", "worried": "😟", "sad": "😢", "angry": "😠"},
    "rabbit":  {"happy": "🐰", "calm": "🐇", "worried": "😟", "sad": "😢", "angry": "😠"},
    "hamster": {"happy": "🐹", "calm": "🐹", "worried": "😟", "sad": "🥺", "angry": "😡"},
    "koala":   {"happy": "🐨", "calm": "🐨", "worried": "😟", "sad": "😢", "angry": "😠"},
    "penguin": {"happy": "🐧", "calm": "🐧", "worried": "🥺", "sad": "😢", "angry": "😠"},
}

# 主程序内部 emotion → 美术资源 emotion 的映射
# pet_state 用：happy/calm/worried/crying/sick/faint
# 美术资源用：happy/calm/worried/sad/angry
EMOTION_ALIAS = {
    "happy":   "happy",
    "calm":    "calm",
    "worried": "worried",
    "crying":  "sad",
    "sick":    "sad",
    "faint":   "sad",
    # show_alert 直接传入的（红色气泡）
    "alert":   "sad",
}

EMOTION_TEXT = {
    "happy":   "棒！继续保持～",
    "calm":    "状态不错",
    "worried": "诶？姿势怪怪的",
    "crying":  "呜呜呜坐好啦",
    "sick":    "我快撑不住了…",
    "faint":   "我倒下了…",
}

ASSETS_DIR = Path(__file__).parent / "assets"


# ============ 动画参数（v4.0）============
ANIM_BREATH_MS = 80          # 呼吸帧间隔
ANIM_BREATH_AMPL = 3         # 呼吸上下浮动像素
ANIM_BREATH_PERIOD = 32      # 呼吸一个周期多少帧（≈ 32*80ms = 2.56s 一次）
ANIM_BLINK_MIN_S = 3.0       # 眨眼最短间隔
ANIM_BLINK_MAX_S = 5.5       # 眨眼最长间隔
ANIM_BLINK_DUR_MS = 120      # 眨眼持续
ANIM_TILT_MIN_S = 25.0       # 歪头最短间隔
ANIM_TILT_MAX_S = 45.0       # 歪头最长间隔
ANIM_LOOK_FOLLOW_PX = 4      # 跟随鼠标朝向最大偏移像素
ANIM_BUBBLE_TYPE_MS = 22     # 气泡逐字显示间隔
PET_BASE_X = 110             # 动物 anchor=center 的基准 x
PET_BASE_Y = 210             # 动物 anchor=center 的基准 y（v4.2 下移，避免气泡盖住）

# ============ 升阶进化特效（v4.1）============
EVOLVE_TOTAL_MS = 1500       # 总特效时长
EVOLVE_FRAME_MS = 50         # 帧间隔
EVOLVE_PARTICLE_NUM = 12     # 星星粒子数量
EVOLVE_FLASH_PERIOD = 6      # 闪光切换周期（每 N 帧一闪）

EVOLVE_BUBBLE_TPL = {
    "幼年期": "新阶段：幼年期 🐾",
    "成长期": "我升级啦！🌟 → 成长期",
    "完全体": "进化完成 🎉 → 完全体！",
}



# ============ 美术加载器 ============
class ArtCache:
    """
    懒加载 + 缓存所有动物表情 PNG。
    资源结构：assets/<animal>/<emotion>.png （建议 160×160 透明 PNG）
    没有 PNG 时返回 None，调用方回退到 emoji。
    """
    def __init__(self):
        self._cache: Dict[Tuple[str, str], Optional[tk.PhotoImage]] = {}

    def get(self, animal: str, emotion: str) -> Optional[tk.PhotoImage]:
        emo = EMOTION_ALIAS.get(emotion, "calm")
        key = (animal, emo)
        if key in self._cache:
            return self._cache[key]
        path = ASSETS_DIR / animal / f"{emo}.png"
        if not path.exists():
            # 找不到对应表情，尝试 calm 兜底
            fallback = ASSETS_DIR / animal / "calm.png"
            if fallback.exists():
                path = fallback
            else:
                self._cache[key] = None
                return None
        try:
            img = tk.PhotoImage(file=str(path))
            self._cache[key] = img
            return img
        except Exception:
            self._cache[key] = None
            return None


# ============ 主窗口 ============
class PetWindow:
    def __init__(self, pet_state):
        self.pet = pet_state
        self.root: Optional[tk.Tk] = None
        self.canvas: Optional[tk.Canvas] = None
        self.lbl_animal: Optional[tk.Label] = None
        self.lbl_text: Optional[tk.Label] = None
        self.lbl_info: Optional[tk.Label] = None
        # v4.3: hp_bar 已移除
        self.bubble_frame: Optional[tk.Frame] = None
        self.bubble_title: Optional[tk.Label] = None
        self.bubble_msg: Optional[tk.Label] = None
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._art = ArtCache()

        # 当前外部 alert 状态（来自主程序）
        self._alert_until_ts: float = 0.0     # 气泡显示截止时间
        self._alert_emotion = None            # alert 期间强制表情
        self._bubble_after_id = None
        # 拖动支持
        self._drag_x = 0
        self._drag_y = 0

        # ===== v4.0 动画状态 =====
        self._anim_frame = 0                  # 呼吸帧计数
        self._anim_blink_until = 0.0          # 眨眼结束时间戳；>now 表示正在眨眼
        self._anim_next_blink_ts = 0.0        # 下次该眨眼的时间戳
        self._anim_next_tilt_ts = 0.0         # 下次歪头的时间戳
        self._anim_tilt_until = 0.0           # 当前歪头动作结束时间
        self._anim_tilt_offsets = []          # 歪头帧偏移序列
        self._anim_tilt_idx = 0
        self._anim_look_dx = 0                # 看鼠标 x 偏移（-N..+N）
        self._cur_animal = None
        self._cur_emotion = None              # 上一次非眨眼时显示的表情，用于眨眼后还原
        self._shake_dx = 0                    # 警告摇头时的 x 偏移
        # 气泡 typewriter
        self._bubble_typing_after = None
        self._bubble_full_title = ""
        self._bubble_full_msg = ""
        self._bubble_type_idx = 0

        # ===== v4.1 升阶进化特效 =====
        self._evolve_canvas: Optional[tk.Canvas] = None
        self._evolve_active = False
        self._evolve_frame = 0
        self._evolve_particles = []   # [(x,y,vx,vy,color), ...]
        self._evolve_after_id = None

    # ---- 启动 ----
    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        self.root = tk.Tk()
        self.root.title("我的小宠物")
        self.root.attributes("-topmost", True)
        self.root.overrideredirect(True)  # 无标题栏
        self.root.attributes("-alpha", 0.96)
        # 主色——奶油白
        self.root.configure(bg="#FFF7E6")

        # 窗口尺寸（v4.3 移除 HP 条后缩短到 365，紧凑一些）
        w, h = 220, 365
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = sw - w - 40
        y = sh - h - 100
        self.root.geometry(f"{w}x{h}+{x}+{y}")

        # ===== 顶部气泡区（默认隐藏，触发 alert 时显示）=====
        # 用 Frame + 圆角效果（tk 没原生圆角，用边距+边框模拟）
        self.bubble_frame = tk.Frame(self.root, bg="#FFEDED",
                                     highlightbackground="#F56C6C",
                                     highlightthickness=2)
        self.bubble_title = tk.Label(self.bubble_frame, text="",
                                     bg="#FFEDED", fg="#C84141",
                                     font=("Microsoft YaHei UI", 10, "bold"),
                                     wraplength=180, justify="left")
        self.bubble_title.pack(anchor="w", padx=8, pady=(6, 0))
        self.bubble_msg = tk.Label(self.bubble_frame, text="",
                                   bg="#FFEDED", fg="#666",
                                   font=("Microsoft YaHei UI", 9),
                                   wraplength=180, justify="left")
        self.bubble_msg.pack(anchor="w", padx=8, pady=(2, 6))
        # 默认 place 在窗口顶部，隐藏
        self.bubble_frame.place(x=10, y=10, width=200)
        self.bubble_frame.place_forget()

        # ===== 关闭按钮（右上角小×）=====
        btn_close = tk.Label(self.root, text="×", bg="#FFF7E6", fg="#999",
                             font=("Microsoft YaHei UI", 14, "bold"), cursor="hand2")
        btn_close.place(x=198, y=2, width=20, height=20)
        btn_close.bind("<Button-1>", lambda e: self._hide())

        # ===== 动物显示区 =====
        # 用 Label 同时支持 image / text（emoji 回退）
        self.lbl_animal = tk.Label(self.root, text="🐱", bg="#FFF7E6",
                                   font=("Segoe UI Emoji", 72))
        self.lbl_animal.place(x=PET_BASE_X, y=PET_BASE_Y, anchor="center")
        self.lbl_animal.bind("<Button-1>", self._on_click_pet)

        # 情绪文字
        self.lbl_text = tk.Label(self.root, text="状态不错",
                                 bg="#FFF7E6", fg="#444",
                                 font=("Microsoft YaHei UI", 10))
        self.lbl_text.place(x=110, y=290, anchor="center")

        # v4.3：HP 条已移除（用表情 + 气泡反馈代替，不再用数字给压迫感）

        # 阶段 / 体型 信息
        self.lbl_info = tk.Label(self.root, text="幼年期 · 正常",
                                 bg="#FFF7E6", fg="#888",
                                 font=("Microsoft YaHei UI", 9))
        self.lbl_info.place(x=110, y=320, anchor="center")

        # 提示
        self.lbl_hint = tk.Label(self.root,
                                 text="左键摸头  ·  右键拖动",
                                 bg="#FFF7E6", fg="#BBB",
                                 font=("Microsoft YaHei UI", 8))
        self.lbl_hint.place(x=110, y=345, anchor="center")

        # 拖动支持（右键）
        for w_ in (self.root, self.lbl_animal, self.lbl_text,
                   self.lbl_info, self.lbl_hint):
            w_.bind("<Button-3>", self._start_drag)
            w_.bind("<B3-Motion>", self._do_drag)

        self._running = True
        # 初始化动画时刻
        now = time.time()
        self._anim_next_blink_ts = now + random.uniform(ANIM_BLINK_MIN_S, ANIM_BLINK_MAX_S)
        self._anim_next_tilt_ts = now + random.uniform(ANIM_TILT_MIN_S, ANIM_TILT_MAX_S)
        self.update_from_state()
        self._anim_tick()  # 启动呼吸/眨眼/歪头/看鼠标循环
        self.root.mainloop()

    # ---- 设置动物图像（image 优先，emoji 回退）----
    def _set_animal_image(self, animal: str, emotion: str, _is_blink: bool = False):
        if self.lbl_animal is None:
            return
        # 记录当前长期表情，用于眨眼后还原
        if not _is_blink:
            self._cur_animal = animal
            self._cur_emotion = emotion
        img = self._art.get(animal, emotion)
        if img is not None:
            self.lbl_animal.config(image=img, text="")
            # 防 GC
            self.lbl_animal.image = img
        else:
            emoji_table = EMOJI_MAP.get(animal, EMOJI_MAP["cat"])
            # emotion 可能是 pet_state 的（worried/crying/sick/faint），也可能是 art 的（sad/angry）
            emo_for_emoji = emotion
            if emotion in ("crying", "sick", "faint"):
                emo_for_emoji = "sad"
            emo_str = emoji_table.get(emo_for_emoji, emoji_table.get("calm", "🐾"))
            self.lbl_animal.config(image="", text=emo_str)
            self.lbl_animal.image = None

    # ---- 状态刷新（每秒）----
    def update_from_state(self):
        if not self._running or self.root is None:
            return
        try:
            snap = self.pet.snapshot()
            now_ts = time.time()

            # 表情决策：alert 期间用 alert 表情（sad/angry），否则用 pet_state 的
            if self._alert_emotion and now_ts < self._alert_until_ts:
                emotion = self._alert_emotion
            else:
                emotion = snap["emotion"]
                # alert 过期了，气泡已自动隐藏，正常显示
                self._alert_emotion = None

            self._set_animal_image(snap["animal"], emotion)

            # 文字
            if self._alert_emotion and now_ts < self._alert_until_ts:
                # alert 期间气泡负责文案，下面情绪文字只显示宠物名
                self.lbl_text.config(text=f"{snap['name']}：(╯︵╰,)", fg="#C84141")
            else:
                self.lbl_text.config(
                    text=f"{snap['name']}：{EMOTION_TEXT.get(emotion, '...')}",
                    fg="#444"
                )

            # v4.3：HP 已不展示，跳过 HP 条相关更新
            # 信息行只显示阶段 + 体型
            self.lbl_info.config(
                text=f"{snap['stage']} · {snap['body']}"
            )
        except Exception as e:
            print(f"[PetWindow] update 失败：{e}")
        # v4.1 升阶事件 poll
        try:
            self._check_evolution()
        except Exception as e:
            print(f"[PetWindow] check_evolution 失败：{e}")
        # 自动 1 秒后再刷新
        if self.root and self._running:
            self.root.after(1000, self.update_from_state)

    # ---- 主程序调用：气泡提醒 ----
    def show_alert(self, cat_key: str, title: str, msg: str, duration_sec: float = 7.0):
        """
        主程序检测到某类不良姿态时调（来自原 main.py 的 CAT_ALERT_MSG）。
        在动物头上方冒气泡，显示 title + msg；同时让动物表情变成"难过"。
        线程安全：被监控线程调用，需要切回 Tk 主线程。
        """
        if self.root is None or not self._running:
            return
        try:
            self.root.after(0, self._show_alert_main_thread,
                            cat_key, title, msg, duration_sec)
        except Exception as e:
            print(f"[PetWindow] show_alert 调度失败：{e}")

    def _show_alert_main_thread(self, cat_key: str, title: str,
                                msg: str, duration_sec: float):
        if not self.bubble_frame:
            return
        # 取消上一次的隐藏定时
        if self._bubble_after_id:
            try:
                self.root.after_cancel(self._bubble_after_id)
            except Exception:
                pass
            self._bubble_after_id = None

        # 显示气泡：高度自适应，宽度固定（v4.2：tkraise 让气泡始终在动物之上）
        self.bubble_frame.place(x=10, y=8, width=200)
        try:
            self.bubble_frame.tkraise()
        except Exception:
            pass

        # 启动逐字显示效果（替代直接 config text）
        self._start_bubble_typing(title, msg)

        # 切换表情为 sad（红色警告状态）
        self._alert_emotion = "sad"
        self._alert_until_ts = time.time() + duration_sec

        # 强制立即刷新一次（不等下一个 update_from_state tick）
        try:
            snap = self.pet.snapshot()
            self._set_animal_image(snap["animal"], "sad")
            self.lbl_text.config(text=f"{snap['name']}：(╯︵╰,)", fg="#C84141")
        except Exception:
            pass

        # 弹出"摇头"动画（左右轻晃 4 次）
        self._shake_animal()

        # duration_sec 秒后自动隐藏
        self._bubble_after_id = self.root.after(
            int(duration_sec * 1000), self._hide_bubble
        )

    def _hide_bubble(self):
        if self.bubble_frame:
            self.bubble_frame.place_forget()
        self._alert_emotion = None
        self._bubble_after_id = None

    def _shake_animal(self):
        """小动画：动物图标左右轻晃 4 次（提示效果）"""
        if not self.lbl_animal:
            return
        offsets = [-6, 6, -4, 4, -2, 2, 0]
        for i, off in enumerate(offsets):
            def set_off(o=off):
                self._shake_dx = o
                self._refresh_pet_position()
            self.root.after(i * 60, set_off)

    # ============ v4.0 动画循环 ============
    def _anim_tick(self):
        """
        每 ANIM_BREATH_MS 跑一次：
          - 呼吸（y 上下浮动）
          - 眨眼调度（到点切 worried 一瞬）
          - 歪头调度（到点跑 4 帧 ±2px）
          - 看鼠标（根据鼠标 x 相对窗口位置算 dx 偏移）
          - 应用合成偏移到 lbl_animal
        """
        if not self._running or self.root is None or self.lbl_animal is None:
            return
        try:
            now = time.time()
            self._anim_frame = (self._anim_frame + 1) % 100000

            # 1) 看鼠标：每 4 帧（约 320ms）算一次，避免抖动
            if self._anim_frame % 4 == 0:
                try:
                    px = self.root.winfo_pointerx()
                    wx = self.root.winfo_rootx()
                    pet_screen_x = wx + PET_BASE_X
                    delta = px - pet_screen_x
                    # 死区 ±40px，外面线性映射到 ±ANIM_LOOK_FOLLOW_PX
                    if abs(delta) < 40:
                        target = 0
                    else:
                        # 用 tanh-ish 映射，最大 ±N
                        sign = 1 if delta > 0 else -1
                        target = sign * min(ANIM_LOOK_FOLLOW_PX,
                                            int(abs(delta) / 60))
                    # 平滑过渡（每次最多变 1px）
                    if target > self._anim_look_dx:
                        self._anim_look_dx += 1
                    elif target < self._anim_look_dx:
                        self._anim_look_dx -= 1
                except Exception:
                    pass

            # 2) 眨眼调度（不在 alert 期间）
            if (self._alert_emotion is None
                    and now >= self._anim_next_blink_ts
                    and now > self._anim_blink_until):
                self._anim_blink_until = now + ANIM_BLINK_DUR_MS / 1000.0
                self._anim_next_blink_ts = (now + ANIM_BLINK_DUR_MS / 1000.0
                                            + random.uniform(ANIM_BLINK_MIN_S,
                                                             ANIM_BLINK_MAX_S))
                # 切到 worried 当眨眼帧
                if self._cur_animal:
                    self._set_animal_image(self._cur_animal, "worried", _is_blink=True)
                # 到时回到原表情
                def _restore_blink():
                    if (self._cur_animal and self._cur_emotion
                            and self._alert_emotion is None):
                        self._set_animal_image(
                            self._cur_animal, self._cur_emotion, _is_blink=True
                        )
                self.root.after(ANIM_BLINK_DUR_MS, _restore_blink)

            # 3) 歪头调度（不在 alert 期间）
            if (self._alert_emotion is None
                    and not self._anim_tilt_offsets
                    and now >= self._anim_next_tilt_ts):
                # 随机左/右倾 2px × 4 帧
                direction = random.choice([-1, 1])
                self._anim_tilt_offsets = [
                    direction * 2, direction * 2, direction * 1, 0
                ]
                self._anim_tilt_idx = 0
                self._anim_next_tilt_ts = now + random.uniform(
                    ANIM_TILT_MIN_S, ANIM_TILT_MAX_S)

            # 4) 计算合成位置
            self._refresh_pet_position()

        except Exception as e:
            print(f"[PetWindow] anim_tick 失败：{e}")

        if self._running and self.root:
            self.root.after(ANIM_BREATH_MS, self._anim_tick)

    def _refresh_pet_position(self):
        """根据呼吸/歪头/看鼠标/警告摇头合成 lbl_animal 的最终位置"""
        if not self.lbl_animal:
            return
        # 呼吸：sin 曲线，幅度 ANIM_BREATH_AMPL
        phase = (self._anim_frame % ANIM_BREATH_PERIOD) / ANIM_BREATH_PERIOD
        breath_dy = int(math.sin(phase * 2 * math.pi) * ANIM_BREATH_AMPL)

        # 歪头帧
        tilt_dx = 0
        if self._anim_tilt_offsets:
            tilt_dx = self._anim_tilt_offsets[self._anim_tilt_idx]
            # 每次 _anim_tick 进 1 帧（80ms），4 帧 = 320ms 一组
            # 但这里 idx 推进只在每 anim_tick 调用时
            # 我们用一个独立的 frame counter
            if self._anim_frame % 4 == 0:  # 每 320ms 推进一帧
                self._anim_tilt_idx += 1
                if self._anim_tilt_idx >= len(self._anim_tilt_offsets):
                    self._anim_tilt_offsets = []
                    self._anim_tilt_idx = 0

        dx = tilt_dx + self._anim_look_dx + self._shake_dx
        dy = breath_dy
        try:
            self.lbl_animal.place(
                x=PET_BASE_X + dx, y=PET_BASE_Y + dy, anchor="center"
            )
        except Exception:
            pass

    # ============ 气泡 typewriter ============
    def _start_bubble_typing(self, title: str, msg: str):
        """启动气泡逐字显示效果"""
        # 取消上一次
        if self._bubble_typing_after:
            try:
                self.root.after_cancel(self._bubble_typing_after)
            except Exception:
                pass
            self._bubble_typing_after = None
        self._bubble_full_title = title or ""
        self._bubble_full_msg = msg or ""
        self._bubble_type_idx = 0
        self.bubble_title.config(text="")
        self.bubble_msg.config(text="")
        self._bubble_type_step()

    def _bubble_type_step(self):
        if not self.bubble_frame or not self.bubble_title:
            return
        title_len = len(self._bubble_full_title)
        msg_len = len(self._bubble_full_msg)
        total = title_len + msg_len
        if self._bubble_type_idx > total:
            return
        # 先把 title 打完，再打 msg
        if self._bubble_type_idx <= title_len:
            self.bubble_title.config(
                text=self._bubble_full_title[: self._bubble_type_idx]
            )
        else:
            # title 已经完整
            self.bubble_title.config(text=self._bubble_full_title)
            msg_show = self._bubble_full_msg[: self._bubble_type_idx - title_len]
            self.bubble_msg.config(text=msg_show)
        self._bubble_type_idx += 1
        if self._bubble_type_idx <= total:
            self._bubble_typing_after = self.root.after(
                ANIM_BUBBLE_TYPE_MS, self._bubble_type_step
            )
        else:
            self._bubble_typing_after = None

    # ============ v4.1 升阶进化特效 ============
    def _check_evolution(self):
        """每秒 update 时 poll，看 pet_state 是否有未消费的升阶事件"""
        if self._evolve_active:
            return
        if not hasattr(self.pet, "consume_evolve_event"):
            return
        stage = self.pet.consume_evolve_event()
        if stage:
            self._play_evolve_effect(stage)

    def _play_evolve_effect(self, stage_name: str):
        """金光闪烁 + 星星粒子上飘 + 升阶气泡"""
        if not self.root or not self._running:
            return
        self._evolve_active = True
        self._evolve_frame = 0

        # 1) 一个覆盖在动物上方的透明 Canvas 当粒子层
        # 用 lbl_animal 的窗口为参考，画在主 root 上层
        try:
            self._evolve_canvas = tk.Canvas(
                self.root, width=220, height=240,
                bg="#FFF7E6", highlightthickness=0
            )
            # 放在动物区域上面，盖住动物中心
            self._evolve_canvas.place(x=0, y=10)
        except Exception:
            self._evolve_active = False
            return

        # 2) 初始化粒子：从动物中心向上散开
        cx, cy = PET_BASE_X, PET_BASE_Y
        self._evolve_particles = []
        colors = ["#FFD700", "#FFEC8B", "#FFA500", "#FF8C00", "#FFFFFF"]
        for _ in range(EVOLVE_PARTICLE_NUM):
            angle = random.uniform(-math.pi * 0.85, -math.pi * 0.15)  # 朝上 + 左右散
            speed = random.uniform(2.0, 4.5)
            vx = math.cos(angle) * speed
            vy = math.sin(angle) * speed  # 向上为负
            self._evolve_particles.append({
                "x": cx + random.uniform(-8, 8),
                "y": cy + random.uniform(-8, 0),
                "vx": vx,
                "vy": vy,
                "color": random.choice(colors),
                "size": random.randint(4, 8),
            })

        # 3) 立即显示升阶气泡（复用 alert 气泡通道，但不切红色 sad）
        bubble_text = EVOLVE_BUBBLE_TPL.get(stage_name, f"我升级了：{stage_name}")
        try:
            if self.bubble_frame and self.bubble_title and self.bubble_msg:
                self.bubble_frame.config(
                    bg="#FFF8DC", highlightbackground="#FFD700"
                )
                self.bubble_title.config(bg="#FFF8DC", fg="#B8860B")
                self.bubble_msg.config(bg="#FFF8DC", fg="#8B6914")
                self.bubble_frame.place(x=10, y=8, width=200)
                # 复用 typewriter
                self._start_bubble_typing(bubble_text, "看到了吗，我变强啦~")
                # 5 秒后还原气泡配色 + 隐藏
                if self._bubble_after_id:
                    try: self.root.after_cancel(self._bubble_after_id)
                    except Exception: pass
                self._bubble_after_id = self.root.after(5000, self._hide_evolve_bubble)
        except Exception:
            pass

        # 4) 强制让动物显示开心表情
        try:
            snap = self.pet.snapshot()
            self._set_animal_image(snap["animal"], "happy")
        except Exception:
            pass

        # 5) 启动粒子 + 闪光动画循环
        self._evolve_after_id = self.root.after(EVOLVE_FRAME_MS, self._evolve_step)

    def _evolve_step(self):
        if not self._running or self._evolve_canvas is None:
            self._evolve_active = False
            return
        try:
            self._evolve_frame += 1
            total_frames = EVOLVE_TOTAL_MS // EVOLVE_FRAME_MS

            # 清屏
            self._evolve_canvas.delete("all")

            # 闪光环：每 EVOLVE_FLASH_PERIOD 帧切换
            if (self._evolve_frame // EVOLVE_FLASH_PERIOD) % 2 == 0:
                # 画一圈金色光晕
                cx, cy = PET_BASE_X, PET_BASE_Y - 10
                # 透明度通过 stipple 模拟
                for r in (50, 40, 30):
                    self._evolve_canvas.create_oval(
                        cx - r, cy - r, cx + r, cy + r,
                        outline="#FFD700", width=2,
                    )

            # 更新粒子
            alive = []
            for p in self._evolve_particles:
                p["x"] += p["vx"]
                p["y"] += p["vy"]
                p["vy"] += 0.12  # 轻微重力，让粒子有弧线
                # 渐隐：用透明色字符星
                progress = self._evolve_frame / total_frames
                if progress < 1.0:
                    sz = max(2, int(p["size"] * (1.0 - progress * 0.6)))
                    self._evolve_canvas.create_oval(
                        p["x"] - sz, p["y"] - sz,
                        p["x"] + sz, p["y"] + sz,
                        fill=p["color"], outline=""
                    )
                    # 加一颗"星芒"
                    self._evolve_canvas.create_text(
                        p["x"], p["y"], text="★",
                        fill=p["color"],
                        font=("Segoe UI Symbol", sz + 2)
                    )
                    alive.append(p)
            self._evolve_particles = alive

            if self._evolve_frame < total_frames and self._running:
                self._evolve_after_id = self.root.after(
                    EVOLVE_FRAME_MS, self._evolve_step
                )
            else:
                self._end_evolve()
        except Exception as e:
            print(f"[PetWindow] evolve_step 失败：{e}")
            self._end_evolve()

    def _end_evolve(self):
        self._evolve_active = False
        self._evolve_after_id = None
        if self._evolve_canvas is not None:
            try:
                self._evolve_canvas.destroy()
            except Exception:
                pass
            self._evolve_canvas = None

    def _hide_evolve_bubble(self):
        """升阶气泡淡出，恢复为默认红色 alert 配色（下一次 alert 会用）"""
        if self.bubble_frame:
            try:
                self.bubble_frame.place_forget()
                self.bubble_frame.config(
                    bg="#FFEDED", highlightbackground="#F56C6C"
                )
                self.bubble_title.config(bg="#FFEDED", fg="#C84141")
                self.bubble_msg.config(bg="#FFEDED", fg="#666")
            except Exception:
                pass
        self._bubble_after_id = None

    # ---- 交互 ----
    def _on_click_pet(self, event=None):
        """戳一戳，宠物会撒娇"""
        if self.lbl_animal is None:
            return
        # 如果当前没在 alert 状态，让它开心一下
        if self._alert_emotion is None:
            try:
                snap = self.pet.snapshot()
                # 临时秀一下 happy 表情 1s
                self._set_animal_image(snap["animal"], "happy")
                old_text = self.lbl_text.cget("text")
                self.lbl_text.config(text=f"{snap['name']}：🥰 主人摸摸~")
                self.root.after(1200, lambda: self.lbl_text.config(text=old_text))
            except Exception:
                pass

    def _start_drag(self, event):
        self._drag_x = event.x_root - self.root.winfo_x()
        self._drag_y = event.y_root - self.root.winfo_y()

    def _do_drag(self, event):
        x = event.x_root - self._drag_x
        y = event.y_root - self._drag_y
        self.root.geometry(f"+{x}+{y}")

    def _hide(self):
        if self.root:
            self.root.withdraw()

    def show(self):
        if self.root:
            self.root.deiconify()

    def stop(self):
        self._running = False
        if self.root:
            try:
                self.root.destroy()
            except Exception:
                pass


# ---- 自测 ----
if __name__ == "__main__":
    import sys
    import os
    import time
    sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
    from pet.pet_state import PetState
    pet = PetState.load()
    print("启动桌宠测试窗口…右键拖动，左键摸头，× 关闭")
    win = PetWindow(pet)
    # 在另一个线程中模拟主程序触发气泡 + 升阶事件
    def fake_alerts():
        time.sleep(3)
        win.show_alert("hunch", "🐢 别缩脖驼背",
                       "肩膀缩起、脖子往前塞了\n→ 挺胸、肩胛骨往后下沉")
        time.sleep(6)
        # 手动注入一次升阶事件给 UI 消费
        pet._evolve_pending = "成长期"
        time.sleep(8)
        pet._evolve_pending = "完全体"
    threading.Thread(target=fake_alerts, daemon=True).start()
    win._run()
