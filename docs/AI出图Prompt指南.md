# 🎨 AI 出图指南 · 坐姿监督员桌宠美术（v3.1）

> 我（开发）已经把代码层全部接好了。**你只要按本指南出图，丢进对应目录，软件自动加载，不需要改任何代码。**

---

## 一、目录结构（已建好）

```
posture_guard/src/pet/assets/
├── cat/      # 橘猫
├── corgi/    # 柯基
├── panda/    # 熊猫
├── fox/      # 小狐狸
├── rabbit/   # 兔子
├── hamster/  # 仓鼠
├── koala/    # 考拉
└── penguin/  # 企鹅
```

每只动物目录下需要 **5 张图**，文件名固定：

| 文件名 | 含义 | 触发场景 |
|---|---|---|
| `happy.png` | 大笑 / 撒娇 | 用户连续 60s 坐姿良好 |
| `calm.png`  | 平静 / 待机 | 默认状态、选宠卡片图 |
| `worried.png` | 担心 / 疑惑 | 用户姿势刚开始变差（<5s）|
| `sad.png`   | 难过 / 哭哭 | 用户姿势超时被提醒、HP<50% |
| `angry.png` | 生气 / 嘟嘴 | HP<20% 或长期不良姿态（可选） |

**最少出 2 张就能跑**：`calm.png` + `sad.png`（其余会自动 fallback 到 calm）。

---

## 二、技术规格（必须遵守）

| 项 | 规格 |
|---|---|
| **格式** | PNG，必须带 alpha 透明通道 |
| **尺寸** | 160×160 像素（宽=高） |
| **背景** | 透明（不要白底！） |
| **主体占比** | 动物占画面 70-80%（不要太小） |
| **构图** | 正面或微 3/4 侧，半身（头+上半身），居中 |
| **风格** | 统一风格，8 只动物看起来像一个系列 |

⚠️ **风格统一极其重要**——所有 40 张图要用同一套 Prompt 模板出，不然 8 只动物像是从不同游戏里拼出来的。

---

## 三、统一风格 Prompt 模板（复制就能用）

### 推荐风格关键词（任选其一，全套统一）

**A. 3D 皮克斯风（推荐⭐）**
> 软萌、有立体感、商业级质感，像《疯狂动物城》

```
3D rendered chibi {animal}, Pixar style, kawaii, soft lighting,
big round eyes, fluffy texture, pastel colors, expression: {emotion},
centered composition, half body portrait, transparent background, PNG
```

**B. 卡通贴纸风**
> 扁平、可爱、像微信表情包

```
cute cartoon sticker of chibi {animal}, flat illustration,
thick outline, bright pastel colors, expression: {emotion},
centered, transparent background, PNG, kawaii style
```

**C. 黏土公仔风**
> 像 Sanrio 旗下的 Cinnamoroll、Pompompurin

```
clay model chibi {animal}, plasticine texture, soft matte surface,
big shiny eyes, expression: {emotion}, studio lighting,
centered, transparent background
```

**默认选 A（3D 皮克斯）**——同样的关键词能让 8 只动物保持一致质感。

---

## 四、每只动物 × 每个表情的 Prompt（直接复制）

### 1. 🐱 橘猫 cat

| 表情 | Prompt |
|---|---|
| calm | `3D rendered chibi orange tabby cat, Pixar style, kawaii, big round green eyes, fluffy orange fur with stripes, calm peaceful expression, sitting upright, half body, transparent background` |
| happy | `... orange tabby cat ..., HAPPY expression, eyes closed smiling, tongue slightly out, paws raised, ...` |
| worried | `... orange tabby cat ..., WORRIED expression, eyebrows raised, slightly tilted head, small open mouth, ...` |
| sad | `... orange tabby cat ..., SAD CRYING expression, tears in eyes, drooping ears, mouth turned down, ...` |
| angry | `... orange tabby cat ..., ANGRY pouting expression, puffed cheeks, eyebrows frowning, ...` |

### 2. 🐶 柯基 corgi

