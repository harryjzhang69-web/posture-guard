# -*- coding: utf-8 -*-
"""
养成系 · 状态管理
================
负责：
- HP / EXP / 阶段 / 当前情绪 的状态机
- 持久化到 %APPDATA%/PostureGuard/pet.json
- 接收主程序每秒姿态判定回调，自动调整状态

外部接口：
    pet = PetState.load()            # 启动时加载（首次会引导选动物）
    pet.tick(is_good=True)           # 主程序每秒调一次
    pet.get_emotion()                # -> "happy" / "calm" / "worried" / "crying" / "sick" / "faint"
    pet.snapshot()                   # -> dict 给 UI 展示
    pet.save()                       # 持久化
"""
from __future__ import annotations

import os
import json
import time
from pathlib import Path
from dataclasses import dataclass, asdict, field
from datetime import datetime, date
from typing import Literal, Optional

# ---- 常量配置（后续可外移到 config）-----------------------------
APPDATA = Path(os.environ.get("APPDATA", str(Path.home()))) / "PostureGuard"
APPDATA.mkdir(parents=True, exist_ok=True)
PET_FILE = APPDATA / "pet.json"

INIT_HP = 100.0
MAX_HP  = 100.0

# HP 变化（每秒）
HP_DRAIN_PER_SEC = 0.5   # 不良姿态每秒掉
HP_HEAL_PER_SEC  = 0.2   # 良好姿态每秒回

# 表情切换阈值（秒）
EMO_WORRIED_AT = 0       # 一进入不良就 worried
EMO_CRYING_AT  = 5       # 不良 ≥ 5s
EMO_SICK_AT    = 30      # 不良 ≥ 30s

# 经验
EXP_PER_GOOD_MIN = 1.0   # 良好姿态每分钟 1 EXP

# 进化阶段（EXP 阈值）
STAGES = [
    ("幼年期", 0),
    ("成长期", 200),
    ("完全体", 1000),
]

# 八只动物（v3.1）
ANIMALS = {
    "cat":     {"name_default": "橘子",   "label": "🐱 橘猫",       "emoji": "🐱", "desc": "慵懒优雅，爱撒娇"},
    "corgi":   {"name_default": "肉松",   "label": "🐶 柯基",       "emoji": "🐶", "desc": "元气满满，小短腿"},
    "panda":   {"name_default": "滚滚",   "label": "🐼 熊猫",       "emoji": "🐼", "desc": "呆萌国宝，爱睡觉"},
    "fox":     {"name_default": "栗子",   "label": "🦊 小狐狸",     "emoji": "🦊", "desc": "机灵狡黠，毛绒绒"},
    "rabbit":  {"name_default": "团团",   "label": "🐰 兔子",       "emoji": "🐰", "desc": "软糯可爱，蹦蹦跳"},
    "hamster": {"name_default": "瓜瓜",   "label": "🐹 仓鼠",       "emoji": "🐹", "desc": "圆滚滚的小球球"},
    "koala":   {"name_default": "树懒",   "label": "🐨 考拉",       "emoji": "🐨", "desc": "佛系慢生活"},
    "penguin": {"name_default": "企鹅",   "label": "🐧 企鹅",       "emoji": "🐧", "desc": "西装小绅士"},
}

Emotion = Literal["happy", "calm", "worried", "crying", "sick", "faint"]


# ---- 单日记录 -------------------------------------------------
@dataclass
class DailyRecord:
    date: str           # YYYY-MM-DD
    good_sec: float = 0.0
    bad_sec: float = 0.0


