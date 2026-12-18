#!/usr/bin/env python3
"""Generates the terminal-style SVG windows for the BoxDelta profile README.

Usage: make.py OUTDIR [--static]
  --static  no animation (for rendering previews)
"""
import html
import os
import sys


OUT = sys.argv[1]
STATIC = "--static" in sys.argv

CW = 8.4          # char width at 14px (forced with textLength so it is exact)
LH = 22           # line height
FS = 14
W = 800
PAD = 24
TITLE_H = 32
FONT = ("'JetBrains Mono','Fira Code','SFMono-Regular',Consolas,"
        "'DejaVu Sans Mono','Liberation Mono',monospace")

BG = "#000000"
FG = "#d4e6d8"
MID = "#8fb59a"
DIM = "#4f6e59"
ACC = "#35e06f"
ACC2 = "#1f9d4c"
LINE = "#173324"

HOST = "boxdelta@arch"


def _mix(a, b, t):
    a = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


# brightness level (0-9) -> colour: deep green shadow to pale phosphor highlight
def _lv(i):
    t = i / 9
    if t < 0.75:
        return _mix("#06200e", "#2fd66a", (t / 0.75) ** 1.15)
    return _mix("#2fd66a", "#e2ffec", (t - 0.75) / 0.25)


LVCOL = [_lv(i) for i in range(10)]


def esc(s):
    return html.escape(s, quote=False)


