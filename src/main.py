# -*- coding: utf-8 -*-
"""
Posture Guard v3.0 - 坐姿监督员（个人 baseline 自适应版）
==========================================================
- 判定从"绝对阈值"改为"个人 baseline + 相对偏移"
- 5 秒 baseline 校准（首次启动 / 托盘"重新校准坐姿"）
- 前倾双指标交叉（肩宽放大 + 鼻Y下移）防误报
- 报警按类别独立 cooldown（默认 45 秒）
- 冷启动 5 秒宽容
- 阈值面板三档场景预设 + ❓ 悬停科普 + 自适应布局 + 统一字体
- 预览画面自动上半身 letterbox + 肩不可见提示
"""
import os, sys, json, time, threading
from pathlib import Path
from datetime import datetime, date

import cv2
import numpy as np
import mediapipe as mp

APPDATA = Path(os.environ.get("APPDATA", str(Path.home()))) / "PostureGuard"
APPDATA.mkdir(parents=True, exist_ok=True)
CONFIG_FILE = APPDATA / "config.json"
STATS_FILE  = APPDATA / "stats.json"
LOG_FILE    = APPDATA / "log.txt"

UI_FONT = "Microsoft YaHei UI"
VERSION = "4.3.0"
AUTHOR_CONTACT = "Harry  ·  15941590710"   # 可在这里改成你公开的微信号 / 邮箱 / 反馈链接
FEEDBACK_URL   = ""        # 可填腾讯文档反馈表链接，留空则不显示

CATEGORIES = [
    ("head_tilt",    "歪头",       "双耳一高一低"),
    ("head_left",    "左偏头",     "鼻子偏到肩中线左边"),
    ("head_right",   "右偏头",     "鼻子偏到肩中线右边"),
    ("head_down",    "低头",       "鼻子离肩太近（看键盘/手机）"),
    ("head_up",      "抬头",       "下巴抬过高"),
    ("lean_forward", "前倾凑屏",   "整个人往屏幕凑（肩变大+头下凑）"),
    ("lean_back",    "后靠",       "离屏幕太远"),
    ("shoulder",     "左右肩不齐", "一边高一边低（坐歪了/翘腿）"),
    ("shoulder_up",  "耸肩",       "双肩同时上抬，肩颈紧绷"),
    ("hunch",        "缩脖驼背",   "肩缩起、脖往里塞"),
    ("twist",        "侧身扭转",   "上半身明显侧扭"),
]
CAT_KEYS  = [c[0] for c in CATEGORIES]
CAT_LABEL = {c[0]: c[1] for c in CATEGORIES}
CAT_DESC  = {c[0]: c[2] for c in CATEGORIES}

# 每类专属提醒文案（标题 + 建议动作），让用户知道具体怎么调整
# v4.3：每类扩充到 7-9 句，分"具体动作 / 健康科普 / 调侃" 三种语气混着轮播
CAT_ALERT_MSG_POOL = {
    "head_tilt": [
        ("🙆 头歪了，正回来", "你的头向一侧歪了，把双耳调到同一条水平线"),
        ("🤔 别歪着头", "歪头看屏幕颈椎一边肌肉一直在拉，正一下"),
        ("😿 脖子要废啦", "侧头超过 10° 颈椎就会错位，赶紧回正"),
        ("🌀 头是斜的", "想象头顶顶着一本书，立刻就正了"),
        ("🪞 照下镜子", "如果你身边有镜子，照一下能立刻发现头歪"),
        ("🙅 不要靠到一侧", "别把头靠在手上、靠在肩膀上，单边受力"),
        ("⚖ 双耳水平", "下巴中线对屏幕中线，双耳在同一水平线上就对了"),
    ],
    "head_left": [
        ("👈 头偏左了", "鼻子偏到了肩中线左边，把视线拉回屏幕中央"),
        ("📺 屏幕在你正前方", "别老把头往左转，对着屏幕直视"),
        ("🙄 左边有啥在看？", "左边的资料/手机/第二屏幕，建议挪到正前方"),
        ("➡️ 回正", "鼻子对准屏幕中线，左肩往后舒展一下"),
        ("🦴 单边颈肌紧", "长时间向左转头会让右侧颈肌持续拉伤"),
        ("🎧 别被左边声音吸引", "如果是被左边动静吸引，干脆把屏幕也转过去"),
        ("🧭 鼻尖对屏中", "记住一个定位：鼻尖对准屏幕中央就稳了"),
    ],
    "head_right": [
        ("👉 头偏右了", "鼻子偏到了肩中线右边，把视线拉回屏幕中央"),
        ("📺 屏幕在你正前方", "别老把头往右转，对着屏幕直视"),
        ("🙄 右边有啥在看？", "右边的资料/手机/第二屏幕，建议挪到正前方"),
        ("⬅️ 回正", "鼻子对准屏幕中线，右肩往后舒展一下"),
        ("🦴 单边颈肌紧", "长时间向右转头会让左侧颈肌持续拉伤"),
        ("📱 别老看手机", "右手边放着手机？把它扣过来或者收起来"),
        ("🧭 鼻尖对屏中", "记住一个定位：鼻尖对准屏幕中央就稳了"),
    ],
    "head_down": [
        ("📵 别低头！", "看屏幕中部，不要盯键盘/手机\n（要看纸质材料请用支架抬高）"),
        ("🦒 抬头看屏幕", "下巴别贴胸口，把屏幕往上抬一点"),
        ("💀 低头 = 颈椎暴击", "低头 15° 颈椎承受 12kg，30° 就是 18kg，抬起来"),
        ("📱 是在看手机吗？", "如果在看手机，立刻放手机支架到视线高度"),
        ("👀 视线水平", "屏幕中心应该跟眼睛平齐或略低 5cm，调高显示器底座"),
        ("⌨️ 别盯着键盘打字", "盲打练起来，眼睛看屏幕，手负责打"),
        ("📐 笔记本垫高", "用笔记本支架/几本书把屏幕抬到视线高度"),
        ("🐢 乌龟颈警告", "再低就成乌龟脖了，长期颈后会鼓起一个富贵包"),
    ],
    "head_up": [
        ("🙃 头仰太高了", "下巴抬得过高，把视线放到屏幕中部偏下"),
        ("🦘 仰头颈椎反弓", "仰头超过 15° 颈椎会反弓，调低显示器或坐高一点"),
        ("📐 显示器太高了", "理想：屏幕顶端不超过眼睛水平、中心略低眼 5cm"),
        ("😵 脖子后仰发酸", "现在是不是脖子后侧很紧？该降一下显示器了"),
        ("⬇️ 屏幕往下放", "如果是用支架的，把屏幕往下调 3-5cm"),
        ("🪑 椅子太低了？", "也可能是椅子太矮，把椅子调高一档"),
        ("🌟 视线略向下", "正确视线：眼睛微微向下看屏幕中央，最舒服"),
    ],
    "lean_forward": [
        ("🚧 别凑屏！", "整个人往前探了，靠回椅背\n→ 看不清就调大字号，不是把头凑过去"),
        ("🐢 离远点", "鼻尖快贴屏幕了，往后挪 20cm"),
        ("👁 字号 +1", "近视/老花就改系统字号（Ctrl + +），别用脖子代偿"),
        ("🪑 后背找椅背", "肩胛骨贴椅背一秒，立刻就不前倾了"),
        ("⚠ 颈椎警报", "前倾 = 头部杠杆变长 5 倍，整条颈椎都在硬扛"),
        ("🔍 是字看不清吗？", "Ctrl + 滚轮放大屏幕，比凑过去舒服多了"),
        ("🦴 腰也跟着前倾", "前倾不只伤颈椎，腰椎也会一起前曲，赶紧靠回去"),
        ("📏 一臂距离", "屏幕和眼睛保持一臂的距离最舒服"),
    ],
    "lean_back": [
        ("🛋 离屏幕太远了", "稍微坐前一点、上半身贴近椅背，手肘自然垂落"),
        ("💺 别瘫了", "瘫坐久了腰椎曲线消失，坐直一点"),
        ("🥱 是不是要睡着了", "起来活动一下，别瘫在椅子上"),
        ("🪑 腰垫顶住腰", "用靠垫顶住下腰（腰椎处），背就直了"),
        ("👨‍💻 椅子坐满 2/3", "坐满椅面 2/3，背贴椅背，别只坐前缘也别瘫到底"),
        ("🦴 骨盆立起来", "骨盆要立着坐，不要往后躺成「凹」型"),
        ("☕ 累了起来走走", "如果是累瘫了，干脆站起来接杯水换换姿势"),
    ],
    "shoulder": [
        ("⚖ 左右肩不齐", "肩膀一高一低，可能是翘腿/单手撑头/单边鼠标用力"),
        ("🦴 别歪着坐", "肩高差超过 2cm 长期下来是脊柱侧弯前兆"),
        ("🦵 翘二郎腿了？", "翘腿 30 分钟骨盆就倾斜，放下来双脚平放"),
        ("✋ 别托腮了", "单手托腮 = 半个身子都歪了"),
        ("🖱 鼠标手用力？", "右手长时间使用鼠标会自然抬高右肩，注意放松"),
        ("👜 单肩包惯性", "如果常背单肩包，那一侧的肩膀已经习惯抬高了"),
        ("🧘 双肩沉一下", "深呼吸，呼气时让两边肩膀同时往下沉"),
    ],
    "shoulder_up": [
        ("💆 耸肩了，放松", "双肩明显往上抬，颈肩很紧绷\n→ 深呼吸，肩膀向下沉远离耳朵"),
        ("🧘 沉肩呼吸", "吸气，呼气时让肩膀像融化一样往下沉"),
        ("⛓ 肩颈僵了", "耸肩超过 5 分钟肩颈就锁死了，赶紧松开"),
        ("🤲 双手抖一抖", "甩甩手腕，肩膀会自然垂下来"),
        ("⌨️ 键盘太高了？", "如果键盘高于手肘，会被迫抬肩，调低键盘或调高椅子"),
        ("🪑 扶手撑住手肘", "椅子有扶手就用上，让手肘有支撑就不会耸肩"),
        ("😤 是不是焦虑了", "情绪紧张也会下意识耸肩，深呼吸 5 次"),
    ],
    "hunch": [
        ("🐢 别缩脖驼背", "肩膀缩、脖子往前塞了\n→ 挺胸、肩胛骨后下沉、下巴微收"),
        ("🐪 驼背警告", "把肩胛骨往后夹一下，胸口打开"),
        ("🎯 头-肩-胯一线", "侧面看耳朵应该在肩膀正上方"),
        ("📏 想象头顶有根线", "有根线把你的头往天花板提，整个人立刻就直了"),
        ("🪖 收下巴", "下巴微收 + 后脑勺往后推，乌龟脖立马消失"),
        ("💪 胸肌打开", "感觉胸口锁起来了？双手往后背一下打开胸腔"),
        ("🪑 屁股坐到椅背", "屁股往后坐到椅背根，背就自然直了"),
        ("📱 别看着手机塌着", "看手机时也要把手机抬到视线高度，不要低头加缩脖"),
    ],
    "twist": [
        ("🔄 上半身扭了", "整个上半身侧扭，可能是侧着面向屏幕\n→ 让屏幕正对你"),
        ("🌪 别扭着坐", "屏幕在右边、键盘在左边？两个都摆正"),
        ("🚪 椅子转回来", "椅子转了不重要，关键是胸口对着屏幕"),
        ("🧭 胸口对屏", "肚脐眼对准屏幕中线，整个上半身就回正了"),
        ("📐 双屏的话", "用双屏的话，主屏放正前方，副屏当辅助"),
        ("🦴 腰椎扭着不舒服", "扭着坐久了腰椎一侧椎间盘会受压，正过来"),
    ],
}

