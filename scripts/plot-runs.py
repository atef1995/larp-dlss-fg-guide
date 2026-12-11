#!/usr/bin/env python3
"""Turn each run's play.log into a picture and a one-page summary.

The layer keeps no history: logs/play.log is rewritten every start. So this
script first copies the current log into runs/<start>/play.log, then reads
every run it finds there and writes, per run:

    runs/<start>/run.svg       four panels: frame time, where the time went,
                               card memory against its budget, draws and busy
    runs/<start>/summary.txt   the run's settings and its numbers
    runs/index.html            every run, newest first, with the settings
                               so two runs can be compared at a glance

No dependencies: the SVG is written by hand, so any Python 3 runs this.

Usage (from the Larp folder):
    python tools/plot-runs.py            archive the current log, then plot all
    python tools/plot-runs.py --no-archive      plot what is already archived
    python tools/plot-runs.py --archive-only    just keep the current log (the
                                                launcher calls this at start)
"""

import html
import os
import re
import shutil
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LOG = os.path.join(ROOT, "logs", "play.log")
RUNS = os.path.join(ROOT, "runs")

TS = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)")
ANSI = re.compile(r"\x1b\[[0-9;]*m")
FRAME = re.compile(
    r"([\d.]+) fps, ([\d.]+) ms/frame \(([\d.]+) ms preparing[^;]*; "
    r"([\d.]+) ms on the GPU; ([\d.]+) ms copying back"
)
DRAWS = re.compile(r"([\d.]+) draws/frame")
BUSY = re.compile(r"the card about (\d+)% busy")
VRAM = re.compile(r"in use (\d+) MB of a budget of (\d+) MB")
PRESENTS = re.compile(r"times between presents over (\d+) frames: shortest ([\d.]+) ms, median ([\d.]+)")
REFUSALS = re.compile(r"streamed memory: (\d+) refusals of ([\d.]+) MB")
SETTINGS = re.compile(r"options set: (.+?)(?:; fixed by the environment: (.+))?$")


def parse_settings(line):
    m = SETTINGS.search(line)
    if not m:
        return {}
    out = {}
    for part in m.group(1).split(","):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip()] = v.strip()
    if m.group(2):
        for part in m.group(2).split(","):
            if "=" in part:
                k, v = part.split("=", 1)
                out[k.strip() + " (env)"] = v.strip()
    return out


def parse(path):
    frames, settings, presents, refusals, budget = [], {}, [], [], None
    vram_series = []
    with open(path, "rb") as fh:
        text = fh.read().decode("utf-8", "replace")
    for line in text.splitlines():
        line = ANSI.sub("", line)
        ts = TS.match(line)
        if "options set:" in line and not settings:
            settings = parse_settings(line)
        m = FRAME.search(line)
        if m and ts:
            d = DRAWS.search(line)
            b = BUSY.search(line)
            frames.append({
                "t": ts.group(1)[11:],
                "fps": float(m.group(1)),
                "ms": float(m.group(2)),
                "prep": float(m.group(3)),
                "gpu": float(m.group(4)),
                "back": float(m.group(5)),
                "draws": float(d.group(1)) if d else 0.0,
                "busy": int(b.group(1)) if b else None,
            })
            continue
        m = VRAM.search(line)
        if m and ts:
            if budget is None:
                budget = (int(m.group(1)), int(m.group(2)))
            vram_series.append(int(m.group(1)))
        m = PRESENTS.search(line)
        if m and ts:
            presents.append({"t": ts.group(1)[11:], "n": int(m.group(1)), "median": float(m.group(3))})
        m = REFUSALS.search(line)
        if m and ts:
            refusals.append({"t": ts.group(1)[11:], "n": int(m.group(1)), "mb": float(m.group(2))})
    return {
        "name": os.path.basename(os.path.dirname(path)),
        "settings": settings,
        "frames": frames,
        "presents": presents,
        "refusals": refusals,
        "vram": budget,
        "vram_series": vram_series,
    }


