# The hardware guide: what to set on your card

This is the short version: find your card's memory below, copy the block, play. The reasoning, the
crash triage and the log decoder live in `README.md` next to it; this file assumes that one
exists and only answers "which values, for my hardware".

Every number marked as measured below comes from a run that is kept and drawn: `scripts/Plot-Runs.cmd` archives
each session into `runs/<start>/` with its settings, a chart and a CSV, so any claim here can be
checked against the session it came from.

Three rules first, because they are worth more than every number below:

- **The card's own memory is the whole game.** Not its speed, not its shader count. Every setting here
  is chosen to keep "card's own in use" under about 93% of "a budget of" in `logs\play.log`.
- **Never set the frame generation multiplier above what its row says.** Each step adds a full-size
  picture buffer, and on a card that is already at 95% the step is what crashes it.
- **Do not fix memory by starving the stream budget.** A budget the world cannot live in makes the
  title ask for the same texture millions of times a minute (section 5). Take memory from
  `texture_detail` and from resolution first.

## 1. Read your card in thirty seconds

Press **F9** in game (the panel shows the VRAM row), or read the memory line in `logs\play.log`:

    card memory, the system's count: the card's own in use 7026 MB of a budget of 7080 MB

The second number is your working ceiling, and it is smaller than what the box says: a "12 GB" card
reports about 11,200 MB there, an "8 GB" about 7,100. Use the panel's number, not the sticker.

You also need three facts about the machine, not the card:

    Win+R -> dxdiag              DirectX version (must be 12) and the driver date
    GPU-Z or the driver panel    Resizable BAR: Enabled / Disabled
    Settings > System > About    installed RAM (32 GB or more matters, see section 2)

## 2. The settings that are not in the menu

Do these once, before tuning anything. The `scripts` folder in this repo has the helpers.

| What | Why | How |
|------|-----|-----|
| Shader heap 1024 MB | The layer's own pipeline cache needs a heap of its own; the default is too small on 8 GB cards | Double-click `Fix-NVIDIA-ShaderHeap-RunAsAdmin.bat`, choose 1 (or 2 on 12 GB and up) |
| Page file at least 8 GB, growing to 32-64 GB | Commit headroom warnings and mid-session stalls | See `README.md` section 1; 64 GB max is safe when the drive has room |
| Hardware-accelerated GPU scheduling (HAGS) on | Frame generation and Reflex need it | Settings > System > Display > Graphics > Change default graphics settings |
| Resizable BAR on | Worth 5-15% on this title, and DLSS-G wants it | BIOS: Resizable BAR + Above 4G Decoding |
| `keep_graphics_pipelines = off` under 64 GB RAM | It held 31 GB of 39 GB commit on a 32 GB box and did not help | `data\<title-id>\settings.ini` |

## 3. Pick your row

Values are for 1080p unless the row says otherwise. Frame generation is the multiplier and the
generator together; "2x DLSS" means `frame_generation = 2x` and `frame_generator = dlss`.

