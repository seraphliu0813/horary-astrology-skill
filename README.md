# Western Classical Horary Astrology Skill · 西方古典卜卦占星 AI 技能

> **「遇事不决，西方也有“六爻起卦”」**  
> 像周易六爻、梅花易数一样**“心念一动，一事一占”**的西方古典决策占星（Horary Astrology / 时辰占星）Agent Skill。无需出生时间，零占星基础友好引导，基于 **Swiss Ephemeris** 天文级星历引擎确定性计算**回归黄道整宫制（Whole Sign）星盘**并生成高清 **SVG 星盘图**，彻底拒绝大模型“心算星盘”幻觉。

[![License: MIT](https://img.shields.io/badge/License-MIT-amber.svg)](./LICENSE)
[![Python 3.11](https://img.shields.io/badge/uv%20%7C%20Python-3.11-blue.svg)](https://docs.astral.sh/uv/)
[![Ephemeris](https://img.shields.io/badge/Swiss%20Ephemeris-pyswisseph-purple.svg)](https://www.astro.com/swisseph/)

---

## 简介（Why Horary Astrology for Life Decisions?）

如果你习惯在生活与职场的关键路口，借助**卜卦、周易六爻、梅花易数、奇门、塔罗或占星**来做辅助决策与风险推演，却常常遇到两个痛点：
1. **门槛高、不会问**：不懂西方卜卦的提问边界，也没提前看表记录“心念闪动时间”；
2. **AI 算盘容易胡编**：普通大模型直接聊占星时，90% 会把行星度数、上升星座和入/出相位算错。

**`horary-astrology-skill`** 将 **确定性天文历法计算** 与 **17 世纪古典占星大师 William Lilly（《基督教占星学》）& John Frawley 断卦法则** 封装为开箱即用的 AI Agent Skill：
- **零基础大白话对焦**：不用背术语、不用提前记时间——自动像“拍照对焦”一样帮你把模糊焦虑转化为高价值的具体问题，默认锚定提问当下时刻与所在城市即可起卦。
- **专解五大高频生活决策**：
  - **职场求职与晋升**：面试能否拿 Offer？薪资空间如何？有没有竞争对手截胡？去 A 公司还是留原公司？
  - **感情关系与复合**：对方是认真的吗？未来 1–3 个月会有实质推进或回头复合吗？
  - **失物寻回与方位**：东西还能找回来吗？掉在高处还是低处、厨卫还是书房、哪个罗盘方位？
  - **投资买卖与商业交易**：挂单抄底能否接货获利？买房/签合同有没有隐蔽硬伤？卖方会不会降价？
  - **A / B 二选一抉择**：两条路径各自的质量、契合度与落地阻力对比。

---

## 核心特性

- **算推分离，零星历幻觉**：所有天体黄经、每日速度、精确上升点（`ASC`）/ 中天（`MC`）、回归黄道**整宫制 12 宫**、昼夜盘（Sect）、不等分迦勒底行星时（Planetary Hour）全部由 `scripts/horary_engine.py` 确定性计算。
- **古典卜卦全量动力学仿真**：
  - 默认内置 **William Lilly 尊贵体系**（托勒密界 + 多罗修斯昼夜三分主星 + 区分昼夜福点），支持 `--terms egyptian` 一键切换希腊化埃及界；
  - 自动输出先天尊贵/落陷计分、**双向接纳与互容矩阵（Reception）**、日核（Cazimi）/ 焦伤（Combust）/ 日下、留与顺逆行、四大古典恒星（大陵五、轩辕十四、角宿一、心宿二）岁差合相；
  - **60 天真实星历步进仿真**：精确捕捉双方换座前的入相位成相（Perfection）、月亮本座过去/未来相位链、月亮空亡（Void of Course）、燃烧之路、**光线传递（Translation）**、**光线收集（Collection）**、**他星阻断（Prohibition）**与**逆行退避/换座逃逸（Refranation / Evasion）**。
- **双层全球城市、大时差地区真经度与历史夏令时解析**：内置 114 个国内外高频城市离线秒查库（完整覆盖新疆、西藏等大自然时差地区重点城市，强制切换当地实际经纬度计算地方恒星时、当地平太阳时与昼夜盘，支持北京时间 `UTC+8` 与新疆时间 `UTC+6` 切换，并自动拦截仅填省名的模糊输入）；长尾城市自动回退 Open-Meteo / Nominatim + `tzfpy` 离线时区反查与 `zoneinfo` 历史夏令时换算，同时支持 `--lat --lon --tz` 纯离线传参。
- **零依赖高清矢量 SVG 星盘图**：纯 Python 标准库生成古典羊皮纸风整宫制十二宫 SVG 圆盘（含四元素着色、精确轴点指针、星体拥挤自动排斥防重叠与盘面元数据栏）。

---

## 目录结构

```text
horary-astrology-skill/
├── SKILL.md                              # Agent 主控工作流、零基础引导状态机与解盘 SOP
├── scripts/
│   └── horary_engine.py                  # PEP 723 自包含排盘、古典动力学仿真与 SVG 渲染引擎
├── resources/
│   └── cities_seed.json                  # 国内外高频城市经纬度与 IANA 时区离线种子库
├── references/
│   ├── question_framing_guide.md         # 零基础通俗引导话术、问法转化对照表、12宫与转宫法速查
│   ├── classical_rules_manual.md         # 整宫制古典裁断手册（卦前审视、尊贵接纳、成败五法、应期矩阵）
│   └── specialized_topics.md             # 感情、求职、寻物方位、买卖交易、二选一五大专项断法 SOP
└── LICENSE                               # MIT License
```

---

## 安装与使用

### 前置依赖
本技能通过 [uv](https://docs.astral.sh/uv/)（PEP 723 单文件脚本依赖管理）运行，首次调用时会自动在隔离缓存中拉取预编译的 `pyswisseph`、`tzfpy` 与 `tzdata`，无需手动创建虚拟环境或配置 C++ 编译器。

```bash
# 如尚未安装 uv：
# macOS / Linux:
curl -LsSf https://astral.sh/uv/install.sh | sh
# Windows PowerShell:
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### 作为 AI Agent Skill 安装（Antigravity / Claude Code / Cursor / Codex）

将本仓库克隆到对应 Agent 的 Skills 目录即可自动识别激活：

```bash
# 项目级使用（推荐放在项目根目录 .agents/skills/ 下）
git clone https://github.com/seraphliu0813/horary-astrology-skill.git .agents/skills/horary-astrology

# 或全局安装（以 Antigravity 全局配置为例）
git clone https://github.com/seraphliu0813/horary-astrology-skill.git ~/.gemini/config/skills/horary-astrology
```

激活后，直接用自然语言向 Agent 提问即可，例如：
- *“帮我占一卦，我上周面试的那家公司能给我发 Offer 吗？”*
- *“耳机今天在家里找不到了，帮我用西方卜卦看看还能找回来吗，大概在什么位置？”*
- *“未来三个月我和他还有机会复合吗？”*

### 独立命令行运行排盘引擎

你也可以直接通过 CLI 调用排盘脚本生成 Markdown + JSON 分析报告及 SVG 星盘图：

```bash
uv run scripts/horary_engine.py \
  --datetime "2026-12-07 14:30" \
  --city "上海" \
  --question "本次晋升评审能否顺利通过？" \
  --svg "./horary_chart.svg"
```

可选切换希腊化埃及界或显式指定经纬度：

```bash
uv run scripts/horary_engine.py \
  --datetime "2026-07-15 23:15" \
  --city "London" \
  --terms egyptian \
  --format json
```

---

## 免责声明

本工具基于西方古典占星文献（William Lilly *Christian Astrology* 等）与现代天文星历算法构建，旨在从传统文化与古典象征体系视角为日常生活决策提供启发与参考，不构成任何医疗、法律或金融投资建议。

## License

[MIT](./LICENSE)