def stats(run):
    f = [x for x in run["frames"] if x["draws"] > 3000] or run["frames"]
    if not f:
        return {}
    fps = sorted(x["fps"] for x in f)
    ms = sorted(x["ms"] for x in f)

    def low_fps(fraction):
        # The samples are 5 s averages, so this is the mean of the worst
        # (fraction) of them: a snapshot of the bad stretches, not the
        # worst (fraction) of individual frames. Never fewer than three.
        take = max(3, int(round(len(ms) * fraction)))
        take = min(take, len(ms))
        return sum(1000.0 / m for m in ms[-take:]) / take, take

    out = {
        "samples": len(run["frames"]),
        "gameplay": len(f),
        "fps_med": fps[len(fps) // 2],
        "fps_p5": fps[max(0, int(len(fps) * 0.05))],
        "fps_min": fps[0],
        "fps_max": fps[-1],
        "ms_med": ms[len(ms) // 2],
        "ms_p99": ms[min(len(ms) - 1, int(len(ms) * 0.99))],
        "fps_1pct_low": low_fps(0.01)[0],
        "fps_1pct_n": low_fps(0.01)[1],
        "fps_01pct_low": low_fps(0.001)[0],
        "fps_01pct_n": low_fps(0.001)[1],
        "worst_window": 1000.0 / ms[-1],
        "gpu_med": sorted(x["gpu"] for x in f)[len(f) // 2],
        "prep_med": sorted(x["prep"] for x in f)[len(f) // 2],
        "draws_med": sorted(x["draws"] for x in f)[len(f) // 2],
        "busy_med": sorted(x["busy"] for x in f if x["busy"] is not None)[len([x for x in f if x["busy"] is not None]) // 2] if any(x["busy"] is not None for x in f) else None,
    }
    series = [v for v in run.get("vram_series", []) if v > 0]
    if series and run["vram"]:
        used = sorted(series)
        out["vram_used"] = used[len(used) // 2]
        out["vram_max"] = used[-1]
        out["vram_budget"] = run["vram"][1]
        out["vram_pct"] = 100.0 * out["vram_max"] / max(1, out["vram_budget"])
    if run["refusals"]:
        out["refusals_med"] = sorted(r["n"] for r in run["refusals"])[len(run["refusals"]) // 2]
    if run["presents"]:
        out["present_med"] = sorted(p["median"] for p in run["presents"])[len(run["presents"]) // 2]
    return out


# --- a very small SVG chart writer -------------------------------------------

W, PAD_L, PAD_R = 1000, 70, 190
H_PANEL, GAP, TOP = 150, 44, 66


def esc(s):
    return html.escape(str(s), quote=True)


def p95(values):
    v = sorted(values)
    return v[min(len(v) - 1, int(len(v) * 0.95))] if v else 0.0


def panel(series, x_max, y_max, title, unit, y_fmt="{:.0f}", lines=(), clip_note=0):
    """series: list of (label, color, [(x, y)...]); lines: [(value, label, dash)]"""
    out = []
    h = H_PANEL
    x = lambda i: PAD_L + (W - PAD_L - PAD_R) * (i / max(1, x_max - 1))
    y = lambda v: h - 28 - (h - 58) * (v / max(0.001, y_max))
    out.append(f'<text x="{PAD_L}" y="20" class="ttl">{esc(title)}</text>')
    # grid
    for step in range(0, 5):
        v = y_max * step / 4
        out.append(f'<line x1="{PAD_L}" y1="{y(v):.1f}" x2="{W-PAD_R}" y2="{y(v):.1f}" class="grid"/>')
        out.append(f'<text x="{PAD_L-8}" y="{y(v)+4:.1f}" class="ax" text-anchor="end">{esc(y_fmt.format(v))}</text>')
    for value, label, dash in lines:
        if value <= y_max:
            out.append(f'<line x1="{PAD_L}" y1="{y(value):.1f}" x2="{W-PAD_R}" y2="{y(value):.1f}" class="mark" stroke-dasharray="{dash}"/>')
            out.append(f'<text x="{W-PAD_R+6}" y="{y(value)+4:.1f}" class="mk">{esc(label)}</text>')
    for label, color, pts in series:
        if not pts:
            continue
        path = " ".join(f"{x(i):.1f},{y(min(v, y_max)):.1f}" for i, v in pts)
        out.append(f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="1.4" stroke-linejoin="round"/>')
    out.append(f'<text x="{W-PAD_R+6}" y="20" class="ax">{esc(unit)}</text>')
    if clip_note:
        out.append(f'<text x="{PAD_L}" y="34" class="mk">{clip_note} above this scale (drawn at the top edge)</text>')
    # legend
    lx = PAD_L + 8
    for label, color, _ in series:
        out.append(f'<rect x="{lx}" y="{h-20}" width="10" height="3" fill="{color}"/>')
        out.append(f'<text x="{lx+14}" y="{h-14}" class="ax">{esc(label)}</text>')
        lx += 22 + 7 * len(label)
    return "".join(out)


def svg(run):
    f = run["frames"]
    if not f:
        return None
    s = stats(run)
    n = len(f)
    ms_top = max(60.0, p95([x["ms"] for x in f]) * 1.3)
    spikes = sum(1 for x in f if x["ms"] > ms_top)
    panels = [
        panel([("frame time ms", "#1f77b4", [(i, x["ms"]) for i, x in enumerate(f)])],
              n, ms_top, "Frame time (lower is better)", "ms",
              lines=[(16.7, "60 fps", "4 3"), (33.3, "30 fps", "4 3")],
              clip_note=f"{spikes} spike(s)"),
        panel([("waiting on the GPU", "#d62728", [(i, x["gpu"]) for i, x in enumerate(f)]),
               ("preparing (CPU)", "#2ca02c", [(i, x["prep"]) for i, x in enumerate(f)])],
              n, max(20.0, p95([x["gpu"] for x in f]) * 1.3, p95([x["prep"] for x in f]) * 1.3),
              "Where the frame went (0 = the thread never waited for the card)", "ms"),
        panel([("card in use", "#9467bd", [(i, x["ms"] * 0 + 0) for i, x in enumerate(f)])] if False else [],
              n, 1, "Card memory", "MB"),
        panel([("draws/frame", "#ff7f0e", [(i, x["draws"]) for i, x in enumerate(f)])],
              n, max(1000.0, p95([x["draws"] for x in f]) * 1.15), "Draw calls per frame", "draws"),
    ]
    # panel 3 from the per-frame VRAM series, if the log carries one per sample
    vram = [(i, v) for i, v in enumerate(run.get("vram_series", [])) if i < n]
    if vram:
        panels[2] = panel([("in use", "#9467bd", vram)],
                          n, max(1.0, (run["vram"][1] if run["vram"] else 8000) * 1.02),
                          f"Card memory (budget {run['vram'][1]} MB)" if run["vram"] else "Card memory", "MB",
                          lines=[((run["vram"][1] if run["vram"] else 8000) * 0.95, "95% of budget", "4 3")] if run["vram"] else ())
    body = []
    ty = TOP
    for p in panels:
        body.append(f'<g transform="translate(0,{ty})">{p}</g>')
        ty += H_PANEL + GAP
    height = ty + 40
    rows = "".join(
        f'<text x="20" y="{height-14 + 0}" class="ax"></text>'
    )
    head = "".join(
        f'<text x="20" y="{24 + 18*i}" class="hd">{esc(k)}: <tspan class="hv">{esc(v)}</tspan></text>'
        for i, (k, v) in enumerate(list(run["settings"].items())[:3])
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" viewBox="0 0 {W} {height}">
<style>
 .bg {{ fill:#ffffff }} .ttl {{ font:600 13px Segoe UI,sans-serif; fill:#111 }}
 .ax {{ font:11px Segoe UI,sans-serif; fill:#666 }} .mk {{ font:10px Segoe UI,sans-serif; fill:#999 }}
 .hd {{ font:11px Segoe UI,sans-serif; fill:#888 }} .hv {{ fill:#222 }}
 .grid {{ stroke:#e8e8e8; stroke-width:1 }} .mark {{ stroke:#bbbbbb; stroke-width:1 }}
</style>
<rect class="bg" width="100%" height="100%"/>
{head}{rows}{''.join(body)}
</svg>'''


def summary(run):
    s = stats(run)
    lines = [f"run {run['name']}", ""]
    for k in sorted(run["settings"]):
        lines.append(f"  {k:34s} {run['settings'][k]}")
    folder = os.path.join(RUNS, run["name"])
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if name.endswith(".ini"):
            lines += ["", f"settings in {name} (as they were for this session)"]
            for k, v in read_ini(os.path.join(folder, name)).items():
                lines.append(f"  {k:34s} {v}")
    lines += ["", "numbers"]
    if s:
        lines.append(f"  samples            {s['samples']} ({s['gameplay']} in game)")
        lines.append(f"  fps                median {s['fps_med']:.1f}  p5 {s['fps_p5']:.1f}  min {s['fps_min']:.1f}  max {s['fps_max']:.1f}")
        lines.append(f"  1% low             {s['fps_1pct_low']:.1f} fps   (mean of the worst {s['fps_1pct_n']} five-second samples)")
        lines.append(f"  0.1% low           {s['fps_01pct_low']:.1f} fps   (mean of the worst {s['fps_01pct_n']})")
        lines.append(f"  frame time         median {s['ms_med']:.1f} ms  p99 {s['ms_p99']:.1f} ms")
        lines.append(f"  on the GPU         median {s['gpu_med']:.1f} ms")
        lines.append(f"  preparing (CPU)    median {s['prep_med']:.1f} ms")
        lines.append(f"  draws/frame        median {s['draws_med']:.0f}")
        if s.get("busy_med") is not None:
            lines.append(f"  card busy          median {s['busy_med']}%")
        if "vram_used" in s:
            lines.append(f"  card memory        median {s['vram_used']} MB, peak {s['vram_max']} MB of {s['vram_budget']} MB ({s['vram_pct']:.0f}% at peak)")
        if "present_med" in s:
            lines.append(f"  presents           median {s['present_med']:.1f} ms")
        if "refusals_med" in s:
            lines.append(f"  refusals           median {s['refusals_med']} a line")
    return "\n".join(lines) + "\n"


def digest(path):
    import hashlib

    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ini_files():
    """The files that say how this session was configured, by path."""
    names = []
    for leaf in ("options.ini", "controls.ini"):
        path = os.path.join(ROOT, leaf)
        if os.path.isfile(path):
            names.append(path)
    data = os.path.join(ROOT, "data")
    if os.path.isdir(data):
        for name in sorted(os.listdir(data)):
            path = os.path.join(data, name, "settings.ini")
            if os.path.isfile(path):
                names.append(path)
    return names


def keep_settings(dest):
    """Copy the ini files beside the archived log: settings.ini says how the
    title was set up, and without it an old run cannot be reproduced."""
    for src in ini_files():
        leaf = os.path.relpath(src, ROOT).replace(os.sep, "_")
        shutil.copy2(src, os.path.join(dest, leaf))


def read_ini(path):
    out = {}
    with open(path, "rb") as fh:
        text = fh.read().decode("utf-8-sig", "replace")
    for line in text.splitlines():
        line = line.split(";")[0].split("#")[0].strip()
        if "=" in line and not line.startswith("["):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def archive_current():
    """Copy logs/play.log under runs/<start>/, once: a log already archived
    (same bytes) is not copied again."""
    if not os.path.isfile(LOG):
        return None
    seen = {}
    for name in os.listdir(RUNS) if os.path.isdir(RUNS) else []:
        cand = os.path.join(RUNS, name, "play.log")
        if os.path.isfile(cand):
            seen[digest(cand)] = name
    stamp = digest(LOG)
    if stamp in seen:
        dest = os.path.join(RUNS, seen[stamp])
        keep_settings(dest)
        return dest
    with open(LOG, "rb") as fh:
        head = fh.read(8192).decode("utf-8", "replace")
    start = None
    for line in head.splitlines():
        m = TS.match(ANSI.sub("", line))
        if m:
            start = m.group(1).replace("-", "").replace(":", "")[:13]
            break
    start = start or datetime.now().strftime("%Y%m%dT%H%M")
    dest = os.path.join(RUNS, start)
    os.makedirs(dest, exist_ok=True)
    shutil.copy2(LOG, os.path.join(dest, "play.log"))
    keep_settings(dest)
    return dest


def main(argv):
    os.makedirs(RUNS, exist_ok=True)
    if "--archive-only" in argv:
        if not os.path.isfile(LOG):
            return
        made = archive_current()
        if made:
            print(f"archived the previous log into {made}")
        return
    if "--no-archive" not in argv:
        made = archive_current()
        if made:
            print(f"archived the current log into {made}")
    runs = []
    for name in sorted(os.listdir(RUNS), reverse=True):
        path = os.path.join(RUNS, name, "play.log")
        if not os.path.isfile(path):
            continue
        run = parse(path)
        run["vram_series"] = []
        with open(path, "rb") as fh:
            text = fh.read().decode("utf-8", "replace")
        # VRAM samples come on their own lines; keep them in order for the panel
        for line in text.splitlines():
            if "card memory, the system's count" in line:
                m = re.search(r"in use (\d+) MB", line)
                if m:
                    run["vram_series"].append(int(m.group(1)))
        picture = svg(run)
        if picture:
            with open(os.path.join(RUNS, name, "run.svg"), "w", encoding="utf-8") as fh:
                fh.write(picture)
        with open(os.path.join(RUNS, name, "summary.txt"), "w", encoding="utf-8") as fh:
            fh.write(summary(run))
        with open(os.path.join(RUNS, name, "samples.csv"), "w", encoding="utf-8", newline="") as fh:
            fh.write("time,fps,frame_ms,preparing_ms,gpu_wait_ms,copy_back_ms,draws,busy_pct,vram_mb\n")
            series = run.get("vram_series", [])
            for i, x in enumerate(run["frames"]):
                fh.write(
                    f"{x['t']},{x['fps']:.1f},{x['ms']:.1f},{x['prep']:.1f},{x['gpu']:.1f},"
                    f"{x['back']:.1f},{x['draws']:.0f},{x['busy'] if x['busy'] is not None else ''},"
                    f"{series[i] if i < len(series) else ''}\n"
                )
        runs.append((run, stats(run)))
        print(f"  {name}: {len(run['frames'])} samples -> run.svg, summary.txt")

    rows = []
    for run, s in runs:
        set_ = ", ".join(f"{k}={run['settings'][k]}" for k in
                         ("resolution", "upscaler", "upscaler_mode", "frame_generation", "texture_detail")
                         if k in run["settings"])
        rows.append(
            "<tr>"
            f'<td><a href="{esc(run["name"])}/run.svg">{esc(run["name"])}</a></td>'
            f"<td>{esc(set_)}</td>"
            f'<td>{s.get("fps_med", 0):.1f}</td>'
            f'<td>{s.get("fps_1pct_low", 0):.1f}</td>'
            f'<td>{s.get("ms_med", 0):.0f}</td>'
            f'<td>{s.get("draws_med", 0):.0f}</td>'
            f'<td>{s.get("vram_pct", 0):.0f}%</td>'
            f'<td>{s.get("busy_med", "-")}</td>'
            f'<td><a href="{esc(run["name"])}/summary.txt">summary</a></td>'
            "</tr>"
        )
    with open(os.path.join(RUNS, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(
            "<!doctype html><meta charset=utf-8><title>Larp runs</title>"
            "<style>body{font:14px Segoe UI,sans-serif;margin:24px;color:#222}"
            "table{border-collapse:collapse}td,th{padding:6px 12px;border-bottom:1px solid #e5e5e5;text-align:left}"
            "th{color:#666;font-weight:600}</style>"
            "<h2>Runs, newest first</h2>"
            "<table><tr><th>run</th><th>settings</th><th>fps med</th><th>1% low</th><th>ms med</th>"
            "<th>draws</th><th>VRAM</th><th>busy</th><th></th></tr>"
            + "".join(rows) + "</table>"
            "<p>Each run's picture is <code>run.svg</code> beside its log.</p>"
        )
    print(f"\n{len(runs)} run(s) plotted. Open {os.path.join(RUNS, 'index.html')}")


if __name__ == "__main__":
    main(sys.argv[1:])