# 兼容旧引用：保留 CAT_ALERT_MSG，每类取第一句（fallback 用）
CAT_ALERT_MSG = {k: v[0] for k, v in CAT_ALERT_MSG_POOL.items()}


def pick_cat_msg(cat_key: str) -> tuple:
    """v4.2：从每类话术池里随机抽一句（避免每次都看同一句产生免疫）"""
    import random as _r
    pool = CAT_ALERT_MSG_POOL.get(cat_key)
    if not pool:
        return ("坐直！注意坐姿 🙆", f"{CAT_LABEL.get(cat_key, '')}\n请调整一下坐姿吧")
    return _r.choice(pool)

SCENE_PRESETS = {
    "laptop": {
        "name": "💻 笔记本（13-14寸 · 眼离屏 50-60cm）",
        "desc": "笔记本镜头近、广角大，按人体工学放宽，避免日常微动作误报",
        "thresholds": {
            "lean_forward_shoulder": 0.55, "lean_forward_nose_y": 0.15,
            "lean_back_shoulder":    0.35,
            "head_down": 0.24, "head_up": 0.40,
            "head_tilt": 0.12, "head_left": 0.25, "head_right": 0.25,
            "shoulder":  0.06, "shoulder_up": 0.12, "hunch": 0.25, "twist": 0.40,
        },
        "bad_hold_sec": 8, "alert_cooldown_sec": 25,
    },
    "desktop_24": {
        "name": "🖥️ 台式 24寸（眼离屏 60-70cm）",
        "desc": "标准距离，按人体工学正常档",
        "thresholds": {
            "lean_forward_shoulder": 0.50, "lean_forward_nose_y": 0.13,
            "lean_back_shoulder":    0.35,
            "head_down": 0.20, "head_up": 0.36,
            "head_tilt": 0.10, "head_left": 0.22, "head_right": 0.22,
            "shoulder":  0.05, "shoulder_up": 0.10, "hunch": 0.22, "twist": 0.35,
        },
        "bad_hold_sec": 6, "alert_cooldown_sec": 25,
    },
    "desktop_27": {
        "name": "🖥️ 台式 27寸+（眼离屏 70-80cm）",
        "desc": "大屏远距离，姿势变化更明显，可比标准档稍敏感",
        "thresholds": {
            "lean_forward_shoulder": 0.45, "lean_forward_nose_y": 0.11,
            "lean_back_shoulder":    0.30,
            "head_down": 0.18, "head_up": 0.33,
            "head_tilt": 0.08, "head_left": 0.18, "head_right": 0.18,
            "shoulder":  0.04, "shoulder_up": 0.08, "hunch": 0.20, "twist": 0.30,
        },
        "bad_hold_sec": 5, "alert_cooldown_sec": 25,
    },
}

THRESHOLD_RANGES = {
    "lean_forward_shoulder": (0.15, 0.70, 0.01),
    "lean_forward_nose_y":   (0.04, 0.30, 0.01),
    "lean_back_shoulder":    (0.10, 0.50, 0.01),
    "head_down": (0.05, 0.40, 0.01),
    "head_up":   (0.08, 0.50, 0.01),
    "head_tilt": (0.03, 0.25, 0.005),
    "head_left": (0.08, 0.40, 0.01),
    "head_right":(0.08, 0.40, 0.01),
    "shoulder":     (0.01, 0.15, 0.005),
    "shoulder_up":  (0.03, 0.25, 0.005),
    "hunch":     (0.08, 0.40, 0.01),
    "twist":     (0.10, 0.60, 0.01),
}

THRESHOLD_HELP = {
    "lean_forward_shoulder":
        "前倾·肩宽放大%：坐正校准时的肩宽=100%。\n肩宽放大超过这个%才认为是凑屏。\n推荐(已按人体工学放宽)：💻55% / 🖥️45-50%。",
    "lean_forward_nose_y":
        "前倾·鼻Y下移%：前倾时鼻子在画面里会往下。\n必须同时满足'肩宽放大'+'鼻Y下移'才算前倾（双指标防误报）。\n推荐：💻15% / 🖥️11-13%。",
    "lean_back_shoulder":
        "后靠·肩宽缩小%：往椅背靠时肩在画面里会缩小。\n推荐：💻35% / 🖥️30-35%。",
    "head_down":
        "低头·颈长缩短%：低头时鼻-肩垂直距离会变短。\n打字时鼻尖天然略低，已大幅放宽。\n推荐：💻24% / 🖥️18-20%。",
    "head_up":
        "抬头·颈长拉长%：仰头时鼻-肩距离变大。\n正常坐着抬头看屏幕属正常，已大幅放宽。\n推荐：💻40% / 🖥️33-36%。",
    "head_tilt":
        "歪头：耳朵Y差/耳朵X距，绝对值。\n短暂思考偏头属正常，已放宽。\n推荐：💻12% / 🖥️8-10%。",
    "head_left":
        "左偏头：鼻偏中线/肩宽。看旁边材料属正常。\n推荐：💻25% / 🖥️18-22%。",
    "head_right":
        "右偏头：同上但偏向右侧。\n推荐：💻25% / 🖥️18-22%。",
    "shoulder":
        "左右肩高低差：相对你校准时的baseline的偏移量/肩宽。\n单手操作鼠标天然有3-4%偏差，已放宽。\n推荐：💻6% / 🖥️4-5%。",
    "shoulder_up":
        "耸肩：双肩同时整体上抬（相对baseline，肩中点Y上升）。\n跟「缩脖」区分：耸肩=肩主动抬高，缩脖=颈缩短。\n推荐：💻12% / 🖥️8-10%。",
    "hunch":
        "缩脖驼背·颈长缩短%。比低头门槛更严，避免重复报。\n推荐：💻25% / 🖥️20-22%。",
    "twist":
        "侧身：双耳/双肩水平距比例 比 baseline 缩小%。\n转身拿东西属正常，已放宽。\n推荐：💻40% / 🖥️30-35%。",
}

DEFAULT_CONFIG = {
    "scene": "laptop",
    "thresholds": dict(SCENE_PRESETS["laptop"]["thresholds"]),
    "bad_hold_sec":      SCENE_PRESETS["laptop"]["bad_hold_sec"],
    "alert_cooldown_sec": SCENE_PRESETS["laptop"]["alert_cooldown_sec"],
    "cold_start_sec": 5,
    "alert_title": "坐直！注意坐姿 🙆",
    "alert_msg_suffix": "\n请调整一下坐姿吧",
    "camera_index": 0,
    "configured": False,
    "show_preview": False,
    "auto_letterbox": True,
    "enabled_categories": CAT_KEYS[:],
    "baseline": None,
}


def log(msg):
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}\n")
    except Exception:
        pass


def load_config():
    if CONFIG_FILE.exists():
        try:
            cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            merged = dict(DEFAULT_CONFIG); merged.update(cfg)
            # —— v4.3.0 迁移：抬头/低头阈值大幅放宽 + 提醒更勤（bad_hold_sec/cooldown 缩短）——
            # 保留 scene 选择 / baseline / enabled_categories / configured 等用户偏好
            old_ver = str(merged.get("cfg_version", "0"))
            if old_ver < "4.3.0":
                scene_key = merged.get("scene", "laptop")
                if scene_key in SCENE_PRESETS:
                    p = SCENE_PRESETS[scene_key]
                    merged["thresholds"]        = dict(p["thresholds"])
                    merged["bad_hold_sec"]      = p["bad_hold_sec"]
                    merged["alert_cooldown_sec"] = p["alert_cooldown_sec"]
                merged["cfg_version"] = "4.3.0"
                log(f"config migrated to 4.3.0 (head_up/down relaxed + alerts more frequent), scene={scene_key}")
            if not isinstance(merged.get("thresholds"), dict):
                merged["thresholds"] = dict(SCENE_PRESETS[merged.get("scene","laptop")]["thresholds"])
            else:
                base = SCENE_PRESETS.get(merged.get("scene","laptop"), SCENE_PRESETS["laptop"])["thresholds"]
                for k,v in base.items():
                    merged["thresholds"].setdefault(k,v)
            if not isinstance(merged.get("enabled_categories"), list) or not merged.get("enabled_categories"):
                merged["enabled_categories"] = CAT_KEYS[:]
            else:
                # 过滤掉历史脏数据中不存在的 key，确保所有 key 都是合法的
                valid = [k for k in merged["enabled_categories"] if k in CAT_KEYS]
                merged["enabled_categories"] = valid if valid else CAT_KEYS[:]
            return merged
        except Exception as e:
            log(f"load_config err: {e}")
    d = dict(DEFAULT_CONFIG)
    d["cfg_version"] = "4.3.0"
    return d


def save_config(cfg):
    try:
        CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        log(f"save_config err: {e}")


def load_stats():
    today = str(date.today())
    if STATS_FILE.exists():
        try:
            d = json.loads(STATS_FILE.read_text(encoding="utf-8"))
            if d.get("date") == today: return d
        except: pass
    return {"date": today, "monitor_sec": 0, "bad_count": 0, "alert_count": 0}


def save_stats(s):
    try: STATS_FILE.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
    except: pass


def apply_scene_preset(cfg, scene_key):
    if scene_key not in SCENE_PRESETS: return
    p = SCENE_PRESETS[scene_key]
    cfg["scene"] = scene_key
    cfg["thresholds"] = dict(p["thresholds"])
    cfg["bad_hold_sec"] = p["bad_hold_sec"]
    cfg["alert_cooldown_sec"] = p["alert_cooldown_sec"]


try:
    from winotify import Notification, audio
    HAS_WINOTIFY = True
except ImportError:
    HAS_WINOTIFY = False


# ---- 桌宠模块（v3.1 养成系，强依赖）----
# 全局桌宠窗口引用，send_notify 会向它推气泡
_PET_WIN = None
_PET_STATE = None

def _set_pet_targets(pet_state, pet_window):
    """主程序启动后调用，把桌宠状态/窗口注入到全局，供 send_notify 用"""
    global _PET_STATE, _PET_WIN
    _PET_STATE = pet_state
    _PET_WIN = pet_window


def send_notify(title, msg, cat_key=None):
    """
    v3.1：不再用右下角 winotify 系统弹窗。
    所有提醒都改由桌宠头上的气泡显示（保留 cat_key 透传给桌宠表情切换）。
    日志依然写本地，便于排查。
    """
    log(f"NOTIFY: {title} - {msg}")
    if _PET_WIN is not None:
        try:
            _PET_WIN.show_alert(cat_key or "alert", title, msg, duration_sec=7.0)
            return
        except Exception as e:
            log(f"pet show_alert fail: {e}")
    # 桌宠没起来时（启动初期/异常）才走 winotify 兜底，保证消息不丢
    if HAS_WINOTIFY:
        try:
            t = Notification(app_id="坐姿监督员", title=title, msg=msg, duration="short")
            t.set_audio(audio.Default, loop=False); t.show()
        except Exception as e:
            log(f"notify fail: {e}")


