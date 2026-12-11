# What to do with the settings

Notes from a week of running this title through the layer on a small NVIDIA card. I did it on an
8 GB RTX 3070 at 1440p, which is roughly the worst case most people will hit, so treat the numbers
here as that card's numbers and the advice as general.

Everything below is a switch the layer already has. No patches, no mods, no guessing at values.

For a card-by-card table of the values to copy (4 GB to 16 GB and up), see `HARDWARE-SETTINGS.md`
next to this file. This one explains why; that one says what to set.

Paths are relative to your Larp folder:

```
options.ini                      read by the launcher at every start
data\<title-id>\settings.ini      the title's own settings, also editable in-game
logs\play.log                     written out when the game closes
```

Two habits worth keeping:

- Use `series-s.cmd` on cards up to about 10 GB of VRAM. `series-x.cmd` allocates bigger heaps and
  will thrash a small card.
- Change one thing per run. I burned an evening on four changes at once and then had no idea which
  one was crashing the game.

## Charts of every run (`scripts/Plot-Runs.cmd`)

The layer keeps no history: `logs\play.log` is rewritten at every start. So the tool in `scripts/`
copies the current log into `runs\<start>\` (once: a log already archived is not copied again), then
draws, per run, four panels and a summary:

    frame time over the run, with 60 and 30 fps guides
    where the frame went: CPU preparing against waiting for the card
    card memory against its budget, with the 95% line
    draw calls per frame

It needs Python 3 and nothing else (the SVG is written by hand, no libraries). Double-click
`scripts\Plot-Runs.cmd` after a session, or run `python scripts\plot-runs.py` from the Larp folder. The
result is `runs\index.html`: every run, newest first, with its medians and 1% low side by side, which is
the fastest way to see whether a change helped.

Each run folder also gets a copy of `options.ini`, `controls.ini` and every `data\*\settings.ini` as they
were for that session, so an old run can be reproduced or compared exactly, plus `summary.txt` with the
whole configuration and the numbers, and `samples.csv` for a spreadsheet. The 1% and 0.1% lows are means
of the worst five-second samples, which is what the log gives: treat them as a picture of the bad
stretches rather than a per-frame benchmark.

It archives when it runs, so a session you never plot is lost. To keep every run automatically, add this
to `launch.ps1` just after the `$env:` lines and before the game starts:

```powershell
$archiveTool = Join-Path $here 'tools\plot-runs.py'
if ((Test-Path -LiteralPath $archiveTool) -and (Test-Path -LiteralPath (Join-Path $here 'logs\play.log'))) {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) { try { & $python.Source $archiveTool --archive-only 2>$null | Out-Null } catch { } }
}
```

Then the previous session's log is saved before each new one overwrites it, and the run of the script
only draws. Each run also gets `samples.csv` (time, fps, frame ms, preparing, waiting on the card, draw
calls, busy, card memory) if you want to chart it yourself.

## If you would rather click than type

Most of this guide is written as commands because that is how I work. You can do all of it from the
mouse:

| Job | Without a terminal |
|-----|--------------------|
| Shader heap | Double-click `Fix-NVIDIA-ShaderHeap-RunAsAdmin.bat` from the `scripts` folder, accept the admin prompt, pick 1 or 2 |
| Page file | Win+R, run `SystemPropertiesPerformance.exe`, Advanced tab, Change under Virtual memory, then System managed size or a custom one |
| HAGS | Settings, System, Display, Graphics, Change default graphics settings |
| Resizable BAR | Reboot into BIOS and enable Resizable BAR plus Above 4G Decoding |
| `nvapi_cvv` and the other ini values | Right-click the file, Open with, Notepad. Most of the same switches are on the layer's F10 menu too |
| Frame generation setup | Double-click `enable-dlss-fg.cmd` in `scripts`. `revert-dlss-fg.cmd` undoes it |
| Reading the log | Close the game, then open `logs\play.log` in Notepad |

The two files worth leaving alone in Notepad are `launch.ps1` and the launcher scripts. If you do edit
`launch.ps1`, add your lines next to the other `$env:` ones and save as UTF-8, not UTF-16.

The `scripts` folder in this repo holds the enable and revert scripts in both `.cmd` and `.ps1`
form, the shader heap `.bat`, and a folder with the unlocker's `winmm.dll`. Nothing else is needed:
Streamline comes down from NVIDIA's own release page. Keep those files in the same folder as each other: the `.cmd` looks for
the `.ps1` and for `mfg\winmm.dll` beside itself, so copying only the `.cmd` somewhere else will fail
with a message about the unlocker.

## 1. Four things to fix before you tune anything

None of these are tuning. If you skip them, the layer crashes or freezes no matter what else you set.

| What | How to check | How to fix |
|------|--------------|------------|
| NVIDIA shader heap. The driver gives 512 MiB by default, which fills up once a few thousand ray-tracing and compute pipelines are loaded, and then the GPU is removed. | `bin\larp.exe nv-profile` prints the size it has now | Open PowerShell as administrator, `cd` into the package's `bin`, run `.\larp.exe nv-profile --mb 1024` on an 8 to 10 GB card, or `--mb 2048` on 12 GB and up. `scripts` has a double-click version of this: `Fix-NVIDIA-ShaderHeap-RunAsAdmin.bat` |
| Hardware-accelerated GPU scheduling (HAGS) | Settings, System, Display, Graphics, Change default graphics settings | Turn it on, then reboot |
| Resizable BAR | NVIDIA Control Panel, Help, System Information, look for "Resizable BAR" | Enable Resizable BAR and Above 4G Decoding in BIOS |
| A page file with room to grow | `Get-CimInstance Win32_PageFileUsage`, and the commit limit | Let Windows manage it, or set something around twice your RAM. In Windows: Win+R, `SystemPropertiesPerformance.exe`, Advanced, Change |

That last one looks like a leftover from 2009 and it is not. This title commits far more than the
machine has RAM, so a small page file shows up as multi-second freezes, or as an allocation failure
that kills the run. Mine was a fixed 6.6 GB on a 32 GB machine, which was not enough.

## 2. If the card has a large BAR, turn the mapping on

With Resizable BAR enabled, the driver lets the CPU address card memory. The layer uses that for the
windows of title memory it mirrors, and going through that path is much cheaper than copying over
PCIe. It is off by default, so you have to ask for it:

```ini
; data\<title-id>\settings.ini
nvapi_cvv = on
```

No terminal needed for this one: right-click `settings.ini`, Open with, Notepad. The same switch may
also be on the layer's F10 menu.

Start the game, close it, then look in `logs\play.log` for two lines:

```text
INFO larp_gpu::nvapi: NVAPI CPU-visible vidmem total_mib=<BAR size> free_mib=<free>
INFO larp_gpu::host:  card memory the CPU maps supported=true way="NVAPI CVV" cvv_mib=<BAR size>
```

`cvv_mib` should land close to your VRAM. If you get `supported=false` with no `way=` on the line,
the path is not available: either the setting is off, or your driver offers neither GPU upload heaps
nor an expanded BAR.

## 3. On a small card, everything is VRAM

Find the row nearest your card and move one step at a time from there.

| VRAM | Output | `stream_budget` | `texture_detail` | What to expect |
|------|--------|-----------------|------------------|----------------|
| 6 GB | 1080p | 2000 to 3000 | 1 level down | Textures pop in below about 2000 |
| 8 GB | 1080p | 3000 | 1 level down | Safe range for 8 GB at any resolution |
| 8 GB | 1440p | 3000 | 1 level down, 2 if the log peaks over 95% | Looks best, runs closest to the ceiling |
| 12 GB | 1440p | default (3977) | default | What Series S is actually designed for |
| 16 GB and up | 1440p or 4K | default | default | Only here is `keep_graphics_pipelines` worth turning on |

The two ways to get this wrong pull in opposite directions. Set `stream_budget` too low and the game
stops loading textures until you are nearly on top of them, so the road appears late while you drive: on
a 3070 at 1440p with a budget of 2500 the log recorded nine million refused loads a minute, with the pool
pinned at its ceiling. Set it too high and VRAM sits at 95 to 99 percent, the card stays pegged, and the
run eventually ends with `0x887A0005 device removed`.

That sets the order of the fixes: `texture_detail` first (fewer bytes per texture and no refusals),
resolution second (the biggest buffer saving for the least work), and `stream_budget` last. Never use a
budget below 2000 on a 4 or 6 GB card, or 3000 on 8 GB at 1440p.

Resolution is the cheapest VRAM you can buy. At 1440p on an 8 GB card the working set is already past
6 GB before a single texture streams in, which is why my first attempts crashed with nothing else
changed.

In `options.ini`:

```ini
frame_rate = 60
stream_budget = 3000
```

In `data\<title-id>\settings.ini`:

```ini
resolution = 2560x1440
upscaler = dlss
upscaler_mode = performance
texture_detail = 1 level down
```

## 4. Frame generation: what your card can actually do

On RTX 40 and newer, DLSS frame generation works out of the box. On an RTX 20 or 30 card the default
path asks the driver and gets `FeatureNotSupported` (`0xbad00001`) back for `nvngx_dlssg.dll`, and you
can flip all the menu switches you like without changing that answer.

There is a second backend in the layer that goes around it, and section 5 walks through setting it up.

If you do not want to chase that, the layer has its own generator which runs on any card up to 6x:

```ini
; data\<title-id>\settings.ini
frame_generator  = mvfg
frame_generation = 2x
```

Either way, frame generation needs GPU time it does not create. If the card is already at 90 percent
busy or more, you get the menu saying "3x" while the intervals between presents stay exactly equal to
the frame time. Reduce the load first and raise the multiplier after.

## 5. Step by step: DLSS frame generation on RTX 20/30

This is the setup I ended up with. It needs NVIDIA's Streamline runtime, which the package cannot ship
because it is NVIDIA's SDK, plus an unlocker that lets the DLSS-G plugin create an instance on a card
the driver would otherwise refuse.

Before you start: HAGS on (section 1), DLSS upscaling active, and a native frame rate around 30 fps or
better. Below that the generator spends more than it saves, which is exactly what happened on my card.

Step one, the Streamline runtime. There is a script that does this part for you. Without a terminal,
double-click `enable-dlss-fg.cmd` in `scripts`, answer with your Larp folder (or drag the folder onto
the .cmd) and watch the window. With a terminal, run
`enable-dlss-fg.ps1 -LarpRoot "C:\path\to\Larp"`. Either way it downloads the SDK release from
`github.com/NVIDIA-RTX/Streamline` (2.14.16 by default), copies the seven DLLs out of the archive into
`bin\streamline`, puts the unlocker in `bin\mfg`, and adds the two launcher lines below. It is safe to
run twice, and `revert-dlss-fg.cmd` undoes all of it.

If you would rather do it by hand: download the SDK from `github.com/NVIDIA-RTX/Streamline`, and in
the archive take the release build from `bin/x64/`, not the folder named `development/`. Copy these
seven files into a new `bin\streamline` folder:

```
sl.interposer.dll   sl.common.dll   sl.dlss_g.dll
sl.dlss.dll         sl.pcl.dll      sl.reflex.dll
nvngx_dlssg.dll
```

The layer looks in `bin\streamline` first, then `bin\dlss`, and takes whichever holds
`sl.interposer.dll`. `LARP_STREAMLINE_DIR` points it somewhere else if you prefer. It checks the
interposer's signature on load, and `LARP_STREAMLINE_VERIFY=0` turns that check off.

Step two, the unlocker. Its `winmm.dll` goes in `bin\mfg\winmm.dll`, or wherever `LARP_MFG_UNLOCKER_DLL`
points. Do not leave a second copy in `mods\`, or the mod loader injects the same DLL twice and you get
two menus.

Step three, the launcher. In `bin\launch.ps1`:

```powershell
$env:LARP_MFG_UNLOCKER = '1'
$env:LARP_FG_BACKEND   = 'streamline'
```

The second line is optional when the first is set and Streamline's files are present, since `larp run`
picks the backend itself. I set it anyway so the log states plainly which path ran.

Step four, the settings. The generator has to be DLSS or nothing asks for DLSS-G:

```ini
; data\<title-id>\settings.ini
upscaler         = dlss
frame_generator  = dlss
frame_generation = 2x
```

Step five, launch `series-s.cmd`, play a minute, close the game, and open `logs\play.log` in Notepad.
On a working setup you should find this sequence:

```text
mods:   MFG Unlocker loaded (Backspace opens its menu) path=...\bin\mfg\winmm.dll
slfg:   frame generation: Streamline backend asked for (LARP_FG_BACKEND=streamline)
slfg:   Streamline: DLSS Frame Generation is supported on this GPU requirements="OS ..., driver ..."
slfg:   Streamline loaded (manual hooking, no downloads) library=...\bin\streamline\sl.interposer.dll
slfg:   Streamline: the direct queue was made through the device proxy (frame generation)
slfg:   Streamline: our swap chain is Streamline's proxy; DLSS Frame Generation runs on its presents
slfg:   Streamline: DLSS Frame Generation switched on=true times=2 code=0 result="ok"
dlss:   frame generation by DLSS available: at most N generated to each frame of the title (Mx)
```

That last line is the one to look for. Normally on my card it read `frame generation by DLSS not
there: ... FeatureNotSupported ... 0xbad00001`. When it changes to "available", the unlocker is doing
its job.

Step six, and this is the part people skip: check whether it pays. Compare two numbers from the same
session. `times between presents ... median` should be about half the frame time at 2x, or a third at
3x. If presents come out at roughly the frame time, DLSS-G is creating frames and not landing them, and
you are paying the GPU cost for nothing. In my measured run the frame was 52.4 ms and the present
median came out at 48.9 ms, so the honest answer was "not worth it here".

Things that will bite you along the way:

- The layer warns at load that on RTX 20/30, quote, "the unlocker's NGX detours often make larp's DLSS
  upscaler fail with 0xBAD00004". If the image degrades or upscaling stops working, move the upscaler
  to FSR and keep frame generation going.
- `Streamline: Frame rate over 100.00ms, reseting frame timer` in the log means the base frame is too
  slow for the generator. Fix the base frame rate first.
- To undo all of it: comment out those two launcher lines, set `frame_generator = mvfg`, and delete
  `bin\streamline` if you want the space back.

## 6. keep_graphics_pipelines: leave it off below 64 GB

This one keeps warmed pipeline blobs in system RAM instead of releasing them. The setting's own text
says to enable it only on machines with 64 GB of RAM, and I can confirm the reason. On my 32 GB
machine with a modest page file it pushed system commit to 31 GB of a 39 GB limit within two minutes
of loading, and the layer warned about it twice:

```text
resident graphics pipelines: Windows commit headroom is low
```

Switched off, the pipelines sit in `cache\pipelines` and the hot ones live in the OS file cache
anyway. You pay a disk read now and then, not frame rate.

```ini
; data\<title-id>\settings.ini
keep_graphics_pipelines = off
```

## 7. When it crashes: what to change first

Almost every `0x887A0005` on a card under 12 GB is memory. Read the last
`card's own in use NNNN MB of a budget of NNNN MB` line before the crash and do the arithmetic:

