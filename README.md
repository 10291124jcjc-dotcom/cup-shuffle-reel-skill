# Cup Shuffle Reel Skill (`cup-shuffle-reel`)

> **100% Procedural 60fps Stylized 3D Cup Shuffle / Shell Game Reel Generator** — Zero video-API spend, deterministic answer tracking, frame-synced arcade & foley SFX, and 4 viral visual puzzle game modes (`SPLIT BRAIN`, `THE SWITCH`, `NIGHTMARE 12`, `BACKTRACK`).
>
> **纯代码本地生成 60fps 立体猜球短视频 Skill** — 零视频模型 API 成本、100% 确定性答案追踪、帧级同步滑杯与倒计时音效，内置 4 种高互动视觉挑战模式（上下分屏双球、中途偷换球、12 杯噩梦矩阵、倒带回放）。

<p align="center">
  <img src="docs/demo_split_brain.gif" alt="Split Brain 60fps Cup Shuffle Demo" width="320" />
</p>

- **Full 60fps 1080×1920 MP4 Demo (with Audio)**: [`docs/demo_split_brain.mp4`](docs/demo_split_brain.mp4) (`28.0s`, `60fps`, `H.264/AAC`, `3.53 MB`)
- **Full 1fps Contact Sheet**: [`docs/preview_contact_sheet.jpg`](docs/preview_contact_sheet.jpg)

---

## Why This Skill Exists / 为什么做这个 Skill

Faceless visual puzzle Reels (such as `@spotquestt` style cup-shuffle challenges) regularly hit **500K–10M+ views** with **zero voiceover and zero language barrier** because:
1. Viewers cannot look away while tracking the ball(s) — driving ultra-high completion and replay rates.
2. The final 4-second guessing countdown asks viewers to comment their cup number(s) before the reveal — triggering thousands of comments.
3. **Why pure procedural code beats video generation models**: AI video models hallucinate cup identities, lose track of the ball after 3 swaps, and drop frames. This Skill mathematically tracks cup permutation states and renders crisp **60fps** cylindrical 3D shaded sprites + stereo slide SFX locally in ~45 seconds on CPU.

这类纯视觉猜球挑战短视频天然无语言门槛、完播率和评论互动极高，而 AI 视频模型一换位就会丢球、穿帮。本 Skill 用纯本地代码完成立体杯子着色、椭圆弧线换位、答案状态追踪和同步音效合成，45 秒左右即可渲染一条 60fps 成品，零视频模型费用。

---

## Included Game Modes / 内置 4 种玩法预设

| Mode | Preset Config | Mechanic / 玩法机制 |
| :--- | :--- | :--- |
| **`split_brain`** | [`examples/split_brain/config.json`](examples/split_brain/config.json) | Dual split-screen (top 3 cups + bottom 3 cups) shuffling simultaneously at progressive speed. Viewers must comment both answers (`TOP 2 · BOTTOM 1`). |
| **`the_switch`** | [`examples/the_switch/config.json`](examples/the_switch/config.json) | 5 cups arranged in a pentagon/diamond. Mid-shuffle, the cups lift and the glowing ball arcs visibly into a new cup before resuming speed. |
| **`grid`** (`nightmare_12`) | [`examples/nightmare_12/config.json`](examples/nightmare_12/config.json) | 3×4 grid of 12 glossy cups executing rapid multi-cup row/column/diagonal swaps. |
| **`backtrack`** | [`examples/backtrack/config.json`](examples/backtrack/config.json) | 6 cups arranged in a ring with a mid-game `REWIND` phase that reverses previous moves with tape-rewind audio before accelerating again. |

---

## Quick Start / 快速上手

### Option A: Use Directly as an Antigravity / Claude Code Skill

Install this repo into your workspace `.agents/skills/` directory, or simply paste this prompt to your AI coding agent:

```text
Clone https://github.com/10291124jcjc-dotcom/cup-shuffle-reel-skill into .agents/skills/cup-shuffle-reel and use the cup-shuffle-reel skill to generate a 28-second 60fps "SPLIT BRAIN" cup shuffle Reel with custom colors and seed.
```

### Option B: Run Locally via CLI

#### 1. Prerequisites
- Python 3.10+
- `ffmpeg` and `ffprobe` available in `PATH`

```bash
pip install -r requirements.txt
```

#### 2. Render Any Preset (60fps 1080×1920)

```bash
# Flagship Split Brain demo
python .agents/skills/cup-shuffle-reel/scripts/render_cups.py \
  --config examples/split_brain/config.json \
  --output out/split_brain.mp4 \
  --contact-sheet out/split_brain_sheet.jpg

# Other built-in modes
python .agents/skills/cup-shuffle-reel/scripts/render_cups.py --config examples/the_switch/config.json --output out/the_switch.mp4
python .agents/skills/cup-shuffle-reel/scripts/render_cups.py --config examples/nightmare_12/config.json --output out/nightmare_12.mp4
python .agents/skills/cup-shuffle-reel/scripts/render_cups.py --config examples/backtrack/config.json --output out/backtrack.mp4
```

#### 3. Verify Output Quality (Codec, 60fps, Audio Loudness)

```bash
python .agents/skills/cup-shuffle-reel/scripts/qa_verify.py out/split_brain.mp4
```

---

## Repository Structure / 目录结构

```text
cup-shuffle-reel-skill/
├── .agents/skills/cup-shuffle-reel/
│   ├── SKILL.md                     # Agent skill instructions & production SOP
│   ├── references/
│   │   └── level_mechanics.md       # Mode schemas, cup skins, pacing & audio design
│   └── scripts/
│       ├── cup_engine.py            # 2x-supersampled 3D shaded cup renderer & permutation engine
│       ├── cup_audio.py             # Frame-synced 44.1kHz stereo SFX & foley synthesizer
│       ├── render_cups.py           # Multi-core 60fps CLI video, contact sheet & GIF renderer
│       └── qa_verify.py             # Automated H.264/AAC, 60fps & loudness QA validator
├── examples/
│   ├── split_brain/config.json
│   ├── the_switch/config.json
│   ├── nightmare_12/config.json
│   └── backtrack/config.json
├── docs/
│   ├── demo_split_brain.mp4         # Full 60fps 1080x1920 reference output
│   ├── demo_split_brain.gif         # Auto-playing preview GIF
│   └── preview_contact_sheet.jpg    # Full 1fps frame-by-frame contact sheet
├── requirements.txt
└── LICENSE
```

---

## Visual Preview (1fps Contact Sheet)

![1fps Contact Sheet](docs/preview_contact_sheet.jpg)

---

## License

MIT License — free for personal and commercial use.