class Win:
    def __init__(self, name, cwd="~"):
        self.name = name
        self.cwd = cwd
        self.items = []

    # item builders -------------------------------------------------------
    def cmd(self, text):
        self.items.append(("cmd", text))

    def out(self, segs, fast=False):
        if isinstance(segs, str):
            segs = [(segs, FG)]
        self.items.append(("out", segs, fast))

    def gap(self):
        self.items.append(("gap",))

    def banner(self, rows, lvls):
        self.items.append(("banner", rows, lvls))

    # rendering -----------------------------------------------------------
    def render(self):
        prefix = f"{HOST}:{self.cwd}$ "
        items = list(self.items) + [("prompt",)]
        n_lines = len(items)
        H = TITLE_H + 18 + n_lines * LH + 14
        body = []
        defs = []
        t = 0.5
        y = TITLE_H + 18 + 14  # first baseline

        def fade_wrap(content, at):
            if STATIC:
                return content
            return (f'<g opacity="0"><set attributeName="opacity" to="1" '
                    f'begin="{at:.2f}s" fill="freeze"/>{content}</g>')

        def text_el(x, yy, segs, extra=""):
            n = sum(len(s) for s, _ in segs)
            tl = n * CW
            spans = "".join(f'<tspan fill="{c}">{esc(s)}</tspan>' for s, c in segs)
            return (f'<text x="{x:.1f}" y="{yy}" textLength="{tl:.1f}" '
                    f'lengthAdjust="spacingAndGlyphs" xml:space="preserve"{extra}>'
                    f'{spans}</text>')

        for idx, it in enumerate(items):
            kind = it[0]
            if kind == "gap":
                t += 0.05
            elif kind == "banner":
                rows, lvls = it[1], it[2]
                ARH, ACW, AFS = 9.6, 4.8, 8
                top = y - 14
                total_h = len(rows) * ARH
                defs.append(
                    f'<filter id="glow" x="-5%" y="-10%" width="110%" height="120%">'
                    f'<feGaussianBlur stdDeviation="2.6"/></filter>')
                texts = []
                for ri, (row, lv) in enumerate(zip(rows, lvls)):
                    spans, cur, buf = [], None, ""
                    for ch, l in zip(row, lv):
                        if l != cur and buf:
                            spans.append((buf, cur)); buf = ""
                        cur = l; buf += ch
                    if buf:
                        spans.append((buf, cur))
                    tsp = "".join(f'<tspan fill="{LVCOL[int(l)]}">{esc(sx)}</tspan>' for sx, l in spans)
                    texts.append(
                        f'<text x="{PAD}" y="{top + (ri + 1) * ARH - 1.5:.1f}" font-size="{AFS}" '
                        f'textLength="{len(row) * ACW:.1f}" lengthAdjust="spacingAndGlyphs" '
                        f'xml:space="preserve">{tsp}</text>')
                art_g = f'<g id="art">{"".join(texts)}</g>'
                if STATIC:
                    body.append(f'<use href="#art" filter="url(#glow)" opacity="0.5"/>')
                    body.append(art_g)
                else:
                    steps = 24
                    vals = ";".join(f"{total_h * i / steps:.1f}" for i in range(steps + 1))
                    defs.append(
                        f'<clipPath id="artclip"><rect x="0" y="{top:.1f}" width="{W}" height="0">'
                        f'<animate attributeName="height" values="{vals}" calcMode="discrete" '
                        f'begin="{t:.2f}s" dur="1.1s" fill="freeze"/></rect></clipPath>')
                    body.append(f'<g clip-path="url(#artclip)"><use href="#art" filter="url(#glow)" opacity="0.5"/>{art_g}</g>')
                t += 1.2
                y += total_h + 10 - LH
            elif kind == "out":
                segs, fast = it[1], it[2]
                body.append(fade_wrap(text_el(PAD, y, segs), t))
                t += 0.03 if fast else 0.09
            elif kind in ("cmd", "prompt"):
                pre = text_el(PAD, y, [(HOST, ACC), (f":{self.cwd}$ ", DIM)])
                body.append(fade_wrap(pre, t))
                x0 = PAD + len(prefix) * CW
                if kind == "cmd":
                    txt = it[1]
                    n = len(txt)
                    dur = max(n * 0.04, 0.1)
                    el = text_el(x0, y, [(txt, FG)])
                    if STATIC:
                        body.append(el)
                    else:
                        cid = f"c{self.name}{idx}"
                        vals = ";".join(f"{i * CW:.1f}" for i in range(n + 1))
                        defs.append(
                            f'<clipPath id="{cid}"><rect x="{x0:.1f}" y="{y - 16}" '
                            f'width="0" height="22">'
                            f'<animate attributeName="width" values="{vals}" '
                            f'calcMode="discrete" begin="{t:.2f}s" dur="{dur:.2f}s" '
                            f'fill="freeze"/></rect></clipPath>')
                        body.append(f'<g clip-path="url(#{cid})">{el}</g>')
                        # travelling block cursor while typing
                        xs = ";".join(f"{x0 + i * CW:.1f}" for i in range(n + 1))
                        body.append(
                            f'<rect y="{y - 13}" width="{CW}" height="17" fill="{ACC}" opacity="0">'
                            f'<set attributeName="opacity" to="1" begin="{t:.2f}s" fill="freeze"/>'
                            f'<animate attributeName="x" values="{xs}" calcMode="discrete" '
                            f'begin="{t:.2f}s" dur="{dur:.2f}s" fill="freeze"/>'
                            f'<set attributeName="opacity" to="0" begin="{t + dur + 0.05:.2f}s" fill="freeze"/>'
                            f'</rect>')
                    t += dur + 0.3
                else:  # final idle prompt with blinking cursor
                    if STATIC:
                        body.append(f'<rect x="{x0:.1f}" y="{y - 13}" width="{CW}" height="17" fill="{ACC}"/>')
                    else:
                        body.append(
                            f'<rect x="{x0:.1f}" y="{y - 13}" width="{CW}" height="17" fill="{ACC}" opacity="0">'
                            f'<set attributeName="opacity" to="1" begin="{t:.2f}s" fill="freeze"/>'
                            f'<animate attributeName="opacity" values="1;0" calcMode="discrete" '
                            f'begin="{t + 0.1:.2f}s" dur="1.1s" repeatCount="indefinite"/>'
                            f'</rect>')
            y += LH if kind != "gap" else LH // 2
            if kind == "gap":
                pass

        # gaps are half-height: recompute total height roughly
        gaps = sum(1 for i in items if i[0] == "gap")
        H -= gaps * (LH // 2)
        for i in items:
            if i[0] == "banner":
                H += len(i[1]) * 9.6 + 10 - LH

        corner = 10
        corners = (
            f'<path d="M0 {corner}V0H{corner} M{W - corner} 0H{W}V{corner} '
            f'M{W} {H - corner}V{H}H{W - corner} M{corner} {H}H0V{H - corner}" '
            f'fill="none" stroke="{ACC}" stroke-width="2" transform="translate(0 0)"/>'
        )
        title = (
            f'<rect x="0" y="0" width="{W}" height="{TITLE_H}" fill="#0a0a0a"/>'
            f'<rect x="0" y="{TITLE_H}" width="{W}" height="1" fill="{LINE}"/>'
            f'<rect x="{PAD}" y="11" width="10" height="10" fill="{ACC}"/>'
            f'<text x="{PAD + 20}" y="21" font-size="12" fill="{MID}">'
            f'{esc(HOST)}: {esc(self.cwd)}</text>'
            f'<text x="{W - PAD}" y="21" font-size="12" fill="{DIM}" text-anchor="end" '
            f'xml:space="preserve">[ _ ]  [ &#9633; ]  [ x ]</text>'
        )
        scan = (
            f'<pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse">'
            f'<rect width="4" height="1" y="3" fill="#9dffbd" opacity="0.03"/></pattern>'
        )
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
            f'width="{W}" height="{H}" role="img" aria-label="{esc(self.name)} terminal">'
            f'<defs>{scan}{"".join(defs)}</defs>'
            f'<rect width="{W}" height="{H}" fill="{BG}"/>'
            f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" fill="none" stroke="{LINE}"/>'
            f'<g font-family="{FONT}" font-size="{FS}" fill="{FG}">{title}{"".join(body)}</g>'
            f'<rect width="{W}" height="{H}" fill="url(#scan)" pointer-events="none"/>'
            f'{corners}</svg>'
        )
        os.makedirs(OUT, exist_ok=True)
        path = os.path.join(OUT, f"{self.name}.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(svg)
        print("wrote", path, f"{W}x{H}")


# ---------------------------------------------------------------- header --
def header():
    w = Win("header", "~")
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "banner.txt"), encoding="utf-8") as f:
        art = f.read().rstrip("\n").split("\n")
    with open(os.path.join(here, "banner.lv"), encoding="utf-8") as f:
        lvls = f.read().rstrip("\n").split("\n")
    w.banner(art, lvls)
    w.gap()
    w.cmd("cat profile.yml")
    rows = [
        ("role", "Software Developer"),
        ("focus", "Desktop applications, local AI tooling, automation"),
        ("stack", "Python, TypeScript, FastAPI, React, Tauri"),
        ("availability", "Open to remote, entry-level roles"),
    ]
    for k, v in rows:
        w.out([(f"{k + ':':<15}", ACC), (v, FG)])
    w.render()