- **94 percent or more of the budget**: you are out of VRAM. Section 3's table is the fix, in this order:
  `texture_detail` one level down, then resolution one step, then `stream_budget` - and never below the
  floor in section 3, because a starved budget trades a crash for a texture pop and a refusal storm.
- **under 90 percent**: memory is not your problem. Go to the checklist further down.

Three runs on an 8 GB RTX 3070 with the same build, to show what the knobs are worth:

| Run | VRAM peak | Frame time | Result |
|-----|-----------|------------|--------|
| 1440p, full texture detail, FG 2x | 7225 of 7080 MB (102%) | 54 ms median | crashed |
| 1440p, full detail, FG 5x | 7307 of 7125 MB (103%) | up to 149 ms, `preparing` 44 ms | crashed, 7 fps dips |
| 1080p, FG 2x, budget 2000 MB | 4968 of 7250 MB (69%) | 42 ms median | survived, textures popped early |

That middle row is the one people fall into: raising the multiplier looks free in the menu and it is not.
Every step above 2x costs another full-size present buffer, and on 8 GB they are the difference between
93 and 103 percent.

### The crash checklist

Stop at the first line that fixes the run; changing two things at once wastes the run.

1. **Shader heap**, per section 1. Check what `nv-profile` prints rather than trusting that you set it.
2. `set LARP_D3D12_DRED=1` and reproduce. It changes nothing about the crash, but the report then names
   the command and the faulting address. If it says no list was in flight and no page fault, the device
   died outside the layer's command lists, which points at capacity or the driver rather than at a
   particular draw.