# ============ tooltip ============
class _ToolTip:
    def __init__(self, widget, text, wraplength=320):
        self.widget=widget; self.text=text; self.wrap=wraplength
        self.tip=None; self.after_id=None
        widget.bind("<Enter>", self._enter)
        widget.bind("<Leave>", self._leave)
    def _enter(self,_):
        self.after_id = self.widget.after(500, self._show)
    def _leave(self,_):
        if self.after_id:
            try: self.widget.after_cancel(self.after_id)
            except: pass
            self.after_id=None
        if self.tip:
            try: self.tip.destroy()
            except: pass
            self.tip=None
    def _show(self):
        import tkinter as tk
        if self.tip: return
        x = self.widget.winfo_rootx()+20
        y = self.widget.winfo_rooty()+self.widget.winfo_height()+4
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f"+{x}+{y}")
        tk.Label(self.tip, text=self.text, justify="left",
                 background="#fffbe6", relief="solid", borderwidth=1,
                 wraplength=self.wrap, font=(UI_FONT,9), padx=8, pady=6).pack()



# ============ 首次配置对话框 ============
def show_config_dialog(cfg):
    import tkinter as tk
    from tkinter import messagebox
    root = tk.Tk()
    root.title("坐姿监督员 - 首次设置")
    root.geometry("540x460")
    root.resizable(False, False)
    root.option_add("*Font", (UI_FONT, 10))
    result = {"saved": False}

    tk.Label(root, text="🪑 坐姿监督员", font=(UI_FONT,18,"bold")).pack(pady=(15,4))
    tk.Label(root, text="设置完成后会最小化到系统托盘", fg="gray", font=(UI_FONT,9)).pack()

    scene_frm = tk.LabelFrame(root, text="① 选择你的使用场景", font=(UI_FONT,10,"bold"), padx=12, pady=8)
    scene_frm.pack(fill="x", padx=18, pady=(12,8))
    scene_var = tk.StringVar(value=cfg.get("scene","laptop"))
    for i,(key,p) in enumerate(SCENE_PRESETS.items()):
        tk.Radiobutton(scene_frm, text=p["name"], variable=scene_var, value=key,
                       anchor="w", font=(UI_FONT,10)).grid(row=i,column=0,sticky="w",pady=2)
        tk.Label(scene_frm, text=p["desc"], fg="#888", font=(UI_FONT,9)).grid(row=i,column=1,sticky="w",padx=(8,0))

    adv_frm = tk.LabelFrame(root, text="② 高级（一般不用改）", font=(UI_FONT,10,"bold"), padx=12, pady=8)
    adv_frm.pack(fill="x", padx=18, pady=(0,8))
    tk.Label(adv_frm, text="姿势不正持续多少秒提醒：", font=(UI_FONT,9)).grid(row=0,column=0,sticky="w",pady=4)
    hold_var = tk.IntVar(value=cfg.get("bad_hold_sec",10))
    tk.Spinbox(adv_frm, from_=3, to=60, textvariable=hold_var, width=6, font=(UI_FONT,9)).grid(row=0,column=1,sticky="w")
    tk.Label(adv_frm, text="秒（默认10）", fg="gray", font=(UI_FONT,9)).grid(row=0,column=2,sticky="w")
    tk.Label(adv_frm, text="同类提醒最少间隔：", font=(UI_FONT,9)).grid(row=1,column=0,sticky="w",pady=4)
    cd_var = tk.IntVar(value=cfg.get("alert_cooldown_sec",45))
    tk.Spinbox(adv_frm, from_=10, to=300, textvariable=cd_var, width=6, font=(UI_FONT,9)).grid(row=1,column=1,sticky="w")
    tk.Label(adv_frm, text="秒（默认45，避免连环报）", fg="gray", font=(UI_FONT,9)).grid(row=1,column=2,sticky="w")
    preview_var = tk.BooleanVar(value=cfg.get("show_preview",False))
    tk.Checkbutton(adv_frm, text="启动后立即打开实时预览", variable=preview_var, font=(UI_FONT,9)
                   ).grid(row=2,column=0,columnspan=3,sticky="w",pady=4)

    tk.Label(root,
        text="🔒 画面仅本机分析、不存盘、不上传\n💡 启动后会弹 5 秒「坐正校准」窗口，请按平时坐姿坐好\n💡 托盘 🪑 图标可暂停 / 调阈值 / 重新校准",
        fg="#555", justify="left", font=(UI_FONT,9)).pack(pady=8, padx=18, anchor="w")

    def on_save():
        apply_scene_preset(cfg, scene_var.get())
        cfg["bad_hold_sec"] = int(hold_var.get())
        cfg["alert_cooldown_sec"] = int(cd_var.get())
        cfg["show_preview"] = bool(preview_var.get())
        cfg["configured"] = True
        cfg["baseline"] = None
        save_config(cfg)
        result["saved"] = True
        root.destroy()
    def on_cancel():
        if messagebox.askyesno("退出","取消设置将退出程序，确定吗？"):
            root.destroy()
    btn = tk.Frame(root); btn.pack(pady=10)
    tk.Button(btn, text="保存并启动", command=on_save, width=14,
              bg="#4CAF50", fg="white", font=(UI_FONT,10,"bold")).pack(side="left",padx=10)
    tk.Button(btn, text="取消", command=on_cancel, width=10, font=(UI_FONT,10)).pack(side="left")
    root.protocol("WM_DELETE_WINDOW", on_cancel)
    root.update_idletasks()
    x=(root.winfo_screenwidth()-root.winfo_width())//2
    y=(root.winfo_screenheight()-root.winfo_height())//2
    root.geometry(f"+{x}+{y}")
    root.mainloop()
    return result["saved"]


def show_stats_dialog(stats):
    import tkinter as tk
    root=tk.Tk(); root.title("今日统计"); root.geometry("300x220"); root.resizable(False,False)
    root.option_add("*Font",(UI_FONT,10))
    mins = stats.get("monitor_sec",0)//60
    tk.Label(root, text="📊 今日坐姿数据", font=(UI_FONT,14,"bold")).pack(pady=10)
    tk.Label(root, text=f"日期：{stats.get('date','-')}\n\n监控时长：{mins} 分钟\n不端正次数：{stats.get('bad_count',0)} 次\n提醒触发：{stats.get('alert_count',0)} 次",
             font=(UI_FONT,11), justify="left").pack(pady=5)
    tk.Button(root, text="关闭", command=root.destroy, width=10, font=(UI_FONT,10)).pack(pady=10)
    root.update_idletasks()
    x=(root.winfo_screenwidth()-root.winfo_width())//2
    y=(root.winfo_screenheight()-root.winfo_height())//2
    root.geometry(f"+{x}+{y}")
    root.mainloop()


def show_error_dialog(title, msg):
    import tkinter as tk
    from tkinter import messagebox
    r=tk.Tk(); r.withdraw(); messagebox.showerror(title,msg); r.destroy()


def show_about_dialog():
    """关于 + 隐私声明：消除用户'会不会偷数据'的疑虑"""
    import tkinter as tk
    root = tk.Tk()
    root.title(f"关于 - 坐姿监督员 v{VERSION}")
    root.geometry("520x600")
    root.resizable(False, False)
    root.option_add("*Font", (UI_FONT, 10))

    # 顶部标题
    head = tk.Frame(root, bg="#2196F3", height=80)
    head.pack(fill="x")
    head.pack_propagate(False)
    tk.Label(head, text="🪑 坐姿监督员",
             fg="white", bg="#2196F3", font=(UI_FONT, 18, "bold")).pack(pady=(14,0))
    tk.Label(head, text=f"v{VERSION}  ·  本地 AI 坐姿提醒小工具",
             fg="#e3f2fd", bg="#2196F3", font=(UI_FONT, 10)).pack()

    body = tk.Frame(root, padx=22, pady=14)
    body.pack(fill="both", expand=True)

    # 隐私承诺（最重要，放最显眼位置）
    tk.Label(body, text="🔒 隐私承诺", font=(UI_FONT, 12, "bold"), fg="#0a7").pack(anchor="w", pady=(0,4))
    privacy = (
        "✅ 摄像头画面只在你本机分析，不会保存任何图片\n"
        "✅ 全程离线运行，不连接任何服务器，不上传任何数据\n"
        "✅ 不收集账号、不收集姓名、不收集任何个人信息\n"
        "✅ 关闭软件即停止摄像头读取\n"
        "✅ 源码使用 Python + MediaPipe（Google 开源人体姿态库）"
    )
    tk.Label(body, text=privacy, font=(UI_FONT, 10), justify="left", fg="#333").pack(anchor="w", pady=(0,12))

    # 软件做什么
    tk.Label(body, text="💡 它是干什么的", font=(UI_FONT, 12, "bold"), fg="#1976D2").pack(anchor="w", pady=(0,4))
    what = (
        "启动后 5 秒采集你「平时坐姿」作为基线，\n"
        "之后通过摄像头实时识别你的头、肩、上半身关键点，\n"
        "一旦出现低头/驼背/歪头/前倾等不良姿势，\n"
        "右下角会弹窗 + 提示音轻轻提醒你坐直。"
    )
    tk.Label(body, text=what, font=(UI_FONT, 10), justify="left", fg="#333").pack(anchor="w", pady=(0,12))

    # 数据存哪
    tk.Label(body, text="📁 本地数据位置", font=(UI_FONT, 12, "bold"), fg="#1976D2").pack(anchor="w", pady=(0,4))
    tk.Label(body, text=r"%APPDATA%\PostureGuard\  （仅本机可见）", font=("Consolas", 9), fg="#666", wraplength=470, justify="left").pack(anchor="w", pady=(0,4))
    tk.Label(body, text="（仅本地配置 + 当日次数统计，无任何图像数据）",
             font=(UI_FONT, 9), fg="#999").pack(anchor="w", pady=(0,12))

    # 反馈
    tk.Label(body, text="📮 反馈 / 建议", font=(UI_FONT, 12, "bold"), fg="#1976D2").pack(anchor="w", pady=(0,4))
    contact_txt = f"作者：{AUTHOR_CONTACT}"
    if FEEDBACK_URL:
        contact_txt += f"\n反馈表：{FEEDBACK_URL}"
    contact_txt += "\n免费分享，欢迎告诉我哪里好用 / 哪里不准～"
    tk.Label(body, text=contact_txt, font=(UI_FONT, 10), justify="left", fg="#333").pack(anchor="w", pady=(0,12))

    # 按钮
    btn_row = tk.Frame(body)
    btn_row.pack(pady=(8,0))
    tk.Button(btn_row, text="打开数据目录", width=14, font=(UI_FONT, 10),
              command=lambda: os.startfile(str(APPDATA))).pack(side="left", padx=6)
    tk.Button(btn_row, text="关闭", width=10, bg="#2196F3", fg="white",
              font=(UI_FONT, 10, "bold"), relief="flat", cursor="hand2",
              command=root.destroy).pack(side="left", padx=6)

    root.update_idletasks()
    x = (root.winfo_screenwidth() - root.winfo_width()) // 2
    y = (root.winfo_screenheight() - root.winfo_height()) // 2
    root.geometry(f"+{x}+{y}")
    root.mainloop()