# ----------------------------------------------------------------- about --
def about():
    w = Win("about", "~")
    logo = [
        "       /\\       ",
        "      /  \\      ",
        "     /\\   \\     ",
        "    /      \\    ",
        "   /   ,,   \\   ",
        "  /   |  |  -\\  ",
        " /_-''    ''-_\\ ",
    ]
    info = [
        [(HOST, ACC)],
        [("-" * len(HOST), DIM)],
        [("os      ", ACC), ("Arch Linux", FG)],
        [("de      ", ACC), ("GNOME", FG)],
        [("shell   ", ACC), ("fish", FG)],
        [("gpu     ", ACC), ("RTX 3060 Ti 8GB", FG)],
        [("ram     ", ACC), ("32 GB", FG)],
        [("agents  ", ACC), ("Claude Code, Codex", FG)],
        [("tools   ", ACC), ("Docker, Git, n8n", FG)],
    ]
    w.cmd("neofetch")
    rows = max(len(logo), len(info))
    for i in range(rows):
        l = logo[i] if i < len(logo) else " " * len(logo[0])
        r = info[i] if i < len(info) else [("", FG)]
        w.out([(l, ACC)] + [("  ", FG)] + r, fast=True)
    w.gap()
    blocks = [ACC, ACC2, "#145c30", MID, DIM, "#1f2a23"]
    pad = " " * (len(logo[0]) + 2)
    w.out([(pad, FG)] + [("███", c) if True else ("", c) for c in blocks], fast=True)
    w.render()