3. **Read the VRAM line** as above, and act on section 3.
4. Search the log for `commit headroom`. Low headroom means the page file from section 1, not VRAM.
5. `set LARP_BYTE_VIEWS=0`, and if that does not do it, `set LARP_SHADER_REPLACE=0`. One at a time.
6. If it still dies below 90 percent VRAM, remove any frame generation you added. The unlocker and
   Streamline hook a card that NVIDIA does not officially support for it, so that is the next suspect,
   and section 5's revert script takes it back out cleanly.

### The other symptoms, and what they actually mean

Hiccups and frame drops get blamed on the translator far more often than they deserve. These four lines
tell you which of the three causes you have, and none of them is fixed by a faster shader cache:

| Log line | What it means | What to change |
|----------|---------------|----------------|
| `card's own in use ... ` at 94 percent or more, and `the card about 45% busy` on the worst frames | the card is idle while the title evicts and re-fetches textures | `texture_detail` down, `stream_budget` down |
| `Reflex: ... sleeps before a game tick ... 30 ms on average` | the card is 30 ms behind, so the driver is deliberately holding the game back | settings, not Reflex |
| `dlfgPresent ... Frame rate over 100.00ms, reseting frame timer` | the native frame time is too slow for the generator to build on | FG down to 2x or off. Frame generation cannot raise a slow base rate |
| `preparing` above about 20 ms while busy stays under 70 percent | per-frame cost is spent on memory management, not on drawing | the same VRAM fixes |
| `WARN resident graphics pipelines ... commit headroom is low` | system RAM and page file, not VRAM | section 1, and `keep_graphics_pipelines = off` |
| `frame generation by DLSS not there: ... 0xbad00001` | the layer is still on the default path, or Streamline's files are missing | section 5, or use MVFG |