# ============ 阈值调节面板 ============
def show_threshold_panel(state):
    import tkinter as tk
    if getattr(state, "_panel_alive", False): return
    state._panel_alive = True
    root = tk.Tk()
    root.title("坐姿监督员 - 阈值调节面板")
    root.geometry("680x780"); root.minsize(560,600)
    root.option_add("*Font", (UI_FONT, 10))
    root.rowconfigure(2, weight=1); root.columnconfigure(0, weight=1)

    top = tk.Frame(root, bg="#f5f5f5")
    top.grid(row=0, column=0, sticky="ew")
    tk.Label(top, text="🎚 实时阈值调节", font=(UI_FONT,14,"bold"), bg="#f5f5f5").pack(pady=(10,2))
    tk.Label(top, text="第一次用？先点下面对应你设备的预设按钮 → 然后点「重新校准坐姿」即可",
             fg="#0a7", font=(UI_FONT,10), bg="#f5f5f5").pack(pady=(0,8))

    slider_vars = {}
    preset_frm = tk.LabelFrame(root, text="🎯 场景一键预设（最推荐）",
                               font=(UI_FONT,10,"bold"), padx=10, pady=8)
    preset_frm.grid(row=1, column=0, sticky="ew", padx=14, pady=(0,8))
    preset_frm.columnconfigure((0,1,2), weight=1)

    scene_status_var = tk.StringVar(
        value=f"当前场景：{SCENE_PRESETS.get(state.cfg.get('scene','laptop'), SCENE_PRESETS['laptop'])['name']}")

    def apply_preset(scene_key):
        apply_scene_preset(state.cfg, scene_key)
        save_config(state.cfg)
        for k,var in slider_vars.items():
            if k in state.cfg["thresholds"]:
                var.set(state.cfg["thresholds"][k])
        if "_hold_var" in slider_vars: slider_vars["_hold_var"].set(state.cfg["bad_hold_sec"])
        if "_cd_var" in slider_vars: slider_vars["_cd_var"].set(state.cfg["alert_cooldown_sec"])
        scene_status_var.set(f"当前场景：{SCENE_PRESETS[scene_key]['name']}")

    btns = [
        ("laptop",     "💻 笔记本\n(13-14寸)",    "#E3F2FD", "#1976D2"),
        ("desktop_24", "🖥️ 台式 24寸\n(60-70cm)", "#E8F5E9", "#388E3C"),
        ("desktop_27", "🖥️ 台式 27寸+\n(70cm+)", "#FFF3E0", "#F57C00"),
    ]
    for i,(k,lbl,bg,fg) in enumerate(btns):
        b = tk.Button(preset_frm, text=lbl, bg=bg, fg=fg, font=(UI_FONT,10,"bold"),
                      height=2, command=lambda kk=k: apply_preset(kk),
                      relief="flat", cursor="hand2")
        b.grid(row=0, column=i, sticky="ew", padx=4, pady=2)
        _ToolTip(b, SCENE_PRESETS[k]["desc"])
    tk.Label(preset_frm, textvariable=scene_status_var, fg="#555",
             font=(UI_FONT,9)).grid(row=1, column=0, columnspan=3, pady=(6,0))

    # 滚动区
    mid = tk.Frame(root); mid.grid(row=2, column=0, sticky="nsew", padx=14, pady=(0,4))
    mid.rowconfigure(0, weight=1); mid.columnconfigure(0, weight=1)
    canvas = tk.Canvas(mid, highlightthickness=0)
    sb = tk.Scrollbar(mid, orient="vertical", command=canvas.yview)
    inner = tk.Frame(canvas)
    iw = canvas.create_window((0,0), window=inner, anchor="nw")
    inner.bind("<Configure>", lambda e:(canvas.configure(scrollregion=canvas.bbox("all")),
                                         canvas.itemconfig(iw, width=canvas.winfo_width())))
    canvas.bind("<Configure>", lambda e: canvas.itemconfig(iw, width=e.width))
    canvas.configure(yscrollcommand=sb.set)
    canvas.grid(row=0, column=0, sticky="nsew"); sb.grid(row=0, column=1, sticky="ns")
    canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(int(-1*(e.delta/120)), "units"))
    inner.columnconfigure(0, weight=1)

    # 报警节奏
    tfrm = tk.LabelFrame(inner, text="⏱ 报警节奏", font=(UI_FONT,10,"bold"), padx=10, pady=8)
    tfrm.grid(row=0, column=0, sticky="ew", pady=4); tfrm.columnconfigure(1, weight=1)
    tk.Label(tfrm, text="姿势不正持续多少秒才报：", font=(UI_FONT,9)).grid(row=0,column=0,sticky="w",padx=(0,8))
    hold_var = tk.IntVar(value=state.cfg.get("bad_hold_sec",10)); slider_vars["_hold_var"]=hold_var
    tk.Spinbox(tfrm, from_=3, to=60, textvariable=hold_var, width=6, font=(UI_FONT,10),
               command=lambda:(state.cfg.update({"bad_hold_sec":int(hold_var.get())}), save_config(state.cfg))
               ).grid(row=0,column=1,sticky="w")
    tk.Label(tfrm, text="秒", fg="gray", font=(UI_FONT,9)).grid(row=0,column=2,sticky="w",padx=4)
    q1 = tk.Label(tfrm, text="❓", fg="#1976D2", cursor="question_arrow", font=(UI_FONT,11))
    q1.grid(row=0,column=3,sticky="w",padx=4)
    _ToolTip(q1, "持续多久才报警。设短了打扰，设长了不及时。\n推荐：💻10秒 / 🖥️6-8秒。")
    tk.Label(tfrm, text="同类报警最少间隔：", font=(UI_FONT,9)).grid(row=1,column=0,sticky="w",padx=(0,8),pady=(6,0))
    cd_var = tk.IntVar(value=state.cfg.get("alert_cooldown_sec",45)); slider_vars["_cd_var"]=cd_var
    tk.Spinbox(tfrm, from_=10, to=300, textvariable=cd_var, width=6, font=(UI_FONT,10),
               command=lambda:(state.cfg.update({"alert_cooldown_sec":int(cd_var.get())}), save_config(state.cfg))
               ).grid(row=1,column=1,sticky="w",pady=(6,0))
    tk.Label(tfrm, text="秒（默认45，避免连环报）", fg="gray", font=(UI_FONT,9)
             ).grid(row=1,column=2,columnspan=2,sticky="w",padx=4,pady=(6,0))
    q2 = tk.Label(tfrm, text="❓", fg="#1976D2", cursor="question_arrow", font=(UI_FONT,11))
    q2.grid(row=1,column=3,sticky="w",padx=4,pady=(6,0))
    _ToolTip(q2, "报过一次后多久内不再报这一类。\n推荐 45 秒。45秒后会重新检测：恢复了就解除静默，还前倾就再报。")

    # 阈值滑块
    SLIDER_GROUPS = [
        ("⭐ 前倾凑屏（双指标交叉）", [
            ("lean_forward_shoulder","前倾·肩宽放大%"),
            ("lean_forward_nose_y","前倾·鼻Y下移%"),
            ("lean_back_shoulder","后靠·肩宽缩小%"),
        ]),
        ("👤 头部姿态", [
            ("head_down","低头·颈长缩短%"), ("head_up","抬头·颈长拉长%"),
            ("head_tilt","歪头度"),
            ("head_left","左偏头度"), ("head_right","右偏头度"),
        ]),
        ("🧍 肩部 / 侧身", [
            ("shoulder","左右肩高低差（相对baseline）"),
            ("shoulder_up","耸肩·双肩上抬%"),
            ("hunch","缩脖·颈长缩短%"),
            ("twist","侧身·双耳/双肩比缩小%"),
        ]),
    ]
    thfrm = tk.LabelFrame(inner, text="🔧 各项阈值（鼠标移到 ❓ 看说明）",
                          font=(UI_FONT,10,"bold"), padx=10, pady=8)
    thfrm.grid(row=1, column=0, sticky="ew", pady=4); thfrm.columnconfigure(0, weight=1)

    def make_cb(k,var,lbl):
        def _on(_=None):
            # 初始化阶段（Scale 创建时会触发一次 command）跳过，避免把初始值覆盖回去
            if not getattr(root, "_panel_ready", False):
                return
            v = float(var.get())
            lbl.config(text=f"当前 {v:.3f}")
            state.cfg["thresholds"][k] = v
            save_config(state.cfg)
        return _on

    ri_g = 0
    for gtitle, items in SLIDER_GROUPS:
        gf = tk.LabelFrame(thfrm, text=gtitle, font=(UI_FONT,10), padx=8, pady=6)
        gf.grid(row=ri_g, column=0, sticky="ew", pady=4); gf.columnconfigure(1, weight=1)
        ri_g += 1
        for ri,(key,ltxt) in enumerate(items):
            lo,hi,step = THRESHOLD_RANGES[key]
            nf = tk.Frame(gf); nf.grid(row=ri, column=0, sticky="w", padx=(0,8), pady=3)
            tk.Label(nf, text=ltxt, font=(UI_FONT,10)).pack(side="left")
            q = tk.Label(nf, text=" ❓", fg="#1976D2", cursor="question_arrow", font=(UI_FONT,10))
            q.pack(side="left"); _ToolTip(q, THRESHOLD_HELP.get(key,""))
            # 读当前值，并确保在 [lo, hi] 之内，避免历史脏数据让滑块卡死
            cur_raw = state.cfg["thresholds"].get(key, lo)
            try: cur = float(cur_raw)
            except: cur = lo
            cur = max(lo, min(hi, cur))
            # 把 clamp 后的值写回 cfg，下面 Scale 创建时就不会跑偏
            state.cfg["thresholds"][key] = cur
            var = tk.DoubleVar(value=cur); slider_vars[key]=var
            sl = tk.Scale(gf, from_=lo, to=hi, resolution=step, orient="horizontal",
                          variable=var, showvalue=False, length=240, troughcolor="#e0e0e0",
                          highlightthickness=0)
            sl.grid(row=ri, column=1, sticky="ew", padx=4)
            lbl = tk.Label(gf, text=f"当前 {cur:.3f}", font=("Consolas",10), fg="#0a7", width=12)
            lbl.grid(row=ri, column=2, sticky="e", padx=4)
            # 显式 set 一次，确保 Scale 内部 slider 位置与 var 同步
            sl.set(cur)
            sl.config(command=make_cb(key,var,lbl))

    # 启用复选
    en_list = state.cfg.get("enabled_categories")
    if not isinstance(en_list, list) or not en_list:
        en_list = CAT_KEYS[:]
        state.cfg["enabled_categories"] = en_list
        save_config(state.cfg)
    enabled_set = set(en_list)
    enfrm = tk.LabelFrame(inner, text="📋 哪些项要参与提醒（取消勾选则不报警）",
                          font=(UI_FONT,10,"bold"), padx=10, pady=8)
    enfrm.grid(row=2, column=0, sticky="ew", pady=4)
    for i in range(5): enfrm.columnconfigure(i, weight=1)
    for i,key in enumerate(CAT_KEYS):
        env = tk.BooleanVar(value=key in enabled_set)
        def make_encb(k,v):
            def _cb():
                cur = set(state.cfg.get("enabled_categories", CAT_KEYS))
                if v.get(): cur.add(k)
                else: cur.discard(k)
                state.cfg["enabled_categories"] = [c for c in CAT_KEYS if c in cur]
                save_config(state.cfg)
            return _cb
        tk.Checkbutton(enfrm, text=CAT_LABEL[key], variable=env,
                       command=make_encb(key,env), font=(UI_FONT,9)
                       ).grid(row=i//5, column=i%5, sticky="w", padx=4, pady=2)

    # 底部
    btm = tk.Frame(root); btm.grid(row=3, column=0, sticky="ew", padx=14, pady=(4,12))
    btm.columnconfigure(1, weight=1)
    def on_recal():
        state.recalibrate_request = True
        from tkinter import messagebox
        messagebox.showinfo("重新校准",
            "已发送重新校准请求。\n\n请按平时舒适的坐姿坐好（眼离屏 50-70cm，肩膀放松），\n5 秒后系统会自动采集你的坐姿基线。")
    tk.Button(btm, text="🎯 重新校准坐姿", width=18, bg="#2196F3", fg="white",
              font=(UI_FONT,10,"bold"), relief="flat", cursor="hand2",
              command=on_recal).grid(row=0, column=0, sticky="w")
    bl = state.cfg.get("baseline")
    bl_text = "未校准" if not bl else f"已校准（{bl.get('time','-')}）"
    tk.Label(btm, text=f"  baseline: {bl_text}", fg="#555", font=(UI_FONT,9)
             ).grid(row=0, column=1, sticky="w")
    def on_close():
        save_config(state.cfg); state._panel_alive=False
        try: canvas.unbind_all("<MouseWheel>")
        except: pass
        root.destroy()
    tk.Button(btm, text="❌ 关闭", width=10, font=(UI_FONT,10),
              command=on_close).grid(row=0, column=2, sticky="e")
    root.protocol("WM_DELETE_WINDOW", on_close)
    root.update_idletasks()
    x = max(20, root.winfo_screenwidth()-root.winfo_width()-40); y=60
    root.geometry(f"+{x}+{y}")
    # 所有控件创建完毕，开启回调写入开关；之后用户拖滑块才会写 cfg
    root._panel_ready = True
    root.mainloop()


def detect_camera_users():
    """探测当前哪些常见程序可能正在占用摄像头。
    零依赖：用 Windows tasklist 列进程名，对照常见摄像头应用名单。
    返回中文友好名列表（可能为空）。
    """
    # exe 名 -> 用户看得懂的中文名
    suspects = {
        "wemeetapp.exe":     "腾讯会议",
        "wechat.exe":        "微信（视频通话）",
        "weixin.exe":        "微信（视频通话）",
        "qq.exe":            "QQ（视频通话）",
        "dingtalk.exe":      "钉钉",
        "feishu.exe":        "飞书",
        "lark.exe":          "Lark",
        "zoom.exe":          "Zoom",
        "teams.exe":         "Microsoft Teams",
        "ms-teams.exe":      "Microsoft Teams",
        "skype.exe":         "Skype",
        "obs64.exe":         "OBS Studio",
        "obs32.exe":         "OBS Studio",
        "obs.exe":           "OBS Studio",
        "windowscamera.exe": "Windows 相机",
        "yycamera.exe":      "YY 相机",
        "douyin.exe":        "抖音直播伴侣",
        "webcamoid.exe":     "Webcamoid",
        "cameraapp.exe":     "相机应用",
        "ffsplit.exe":       "XSplit",
        "xsplit.broadcaster.exe": "XSplit",
        "snapcamera.exe":    "Snap Camera",
        "manycam.exe":       "ManyCam",
    }
    found = []
    try:
        import subprocess
        # /FO CSV /NH 输出，不带表头，纯 CSV
        out = subprocess.check_output(
            ["tasklist", "/FO", "CSV", "/NH"],
            stderr=subprocess.DEVNULL,
            creationflags=0x08000000,  # CREATE_NO_WINDOW
            timeout=3,
        ).decode("gbk", errors="ignore")
        seen = set()
        for line in out.splitlines():
            # 形如: "wemeetapp.exe","1234","Console","1","123,456 K"
            if not line.startswith('"'): continue
            name = line.split('","', 1)[0].lstrip('"').lower()
            if name in suspects and suspects[name] not in seen:
                found.append(suspects[name])
                seen.add(suspects[name])
    except Exception as e:
        log(f"detect_camera_users failed: {e}")
    return found


def probe_camera(index=0):
    try:
        cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        if not cap.isOpened(): return False, "无法打开摄像头：设备不存在、被占用、或权限被拒"
        ret,_ = cap.read(); cap.release()
        if not ret: return False, "摄像头打开了但读不到画面"
        return True, ""
    except Exception as e: return False, f"摄像头检测异常：{e}"


# ============ 姿态特征 / 判定 ============
mp_pose = mp.solutions.pose

def extract_features(landmarks, w, h):
    L_EAR,R_EAR,L_SHO,R_SHO,NOSE = 7,8,11,12,0
    # 降低 visibility 阈值到 0.35：耸肩时肩点接近画面顶部 visibility 会下降，原 0.4 会被错误过滤
    if any(landmarks[i].visibility<0.35 for i in [L_SHO,R_SHO,NOSE]):
        return None
    def pt(i):
        lm=landmarks[i]; return np.array([lm.x*w, lm.y*h])
    l_sho,r_sho = pt(L_SHO),pt(R_SHO)
    sw = float(np.linalg.norm(l_sho-r_sho))
    if sw<20: return None
    sho_mid = (l_sho+r_sho)/2
    nose = pt(NOSE)
    head_vis = (landmarks[L_EAR].visibility>0.35 and landmarks[R_EAR].visibility>0.35)
    l_ear = pt(L_EAR) if head_vis else None
    r_ear = pt(R_EAR) if head_vis else None
    shoulders_vis = (landmarks[L_SHO].visibility>0.4 and landmarks[R_SHO].visibility>0.4)
    feat = {
        "shoulder_w_norm": sw/w,
        "neck_len_norm": (sho_mid[1]-nose[1])/sw,
        "nose_y_norm": nose[1]/h,
        "head_off_x_norm": (nose[0]-sho_mid[0])/sw,
        "head_tilt": 0.0,
        "shoulder_dy_norm": abs(l_sho[1]-r_sho[1])/sw,
        # 有符号：正=左肩比右肩低（左塌），负=右肩比左肩低
        # 注意：cv2.flip后画面已经镜像，l_sho是用户视角的右肩
        "shoulder_dy_signed_norm": (l_sho[1]-r_sho[1])/sw,
        # 肩中点Y占画面高度比，用于检测耸肩（baseline对比，变小=肩上抬）
        "sho_mid_y_norm": sho_mid[1]/h,
        "ear_sho_ratio": 1.0,
        "head_visible": head_vis,
        "shoulders_visible": shoulders_vis,
        "l_sho": tuple(l_sho.astype(int)), "r_sho": tuple(r_sho.astype(int)),
        "sho_mid": tuple(sho_mid.astype(int)), "nose": tuple(nose.astype(int)),
        "shoulder_w_px": sw,
    }
    if head_vis:
        edx = abs(l_ear[0]-r_ear[0]); edy = abs(l_ear[1]-r_ear[1])
        denom = edx if edx>sw*0.3 else sw
        feat["head_tilt"] = edy/denom
        sdx = abs(l_sho[0]-r_sho[0])
        if sdx>0: feat["ear_sho_ratio"] = edx/sdx
        feat["l_ear"] = tuple(l_ear.astype(int))
        feat["r_ear"] = tuple(r_ear.astype(int))
    return feat


def analyze_pose_v3(feat, baseline, th, enabled, cold_start_remaining):
    if feat is None:
        return [], {"valid": False, "msg": "等待识别人体..."}
    if not feat["shoulders_visible"]:
        return [], {"valid": True, "msg": "请把摄像头拉远 / 身体往后坐\n（看不到完整肩膀，无法判定）",
                    "warn_far": True, "feat": feat, "baseline_set": baseline is not None}
    raw = {}; bad = {k: False for k in CAT_KEYS}
    raw["head_tilt"] = feat["head_tilt"]
    bad["head_tilt"] = feat["head_visible"] and (feat["head_tilt"]>th["head_tilt"])
    raw["head_left"]  = max(0.0, -feat["head_off_x_norm"])
    raw["head_right"] = max(0.0,  feat["head_off_x_norm"])
    bad["head_left"]  = raw["head_left"]>th["head_left"]
    bad["head_right"] = raw["head_right"]>th["head_right"]

    if not baseline:
        # 没校准：肩高低差用绝对值兜底
        raw["shoulder"] = feat["shoulder_dy_norm"]
        bad["shoulder"] = raw["shoulder"]>th["shoulder"]*2  # 没基线时阈值放宽2倍
        raw["shoulder_up"] = 0.0
        bad["shoulder_up"] = False
        for k in ["lean_forward","lean_back","head_down","head_up","hunch","twist"]:
            raw[k] = 0.0
    else:
        bw  = baseline["shoulder_w_norm"]
        bnl = baseline["neck_len_norm"]
        bny = baseline["nose_y_norm"]
        bes = baseline.get("ear_sho_ratio",1.0)
        # baseline 中肩高低差的基准（你校准时本来就有点不齐 → 自动校零）
        b_sho_dy_signed = baseline.get("shoulder_dy_signed_norm", 0.0)
        b_sho_mid_y     = baseline.get("sho_mid_y_norm", feat["sho_mid_y_norm"])

        # 肩高低：相对 baseline 的偏移量绝对值
        sho_dy_dev = abs(feat["shoulder_dy_signed_norm"] - b_sho_dy_signed)
        raw["shoulder"] = sho_dy_dev
        bad["shoulder"] = sho_dy_dev > th["shoulder"]

        # 耸肩：肩中点Y上抬（数值变小=往上移）
        sho_up = (b_sho_mid_y - feat["sho_mid_y_norm"])  # 正=肩抬高了
        raw["shoulder_up"] = max(0.0, sho_up)
        bad["shoulder_up"] = sho_up > th["shoulder_up"]

        sw_growth = (feat["shoulder_w_norm"]-bw)/max(bw,1e-6)
        ny_drop = (feat["nose_y_norm"]-bny)/max(bny,1e-6)
        raw["lean_forward"] = sw_growth
        bad["lean_forward"] = (sw_growth>th["lean_forward_shoulder"] and ny_drop>th["lean_forward_nose_y"])
        sw_shrink = (bw-feat["shoulder_w_norm"])/max(bw,1e-6)
        raw["lean_back"] = sw_shrink
        bad["lean_back"] = sw_shrink>th["lean_back_shoulder"]
        nl_shrink = (bnl-feat["neck_len_norm"])/max(bnl,1e-6)
        raw["head_down"] = nl_shrink
        bad["head_down"] = nl_shrink>th["head_down"]
        nl_grow = (feat["neck_len_norm"]-bnl)/max(bnl,1e-6)
        raw["head_up"] = nl_grow
        bad["head_up"] = nl_grow>th["head_up"]
        raw["hunch"] = nl_shrink
        bad["hunch"] = nl_shrink>th["hunch"]
        if feat["head_visible"]:
            es_shrink = (bes-feat["ear_sho_ratio"])/max(bes,1e-6)
            raw["twist"] = es_shrink
            bad["twist"] = es_shrink>th["twist"]
        else:
            raw["twist"]=0.0; bad["twist"]=False

    # 互斥
    if bad["head_left"] and bad["head_right"]:
        if raw["head_left"]>=raw["head_right"]: bad["head_right"]=False
        else: bad["head_left"]=False
    if bad["head_down"] and bad["head_up"]: bad["head_up"]=False
    if bad["lean_forward"] and bad["lean_back"]: bad["lean_back"]=False
    # 耸肩和缩脖驼背常同时触发，优先报「耸肩」（更具体）
    if bad["shoulder_up"] and bad["hunch"]:
        bad["hunch"]=False
    if bad["hunch"] and (bad["head_down"] or bad["head_tilt"] or bad["twist"]):
        bad["hunch"]=False
    if not feat["head_visible"]:
        bad["head_tilt"]=False; bad["twist"]=False
    if cold_start_remaining>0:
        for k in CAT_KEYS: bad[k]=False

    enabled_set = set(enabled or CAT_KEYS)
    bad_cats = [k for k in CAT_KEYS if bad[k] and k in enabled_set]
    return bad_cats, {
        "valid": True, "raw": raw, "bad": bad, "feat": feat,
        "enabled": list(enabled_set), "baseline_set": baseline is not None,
        "cold_start": cold_start_remaining,
    }


# ============ 可视化 ============
mp_drawing = mp.solutions.drawing_utils
GREEN=(60,200,60); RED=(40,40,230); GRAY=(180,180,180); YELLOW=(40,220,230)

def _put_text_cn(img, text, org, color=(255,255,255), size=18):
    try:
        from PIL import Image, ImageDraw, ImageFont
        img_pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(img_pil)
        font = None
        for fp in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyh.ttf",
                   r"C:\Windows\Fonts\simhei.ttf"):
            if os.path.exists(fp):
                try: font = ImageFont.truetype(fp, size); break
                except: pass
        if font is None: font = ImageFont.load_default()
        draw.text(org, text, font=font, fill=(color[2],color[1],color[0]))
        return cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)
    except:
        cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 1, cv2.LINE_AA)
        return img


