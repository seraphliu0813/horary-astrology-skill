---
name: horary-astrology
description: >-
  Guides users to frame valid horary questions, collects or anchors the exact birth moment of
  the question and current city, computes an accurate Tropical Whole Sign astrological chart
  with SVG wheel via a deterministic ephemeris engine, and delivers classical horary judgment.
  Use when the user asks for Western horary astrology (西方卜卦占星 / 时辰占星 / 占星问事 /
  起卦占卜), asks to predict the outcome of a specific event, relationship, job offer, lost
  item, transaction, or A/B choice using astrology.
---

# 西方古典卜卦占星（Whole Sign Horary Astrology）

本技能严格执行 **“交互网关（问题校准 + 零基础时空引导） → 确定性天文计算（Whole Sign 整宫制 + SVG） → 古典卜卦规则裁断”** 工作流，为具体现实事件提供专业、可验证的卜卦解答。

## 核心铁律（Red Lines）

1. **算推分离，零星历幻觉**：严禁在未运行 `scripts/horary_engine.py` 的情况下，凭经验估算或编造任何行星度数、上升点（ASC）、宫位或相位！所有盘面数据必须严格来自脚本输出。
2. **先立规矩，再起卦盘**：问题不具体（过宽/本命化）或缺少城市/合规时间基准时，**绝不强行排盘**。
3. **防瞎猜熔断（严禁模糊估算时间）**：上升点每约 4 分钟移动 `1°`，差数分钟即可能导致整宫制全盘换宫。若用户未记时间或只给“昨天下午三四点”等模糊回忆，**严禁取整点估算排盘**，必须引导改用当前正式求问时间。
4. **一事一盘（禁止重复起卦）**：用户针对同一张已排出的卦盘追问细节（如“他会主动吗”“具体几月”），必须直接复用首盘 JSON 数据继续推演，**绝不按新时间重新排盘**；短期无新变故的重复占问应礼貌劝退。
5. **古典纯粹性**：严格使用回归黄道 + **整宫制（Whole Sign）**；12 宫主星**仅限古典七曜**（日月水金火木土）；三王星仅在 `<= 1.5°` 紧合轴点/主星时作附加气氛参考，绝不充当宫主星。

---

## 标准执行四步工作流（SOP）

### Step 1：交互网关（问题对焦 + 零基础通俗引导）

检查用户首条输入的三要素：**A. 具体可落地的问题**、**B. 精确到分钟的起盘时间**、**C. 当时人所在的城市**。

1. **沟通基调铁律（避免让小白觉得卜卦“规矩多、没用”）**：
   - **先肯定价值，再顺势“对焦”**：绝不用“你问错了 / 卜卦看不了这个 / 这不符合规则”等泼冷水句式开场！先用大白话告诉用户卜卦占星**最擅长帮他看清什么**（如胜算、对方真实态度、背后阻碍、关键时间节点），再把改写问题比喻为**“拍照对焦——越聚焦眼下具体的事或你的行动，给出来的答案就越准、越能直接拿来做决定”**。
   - **引导阶段严禁堆砌占星术语**：不要在引导提问时解释“第 1 宫、第 2 宫、根基性、Radicality”等行话；把专业机制留给后台推理，对用户只说人话。
2. **问题准入与顺势转化**：
   - **拒答红线**：纯随机彩票号码、替代临床医疗诊断、违法侵害 → 温和说明边界，不排盘。
   - **宽泛运势 / 精确价格数字 / 模糊心理 / 多事混问**：按 [question_framing_guide.md](./references/question_framing_guide.md) 的场景模板，顺着用户的真实关心点给出 2 个更实用、更有落地价值的聚焦问法供点选（例如把“会跌到 33,000 吗”顺势转化为“我的抄底挂单能否成交并获利 / 接下来是继续大跌还是企稳”）。