| 表情 | Prompt |
|---|---|
| calm | `3D rendered chibi corgi puppy, Pixar style, kawaii, big round eyes, fluffy orange and white fur, short legs, calm peaceful expression, sitting upright, half body, transparent background` |
| happy | `... corgi puppy ..., HAPPY expression, tongue out smiling, ears perked up, joyful, ...` |
| worried | `... corgi puppy ..., WORRIED expression, ears slightly down, head tilted, ...` |
| sad | `... corgi puppy ..., SAD CRYING expression, tears in eyes, ears flat down, drooping, ...` |
| angry | `... corgi puppy ..., ANGRY expression, puffed cheeks, frowning, ...` |

### 3. 🐼 熊猫 panda

| 表情 | Prompt |
|---|---|
| calm | `3D rendered chibi panda bear, Pixar style, kawaii, big round black eye patches, fluffy black and white fur, round belly, calm peaceful expression, sitting upright, half body, transparent background` |
| happy | `... panda ..., HAPPY expression, eyes closed in joyful smile, paws raised, ...` |
| worried | `... panda ..., WORRIED expression, raised eyebrows, slightly open mouth, ...` |
| sad | `... panda ..., SAD CRYING expression, big tears, mouth turned down, ...` |
| angry | `... panda ..., ANGRY expression, puffed cheeks, eyebrows frowning, ...` |

### 4. 🦊 小狐狸 fox

| 表情 | Prompt |
|---|---|
| calm | `3D rendered chibi fox, Pixar style, kawaii, big round eyes, fluffy orange fur with white belly and tail tip, pointed ears, calm peaceful expression, sitting upright, half body, transparent background` |
| happy | `... fox ..., HAPPY mischievous grin, eyes squinting in joy, ...` |
| worried | `... fox ..., WORRIED expression, ears slightly back, head tilted, ...` |
| sad | `... fox ..., SAD CRYING expression, tears in eyes, ears drooping, ...` |
| angry | `... fox ..., ANGRY expression, puffed cheeks, ears back, frowning, ...` |

### 5. 🐰 兔子 rabbit

| 表情 | Prompt |
|---|---|
| calm | `3D rendered chibi white rabbit, Pixar style, kawaii, big round pink eyes, long fluffy ears, soft white fur, calm peaceful expression, sitting upright, half body, transparent background` |
| happy | `... rabbit ..., HAPPY expression, big smile, ears perked up, paws raised, ...` |
| worried | `... rabbit ..., WORRIED expression, one ear down, head tilted, ...` |
| sad | `... rabbit ..., SAD CRYING expression, tears in eyes, ears drooping, ...` |
| angry | `... rabbit ..., ANGRY expression, puffed cheeks, frowning, ears back, ...` |

### 6. 🐹 仓鼠 hamster

| 表情 | Prompt |
|---|---|
| calm | `3D rendered chibi golden hamster, Pixar style, kawaii, big round black eyes, round chubby body, soft golden fur, tiny pink paws, calm peaceful expression, sitting upright, half body, transparent background` |
| happy | `... hamster ..., HAPPY expression, cheeks full of food, joyful smile, ...` |
| worried | `... hamster ..., WORRIED expression, raised eyebrows, head tilted, ...` |
| sad | `... hamster ..., SAD CRYING expression, big tears in eyes, mouth quivering, ...` |
| angry | `... hamster ..., ANGRY expression, puffed cheeks, frowning, ...` |

### 7. 🐨 考拉 koala

| 表情 | Prompt |
|---|---|
| calm | `3D rendered chibi koala, Pixar style, kawaii, big round black nose, fluffy gray fur, big round ears, droopy sleepy eyes, calm peaceful expression, sitting upright, half body, transparent background` |
| happy | `... koala ..., HAPPY expression, eyes closed in lazy smile, ...` |
| worried | `... koala ..., WORRIED expression, eyes opened wider than usual, ...` |
| sad | `... koala ..., SAD CRYING expression, tears in eyes, ears drooping, ...` |
| angry | `... koala ..., grumpy ANGRY expression, frowning, ears back, ...` |