def auto_letterbox_upper_body(frame, feat, target_size=(640,480)):
    """自动把上半身裁出来 letterbox 到目标尺寸，让人在画面里不会太大。"""
    h,w = frame.shape[:2]
    if feat is None or not feat.get("shoulders_visible"):
        return cv2.resize(frame, target_size)
    sho_mid = feat["sho_mid"]; sw = feat["shoulder_w_px"]
    cx,cy = sho_mid
    box_w = sw*2.4; box_h = sw*2.6
    cy_off = cy - sw*0.4
    x1 = int(max(0, cx-box_w/2)); x2 = int(min(w, cx+box_w/2))
    y1 = int(max(0, cy_off-box_h/2)); y2 = int(min(h, cy_off+box_h/2))
    if x2-x1<50 or y2-y1<50:
        return cv2.resize(frame, target_size)
    crop = frame[y1:y2, x1:x2]
    th_,tw = target_size[1], target_size[0]
    ch,cw = crop.shape[:2]
    scale = min(tw/cw, th_/ch)
    nw,nh = int(cw*scale), int(ch*scale)
    resized = cv2.resize(crop, (nw,nh))
    out = np.zeros((th_, tw, 3), dtype=np.uint8)
    out[:] = (30,30,30)
    ox = (tw-nw)//2; oy = (th_-nh)//2
    out[oy:oy+nh, ox:ox+nw] = resized
    return out