| Card memory | Resolution | Upscaler + mode | Sharpening | Frame generation | Texture detail | Stream budget |
|-------------|-----------|-----------------|-----------|------------------|----------------|---------------|
| 4 GB (GTX 1650, RX 6400) | 1920x1080 | FSR, balanced | 0.3 | off | 2 levels down | 2000 |
| 6 GB (RTX 2060, 3050, RX 5600 XT) | 1920x1080 | DLSS/FSR, balanced | 0.3 | off, or 2x MVFG if the log stays under 90% | 1 level down | 2000-3000 |
| 8 GB at 1080p (3060 Ti, 4060, RX 6600) | 1920x1080 | DLSS/FSR, quality | 0.3-0.5 | 2x DLSS or 2x MVFG | 1 level down | 3000 |
| 8 GB at 1440p (3070, 4060 Ti, RX 7600) | 2560x1440 | DLSS/FSR, performance | 0.5 | 2x DLSS, and only if the log stays under 95% | 1-2 levels down | 3000 |
| 10-12 GB (3080 12G, 4070, 6700 XT) | 2560x1440 | DLSS/FSR, quality | 0.5 | 2x, 3x if the log lets you | full | 4000 or default |
| 16 GB and up (4080, 7800 XT) | 2560x1440 or 3840x2160 | DLSS/FSR, quality | 0.5 | 3x-4x | full | default (the title's own) |

Notes that matter more than the table:

- **AMD and Intel cards**: `upscaler = fsr`. On RDNA4 and Arc, FSR 4 is what loads; elsewhere FSR 3.1.
  Never set `upscaler = dlss` on a non-NVIDIA card.
- **RTX 20-series (Turing)**: DLSS frame generation is not supported by the driver. Use
  `frame_generator = mvfg` (the layer's own, any card) or leave frame generation off.
- **RTX 30-series**: DLSS frame generation works only through the Streamline route (section 5 of
  `README.md`); the driver alone refuses it. Above 2x on 8 GB it is a crash, not a gain.
- **8 GB + 1440p is the edge case this guide is really about.** Measured on a 3070: at 1440p with
  full textures the card sits at 102% of budget and ends in a device removal; at 1080p it sits at 69%.

## 4. Frame generation, honestly

It generates pictures between the frames the world actually draws. It cannot make a slow frame fast: if
the base rate is under about 30 fps, the generator has nothing to build on, and you get the stutter plus
the memory cost.

| Your card | What to expect | What to set |
|-----------|----------------|-------------|
| under 6 GB | nothing good | `frame_generation = off` |
| 6-8 GB, 1080p | 2x helps when the world runs above 30 fps | `2x` + `dlss` (30-series via Streamline) or `mvfg` |
| 8 GB, 1440p | marginal, memory-bound | `2x` at most, texture detail down one level |
| 12 GB and up | 2x-3x is comfortable | `3x` + `dlss` |
| 16 GB and up | 4x and beyond on a fast card | `4x` + `dlss` |

Check the result in the log rather than by eye:

    grep "times between presents" logs/play.log | tail -1

If the present median is not clearly below the frame time, generation is not paying and the multiplier
is only costing memory.

Measured on a 3070 at 1080p with the same settings, two runs back to back:

| Frame generation | fps median | 1% low | card memory peak | card busy |
|------------------|-----------|--------|------------------|-----------|
| off | 20.6 | 11.9 | 109% of budget | 96% |
| 2x | 18.8 | 16.8 | 90% of budget | 89% |

Read that carefully, because it is the opposite of what the multiplier promises. Turning it on **lowers**
the average by nearly two frames and **raises** the worst stretches by five, and it takes the card off its
memory ceiling. If you bought frame generation for the number in the top corner, turn it off. If you
bought it for the dips, leave it at 2x and do not go higher.

## 5. The refusal storm (why a tiny stream budget backfires)

The stream budget caps how much of the world's textures and models live on the card at once. Lower it
and you save memory, but the title does not stop asking: it re-requests what it cannot keep. When the
budget is far below what the scene wants, the log fills with this, once a minute:

    streamed memory: 9124267 refusals of 2963710.6 MB in all for the title's budget ... in use 2389.9 MB
    of a 2500.0 MB budget, asked for at launch

Read that literally: nine million refused loads in a minute, with the pool pinned at 100% of its budget.
Measured on a 3070 at 1440p with `stream_budget = 2500`, ten of eleven samples showed between 5 and 19
million refusals a minute. That is the "textures only appear when I am on top of them" complaint, and it
is also part of the frame-time spikes, because every refusal is work the title repeats.

How to read it:

| Refusals a minute | Meaning | Do |
|-------------------|---------|-----|
| under a few thousand | healthy: the pool is doing its job | nothing |
| tens of thousands | tight but workable | consider one level of texture detail back up |
| millions | the budget is starving the world | raise it, and cut `texture_detail` instead |

So the order of memory fixes is: **`texture_detail` first** (fewer bytes per texture, no refusals),
**resolution second** (the biggest buffer saving for the least work), **`stream_budget` last**, and never
below 2000 on 4 GB or 3000 on 8 GB at 1440p.

## 6. Copy-paste blocks

Put the settings block in `data\<title-id>\settings.ini` and the options block in `options.ini` at the
package root, with the game closed. Back the files up first; the game rewrites them from the menu.

The frame-rate cap is one of 30, 40 or 60: that is the title's own list, and 60 is what a 60 Hz or
variable-refresh monitor wants. Leave the line out where you do not want a cap.

### 4 GB

```ini
resolution = 1920x1080
upscaler = fsr
upscaler_mode = balanced
upscaler_sharpening = 0.3
frame_generation = off
texture_detail = 2 levels down
motion_blur = off
```

```ini
stream_budget = 2000
frame_rate = 30
```

### 6 GB

```ini
resolution = 1920x1080
upscaler = dlss
upscaler_mode = balanced
upscaler_sharpening = 0.3
frame_generation = 2x
frame_generator = mvfg
texture_detail = 1 level down
motion_blur = off
```

```ini
stream_budget = 2000
frame_rate = 60
```

### 8 GB at 1080p

```ini
resolution = 1920x1080
upscaler = dlss
upscaler_mode = quality
upscaler_sharpening = 0.4
frame_generation = 2x
frame_generator = dlss
texture_detail = 1 level down
motion_blur = off
```

```ini
stream_budget = 3000
frame_rate = 60
```

### 8 GB at 1440p (the 3070 case)

```ini
resolution = 2560x1440
upscaler = dlss
upscaler_mode = performance
upscaler_sharpening = 0.5
frame_generation = 2x
frame_generator = dlss
texture_detail = 1 level down
motion_blur = off
```

```ini
stream_budget = 3000
frame_rate = 60
```

If the log shows over 95% of budget with that, change one thing: `texture_detail = 2 levels down`. If it
is still over, drop to the 1080p block. Do not lower the stream budget below 3000 here, and do not raise
the multiplier to compensate; both make it worse.

### 12 GB and up

```ini
resolution = 2560x1440
upscaler = dlss
upscaler_mode = quality
upscaler_sharpening = 0.5
frame_generation = 3x
frame_generator = dlss
texture_detail = full
```

```ini
stream_budget = 4000
frame_rate = 60
```

### 16 GB and up

```ini
resolution = 2560x1440
upscaler = dlss
upscaler_mode = quality
upscaler_sharpening = 0.5
frame_generation = 4x
frame_generator = dlss
texture_detail = full
```

```ini
frame_rate = 60
```

On a card with room, leave `stream_budget` out entirely: the layer then works the budget out from the
card (a third of the process budget under 10 GB, the title's own above it).

## 7. The title's own quality settings

These are the game's settings, exposed through the same ini. The layer lists them as untested, which
means it does not verify them; they are worth using anyway, because they cost real GPU time:

```ini
directional_shadow_quality = medium
local_shadow_quality = medium
global_illumination_quality = medium
reflection_quality = medium
volumetrics_quality = medium
```

Values are `low`, `medium`, `high`, `ultra`. On 4-8 GB, start everything at `medium` and raise one row
at a time if the frame time has room. Shadows and global illumination are the two that cost the most;
reflections are the one people notice most when lowered.

## 8. If it crashes anyway

Four checks, in this order, all in `logs\play.log`:

    grep "card's own in use" logs/play.log | tail -3       # 94% or more of budget = memory
    grep "times between presents" logs/play.log | tail -1  # compare with the frame time
    grep "preparing" logs/play.log | tail -3               # above ~20 ms = evicting and re-fetching
    grep "commit headroom" logs/play.log | tail -3         # low = page file, not VRAM

At 94% or more of budget, the fix is one of three, in this order: `texture_detail` one level down,
resolution down one step, then `stream_budget` down to no lower than the section 3 row. Below 90%, memory
is not your problem and the ladder in `README.md` section 7 applies.

A `0x887A0005` crash with the card under 90% and no `preparing` spike is not a settings problem, whatever
your multiplier is. Collect it with `set LARP_D3D12_DRED=1` and file it; changing settings will not
fix it.

## 9. What each setting costs visually

| Setting | Lower it and you lose | Lower it and you gain |
|---------|----------------------|----------------------|
| `resolution` | a softer picture everywhere | the largest memory and frame-time win available |
| `upscaler_mode` | quality to performance: more shimmer on thin geometry, softer distant detail | 20-40% frame time per step |
| `upscaler_sharpening` | crispness on edges | a full-screen pass, about 1 ms |
| `frame_generation` | smoothness between frames | memory for extra picture buffers |
| `texture_detail` | fine detail up close; distance barely changes | about a quarter off the nearest textures per level, with no refusals |
| `stream_budget` | textures arriving later than you reach them, and a refusal storm | memory, but at the cost in section 5 |
| shadow/lighting quality | contrast and depth in interiors and at night | a lot of frame time |

## 10. Measuring whether it worked

One run, ten minutes, the same route. Note these four numbers before and after:

    grep "card's own in use" logs/play.log | tail -1
    grep " ms/frame" logs/play.log | awk '{for(i=1;i<=NF;i++) if ($i=="ms/frame") print $(i-1)}' | sort -n | awk '{a[NR]=$1} END {print "median", a[int(NR/2)], "ms"}'
    grep "refusals" logs/play.log | tail -1
    grep -c "ERROR" logs/play.log

The first under 93%, the third under a few thousand, and the fourth at zero is the goal. Frame time
moving a little one way or the other is noise compared to not crashing.

## 11. What the runs actually showed

Everything here is from one machine - RTX 3070 8 GB, Windows 10, 32 GB RAM, larp v1.3.0 - and every row
is a session kept in `runs\` with its own chart and settings file. Routes differ, so compare rows within
a group, not across groups.

The crash runs, before the memory work:

| Run | VRAM peak | Frame time | Result |
|-----|-----------|------------|--------|
| 1440p, full textures, FG 2x | 7225 of 7080 MB (102%) | 54 ms median | crashed |
| 1440p, full textures, FG 5x | 7307 of 7125 MB (103%) | up to 149 ms | crashed, 7 fps dips |
| 1080p, FG 2x, budget 2000 | 4968 of 7250 MB (69%) | 42 ms median | survived, textures popped |

The refusal storm, which is a memory finding rather than a crash one:

| Run | Budget | Refusals | What it looked like |
|-----|--------|----------|---------------------|
| 1440p, budget 2500 | pinned at 2500 MB | 5 to 19 million a minute | textures appearing only up close, stutter |

The two runs that set the ceiling on this card, both 1080p, DLSS balanced, shadows and particles low:

| Run | Frame generation | fps median | 1% low | draws | VRAM peak | card busy |
|-----|------------------|-----------|--------|-------|-----------|-----------|
| `20261211T0152` | off | 20.6 | 11.9 | 6540 | 109% | 96% |
| `20261211T0209` | 2x | 18.8 | 16.8 | 6249 | 90% | 89% |

What those two rows say, in order of how much they matter:

- **The card is the ceiling, not a setting.** 96% busy and 6,540 draws per frame at 20 fps means the time
  is spent drawing the title's own frame. Nothing in the layer, and no memory setting, moves that number
  much. The honest expectation on 8 GB is the low-to-mid twenties.
- **Draw calls, not pixels, are what the dips are made of.** Every slow frame in every session had more
  draws than the median: 6,500 to 7,100 in traffic and among buildings, against 4,800 in open road. The
  quality rows in section 7 are the only lever that touches draws, which is why they are there.
- **Frame generation trades average for consistency.** See section 4. It is worth having for the low, not
  for the top number, and only at 2x.
- **Texture detail does nothing for frame rate.** It is memory, and on this card it is the difference
  between running at 109% of budget and running at 90%, which is the difference between spikes and none.
- **`stream_budget` below what the world wants costs more than it saves.** Section 5.

Every row in section 3 other than the 8 GB ones is a starting point from those measurements and from the
setting descriptions, not a benchmark. Treat it as a place to start, and let the log decide.