### 8. 🐧 企鹅 penguin

| 表情 | Prompt |
|---|---|
| calm | `3D rendered chibi penguin chick, Pixar style, kawaii, big round eyes, fluffy black and white feathers, orange beak and feet, calm peaceful expression, standing upright, half body, transparent background` |
| happy | `... penguin chick ..., HAPPY expression, flippers raised, joyful smile, ...` |
| worried | `... penguin chick ..., WORRIED expression, raised eyebrows, slightly tilted head, ...` |
| sad | `... penguin chick ..., SAD CRYING expression, tears in eyes, mouth quivering, ...` |
| angry | `... penguin chick ..., ANGRY expression, puffed cheeks, flippers crossed, frowning, ...` |

---

## 五、出图工具推荐（按性价比排序）

### 1️⃣ 即梦 AI（jimeng.jianying.com）— 推荐⭐⭐⭐
- 免费（每天送积分够出 30+ 张）
- 中文 Prompt 也能读懂
- 出图速度快、风格统一性好
- **直接复制上面 Prompt 粘进去即可**

### 2️⃣ 可灵 AI（klingai.com）— 推荐⭐⭐
- 免费试用，质感好
- 适合追求质量

### 3️⃣ Midjourney — 不推荐（要梯子 + 付费）
- 质量最高但成本最高
- 如果懂英文 Prompt 可以试

### 4️⃣ Stable Diffusion 本地（懂技术再用）
- 完全免费、可控性强
- 推荐 lora 模型："Pixar Style"、"Chibi Pet"

---

## 六、操作流程（出一只动物的完整流程）

以橘猫为例：

1. 打开**即梦 AI**
2. 复制橘猫 `calm` 的 Prompt
3. 设置画面比例为 **1:1**（正方形）
4. 生成 4 张，选最好看的一张
5. **抠图**（即梦自带"去除背景"功能，或用 https://www.remove.bg/）
6. 调整尺寸到 **160×160**（用 https://www.iloveimg.com/zh-cn/resize-image 或 PS）
7. 保存为 `calm.png`，放到 `posture_guard/src/pet/assets/cat/calm.png`
8. 重复出 `happy / worried / sad / angry` 共 5 张
9. 重启程序 → 立刻看到效果

**一只动物 5 张约 15-20 分钟**（含抠图+缩放），8 只共 2-3 小时能搞完。

---

## 七、最低成本路径（要赶时间的话）

如果你今晚想立刻看到效果，最少只要这样：

1. **只先出 1 只动物，每只 2 张**（calm + sad）= 2 张图
2. 比如先出橘猫 → 软件首启选橘猫 → 直接看完整交互
3. 之后再补其他动物

代码已经做了 fallback：
- 没有 PNG → 自动用 emoji 占位
- 没有对应表情 → fallback 到 calm.png
- 没有 calm.png → fallback 到 emoji

所以**任何时候出几张就生效几张**，不会因为图不全跑不起来。

---

## 八、出图踩坑提醒

❌ **不要做的**：
- 给动物加文字、对话框、礼物盒等元素 → 软件自己有气泡，画面会乱
- 用四足站立全身像 → 桌宠窗只有 220×320，全身像看不清
- 出图带阴影背景 → 没透明的话窗口会有白边
- 把表情画得太微妙 → "开心 vs 平静"必须明显能看出区别

✅ **要做的**：
- 8 只动物所有 Prompt **开头格式完全一致**（保证风格统一）
- 抠图后**预览一下**透明背景在白底/黑底上是否都干净
- `calm.png` 优先做好（选宠卡片用它，最显眼）

---

## 九、做完之后告诉我

把图全部丢进对应目录后，跟我说一声"图出完了"，我帮你：
1. 跑一遍程序验证显示效果
2. 调整 emoji 字号 / 图像缩放（如果图不是 160×160）
3. 如果某个动物的表情区分度不够，告诉你怎么改 Prompt

**接下来你只要打开即梦开始出图就行了。**