The pattern behind most of these: when the card is genuinely busy at 90 to 100 percent and slow, only
resolution, texture detail and the stream budget move the number. When it is slow at 45 percent busy,
something is waiting on memory, and the same three settings are still the answer, just for a different
reason. Frame generation moves neither.

## 8. Things that waste your time

Deleting `cache\` to chase a crash does not fix a device removal. It only costs you a full pipeline
rebuild.

Running two frame generators at once does not work. A Streamline DLSS-G session and the layer's own
MVFG are alternatives, so pick one for the run.

Pushing 1440p with full texture detail on 8 GB and then blaming the translator gets you nowhere. The
card runs out of memory before the first car drives past.

Pairing `series-x.cmd` with a 6 to 8 GB card is the same mistake in a different form.

Changing four settings between runs and then reporting "it crashed" makes the log useless. One change,
one run.

Raising the frame generation multiplier to 5x or 6x on an 8 GB card does not raise the frame rate. It
adds buffers until the budget goes over, and then it dips to single digits and takes the device with it.

Judging a fix by whether it "feels smoother" in one run tells you nothing. Note the VRAM peak and the
median frame time, and compare the next run against those two numbers.

## 9. Reading the log

`logs\play.log` gets flushed when the game exits, so close the game before you open the file in
Notepad. If you read it
while the game is running you will see a small file and assume nothing happened.

| Line | What it means |
|------|---------------|
| `card memory the CPU maps supported=true way="NVAPI CVV"` | The large-BAR path is in use |
| `card's own in use NNNN MB of a budget of NNNN MB` | VRAM pressure, sampled about once a second |
| `the card about 97% busy` | GPU-bound. Settings are your limit here, not the translator |
| `times between presents ... median` | Compare it against the frame time. Equal values mean nothing is being generated |
| `slfg: Streamline backend asked for` | The backend from section 5 is active |
| `slfg: DLSS Frame Generation switched on=true ... result="ok"` | DLSS-G created an instance |
| `frame generation by DLSS not there: ... 0xbad00001` | Still on the default path, or Streamline's files are missing |
| `streamed memory: NNNN refusals of NNNN MB in all ...` | the title asking for more than the stream budget allows; millions a minute means the budget is starving the world |
| `WARN resident graphics pipelines ... commit headroom is low` | Page file too small, or keep-graphics-pipelines still on |
| `ERROR host GPU device removed ... 0x887A0005` | See section 7 |

## 10. What to expect

A card under 12 GB will not match Series X at 1440p, and no setting changes that. The realistic target
is a run that does not crash, textures that arrive before you reach them, and a frame rate the card can
hold. When the card reports 90 to 100 percent busy, it is out of headroom, and only resolution, texture
detail or the stream budget will move the number. Frame generation will not, however it is configured.