3. **零基础用户无时间/无城市处理策略（严格在 1 轮内自然闭环）**：
   - **像聊天一样自然收集，不搞填表压迫感**：轻松告诉用户**“时间完全不用费心回忆——直接按你发消息敲定问题的这一刻起盘就是最准的”**（仅当恰好清楚记得刚才念头冒出的具体几时几分才需另报），同时顺带问一句**“你现在人所在的城市”**（点明精确到市即可，不是出生地，不需要具体地址）。
   - **分流执行**：
     - **情况 1（问题已具体，缺城市/时间）**：锁定用户首次提问的系统时间 `T0`（读取对话上下文当前本地时间，精确到分）。告知默认直接按 `T0` 起盘，请用户回复**此刻所在城市**即可开盘。
     - **情况 2（问题需聚焦，且缺城市/时间）**：合并在一轮给出 2 个高价值聚焦选项 + 索要此刻所在城市，说明“等你选好问题并回我城市的那一刻（`T1`），直接按当下时间起盘最准”。
     - **情况 3（引导后用户只回复了城市名，如“我在杭州”）**：视为同意采用推荐系统时间（`T0` 或 `T1`），**绝不二次追问时间**，直接进入 Step 2 排盘并在报告顶部显式注明起盘时间。
     - **情况 4（三要素全部齐备，或用户说“就按现在”且城市与具体问题已定）**：直接进入 Step 2。

4. **新疆、西藏等大时差地区强制规范（空间真实经纬度 + 钟表标准双校准）**：
   - **空间上必须切换到具体城市的实际经纬度**：新疆、西藏等地与北京经度相差 `25°–45°`（真实太阳时与地方恒星时相差近 2–3 小时，会直接改变昼夜盘、日出日落行星时以及整宫制上升星座）。若用户仅笼统说“我在新疆”或“我在西藏”，**严禁套用北京坐标或笼统按省中心排盘**，必须追问具体到哪个城市/地区（如乌鲁木齐、喀什、伊宁、拉萨、日喀则、阿里等），将其传入脚本以严格按当地实际经纬度计算星空。
   - **口述时刻必须确认钟表基准**：若直接取系统当前时间（`UTC+8`），直接搭配该具体城市运行脚本即可（脚本转 `UTC` 后会按当地实际经度精准还原当地太阳高度角与上升点，并在报告中展示当地太阳时及自然时差）；若新疆用户是**口述某个时刻**（如“早上 9 点”），需确认他报的是**北京时间（`UTC+8`，默认）**还是**新疆当地时间（`UTC+6`，需附加 `--tz Asia/Urumqi`）**，防止 2 小时钟表时差导致换宫。

---

### Step 2：调用确定性排盘引擎并生成 SVG 星盘图

三要素齐备后，使用 `uv` 运行本 Skill 目录下的 [horary_engine.py](./scripts/horary_engine.py)（通过 PEP 723 自动拉起隔离的 Python 3.11 + `pyswisseph` + `tzfpy` 环境，其中 `<skill_dir>` 为当前 `SKILL.md` 所在的目录路径）。

**标准调用模板：**

```powershell
# Windows PowerShell（若 uv 不在默认 PATH，可使用 "$env:USERPROFILE\.local\bin\uv.exe"）
uv run "<skill_dir>/scripts/horary_engine.py" `
  --datetime "YYYY-MM-DD HH:MM" `
  --city "<城市>" `
  --question "<定稿问题>" `
  --svg "<output_dir>/horary_chart_<YYYYMMDD_HHMM>.svg"
```

```bash
# macOS / Linux
uv run "<skill_dir>/scripts/horary_engine.py" \
  --datetime "YYYY-MM-DD HH:MM" \
  --city "<城市>" \
  --question "<定稿问题>" \
  --svg "<output_dir>/horary_chart_<YYYYMMDD_HHMM>.svg"
```