def render_preview(frame, results, bad_cats, metrics, paused=False,
                   calibrating=False, calib_progress=0.0,
                   baseline_set=False, scene_name=""):
    img = frame.copy(); h,w = img.shape[:2]

    if results and results.pose_landmarks:
        mp_drawing.draw_landmarks(
            img, results.pose_landmarks, mp_pose.POSE_CONNECTIONS,
            landmark_drawing_spec=mp_drawing.DrawingSpec(color=(0,255,200), thickness=2, circle_radius=3),
            connection_drawing_spec=mp_drawing.DrawingSpec(color=(0,200,255), thickness=2))

    feat = metrics.get("feat") if metrics.get("valid") else None
    if feat:
        bad = metrics.get("bad", {k:False for k in CAT_KEYS})
        l_sho=feat["l_sho"]; r_sho=feat["r_sho"]; sho_mid=feat["sho_mid"]; nose=feat["nose"]
        c_sh = RED if (bad.get("shoulder") or bad.get("shoulder_up")) else GREEN
        cv2.line(img, l_sho, r_sho, c_sh, 3 if (bad.get("shoulder") or bad.get("shoulder_up")) else 2)
        cv2.circle(img, l_sho, 6, c_sh, -1); cv2.circle(img, r_sho, 6, c_sh, -1)
        c_neck = RED if (bad.get("head_down") or bad.get("head_up") or bad.get("hunch")) else GREEN
        cv2.line(img, nose, sho_mid, c_neck, 3 if c_neck==RED else 2)
        cv2.circle(img, nose, 6, c_neck, -1)
        if feat.get("head_visible") and "l_ear" in feat:
            c_ht = RED if bad.get("head_tilt") else GREEN
            cv2.line(img, feat["l_ear"], feat["r_ear"], c_ht, 3 if bad.get("head_tilt") else 2)

    # 顶部状态条
    if paused:
        sc=(60,60,60); st="⏸ 已暂停"
    elif calibrating:
        sc=(200,130,30); st=f"📐 校准中…坐正不动 ({calib_progress*100:.0f}%)"
    elif metrics.get("warn_far"):
        sc=(40,130,200); st="⚠ 请把摄像头拉远 / 身体往后坐（看不到完整肩膀）"
    elif not baseline_set:
        sc=(60,60,200); st="⚠ 还没校准坐姿，请去托盘菜单点「重新校准」"
    elif metrics.get("cold_start",0)>0:
        sc=(100,100,100); st=f"⏳ 冷启动 {metrics['cold_start']:.0f}s（先不打扰你）"
    elif bad_cats:
        sc=(0,0,220); st="❌ "+"、".join(CAT_LABEL[k] for k in bad_cats)
    else:
        sc=(40,160,40); st="✅ 坐姿良好"
    cv2.rectangle(img, (0,0), (w,40), sc, -1)
    img = _put_text_cn(img, st, (10,8), (255,255,255), 20)

    # 右侧面板
    if metrics.get("valid") and metrics.get("baseline_set"):
        pw=280; px=w-pw
        ovr = img.copy()
        cv2.rectangle(ovr,(px,44),(w,h),(20,20,20),-1)
        img = cv2.addWeighted(ovr, 0.55, img, 0.45, 0)
        img = _put_text_cn(img, "📊 实时指标（vs 你的baseline）", (px+10, 52), (255,255,255), 14)
        raw = metrics.get("raw", {}); bad = metrics.get("bad", {})
        enabled = set(metrics.get("enabled", CAT_KEYS))
        ITEMS = [
            ("lean_forward","前倾"),("lean_back","后靠"),("head_down","低头"),
            ("head_up","抬头"),("head_tilt","歪头"),("head_left","左偏头"),
            ("head_right","右偏头"),("shoulder","肩不齐"),("shoulder_up","耸肩"),
            ("hunch","缩脖"),("twist","侧身"),
        ]
        y0=78; lh=28
        for i,(key,lbl) in enumerate(ITEMS):
            v = raw.get(key, 0.0); is_b = bad.get(key, False)
            disabled = key not in enabled
            if disabled: color=(140,140,140); tag=" [关]"
            elif is_b: color=(60,80,250); tag=" ✗"
            else: color=(120,220,120); tag=" ✓"
            y = y0+i*lh
            img = _put_text_cn(img, f"{lbl}{tag}", (px+10, y), color, 13)
            img = _put_text_cn(img, f"{v*100:+.1f}%", (px+130, y), (220,220,220), 12)

    img = _put_text_cn(img, f"场景: {scene_name}  |  Q=关预览  托盘菜单可调阈值",
                        (10, h-26), (200,200,200), 12)
    return img


# ============ 监控状态 ============
class MonitorState:
    def __init__(self):
        self.running=True; self.paused=False; self.should_exit=False
        self.show_preview=False
        # 摄像头/识别运行时状态，托盘 tooltip 实时显示
        # 取值："starting" / "running" / "no_person" / "reconnecting" / "paused" / "exit"
        self.cam_status = "starting"
        self.stats = load_stats()
        self.cfg = load_config()
        self._panel_alive = False
        self.recalibrate_request = False

    def reload_stats_if_new_day(self):
        today = str(date.today())
        if self.stats.get("date") != today:
            save_stats(self.stats)
            self.stats = {"date":today, "monitor_sec":0, "bad_count":0, "alert_count":0}


# ============ 监控主循环 ============
def _open_camera(cfg):
    """打开摄像头并设置分辨率，失败返回 None。"""
    try:
        cap = cv2.VideoCapture(cfg["camera_index"], cv2.CAP_DSHOW)
        if not cap.isOpened():
            try: cap.release()
            except: pass
            return None
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        # 试读一帧确认真的能用
        ok, _ = cap.read()
        if not ok:
            try: cap.release()
            except: pass
            return None
        return cap
    except Exception as e:
        log(f"open camera exception: {e}")
        return None


