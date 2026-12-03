---
name: cup-shuffle-reel
description: >-
  End-to-end pure-code 60fps production pipeline for viral faceless Shell Game / Cup Shuffle
  visual puzzle Reels (1080x1920 vertical, 60fps, 25–30s, @spotquestt style). Pre-renders
  2x-supersampled 3D cylindrical normal-shaded cup sprites (chevron, stripes, checker, crown,
  glossy solo) and glowing specular balls, runs deterministic progressive-speed elliptical swaps
  across 4 modes (split_brain, grid, the_switch, backtrack), and synthesizes frame-synced
  tabletop sliding whooshes, countdown beeps, rising guess-timer ticks, and win fanfare — 100%
  locally in Python with zero video-API fees.
---

# Cup Shuffle Reel — 60fps Visual Tracking Puzzle Pipeline

Turn **any JSON puzzle level config** (`SPLIT BRAIN`, `THE SWITCH`, `NIGHTMARE 12`, `BACKTRACK`, or custom grids/skins) into a viral, comment-driving **1080×1920 (60fps, H.264 + AAC)** shell-game puzzle Reel — **100% locally in pure Python, zero AI video spend, ~25 seconds render time**.

---

## Why This Format Drives Massive Retention & Comments

1. **Silky 60 FPS Tracking**: Fast cup swaps blur at 30fps. Rendering natively at **60fps** keeps every curved swap readable *just* long enough to hook the viewer's eyes for 20+ seconds straight.
2. **Progressive Flow Acceleration**: Swaps begin gently (`~0.80s` per move) so viewers lock in confidently, then ramp down to `~0.30s` per move — triggering 2× rewatches when they lose track near the end.
3. **Guaranteed Mathematical Truth**: The cup permutation engine tracks every swap, rewind, and ball switch deterministically — making it mathematically impossible to reveal the wrong cup.
4. **High-Comment Guess Hook**: A 4-second rising-pitch countdown timer (`TOP? BOTTOM? / Comment both numbers`) followed by a crisp color-coded reveal (`TOP 2 · BOTTOM 1 / Did you get it?`) drives huge comment volume.

---

## Mandatory 4-Step Production Workflow

### Step 1: Choose Level Mode, Cup Skin & Twist
Consult `references/level_mechanics.md` or start from one of the 4 included JSON presets in `examples/`:
- **`split_brain`**: Dual vertical split-screen tracking 2 independent glowing balls simultaneously (`examples/split_brain/config.json`).
- **`grid`**: Full-screen high-count grids (`2x4` Ultra, `3x3` Hardcore, `4x3` 12-cup Nightmare — `examples/nightmare_12/config.json`).
- **`the_switch`** (`twist: "the_switch"`): Mid-shuffle glowing ball visibly arcs and jumps to a different cup (`examples/the_switch/config.json`).
- **`backtrack`** (`twist: "backtrack"`): Mid-shuffle `<< REWIND` replays the last 3 swaps backwards with tape-rewind audio (`examples/backtrack/config.json`).
- **Built-in 3D Cup Skins (`skin`)**: `"chevron"`, `"stripes"`, `"checker"`, `"crown"`, `"solid_gloss"`.

### Step 2: Fast 1-Second 8-Keyframe Visual QA
Always run `--keyframes-only` first (~1 second) to verify zero title/cup overlap, centered countdown digits, and crisp contrast:

```bash
python .agents/skills/cup-shuffle-reel/scripts/render_cups.py \
  --config examples/<level>/config.json \
  --out examples/<level>/build/preview.mp4 \
  --keyframes-only
```

### Step 3: Full 60 FPS Multi-Core 1080p Render + Synced Arcade/Foley Audio (~25s)

```bash
python .agents/skills/cup-shuffle-reel/scripts/render_cups.py \
  --config examples/<level>/config.json \
  --out examples/<level>/build/<level>_60fps.mp4 \
  --sheet examples/<level>/build/qa_full_sheet.jpg \
  --gif examples/<level>/build/preview.gif
```

### Step 4: Automated Stream, 60fps & Loudness QA Verification

```bash
python .agents/skills/cup-shuffle-reel/scripts/qa_verify.py \
  examples/<level>/build/<level>_60fps.mp4
```

Confirm `RESULT: PASSED (0 errors)` (`1080×1920`, `60fps`, `H.264 High / yuv420p`, `AAC 44.1kHz stereo`, RMS `-22` to `-12 dBFS`, zero clipping) before publishing.