# ---- 主状态 ---------------------------------------------------
@dataclass
class PetState:
    animal: str = "cat"           # cat / corgi / panda / fox / rabbit / hamster / koala / penguin
    name: str = "橘子"
    hp: float = INIT_HP
    exp: float = 0.0
    bind_date: str = field(default_factory=lambda: date.today().isoformat())
    selected: bool = False        # 是否完成首启选宠（False 时主程序会弹选宠界面）

    # 运行时状态（不持久化，每次启动重置）
    _bad_streak_sec: float = 0.0  # 当前连续不良秒数
    _good_streak_sec: float = 0.0 # 当前连续良好秒数
    _last_tick_ts: float = 0.0    # 上次 tick 的时间戳
    _today: Optional[DailyRecord] = None
    # v4.1 进化事件：tick 检测到阶段跃迁时置位，UI 消费后清零
    _evolve_pending: Optional[str] = None   # 跃迁后的新阶段名（如"成长期"）
    _last_stage: Optional[str] = None       # 上一次 tick 时的阶段，用来检测变化

    # 历史记录
    history: list = field(default_factory=list)

    # ------- 工厂方法 -------
    @classmethod
    def load(cls) -> "PetState":
        if PET_FILE.exists():
            try:
                data = json.loads(PET_FILE.read_text(encoding="utf-8"))
                # 抽出运行时字段（不从存档读）
                for k in ("_bad_streak_sec", "_good_streak_sec", "_last_tick_ts",
                          "_today", "_evolve_pending", "_last_stage"):
                    data.pop(k, None)
                pet = cls(**data)
                pet._ensure_today()
                return pet
            except Exception as e:
                print(f"[PetState] load 失败：{e}，重新初始化")
        # 首次启动
        return cls()

    def save(self) -> None:
        # 把今天的记录合进 history
        self._ensure_today()
        data = asdict(self)
        # 不存运行时字段
        for k in ("_bad_streak_sec", "_good_streak_sec", "_last_tick_ts",
                  "_today", "_evolve_pending", "_last_stage"):
            data.pop(k, None)
        # 把 _today 合入 history（同一天去重）
        if self._today:
            data["history"] = [h for h in data.get("history", []) if h.get("date") != self._today.date]
            data["history"].append(asdict(self._today))
        try:
            PET_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as e:
            print(f"[PetState] save 失败：{e}")

    # ------- 动物切换 -------
    def set_animal(self, animal: str, custom_name: Optional[str] = None, reset: bool = True):
        """换动物（默认重置 HP/EXP，因为是新宠物）"""
        if animal not in ANIMALS:
            raise ValueError(f"未知动物：{animal}")
        self.animal = animal
        self.name = custom_name or ANIMALS[animal]["name_default"]
        self.selected = True
        if reset:
            self.hp = INIT_HP
            self.exp = 0.0
            self.bind_date = date.today().isoformat()
            self.history = []
        self.save()

    # ------- 核心 tick -------
    def tick(self, is_good: bool) -> None:
        """
        主程序每秒调一次。
        is_good: 这一秒姿态是否合格。
        """
        now = time.time()
        dt = 1.0 if self._last_tick_ts == 0 else min(now - self._last_tick_ts, 3.0)
        self._last_tick_ts = now

        self._ensure_today()

        # 记录 tick 前阶段（首次 tick 用当前阶段初始化，不触发"升阶"）
        prev_stage = self._last_stage if self._last_stage is not None else self.get_stage()

        if is_good:
            self._good_streak_sec += dt
            self._bad_streak_sec = 0.0
            self.hp = min(MAX_HP, self.hp + HP_HEAL_PER_SEC * dt)
            self._today.good_sec += dt
            # 经验：每分钟+1
            self.exp += (EXP_PER_GOOD_MIN / 60.0) * dt
        else:
            self._bad_streak_sec += dt
            self._good_streak_sec = 0.0
            self.hp = max(0.0, self.hp - HP_DRAIN_PER_SEC * dt)
            self._today.bad_sec += dt

        # 检测阶段跃迁（只在 EXP 增加情况下，且按 STAGES 顺序前进）
        cur_stage = self.get_stage()
        if cur_stage != prev_stage:
            # 只认"前进"，不认"回退"（理论上不会回退，但稳一点）
            order = [s[0] for s in STAGES]
            try:
                if order.index(cur_stage) > order.index(prev_stage):
                    self._evolve_pending = cur_stage
            except ValueError:
                pass
        self._last_stage = cur_stage

    # ------- v4.1 升阶事件消费（UI 调） -------
    def consume_evolve_event(self) -> Optional[str]:
        """UI 检测到升阶时调一次。返回新阶段名，没有则返回 None。"""
        ev = self._evolve_pending
        self._evolve_pending = None
        return ev

    # ------- 查询 -------
    def get_emotion(self) -> Emotion:
        if self.hp <= 0:
            return "faint"
        if self._bad_streak_sec >= EMO_SICK_AT:
            return "sick"
        if self._bad_streak_sec >= EMO_CRYING_AT:
            return "crying"
        if self._bad_streak_sec > EMO_WORRIED_AT:
            return "worried"
        if self._good_streak_sec >= 60:
            return "happy"
        return "calm"

    def get_stage(self) -> str:
        stage = STAGES[0][0]
        for name, threshold in STAGES:
            if self.exp >= threshold:
                stage = name
        return stage

    def get_body_status(self) -> str:
        """根据最近 7 天的良好率判断体型"""
        recent = self.history[-7:] if self.history else []
        if not recent:
            return "正常"
        total_good = sum(h.get("good_sec", 0) for h in recent)
        total_all  = sum(h.get("good_sec", 0) + h.get("bad_sec", 0) for h in recent)
        if total_all < 60:  # 数据太少
            return "正常"
        rate = total_good / total_all
        if rate >= 0.85: return "富态"
        if rate >= 0.70: return "微胖"
        if rate < 0.20:  return "极瘦"
        return "正常"

    def snapshot(self) -> dict:
        """给 UI 用的快照"""
        return {
            "animal": self.animal,
            "animal_label": ANIMALS[self.animal]["label"],
            "name": self.name,
            "hp": round(self.hp, 1),
            "max_hp": MAX_HP,
            "exp": round(self.exp, 1),
            "stage": self.get_stage(),
            "emotion": self.get_emotion(),
            "body": self.get_body_status(),
            "bad_streak_sec": round(self._bad_streak_sec, 1),
            "good_streak_sec": round(self._good_streak_sec, 1),
        }

    # ------- 内部 -------
    def _ensure_today(self):
        today_str = date.today().isoformat()
        if self._today is None or self._today.date != today_str:
            # 把上一天合入 history
            if self._today is not None:
                self.history = [h for h in self.history if h.get("date") != self._today.date]
                self.history.append(asdict(self._today))
            self._today = DailyRecord(date=today_str)


# ---- 简单自测 -------------------------------------------------
if __name__ == "__main__":
    import sys
    # Windows 控制台默认 GBK，emoji 会炸。强转 utf8。
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    def _strip_emoji(d):
        """打印时去掉 emoji 字符，避免 GBK 报错"""
        out = {}
        for k, v in d.items():
            if isinstance(v, str):
                out[k] = "".join(c for c in v if ord(c) < 0x10000 and c.isprintable() or c in " /-_")
            else:
                out[k] = v
        return out

    pet = PetState.load()
    print("[init]", _strip_emoji(pet.snapshot()))
    # 模拟 10 秒不良姿态
    for _ in range(10):
        pet.tick(is_good=False)
        time.sleep(0.01)
        pet._last_tick_ts -= 0.99  # 加速测试
    print("[10s bad ]", _strip_emoji(pet.snapshot()))
    # 模拟 60 秒良好姿态
    for _ in range(60):
        pet.tick(is_good=True)
        pet._last_tick_ts -= 0.99
    print("[60s good]", _strip_emoji(pet.snapshot()))
    pet.save()
    print(f"[saved] {PET_FILE}")