def monitor_loop(state: MonitorState):
    cfg = state.cfg
    cap = _open_camera(cfg)
    if cap is None:
        send_notify("坐姿监督员", "❌ 摄像头打开失败，程序退出")
        state.should_exit=True; return
    pose = mp_pose.Pose(model_complexity=0, min_detection_confidence=0.5, min_tracking_confidence=0.5)

    # —— 休眠/唤醒后摄像头掉线自动重连相关状态 ——
    read_fail_streak = 0
    last_reconnect_attempt = 0.0
    reconnect_backoff = 2.0   # 初始 2s，逐次翻倍直到 30s
    reconnect_notified = False
    last_ok_read_time = time.time()
    # —— v3.0.5 假活检测：cap.read() 返回 True 但黑帧/旧帧不变的情况 ——
    # 用于检测两种"假活"：
    # 1) 连续 N 帧全部为暗帧/无变化（待机后摄像头驱动卡死）
    # 2) 长时间识别不到任何人体（valid=False > 持续秒数）→ 也强制重连一次
    last_frame_signature = None
    static_frame_streak = 0
    dark_frame_streak = 0
    last_pose_seen_time = time.time()
    last_force_reconnect = 0.0
    state.cam_status = "running"

    last_check=0
    bad_start_per_cat = {k: None for k in CAT_KEYS}
    last_alert_per_cat = {k: 0.0 for k in CAT_KEYS}
    last_save = time.time()
    started_at = time.time()
    person_first_seen = None

    calibrating = False
    calib_buffer = []
    calib_start_time = 0.0
    CALIB_DURATION = 5.0

    # 旧版本 baseline 没有肩部新字段 → 标记需要重新校准
    bl = state.cfg.get("baseline")
    if bl and "shoulder_dy_signed_norm" not in bl:
        log("old baseline detected (missing shoulder fields), will recalibrate")
        state.cfg["baseline"] = None
        save_config(state.cfg)

    if not state.cfg.get("baseline"):
        state.recalibrate_request = True

    last_results=None
    last_metrics={"valid":False, "msg":"等待识别..."}
    last_bad_cats=[]

    preview_window = "PostureGuard 实时预览"
    preview_open = False

    scene_name = SCENE_PRESETS.get(state.cfg.get("scene","laptop"), SCENE_PRESETS["laptop"])["name"]

    send_notify("坐姿监督员已启动",
                "🪑 我会默默看着你坐直 ☺ 托盘菜单可调阈值/重新校准/查看预览")
    log("monitor v3 started")

    def _check_preview_closed_by_user():
        """检测用户是否点了窗口右上角 X 关闭"""
        if not preview_open: return False
        try:
            # WND_PROP_VISIBLE: 窗口被销毁/关闭后返回 <1
            if cv2.getWindowProperty(preview_window, cv2.WND_PROP_VISIBLE) < 1:
                return True
        except cv2.error:
            return True
        return False

    def _close_preview():
        nonlocal preview_open
        if preview_open:
            try: cv2.destroyWindow(preview_window)
            except: pass
            # 多次 waitKey 让 destroy 真正生效（Windows 下需要）
            try:
                for _ in range(4): cv2.waitKey(1)
            except: pass
            preview_open = False

    try:
        while not state.should_exit:
            # —— 关闭检测：用户点 X、托盘点关闭、q 键，都在循环开头统一处理 ——
            if preview_open and _check_preview_closed_by_user():
                state.show_preview = False
            if not state.show_preview and preview_open:
                _close_preview()

            if state.paused:
                state.cam_status = "paused"
                if state.show_preview and preview_open:
                    ret,frame = cap.read()
                    if ret:
                        frame = cv2.flip(frame, 1)
                        if state.cfg.get("auto_letterbox", True):
                            frame = auto_letterbox_upper_body(frame, None, target_size=(640,480))
                        img = render_preview(frame, None, [], {"valid":False, "msg":"已暂停"},
                                              paused=True, scene_name=scene_name)
                        cv2.imshow(preview_window, img)
                        if cv2.waitKey(1) & 0xFF == ord('q'):
                            state.show_preview=False
                time.sleep(0.3); continue

            ret,frame = cap.read()
            if not ret:
                # —— 读帧失败：可能是系统休眠唤醒后摄像头掉线 ——
                read_fail_streak += 1
                idle = time.time() - last_ok_read_time
                state.cam_status = "reconnecting"
                # 连续失败 6 次（约 3 秒）或距上次成功读帧 >5s，进入重连逻辑
                if read_fail_streak >= 6 or idle > 5.0:
                    now_t = time.time()
                    if now_t - last_reconnect_attempt >= reconnect_backoff:
                        last_reconnect_attempt = now_t
                        log(f"camera read failed, try reconnect (streak={read_fail_streak}, idle={idle:.1f}s)")
                        try: cap.release()
                        except: pass
                        time.sleep(0.3)
                        new_cap = _open_camera(state.cfg)
                        if new_cap is not None:
                            cap = new_cap
                            read_fail_streak = 0
                            last_ok_read_time = time.time()
                            reconnect_backoff = 2.0
                            if reconnect_notified:
                                send_notify("坐姿监督员", "✅ 摄像头已恢复，继续盯着你坐直 🪑")
                                reconnect_notified = False
                            log("camera reconnected")
                        else:
                            # 退避：2s → 4s → 8s → 16s → 30s 封顶
                            reconnect_backoff = min(reconnect_backoff * 2, 30.0)
                            if not reconnect_notified:
                                send_notify("坐姿监督员",
                                            "⚠️ 摄像头掉线（电脑休眠？），正在自动重连中…")
                                reconnect_notified = True
                            log(f"reconnect failed, next try in {reconnect_backoff:.0f}s")
                time.sleep(0.5); continue

            # 读到帧了：重置失败计数
            if read_fail_streak > 0:
                read_fail_streak = 0
                reconnect_backoff = 2.0
            last_ok_read_time = time.time()

            # —— v3.0.5 假活检测：cap.read 成功，但帧黑/帧不变 ——
            # 仅每秒抽样检测（节省 CPU）：30 帧/秒 × 0.5s sleep 约每秒 2 次
            # 1. 暗帧：均值 < 8（接近全黑）
            # 2. 静帧：与上次签名一致（用极简哈希：4x4 缩略图灰度均值序列）
            try:
                # 暗帧
                small = cv2.resize(frame, (32, 32), interpolation=cv2.INTER_AREA)
                gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
                mean_val = float(gray.mean())
                if mean_val < 8.0:
                    dark_frame_streak += 1
                else:
                    dark_frame_streak = 0
                # 静帧签名：4x4 灰度均值数组
                sig_small = cv2.resize(gray, (4, 4), interpolation=cv2.INTER_AREA)
                sig = tuple(int(v) for v in sig_small.flatten())
                if last_frame_signature is not None and sig == last_frame_signature:
                    static_frame_streak += 1
                else:
                    static_frame_streak = 0
                last_frame_signature = sig
            except Exception:
                pass

            # 触发软重连条件（任一）：
            # a) 连续 30 帧暗（约 1 秒，~10fps 实际处理）
            # b) 连续 60 帧画面完全没变（约 2-3 秒）
            # c) 已经超过 30 秒识别不到任何人体（pose 全失），可能是黑屏导致
            now_t2 = time.time()
            no_pose_idle = now_t2 - last_pose_seen_time
            need_force_reconnect = False
            force_reason = ""
            if dark_frame_streak >= 30:
                need_force_reconnect = True; force_reason = "黑帧"
            elif static_frame_streak >= 60:
                need_force_reconnect = True; force_reason = "画面冻结"
            elif no_pose_idle > 30.0 and last_pose_seen_time > 0:
                # 仅在曾经识别到过人才做这条兜底（避免一直没人时反复重连）
                need_force_reconnect = True; force_reason = f"{int(no_pose_idle)}s 无人体识别"

            # 强制重连最低间隔 20 秒，避免狂重连
            if need_force_reconnect and (now_t2 - last_force_reconnect >= 20.0):
                last_force_reconnect = now_t2
                log(f"force reconnect camera (reason={force_reason}, dark={dark_frame_streak}, static={static_frame_streak})")
                state.cam_status = "reconnecting"
                try: cap.release()
                except: pass
                time.sleep(0.4)
                new_cap = _open_camera(state.cfg)
                if new_cap is not None:
                    cap = new_cap
                    dark_frame_streak = 0
                    static_frame_streak = 0
                    last_frame_signature = None
                    last_pose_seen_time = time.time()
                    send_notify("坐姿监督员", f"🔄 摄像头检测到{force_reason}，已自动重连")
                    log("force reconnect success")
                    state.cam_status = "running"
                else:
                    send_notify("坐姿监督员",
                                "⚠️ 摄像头疑似掉线，自动重连失败，等下次再试")
                    log("force reconnect failed")
                time.sleep(0.3); continue

            now = time.time()
            need = (now - last_check >= 1.0)
            if state.show_preview or calibrating or state.recalibrate_request:
                need = True

            if need:
                last_check = now
                frame = cv2.flip(frame, 1)
                h,w = frame.shape[:2]
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                rgb.flags.writeable = False
                results = pose.process(rgb)
                last_results = results

                feat = None
                if results.pose_landmarks:
                    feat = extract_features(results.pose_landmarks.landmark, w, h)
                    last_pose_seen_time = time.time()
                    state.cam_status = "running"
                else:
                    # 摄像头能读到帧但识别不到人 → 状态降级
                    if state.cam_status == "running":
                        state.cam_status = "no_person"

                # 重新校准请求
                if state.recalibrate_request and not calibrating:
                    calibrating = True
                    calib_buffer = []
                    calib_start_time = now
                    state.recalibrate_request = False
                    person_first_seen = None  # 校准完后冷启动重置
                    log("calibration started")

                if calibrating:
                    elapsed = now - calib_start_time
                    if feat and feat["shoulders_visible"]:
                        calib_buffer.append({
                            "shoulder_w_norm": feat["shoulder_w_norm"],
                            "neck_len_norm": feat["neck_len_norm"],
                            "nose_y_norm": feat["nose_y_norm"],
                            "ear_sho_ratio": feat["ear_sho_ratio"],
                            "shoulder_dy_signed_norm": feat["shoulder_dy_signed_norm"],
                            "sho_mid_y_norm": feat["sho_mid_y_norm"],
                        })
                    progress = min(1.0, elapsed/CALIB_DURATION)
                    last_metrics = {"valid": True, "feat": feat or {},
                                    "warn_far": (feat is None or not feat.get("shoulders_visible")),
                                    "baseline_set": False, "msg": "校准中",
                                    "raw": {}, "bad": {}, "cold_start": 0}
                    last_bad_cats = []

                    if elapsed >= CALIB_DURATION:
                        calibrating = False
                        if len(calib_buffer) >= 5:
                            keys = list(calib_buffer[0].keys())
                            bl = {k: float(np.median([s[k] for s in calib_buffer])) for k in keys}
                            bl["time"] = datetime.now().strftime("%Y-%m-%d %H:%M")
                            bl["frames"] = len(calib_buffer)
                            state.cfg["baseline"] = bl
                            save_config(state.cfg)
                            person_first_seen = now  # 重启冷启动
                            send_notify("校准完成 ✅",
                                        f"已采集 {len(calib_buffer)} 帧坐姿基线，开始监督你的坐姿啦")
                            log(f"calibration done: {bl}")
                        else:
                            send_notify("校准失败 ❌",
                                        "5 秒内没有采到足够的清晰人体，请确认\n"
                                        "1) 摄像头能看到你的双肩 2) 没被其他软件占用\n"
                                        "可以从托盘菜单再次发起校准")
                            log("calibration failed: insufficient frames")
                else:
                    # 正常监控
                    profile = state.cfg["thresholds"]
                    enabled = state.cfg.get("enabled_categories", CAT_KEYS)
                    baseline = state.cfg.get("baseline")

                    # 冷启动剩余秒数
                    if results.pose_landmarks and person_first_seen is None:
                        person_first_seen = now
                    cold_remain = 0
                    if person_first_seen is not None:
                        cs = state.cfg.get("cold_start_sec", 5)
                        cold_remain = max(0, cs - (now - person_first_seen))

                    bad_cats, metrics = analyze_pose_v3(feat, baseline, profile, enabled, cold_remain)
                    last_bad_cats = bad_cats
                    last_metrics = metrics

                    # 每类独立计时 + cooldown
                    cd = state.cfg.get("alert_cooldown_sec", 45)
                    hold = state.cfg.get("bad_hold_sec", 10)
                    bad_set = set(bad_cats)
                    for k in CAT_KEYS:
                        if k in bad_set:
                            if bad_start_per_cat[k] is None:
                                bad_start_per_cat[k] = now
                                state.stats["bad_count"] += 1
                            dur = now - bad_start_per_cat[k]
                            if dur >= hold and (now - last_alert_per_cat[k] >= cd):
                                title, msg = pick_cat_msg(k)
                                send_notify(title, msg, cat_key=k)
                                last_alert_per_cat[k] = now
                                bad_start_per_cat[k] = now  # 重置计时，但保持冷却中
                                state.stats["alert_count"] += 1
                        else:
                            bad_start_per_cat[k] = None

                    # ---- 桌宠 tick：每秒同步姿态信号 ----
                    if _PET_STATE is not None:
                        try:
                            _PET_STATE.tick(is_good=(len(bad_cats) == 0))
                        except Exception as e:
                            log(f"pet tick fail: {e}")

                # 预览
                if state.show_preview:
                    show_frame = frame
                    if state.cfg.get("auto_letterbox", True) and feat:
                        show_frame = auto_letterbox_upper_body(frame, feat, target_size=(640,480))
                        # letterbox 后骨骼坐标对不上原图了，所以只画状态条+面板，骨骼传 None
                        img = render_preview(show_frame, None, last_bad_cats, last_metrics,
                                              paused=False,
                                              calibrating=calibrating,
                                              calib_progress=(now-calib_start_time)/CALIB_DURATION if calibrating else 0,
                                              baseline_set=(state.cfg.get("baseline") is not None),
                                              scene_name=scene_name)
                    else:
                        img = render_preview(frame, results, last_bad_cats, last_metrics,
                                              paused=False,
                                              calibrating=calibrating,
                                              calib_progress=(now-calib_start_time)/CALIB_DURATION if calibrating else 0,
                                              baseline_set=(state.cfg.get("baseline") is not None),
                                              scene_name=scene_name)
                    cv2.imshow(preview_window, img)
                    preview_open = True
                    if cv2.waitKey(1) & 0xFF == ord('q'):
                        state.show_preview = False

            # 关窗判断在循环顶部已统一处理，这里保留一个兜底
            if not state.show_preview and preview_open:
                _close_preview()

            if now - last_save >= 30:
                state.stats["monitor_sec"] = int(now-started_at) + state.stats.get("monitor_sec",0)
                started_at = now
                state.reload_stats_if_new_day()
                save_stats(state.stats)
                last_save = now

            # 窗口已开但本帧没 imshow（need=False）→ 也要驱动事件循环，否则 X 按钮无响应
            if preview_open and state.show_preview:
                try: cv2.waitKey(1)
                except: pass

            time.sleep(0.02 if state.show_preview else 0.05)
    except Exception as e:
        log(f"monitor loop crash: {e}")
        send_notify("坐姿监督员异常", f"已退出：{e}")
    finally:
        try: cap.release()
        except: pass
        try: pose.close()
        except: pass
        try: cv2.destroyAllWindows()
        except: pass
        state.stats["monitor_sec"] = int(time.time()-started_at)+state.stats.get("monitor_sec",0)
        save_stats(state.stats)
        log("monitor stopped")