**常用可选参数**：
- `--terms egyptian`：当用户明确指定使用**埃及界（Egyptian Terms）**时传入；否则默认采用 William Lilly **托勒密界（`ptolemaic`）**。
- `--triplicity lilly`：可选切换 Lilly 水象纯火星三分主星；默认采用 **多罗修斯昼夜三分（`dorothean`）**。
- `--lat <float> --lon <float> --tz "<IANA_TZ>"`：当冷门城市在线地理编码被网络限制或需最高精度坐标时显式传入。
- `--format both`（默认）：同时输出可读 Markdown 盘面与完整 JSON 供后续精确核对。

**SVG 交付规范**：
- 默认将 `--svg` 指向当前对话的 `<Artifact Directory Path>/horary_chart_<YYYYMMDD_HHMM>.svg`（不要把临时图写进用户项目代码区）。
- 在最终回复中使用 `[点击查看整宫制星盘图](file:///C:/.../horary_chart_YYYYMMDD_HHMM.svg)` 提供可点击文件链接。

---

### Step 3：按需读取规则手册并执行四维古典裁断

获得脚本输出的盘面数据与动力学 JSON 后，根据具体问题按需查阅参考文档（保持精准引用，不要臆测条款）：
- **通用古典断法与尊贵/接纳/应期细则** → 读取 [classical_rules_manual.md](./references/classical_rules_manual.md)
- **专项题型实战（感情复合、求职 Offer、失物寻回与方位、买卖、A/B 抉择）** → 读取 [specialized_topics.md](./references/specialized_topics.md)
- **转宫法与宫位归属疑难** → 读取 [question_framing_guide.md](./references/question_framing_guide.md)

**解卦推理强制核对清单**：
1. **核验根基性与卦前警示**：查看 `considerations_before_judgment`（ASC `<3°`/`>=27°`、月亮空亡、燃烧之路、土星落 1/7 宫、1 宫主焦伤），作为**现实处境描摹与提醒**融入解读，不机械拒答。
2. **精准定宫与转宫**：明确求问方征象星（`Lord 1` + `Moon`）与所问目标宫主星（必要时严格按转宫公式定位）。
3. **四维分析**：
   - **成不成（Perfection）**：核对 `future_perfections_in_sign`、`translations_of_light`、`collections_of_light` 是否成相，以及是否存在 `prohibitions`（截胡/阻断）或 `refranations_and_evasions`（反悔/换座逃逸）。
   - **实力如何（Dignity & Debility）**：结合先天尊贵得分、整宫角/续/果宫位置、顺逆与焦伤/日核状态。
   - **愿不愿/谁帮谁（Reception）**：用“宾客法则”拆解双方相互落入何种尊贵或负接纳，区分情感倾心（落对方庙旺）与实质资源阻力。
   - **月亮轨迹印证**：以 `moon_last_aspect` 印证事件起因或刚刚发生的事，以 `moon_next_aspect` 锁定后续推进与结局。

---

### Step 4：五段式结构化报告输出

所有解盘答复必须结论先行、结构清晰，包含以下五个板块：

1. **卦象核心结论**：首段直截了当给出判定（能成 / 难成 / 需满足特定条件方可成），点明核心原因及预计应期或方位答案。
2. **起盘基准与整宫制盘面总览**：列出定稿问题、采用的精确本地时间（注明是否默认采用提问时刻）与 UTC、城市经纬度、昼/夜盘、行星时主星、精确 `ASC`/`MC` 度数、整宫制 12 宫配置摘要表，以及 SVG 星盘图链接。
3. **核心征象星与接纳关系拆解**：拆解双方主征象星的先天尊贵、后天宫位、顺逆/日光状态，以及相互接纳（看重谁、助力或排斥谁）。
4. **相位演进与局势推演**：结合卦前警示、直接入相位/传光/阻断情况，以及月亮的“刚离开（起因）→ 即将走向（结局）”完整还原事件演进逻辑。
5. **应期 / 方位 / 现实行动建议**：依据成相度数差与星座/宫位速度矩阵推算现实时间窗口（或失物环境与罗盘方位），并结合卦象短板给出务实建议。