# -------------------------------------------------------------- projects --
def projects():
    w = Win("projects", "~/projects")
    w.cmd("ls --status")
    rows = [
        ("ACTIVE",   "quarry",          "job-search tracker, cover letters via a local model"),
        ("ACTIVE",   "fliptrack",       "deal tracker for flipping used tech · FastAPI, SQLite"),
        ("BUILDING", "daybreak",        "AI daily-routine manager · React, TypeScript, Tauri 2"),
        ("BUILDING", "rations",         "budgeting app for Android + Windows"),
        ("BUILDING", "walker",          "2D deep-RL creature that learns to walk, then use its arms"),
        ("BUILDING", "crypt-crawler",   "first-person Doom-style crypt dungeon crawler, pixel sprites"),
        ("PLANNED",  "flight-recorder", "record + replay Claude Code sessions · web UI + CLI"),
    ]
    w.out([("STATUS    ", DIM), ("NAME             ", DIM), ("DESCRIPTION", DIM)], fast=True)
    w.out([("─" * 88, "#173324")], fast=True)
    colors = {"ACTIVE": ACC, "BUILDING": FG, "PLANNED": DIM}
    for st, name, desc in rows:
        w.out([
            (f"{st:<10}", colors[st]),
            (f"{name:<17}", FG),
            (desc, MID),
        ])
    w.render()


# ----------------------------------------------------------------- stack --
def stack():
    w = Win("stack", "~")
    toml = [
        ("[languages]", None),
        ('core     = ["python", "typescript", "sql"]', 1),
        ('shell    = ["fish", "bash"]', 1),
        ("", None),
        ("[frameworks]", None),
        ('backend  = ["fastapi", "jinja"]', 1),
        ('frontend = ["react", "vite"]', 1),
        ('desktop  = ["tauri 2", "sqlite"]', 1),
        ("", None),
        ("[ai]", None),
        ('agents   = ["claude code", "codex"]', 1),
        ('local    = ["local models on an rtx 3060 ti"]', 1),
        ('flows    = ["n8n"]', 1),
        ("", None),
        ("[infra]", None),
        ('tools    = ["docker", "git", "linux"]', 1),
    ]
    w.cmd("cat stack.toml")
    for text, kind in toml:
        if text == "":
            w.gap()
        elif kind is None:
            w.out([(text, ACC)], fast=True)
        else:
            key, rest = text.split("=", 1)
            segs = [(key + "=", MID)]
            # colour the quoted strings, dim the punctuation
            buf, inq = "", False
            for ch in rest:
                if ch == '"':
                    if inq:
                        buf += ch
                        segs.append((buf, FG))
                        buf = ""
                    else:
                        if buf:
                            segs.append((buf, DIM))
                        buf = ch
                    inq = not inq
                else:
                    buf += ch
            if buf:
                segs.append((buf, DIM))
            w.out(segs, fast=True)
    w.gap()
    w.cmd("./contact")
    w.out([("github  ", ACC), ("github.com/BoxDelta", FG)])
    w.render()


header()
about()
projects()
stack()