# ============ 托盘 ============
def make_tray_icon():
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (64,64), (255,255,255,0))
    d = ImageDraw.Draw(img)
    d.rectangle([18,12,46,22], fill=(76,175,80,255))
    d.rectangle([14,30,50,38], fill=(76,175,80,255))
    d.rectangle([18,38,22,56], fill=(76,175,80,255))
    d.rectangle([42,38,46,56], fill=(76,175,80,255))
    d.rectangle([20,22,24,30], fill=(76,175,80,255))
    d.rectangle([40,22,44,30], fill=(76,175,80,255))
    return img


def run_tray(state: MonitorState, pet_win=None):
    import pystray
    from pystray import MenuItem as Item, Menu
    icon = pystray.Icon("PostureGuard", make_tray_icon(), f"坐姿监督员 v{VERSION} - 启动中...")

    # —— v3.0.5 托盘 tooltip 动态化：根据 cam_status 实时更新 ——
    STATUS_LABEL = {
        "starting":     "启动中",
        "running":      "✅ 识别中",
        "no_person":    "👀 摄像头工作中（未识别到人）",
        "reconnecting": "🔄 摄像头掉线，重连中...",
        "paused":       "⏸ 已暂停",
        "exit":         "退出中",
    }
    def _refresh_title():
        if state.should_exit: return
        label = STATUS_LABEL.get(getattr(state, "cam_status", "running"), "运行中")
        if state.paused:
            label = "⏸ 已暂停"
        try:
            icon.title = f"坐姿监督员 v{VERSION} - {label}"
        except Exception:
            pass
    def _title_loop():
        while not state.should_exit:
            _refresh_title()
            time.sleep(1.5)
    threading.Thread(target=_title_loop, daemon=True).start()

    def on_pause(_,__):
        state.paused = not state.paused
        # title 由 _title_loop 自动刷新，这里不再写死
    def on_preview(_,__): state.show_preview = not state.show_preview
    def on_threshold(_,__):
        threading.Thread(target=show_threshold_panel, args=(state,), daemon=True).start()
    def on_recal(_,__):
        state.recalibrate_request = True
        send_notify("重新校准", "请按平时坐姿坐好，5 秒后自动采集 baseline")
    def on_stats(_,__):
        threading.Thread(target=show_stats_dialog, args=(state.stats,), daemon=True).start()
    def on_about(_,__):
        threading.Thread(target=show_about_dialog, daemon=True).start()
    def on_show_pet(_,__):
        if pet_win is not None:
            try: pet_win.show()
            except Exception as e: log(f"show pet fail: {e}")
    def on_change_pet(_,__):
        """重新选宠物：弹选宠界面，选中后无缝切换桌宠显示"""
        if _PET_STATE is None:
            return
        def _do():
            try:
                from pet.pet_picker import show_pet_picker
                animal, name = show_pet_picker()
                if animal:
                    _PET_STATE.set_animal(animal, custom_name=name, reset=True)
                    log(f"pet switched: {animal} / {name or 'default'}")
                    # 桌宠下次 update_from_state 自动刷新动物图像
                    if pet_win is not None:
                        try: pet_win.show()
                        except Exception: pass
            except Exception as e:
                log(f"change pet fail: {e}")
        threading.Thread(target=_do, daemon=True).start()
    def on_exit(_,__):
        state.should_exit = True; icon.stop()

    icon.menu = Menu(
        Item(lambda i: "▶ 恢复监控" if state.paused else "⏸ 暂停监控", on_pause),
        Item(lambda i: "🙈 关闭实时预览" if state.show_preview else "👁 打开实时预览", on_preview),
        Item("🎯 重新校准坐姿", on_recal),
        Item("🎚 阈值调节面板", on_threshold),
        Item("📊 今日统计", on_stats),
        Menu.SEPARATOR,
        Item("🐾 显示宠物", on_show_pet),
        Item("🔄 换一只宠物", on_change_pet),
        Menu.SEPARATOR,
        Item(f"ℹ 关于 / 隐私 v{VERSION}", on_about),
        Item("❌ 退出程序", on_exit),
    )
    icon.run()


# ============ 主入口 ============
def _close_pyi_splash():
    """如果是 PyInstaller --splash 打的包，关掉启动加载图。
    在普通 python 运行 / 没带 splash 打包时，pyi_splash 不存在，静默忽略。"""
    try:
        import pyi_splash  # type: ignore
        if pyi_splash.is_alive():
            pyi_splash.update_text("启动完成，正在打开…")
            pyi_splash.close()
    except Exception:
        pass


def main():
    log("="*40); log(f"PostureGuard v{VERSION} starting")
    _close_pyi_splash()
    cfg = load_config()
    if not cfg.get("configured"):
        ok = show_config_dialog(cfg)
        if not ok: log("user cancelled"); return
        cfg = load_config()

    ok,err = probe_camera(cfg["camera_index"])
    if not ok:
        log(f"camera fail: {err}")
        users = detect_camera_users()
        if users:
            hint = (
                f"{err}\n\n"
                f"★ 检测到这些程序可能正在使用摄像头：\n"
                f"   {' / '.join(users)}\n\n"
                f"请先关闭上述程序的视频/直播功能，然后重新启动坐姿监督员。\n\n"
                f"如果关闭后仍然失败，请检查：\n"
                f"1. 电脑确实有摄像头（笔记本自带或外接 USB 已插好）\n"
                f"2. Windows 设置 → 隐私 → 摄像头，允许桌面应用使用"
            )
        else:
            hint = (
                f"{err}\n\n"
                f"未检测到常见的摄像头占用程序，请确认：\n"
                f"1. 电脑有摄像头（笔记本自带或外接 USB 已插好）\n"
                f"2. 没被其他软件占用（关闭微信视频、腾讯会议、OBS 等）\n"
                f"3. Windows 设置 → 隐私 → 摄像头，允许桌面应用使用\n\n"
                f"修复后重新启动。"
            )
        show_error_dialog("坐姿监督员 - 无法启动", hint)
        return

    state = MonitorState()
    state.cfg = cfg
    state.show_preview = bool(cfg.get("show_preview", False))

    # ===== v3.1 养成系：加载/初始化桌宠 =====
    pet_state = None
    pet_win = None
    try:
        # 让 pet.* 子包能被导入（PyInstaller 打包后路径调整也兼容）
        _src_dir = os.path.dirname(os.path.abspath(__file__))
        if _src_dir not in sys.path:
            sys.path.insert(0, _src_dir)
        from pet.pet_state import PetState
        from pet.pet_window import PetWindow
        from pet.pet_picker import show_pet_picker

        pet_state = PetState.load()

        # 首启：还没选过宠物 → 弹选宠界面
        if not getattr(pet_state, "selected", False):
            log("first run: showing pet picker")
            try:
                animal, name = show_pet_picker()
            except Exception as e:
                log(f"pet picker failed: {e}")
                animal, name = None, None
            if animal:
                pet_state.set_animal(animal, custom_name=name, reset=True)
                log(f"pet picked: {animal} / {name or 'default'}")
            else:
                # 用户点了"以后再说"：先用默认猫，但不标记 selected，下次启动还会弹
                log("pet picker dismissed, using default cat (will ask again next time)")
                pet_state.animal = "cat"

        pet_win = PetWindow(pet_state)
        pet_win.start()
        # 注入到全局，send_notify 能找到它
        _set_pet_targets(pet_state, pet_win)
        log(f"pet window started: animal={pet_state.animal}, name={pet_state.name}")
    except Exception as e:
        log(f"pet init failed (continue without pet): {e}")
        pet_state = None
        pet_win = None

    t = threading.Thread(target=monitor_loop, args=(state,), daemon=True)
    t.start()
    try: run_tray(state, pet_win=pet_win)
    except Exception as e: log(f"tray crash: {e}")
    state.should_exit = True
    t.join(timeout=3)
    # 保存桌宠状态
    if pet_state is not None:
        try: pet_state.save()
        except Exception as e: log(f"pet save fail: {e}")
    if pet_win is not None:
        try: pet_win.stop()
        except Exception as e: log(f"pet stop fail: {e}")
    log("PostureGuard exited cleanly")


if __name__ == "__main__":
    main()
