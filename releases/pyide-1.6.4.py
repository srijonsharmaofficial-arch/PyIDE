#!/usr/bin/env python3
"""PyIDE - a small desktop Python IDE.

Runs your code with the real Python interpreter and shows the real traceback
(IndentationError, SyntaxError, TypeError ...) in the output pane, like a
terminal does. Syntax errors are also underlined in the editor while you type.

Run:   python pyide.py [file.py]
Needs: Python 3.8+ (Tkinter ships with the python.org installers).
"""
import ast
import bisect
import builtins
import codecs
import collections
import difflib
import inspect
import keyword
import operator
import os
import queue
import re
import shlex
import shutil
import hashlib
import platform
import socket
import io
import tokenize as tokenize_mod
import subprocess
import sys
import tempfile
import threading
import time
import types
import urllib.parse
import urllib.request
import warnings
import webbrowser
import tkinter as tk
from tkinter import filedialog, messagebox, ttk, simpledialog
from tkinter import font as tkfont

# Imported here so the packaged .exe includes them; static_check() looks inside these modules.
import datetime, functools, itertools, json, math, random, statistics, string  # noqa: E401

APP = "PyIDE"
APP_VERSION = "1.6.4"      # the build scripts stamp the real release version in here
GITHUB_REPO = ""           # "owner/name" of your GitHub repo; stamped in by the build (enables update checks)

THEME_DARK = dict(
    bg="#181a20", chrome="#1e2128", panel="#262a33", line="#2c313b", term="#13151a",
    text="#d7dce5", dim="#7f8896", accent="#6ea8ff", run="#2fa968", run_hi="#3dc57c",
    err="#ff6b6b", gutter="#4e5666", sel="#2f4f7f", status="#1e2128",
    btn="#303642", btn_act="#3b4252", disabled="#666666", scroll="#424242", scroll_arrow="#aaaaaa",
    pb_bg="#2a1c1c", pb_title="#ff9d9d", pb_text="#e3cccc", pb_btn="#4a3030", pb_btn_fg="#ffd9d9",
    pb_btn_act="#5c3a3a", cyan="#7ee0f5", outfg="#e6e6e6", o_err="#f48771", o_caret="#ff6b6b",
    red2="#ff8b8b", o_meta="#7d8590", o_bad="#d88a8a", o_good="#6fbf8a", o_link="#ffb4a3",
    step_bg="#14202e", step_btn="#26384d", step_btn_act="#34506f", step_btn_fg="#ffffff", amber="#ffd166",
    step_in="#0c141d", step_fg="#c9d4e0", vars_fg="#d4d4d4", vars_h="#8fa3b8", chg_bg="#4b3a00",
    vars_dim="#6f7f90", inactive_sel="#3a3d41", curline="#20242c", errline="#2c1a1a", stepline="#26405f",
    findmatch="#4d4420", bmatch="#3b4a66", errrange="#6a2222", gutter_cur="#c6c6c6", caret_col="#ffffff",
    sel_fg="#ffffff",
)
THEME_LIGHT = dict(
    bg="#ffffff", chrome="#eef0f4", panel="#e4e7ed", line="#d5d9e0", term="#f7f8fa",
    text="#1f2430", dim="#6b7280", accent="#2f6fdb", run="#1f9d5c", run_hi="#27b36b",
    err="#d92d20", gutter="#9aa3b2", sel="#b9d3ff", status="#eef0f4",
    btn="#dfe3ea", btn_act="#cdd3dd", disabled="#a0a7b4", scroll="#c4c8d0", scroll_arrow="#5b6270",
    pb_bg="#fdeceb", pb_title="#b42318", pb_text="#5a3a38", pb_btn="#f6d2cf", pb_btn_fg="#7a1d16",
    pb_btn_act="#efbdb8", cyan="#0b6e99", outfg="#1f2430", o_err="#c0341d", o_caret="#d92d20",
    red2="#c0341d", o_meta="#6b7280", o_bad="#b4443a", o_good="#1a7f4b", o_link="#b54708",
    step_bg="#e8eef7", step_btn="#cbd7e8", step_btn_act="#b7c8e0", step_btn_fg="#1f2430", amber="#9a6700",
    step_in="#ffffff", step_fg="#2c3a4d", vars_fg="#1f2430", vars_h="#51657d", chg_bg="#fff1c2",
    vars_dim="#7a8798", inactive_sel="#d9dde5", curline="#eef1f6", errline="#fdeceb", stepline="#cfe0ff",
    findmatch="#fff0b3", bmatch="#c8d9f5", errrange="#f7c1bc", gutter_cur="#444b5a", caret_col="#1f2430",
    sel_fg="#1f2430",
)
SYN_DARK = dict(
    k="#c678dd", k2="#56b6c2", s="#98c379", n="#d19a66", c="#5c6370", f="#61afef",
    t="#e5c07b", d="#e5c07b", v="#7fbfdc", sf="#56b6c2",
)
SYN_LIGHT = dict(
    k="#a626a4", k2="#0f7e8a", s="#3b7a24", n="#b45309", c="#8a909c", f="#2457c5",
    t="#a36b00", d="#a36b00", v="#2a6f97", sf="#0f7e8a",
)
C = {}
SYN = {}
CURRENT = {"name": "Dark", "kind": "dark", "path": None}

CORE_KEYS = ("bg", "chrome", "panel", "line", "term", "text", "dim", "accent", "run", "err",
             "gutter", "sel", "amber")
SYN_KEYS = ("k", "k2", "s", "n", "c", "f", "t", "d", "v", "sf")
SYN_ALIASES = dict(keyword="k", keyword2="k2", string="s", number="n", comment="c", function="f",
                   type="t", decorator="d", variable="v", fstring="sf")
SYN_LONG = {v: k for k, v in SYN_ALIASES.items()}


class Col(str):
    """A colour that remembers which theme key it came from, so widgets can be re-coloured live."""
    key = ""


def _mk(key, value):
    c = Col(value)
    c.key = key
    return c


def norm_hex(s):
    """'#abc' or '#aabbcc' -> '#aabbcc'. Anything else -> None."""
    if not isinstance(s, str):
        return None
    m = re.fullmatch(r"#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})", s.strip())
    if not m:
        return None
    h = m.group(1)
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    return "#" + h.lower()


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _hexs(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(v)))) for v in rgb)


def mix(a, b, t):
    """Blend colour a towards colour b by t (0 = a, 1 = b)."""
    return _hexs([x + (y - x) * t for x, y in zip(_rgb(a), _rgb(b))])


def luminance(h):
    def f(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = _rgb(h)
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def derive(core, syn):
    """Build a full palette from the 13 core colours (and the syntax colours)."""
    bg, chrome, text = core["bg"], core["chrome"], core["text"]
    err, accent, amber, run = core["err"], core["accent"], core["amber"], core["run"]
    dim, term, sel = core["dim"], core["term"], core["sel"]
    d = dict(core)
    pb_bg = mix(bg, err, .13)
    d.update(
        status=chrome, run_hi=mix(run, "#ffffff", .15),
        btn=mix(chrome, text, .10), btn_act=mix(chrome, text, .18),
        disabled=mix(bg, text, .35), scroll=mix(bg, text, .20), scroll_arrow=mix(bg, text, .55),
        pb_bg=pb_bg, pb_title=mix(err, text, .35), pb_text=mix(text, err, .12),
        pb_btn=mix(pb_bg, err, .28), pb_btn_act=mix(pb_bg, err, .45),
        cyan=mix(syn["k2"], text, .25), outfg=text, o_err=mix(err, text, .15), o_caret=err,
        red2=mix(err, text, .20), o_meta=dim, o_bad=mix(err, dim, .35), o_good=mix(run, text, .30),
        o_link=mix(err, amber, .5),
        step_bg=mix(chrome, accent, .10), step_btn=mix(chrome, accent, .30), step_btn_act=mix(chrome, accent, .45),
        step_btn_fg=text, step_in=term, step_fg=text, vars_fg=text, vars_h=mix(dim, accent, .30),
        chg_bg=mix(bg, amber, .30), vars_dim=dim, inactive_sel=mix(bg, text, .14),
        curline=mix(bg, text, .045), errline=mix(bg, err, .10), stepline=mix(bg, accent, .20),
        findmatch=mix(bg, amber, .30), bmatch=mix(bg, accent, .30), errrange=mix(bg, err, .40),
        gutter_cur=mix(core["gutter"], text, .70), caret_col=text,
    )
    d["pb_btn_fg"] = max((text, "#ffffff", "#000000"), key=lambda c: contrast(c, d["pb_btn"]))
    d["sel_fg"] = text if contrast(text, sel) >= 4.5 else max(
        (text, "#ffffff", "#000000"), key=lambda c: contrast(c, sel))
    return d


_EXTRA = {
    "Midnight": ("dark",
                 dict(bg="#0f1420", chrome="#141b2b", panel="#1b2338", line="#27314c", term="#0b101b",
                      text="#d0d8ee", dim="#7783a6", accent="#7aa2f7", run="#2f9e6a", err="#f7768e",
                      gutter="#4d5a80", sel="#2a3a66", amber="#e0af68"),
                 dict(k="#bb9af7", k2="#7dcfff", s="#9ece6a", n="#ff9e64", c="#6272a0", f="#7aa2f7",
                      t="#e0af68", d="#e0af68", v="#73daca", sf="#7dcfff")),
    "Dracula": ("dark",
                dict(bg="#282a36", chrome="#21222c", panel="#343746", line="#44475a", term="#1e1f29",
                     text="#f8f8f2", dim="#8590b8", accent="#bd93f9", run="#2f9e5b", err="#ff6e6e",
                     gutter="#6272a4", sel="#44475a", amber="#f1fa8c"),
                dict(k="#ff79c6", k2="#8be9fd", s="#f1fa8c", n="#bd93f9", c="#7482b4", f="#50fa7b",
                     t="#8be9fd", d="#50fa7b", v="#ffb86c", sf="#8be9fd")),
    "Nord": ("dark",
             dict(bg="#2e3440", chrome="#272c36", panel="#3b4252", line="#434c5e", term="#242933",
                  text="#d8dee9", dim="#8f9bb3", accent="#88c0d0", run="#3f9467", err="#e07b84",
                  gutter="#66728c", sel="#434c5e", amber="#ebcb8b"),
             dict(k="#81a1c1", k2="#8fbcbb", s="#a3be8c", n="#b48ead", c="#7885a0", f="#88c0d0",
                  t="#ebcb8b", d="#d08770", v="#a8c7e6", sf="#8fbcbb")),
    "Monokai": ("dark",
                dict(bg="#272822", chrome="#1f201b", panel="#34352d", line="#44453b", term="#1c1d19",
                     text="#f8f8f2", dim="#9a9b92", accent="#66d9ef", run="#3a9a4f", err="#f92672",
                     gutter="#6a6b5e", sel="#49483e", amber="#e6db74"),
                dict(k="#f92672", k2="#66d9ef", s="#e6db74", n="#ae81ff", c="#8a8873", f="#a6e22e",
                     t="#66d9ef", d="#a6e22e", v="#fd971f", sf="#fd971f")),
    "Solarized Light": ("light",
                        dict(bg="#fdf6e3", chrome="#eee8d5", panel="#e6dfc8", line="#d6cfb8", term="#f6efdc",
                             text="#34454c", dim="#6e8083", accent="#1f77bb", run="#25905a", err="#d02b28",
                             gutter="#98a5a2", sel="#cfdde6", amber="#946c00"),
                        dict(k="#6b7d00", k2="#1b7f78", s="#2a7f73", n="#c42a74", c="#7d8c8c", f="#1f6fb0",
                             t="#946c00", d="#b04a1a", v="#4f6f8a", sf="#1b7f78")),
    "High Contrast": ("dark",
                      dict(bg="#000000", chrome="#0b0b0b", panel="#1c1c1c", line="#6a6a6a", term="#000000",
                           text="#ffffff", dim="#c0c0c0", accent="#3ddcff", run="#1b8a4a", err="#ff6b6b",
                           gutter="#a8a8a8", sel="#004f9e", amber="#ffd60a"),
                      dict(k="#ff7ab2", k2="#5dd8ff", s="#9ee27d", n="#ffb86b", c="#b0b0b0", f="#6cb6ff",
                           t="#ffd60a", d="#ffd60a", v="#8fe3ff", sf="#5dd8ff")),
    "Gruvbox Dark": ("dark",
                     dict(bg="#282828", chrome="#1d2021", panel="#32302f", line="#3c3836", term="#1d2021",
                          text="#ebdbb2", dim="#a89984", accent="#83a598", run="#4f9a5a", err="#fb4934",
                          gutter="#7c6f64", sel="#504945", amber="#fabd2f"),
                     dict(k="#fb4934", k2="#8ec07c", s="#b8bb26", n="#d3869b", c="#928374", f="#fabd2f",
                          t="#83a598", d="#fe8019", v="#ebdbb2", sf="#8ec07c")),
    "Tokyo Night": ("dark",
                    dict(bg="#1a1b26", chrome="#16161e", panel="#24283b", line="#292e42", term="#13141c",
                         text="#c0caf5", dim="#7982ad", accent="#7aa2f7", run="#2f9e6a", err="#f7768e",
                         gutter="#565f89", sel="#33467c", amber="#e0af68"),
                    dict(k="#bb9af7", k2="#7dcfff", s="#9ece6a", n="#ff9e64", c="#6b749f", f="#7aa2f7",
                         t="#2ac3de", d="#e0af68", v="#c0caf5", sf="#73daca")),
    "One Dark": ("dark",
                 dict(bg="#282c34", chrome="#21252b", panel="#2c313a", line="#3b4048", term="#1e2227",
                      text="#d0d5df", dim="#8a919f", accent="#61afef", run="#3f9a58", err="#e06c75",
                      gutter="#5c6370", sel="#3e4451", amber="#d9b36f"),
                 dict(k="#c678dd", k2="#56b6c2", s="#98c379", n="#d19a66", c="#7f848e", f="#61afef",
                      t="#e5c07b", d="#e5c07b", v="#e06c75", sf="#56b6c2")),
    "Catppuccin Mocha": ("dark",
                         dict(bg="#1e1e2e", chrome="#181825", panel="#313244", line="#45475a", term="#11111b",
                              text="#cdd6f4", dim="#9399b2", accent="#89b4fa", run="#3f9a5e", err="#f38ba8",
                              gutter="#6c7086", sel="#45475a", amber="#f9e2af"),
                         dict(k="#cba6f7", k2="#89dceb", s="#a6e3a1", n="#fab387", c="#7f849c", f="#89b4fa",
                              t="#f9e2af", d="#f5c2e7", v="#f2cdcd", sf="#94e2d5")),
    "Solarized Dark": ("dark",
                       dict(bg="#002b36", chrome="#00212b", panel="#073642", line="#0f4a58", term="#00202a",
                            text="#b8c6c7", dim="#8a9ea0", accent="#2aa198", run="#2f9a5a", err="#e8605c",
                            gutter="#587a82", sel="#0e4a5a", amber="#d9a521"),
                       dict(k="#a9b800", k2="#2aa198", s="#4cb5a8", n="#e0609a", c="#7b9ba2", f="#4a9fe0",
                            t="#d9a521", d="#e0713a", v="#83a5c2", sf="#2aa198")),
    "Ayu Mirage": ("dark",
                   dict(bg="#1f2430", chrome="#191e2a", panel="#272d3b", line="#323a4c", term="#171b26",
                        text="#dedcd5", dim="#8590a6", accent="#73d0ff", run="#3f9a60", err="#f28779",
                        gutter="#5c6773", sel="#34455a", amber="#ffcc66"),
                   dict(k="#ffad66", k2="#5ccfe6", s="#d5ff80", n="#dfbfff", c="#7a8699", f="#ffd173",
                        t="#73d0ff", d="#f29e74", v="#dedcd5", sf="#95e6cb")),
    "GitHub Light": ("light",
                     dict(bg="#ffffff", chrome="#f6f8fa", panel="#eaeef2", line="#d0d7de", term="#f6f8fa",
                          text="#1f2328", dim="#59636e", accent="#0969da", run="#1a7f37", err="#cf222e",
                          gutter="#8c959f", sel="#b6d6f7", amber="#8a5a00"),
                     dict(k="#cf222e", k2="#0550ae", s="#0a3069", n="#0550ae", c="#6e7781", f="#8250df",
                          t="#953800", d="#8250df", v="#1f2328", sf="#0a3069")),
    "Paper": ("light",
              dict(bg="#f7f1e3", chrome="#ece4d0", panel="#e3dac3", line="#d3c9ae", term="#f1e9d6",
                   text="#33302a", dim="#6e6858", accent="#a1582c", run="#2f7d4a", err="#b3261e",
                   gutter="#9a927c", sel="#e3cfa6", amber="#8a5a00"),
              dict(k="#9c3d54", k2="#2c6e7a", s="#3d6b2c", n="#a24b10", c="#857d68", f="#2f5a99",
                   t="#8a5a00", d="#7a4a9c", v="#4a4639", sf="#2c6e7a")),
    "Catppuccin Latte": ("light",
                         dict(bg="#eff1f5", chrome="#e6e9ef", panel="#dce0e8", line="#ccd0da", term="#e9ecf1",
                              text="#3a3d57", dim="#62657c", accent="#1e66f5", run="#2a8a3e", err="#d20f39",
                              gutter="#9ca0b0", sel="#c5d3f7", amber="#8f5a00"),
                         dict(k="#8839ef", k2="#04788f", s="#2b7a1f", n="#c24c06", c="#7c7f93", f="#1e66f5",
                              t="#8f5a00", d="#a8328b", v="#3a3d57", sf="#04788f")),
}
BUILTIN_ORDER = ("Dark", "Light", "Midnight", "Dracula", "Nord", "Monokai", "Solarized Light", "High Contrast",
                 "Gruvbox Dark", "Tokyo Night", "One Dark", "Catppuccin Mocha", "Solarized Dark", "Ayu Mirage",
                 "GitHub Light", "Paper", "Catppuccin Latte")


def builtin_theme(name):
    """-> (kind, colours, syntax) of a built-in theme."""
    if name == "Dark":
        return "dark", dict(THEME_DARK), dict(SYN_DARK)
    if name == "Light":
        return "light", dict(THEME_LIGHT), dict(SYN_LIGHT)
    kind, core, syn = _EXTRA[name]
    return kind, derive(core, syn), dict(syn)


def themes_dir():
    return os.path.join(os.path.dirname(settings_path()), "themes")


def parse_theme(data, fallback_name="Custom"):
    """Turn the contents of a theme file into a palette.
    -> (name, kind, colours, syntax, warnings). Raises ValueError when the file is unusable."""
    warns = []
    if not isinstance(data, dict):
        raise ValueError("the file must contain one JSON object, like { \"name\": ... }")
    name = data.get("name")
    name = name.strip()[:40] if isinstance(name, str) and name.strip() else fallback_name
    base = str(data.get("base", "dark")).strip().lower()
    if base not in ("dark", "light"):
        warns.append('"base" must be "dark" or "light" (using "dark")')
        base = "dark"
    basec = dict(THEME_LIGHT if base == "light" else THEME_DARK)
    basesyn = dict(SYN_LIGHT if base == "light" else SYN_DARK)
    user, synu = {}, {}
    cols = data.get("colors", {})
    if not isinstance(cols, dict):
        warns.append('"colors" must be an object')
        cols = {}
    for k, v in cols.items():
        if k not in THEME_DARK:
            warns.append(f'unknown colour "{k}" was ignored')
            continue
        h = norm_hex(v)
        if not h:
            warns.append(f'"{k}": {json.dumps(v)} is not a colour like "#1e1e2e"')
            continue
        user[k] = h
    sy = data.get("syntax", {})
    if not isinstance(sy, dict):
        warns.append('"syntax" must be an object')
        sy = {}
    for k, v in sy.items():
        key = SYN_ALIASES.get(k, k)
        if key not in SYN_KEYS:
            warns.append(f'unknown syntax colour "{k}" was ignored')
            continue
        h = norm_hex(v)
        if not h:
            warns.append(f'syntax "{k}": {json.dumps(v)} is not a colour like "#98c379"')
            continue
        synu[key] = h
    syn = dict(basesyn)
    syn.update(synu)
    if any(k in user for k in CORE_KEYS):
        core = {k: user.get(k, basec[k]) for k in CORE_KEYS}
        colors = derive(core, syn)
    else:
        colors = dict(basec)
        if synu:
            colors["cyan"] = mix(syn["k2"], colors["text"], .25)
    colors.update(user)
    return name, base, colors, syn, warns


def load_custom_themes():
    """Read every *.json in the themes folder.
    -> ({name: {kind, colors, syn, path, warnings}}, [(file name, message)])"""
    out, problems = {}, []
    folder = themes_dir()
    try:
        files = sorted(f for f in os.listdir(folder) if f.lower().endswith(".json"))
    except OSError:
        return out, problems
    taken = {n.lower() for n in BUILTIN_ORDER}
    for fn in files:
        path = os.path.join(folder, fn)
        try:
            with open(path, "r", encoding="utf-8-sig") as fh:
                data = json.load(fh)
            name, kind, colors, syn, warns = parse_theme(data, os.path.splitext(fn)[0])
        except (OSError, ValueError) as ex:
            problems.append((fn, str(ex)))
            continue
        base = name
        n = 1
        while name.lower() in taken:
            n += 1
            name = f"{base} (custom)" if n == 2 else f"{base} (custom {n - 1})"
        taken.add(name.lower())
        out[name] = dict(kind=kind, colors=colors, syn=syn, path=path, warnings=warns)
        for w in warns:
            problems.append((fn, w))
    return out, problems


def list_themes():
    """-> [(name, kind, path or None)] built-in first, then your own."""
    rows = [(n, builtin_theme(n)[0], None) for n in BUILTIN_ORDER]
    customs, _ = load_custom_themes()
    rows += [(n, v["kind"], v["path"]) for n, v in customs.items()]
    return rows


def resolve_theme(name):
    """-> (name, kind, colours, syntax, path). Unknown names give the Dark theme."""
    low = str(name or "").strip().lower()
    for b in BUILTIN_ORDER:
        if b.lower() == low:
            kind, colors, syn = builtin_theme(b)
            return b, kind, colors, syn, None
    customs, _ = load_custom_themes()
    for n, v in customs.items():
        if n.lower() == low:
            return n, v["kind"], v["colors"], v["syn"], v["path"]
    kind, colors, syn = builtin_theme("Dark")
    return "Dark", kind, colors, syn, None


def apply_theme(name):
    """Make `name` the active palette. Returns the name that was really applied."""
    canon, kind, colors, syn, path = resolve_theme(name)
    for k in THEME_DARK:
        C[k] = _mk(k, colors.get(k, THEME_DARK[k]))
    for k in SYN_KEYS:
        SYN[k] = _mk("syn:" + k, syn.get(k, SYN_DARK[k]))
    CURRENT.update(name=canon, kind=kind, path=path)
    return canon


CORE_LABELS = (("bg", "Editor background"), ("text", "Text"), ("dim", "Muted text"), ("chrome", "Toolbars and tabs"),
               ("panel", "Panels"), ("line", "Borders"), ("term", "Output background"), ("accent", "Accent (links, focus)"),
               ("run", "Run button"), ("err", "Errors"), ("amber", "Warnings and highlights"),
               ("gutter", "Line numbers"), ("sel", "Selection"))
SYN_LABELS = (("k", "Keywords (if, def, return)"), ("k2", "Built-in names and constants"), ("s", "Strings"),
              ("n", "Numbers"), ("c", "Comments"), ("f", "Functions"), ("t", "Types and classes"),
              ("d", "Decorators"), ("v", "Variables"), ("sf", "Text inside f-strings"))


def apply_palette(name, kind, core, syn):
    """Make an unsaved palette (13 core colours + 10 syntax colours) the active one, for live preview."""
    colors = derive(core, syn)
    for k in THEME_DARK:
        C[k] = _mk(k, colors.get(k, THEME_DARK[k]))
    for k in SYN_KEYS:
        SYN[k] = _mk("syn:" + k, syn[k])
    CURRENT.update(name=name, kind=kind, path=None)


def theme_values(name):
    """(kind, {13 core colours}, {10 syntax colours}, path or None) of a theme, as plain text colours."""
    _n, kind, colors, syn, path = resolve_theme(name)
    return (kind, {k: str(colors.get(k, THEME_DARK[k])) for k in CORE_KEYS},
            {k: str(syn.get(k, SYN_DARK[k])) for k in SYN_KEYS}, path)


def theme_file_text(name, kind, core, syn):
    data = {"name": name, "base": kind, "colors": dict(core), "syntax": {SYN_LONG[k]: syn[k] for k in SYN_KEYS}}
    return json.dumps(data, indent=2) + "\n"


def new_theme_path(folder, name):
    stem = re.sub(r"[^A-Za-z0-9 _-]+", "", name).strip().replace(" ", "-").lower() or "my-theme"
    path = os.path.join(folder, stem + ".json")
    n = 2
    while os.path.exists(path):
        path = os.path.join(folder, f"{stem}-{n}.json")
        n += 1
    return path


def theme_template(name, kind):
    """Text of a new theme file, starting from the colours that are active now."""
    data = {
        "name": name,
        "base": kind,
        "colors": {k: str(C[k]) for k in CORE_KEYS},
        "syntax": {SYN_LONG[k]: str(SYN[k]) for k in SYN_KEYS},
    }
    return json.dumps(data, indent=2) + "\n"


_COL_ALIAS = {"bg": "background", "fg": "foreground", "bd": "borderwidth"}


def _install_hooks():
    """Remember which theme colour every widget option uses, so the theme can change while the app runs."""
    Misc = getattr(tk, "Misc", None)
    if Misc is None or getattr(Misc, "_pyide_hooked", False) or not hasattr(tk, "_cnfmerge"):
        return
    orig_options = Misc._options

    def _options(self, cnf, kw=None):
        try:
            d = self.__dict__
            if not d.get("_in_skip"):
                merged = tk._cnfmerge((cnf, kw)) if kw else tk._cnfmerge(cnf)
                rec = d.setdefault("_tkey", {})
                for k, v in merged.items():
                    if isinstance(k, str):
                        a = _COL_ALIAS.get(k, k)
                        if isinstance(v, Col) and v.key:
                            rec[a] = (v.key, k)
                        else:
                            rec.pop(a, None)
        except Exception:
            pass
        return orig_options(self, cnf, kw)
    Misc._options = _options

    def skipping(cls, name):
        f = getattr(cls, name, None)
        if f is None:
            return

        def wrapper(self, *a, **k):
            d = self.__dict__
            prev = d.get("_in_skip")
            d["_in_skip"] = True
            try:
                return f(self, *a, **k)
            finally:
                d["_in_skip"] = prev
        wrapper.__name__ = name
        setattr(cls, name, wrapper)
    for cls, names in ((tk.Canvas, ("_create",)), (tk.Menu, ("add", "insert", "entryconfigure")),
                       (tk.PanedWindow, ("add", "paneconfigure")), (tk.Text, ("window_create", "image_create"))):
        for n in names:
            skipping(cls, n)

    orig_tag = tk.Text.tag_configure

    def tag_configure(self, tagName, cnf=None, **kw):
        d = self.__dict__
        try:
            merged = {}
            if isinstance(cnf, dict):
                merged.update(cnf)
            merged.update(kw)
            if merged:
                rec = d.setdefault("_ttag", {}).setdefault(tagName, {})
                for k, v in merged.items():
                    if isinstance(v, Col) and v.key:
                        rec[k] = v.key
                    else:
                        rec.pop(k, None)
        except Exception:
            pass
        prev = d.get("_in_skip")
        d["_in_skip"] = True
        try:
            return orig_tag(self, tagName, cnf, **kw)
        finally:
            d["_in_skip"] = prev
    tk.Text.tag_configure = tag_configure
    Misc._pyide_hooked = True


_install_hooks()
apply_theme("Dark")

# The PyIDE logo (PNG, base64) so the app stays a single file.
LOGO_128 = (
    "iVBORw0KGgoAAAANSUhEUgAAAIAAAACACAYAAADDPmHLAAAn6ElEQVR42u2de5Rld1XnP/v3O+e+6tFV1a90+pEHIZ0XUZOQAZcB"
    "QSCQURgV1iDOoKPOUmCcWT5QR2cc3zroOLNwEBgBBUHjIGp0jWMgECEwOhNAEEJokk46/Uw/63mf55zfnj/O455z7r1Vle6qdHVT"
    "Z61Kd6qrzr337P3bj+/+7r2FC7sEsECYfWfnzrFar3arQV+EcjtwNapXIuwGNPmdzWv0FT8j5Rgix4FDCJ9zyKc6lc4/cvJkM/ez"
    "HhAlv3PeAjzf3zPJiwPXVetT3VcArxF4KXC1iBFN35dyIe/x6/SSTDqCoOoUOKTwCeC+9lz1o/B4N/lhC7jzecjnowA2FfzY2I6d"
    "zqu+SUReLyL7AVQ1fR9R7v6yefLPyxJo7u8WBJH4MarqAVW914Tddzabp06WZbNeCuDF5v6mSmNq4acU+VEjZoeioOoSLTTJ1+a1"
    "9lf/GYsYQXDqTgn6O625ybfBV3p9Ga2tAqQn2DUm99ytxvwXI3JzfNpdCLIp9IuiDOrAeCKCU31EnPuJ1sLR+xNZ6Gpcgl3FC2U3"
    "q2/Z+wtizXtE2IFqmDgqu2neL1qQkMhGIxG5AiP/wqtOSthdeLAku/O2AAZwW7bsm+6J/rERc7eqc7l/27w2lntAxBin7v6KyvfM"
    "zx+eTWV4PgqQCT8Q7heR56u6APA3n/WGvgIR46vqw75y90pKYDaFf9ldvqoLROT5gXD/li37pnPB+aoUQACdmLhya0744abwLzkl"
    "CFMlmJi4cusoEM6MCvpC692bO/ne5jO95C4vtQSh9e5NFMCslAV4QFTfsvcXjDE/sGn2L/nLggZGzHNz2YGXjwekjPCNbdn3MjV8"
    "NAF27OYzvCyuCBEjjlc05w8/kEcMTd7vw00VJ/oO2YRuLzvMQECc6Dvgpko+HrD5YkJjqvYzRszrNAZ5Nk//ZQUaERox2/1atxt0"
    "Fj6VyFezkz4+vmtr5HkHBKYvsFK4ebFhi0sozNow3L+0dOJs6gIsoM7z32LEzJSqeJvX5WUFIiNmxnn+W9IKowGiPXv21BX3xqSW"
    "uwnxXr6XQVUV98Y9e/bUgcgAeq6pLxEx1yqbCnC5K4CiKmKuPdfUlwBqAFTNdwuiyxUNNq/L5nKCqKr5bgDZvn37eLNXewSRfcQW"
    "QJ5N6tsaxTYr3Ety/ywjf1opUddUL9NgUATVw2OVzs1ep1O5BcuVFyp8zT0seUaCu1DRa8qaAzEZZQp18XtSRTWK/0yFqprgXFrg"
    "u4gkGTMgYuL7GZt8L6FjqeZpbxc3sz/vYFAV4cpOp3KLF3j2Lot4qi56dnN/WZs7iI0/UhTgghZECU/FGIytIJU6XmUS41WxlTpi"
    "Kxi/ilg/FqJzOOdiYavDRT1c0CbsLOGCDhp0cEEHF8T8S7E+xq9hrJ8omLs03YAYL/DkLs+ovuACtGldjftIqSsJGQZct4lThz82"
    "Q33XTdR2PIf6tmuoTl1BZXwrXn0CvzqOeBUwHioGEYuxMZFJVXEuthaS8CpEHVHYJeq1cZ15ovYinbmjtE4epH3ya7RPHSRcnMX4"
    "PsavE5+dSzEi1BdIY2rPw4i5I7GJZi1cwLqhSClN2lhcrw3qmLz6Tqaf90omrr0Db+IK8KoYQHAxXTGK4o+Wmn11OO1b0Yyxrg5N"
    "zLykrkQEjAWxGM8DY9CwR2/uGPMHPsmpz/057ZOPY6tjsUJm1kDWvwXiwg6tQ8Sg7rPS2LL3KEZ2JxKUDasAmfA9wvY89e3PYffd"
    "P87Uc16IiE8UdMAFseCzZySZ/87ihSQW0IKYBEX77znViuTPzDpI0g7hVfAqNcLOPCce/jDHP/EujDpMpYa6MI1Ilgk3L7oCKDGT"
    "9Jg0pvauSTTzzIPAZx4iiBii9hLTN7yIPd/1y3iVLbjOIiKKEYNqEs4ZQUzMh8wLOnuLqqUQTlcZm0oSQjnUOUQsdmyKxac+z6GP"
    "/By9xZMYr0LMn5HcR5CNpgD92zSm9rq1eIepAsg6xYYihqjXZnzP89j//e9CXfz/GEt6xj2/ivGrgOJ6bZyLUDGxwNNMMGf3tZzq"
    "6bLRZs5saBpLg4uojM3QOvMkB97/IwRLpxHPz+4rG1sB1KzlgRXWMK0f+Lbi+Q2uuucnEFNFww5ivEyQptqgu3SS2cc/zcKRzxMS"
    "IX4dXASSnEYFnKIkmGe+70ZX0aMjRYUwxmA8n6B5jvq2q9n36v+Ai3rxa+aSVN24bXHibcjIv3QzEUPYXmDixm+lduVNhK3FOIpX"
    "MFjEehz7xDs4/Q/3EbbmURdQ33kd13zHzzK57zaibivBPjQH8Ej/9MsKClDGkTJzkojWegTNc0xf/yJm7ngt5x7+MF59iphQ9azk"
    "RhdQHNgwWf2ozrjEwEcB49c8H9QmDz4GbvzGBCceei/HH3w3GrSxfgWvMkb35EGeuPettM8+hfFrxO0MI1BDXd7U5r154WezwEJj"
    "wKjXYs8L/yX++I4BfEA3aIF14xd+VFHnsJUG4zv3Ixo/bBHFeBVapw9z4u8+hKk1EpQvlq8/Nk1v8TTHP/0BsD5O3aCcRXLOS4b4"
    "NBntn1LBp6mjMbiwy9j2qxnfdythez5GEwtObFMBzs8QaITxqvhjU4goYiTO6a3PwtOPEbZnMbbSF6IqLgrA+rSePkDYa2XC0GXN"
    "l6wQzchA1COJhZBcMjlxzR2gUdFysDFb5M1G6oMufxUZbYbUGKsmQVwUUR2bxvoNjPGSOoAm/+5QF1JpTGP9anKgpWxciu65FOSt"
    "XHyS3PuMT7iLQsZ23YipjqeOqnCvUXGnjohF9eveBeQebwrbxsGfwQUdJvfezMS+2wjaC2C8GMUzMcwbdVtM3fhtGOPF4lEKYI+s"
    "4jELw+ZiSNFFJQqpcVGCytg0xq/l4oCRqMNIoZeTlMtaAWQ1GaFzuCiKU3CJwZ70I+y75yeoTF1JsHSGsLNI1Fkkas6x8wVvYOrW"
    "e+g151EkCxEKNy77+lXHh4N5ZFwtdNjqGLYyDs4N+XC6wvnXdaqdMnLgAxtJCXSg7qN9BC4p86ZAjIgQdZtUtj6H537/73HmH+6j"
    "efRLmGqDbTe9jJmbX07U6+ZuqqVEQFbIAAd9eJoF9qffaM77x5mJNRYxBsUh2GVeQy96kc1b9+Osy1T0VmMNsvp+Xwliy5ogbcbg"
    "ei38xjS7X/Jm1DnUxKXdsLuUFHcGX1CGAX06/Ce0WE0o3KofNkhfRbL3vKqPfFEv71k52s9QCYYqkDpSDocmqaExpl/0iQK0NYcY"
    "kwWKebuSIML9jFxL6I6SnOOR1RNEdMh7loG0NXKK04i1LrNfPi6gHHWvpAjq4qg+YfOAQzCoi4p4voBTl+HvgksLgFmhqPBy0s/h"
    "lbIZ0EEhr6jISaVRXeL/kw85VHFWKNZlFmV9S+zes9OOcCEGJDmVYvFrk/iNcVzgxRV/1y/vZnQuHfEG0uBRJDuYIgbnQqJeJxcT"
    "yPI8wVHKnFgmUUVwSJaW5hFNPY+AWEuVxY2uAPoMTvawT62DNzPWgFRoHv484fwRoqgTn2rnEmFKIbbTUsCXz9azmEAMglKZ3EFl"
    "27W4IABTrhiu5tTlA8s0CDQY4xEp8emXPhqgA3hEnD2Y5F06pwOxiFx2LmBkSCtg8ifFJNSv2Iwe+uvfwEVhn70uJkH48oTP3M1F"
    "M3fQl1WSslkf122z7fbXcN1rfxENev2sWM8jpkkhHxEUwbkQF/VQZ+l2I6z1EOslihvlSsoGjSIIQzBCdcyn6luiSLOGfr0sFUBy"
    "AlRFoxB1QUbfKiJyUjKFuQBCE2xgwFu6YvqXpJIm8/UODdpEUQ+HxPDyUBdSErouN9EzviLnUNcjCBw7dvi8++f2MlYfAzycU1wY"
    "xO/PVnBiWVhqc+jIIp/5YptPf6HDuXPK2ITF4GI3d9koQPogTQKjBj1c2I1NpFfFjk3jj8/g1cYzODc9tZn4pQStOpfk5ooUIvsi"
    "WUUkYQqLTdhCxHX86StxQYQ6Qcz5xzFpyJbVo4xBbI2JLQ3+6Yu3Y/xK3HXpNP4SYr6hMSATINtA4eDRiN+59wzv/KNjhGFAo26J"
    "57LJJaQAo05REnGH7UVQR2PXDUxffxeN3TdTmdqDPz6DrY3H5jlh6mq+HJAoQD7yz5N0MmygEIRIgdFhRDAJiuhSy9NtZUrxjOOX"
    "MqYg4BnB2kqcXahlbkGp2zCOCVSK3EyTBrIOI3Dtdo//9rNX8OoXe/zQzx3iqaeVsYYhipQi9LShLcAQBy8WjQI0bDO1/1uYue27"
    "mLzmTmpjM7goIgp7MaffOVzUSSyA5gImWRYbz+fwIx+Rxticy1WCJTH/fdzxGeBtA/GAZEoWW6fYrRkSzmKBqJorSKhk9Yp2V3HN"
    "Hi+9c4oH/uAbefkPPsaRE02qVY2VQNaWcew9G+i+GEvYaVKZ3MFVr/yxGKJVg+u26C2eTaJnEz/8NB2TBHgZiONHUStGkzAzJFCH"
    "/4aWq3x6Ppaurw3OxZbFufhUizWxqXdp91Iaqybv00jfdoliPZ+FM8q1uyr84a/u5eU/9GWiyCRlcC6dYpACaixBa47xvbey/wff"
    "y8zz7iHstIg6iwlCZ2LzK7nauuSLNFIovsoK1fr+l+Rg4FyaZiTDA0aW586Xm5kATi4x6bkTMFhvTmdzaF/hVOP/VxU8z7Bwrsc3"
    "3zHFW39gN+3FCGvNmg9eN+spfjGGqDXH1P4Xcf33vYPK2A6CpXOoMRhjCr14w7B6WaZoWlYIGVWtU41TcegTQ8the2od9JmO0B7+"
    "6n33lSiDK2Yow05xP4bpuy9rhc5cwI9/32723zBDu2OT+EUvAQUwlqi9xOS+23jO9/wmBouGHbBekZevFwIlyvKWIIN/XYHGNRzP"
    "11XSw4cQRXOeI/1kkg5QV+m/ruSh5jQIKcHMcbQbg0PGEDhlcrrCv37tVsJ2hDVrmw+Y9epa0SjCG9/ONa/7FaxU0SiIzX354Yrm"
    "AJwR8C2DX8PN/jIqkTGBZYRRkWcY2+biEsnJTvqIhZg+UDXYI6Ar6Hv8F2uEqBnw7S+sMT7Ro9sNNr4FEGPQoMPul72ZyszVRJ0l"
    "NOnc0TIbR4eZYVmx6ibLMrd0/SrpOvp/Nd9XmFeTFM/QvltaXVAZW61OO+S63TVuu6FGtxNlaezGVAARwvYCjT23sPXWe3CtecR6"
    "g4V0Xc3MB+2bSUkApOX4BjKqW0XWvjKrOpQlaIyFsEsUtuNCU9gbHsHoKopMaFKwMtia5Vtumwbnx6+xkS2AOsfOb/5ePK+aoWNF"
    "W1nCQxgWmI3iZ8kygu4TSMt+QnP+Nftz1W1BKyhBvuhkPLpzT+O6LZx6TI5bxhpeX49zwUn+uajkSWGStRxkzSwRfNP+MbA60Ii7"
    "YRRAxEAUMrb3Vqb230XQXkJVihM1lhtDKrr6PrOhTl9W+IFSf1c+ipdRfQIjTE5WPtaMiRxFEU4Ms4e/gOs1Qapcs2+aSsNLkLxi"
    "pa8Q/6mMtGrGGIiE664apzFWIYrWLhA0a9qraGKm7swNd+FVJkCj3HNeBQdXZUTf42oTdR2hD7LCENUhirgcNVxKsWVGVBGiXou5"
    "Rz+B8SrghNtvrMXJgHO5tvNhn0eLPYiSBpGCWCF0sHWmytSWCmHk1kwDzFqifxr1wAhjV99BFHRBDCYFY7RoNnUZlq26URG6juBT"
    "91szyun9kC6TPrFUdcj9y9Th4fle1nuQMgZVsbVJmk99gdaJr4HfwPe6vPT2GnTjZpaCCxpoL5OCMvbJK3E/ROhgsiZM1SB0uvEs"
    "gIrgwoDGzucydsV+iHox2EP+VOsqg6shYVMJGcxbacn7dWFI7VYHBKkp7q/9NFTy99aSluWIJy6t+uUUVcQgLuD4Q+/H8yztpZA7"
    "b/G44+Ya7aZijSkMrChzSSjR1FLAKC6ICc4JFd9QqztcGG1AC6CKhj0m991KrTGNJE0ROkjCH36IdTTfPl83SauCeSSw0OtdDhTT"
    "3FO1GCSSqwjmDqKIlAKVfONHDnmUlKUcE0C9xiSHP/Z25g9+Bq/WAHx+/F9dhVfxcXlOoZbIKTrCG2Xk17gnQp1ifZ/6WH2DQsFJ"
    "mba+6/qEnKkZJMqQAD2P1hVkpFIKAqRIx9aSMqW/6LRIzSrw+/pCTO9R+AnVvE3oQzyaN/kx0VPp8wpj7p/Fa0xz5OO/y7FP/h7V"
    "Ro2F002+85VTfOcrpuksCl46kGpAwWUwUykPrZC+xTLiqHjxzKINVw4WMRi/Tm1mD1EYZsWYAb69jiZTFEidslLwBqKCiiYu3WUU"
    "MC1b8dxKWy1HcWnm4Uo9vCV2kGpS3lGHsQbr1fDqdYKlczz5l7/Cyb//EPWJSZqLPfZe6fFff3I7UcuhmjCeRmUVUpT+AP+B+DPi"
    "InAh6nqJ7zEbSwFUI8RaTH0KDYO46tbnyawCzpdBWF6WQXtSs6zxKTTWB+PFYJHGZ9lAzp+6zCL1eQalaqHmpofkU9YkEItJmw4X"
    "tGidfpz5g3/P2S/eT+/ME4xPb2XuXIutkz4fefu17NtWo7mkWKs5izbE96dslqTdSKWfXPbJpJJBys5FiQKsTVHIWzPzHwaYagNb"
    "34Jk3HzN+Ph6XtBssYEgo39rLAjjVahU6kSdBbonH6N5+kla544QtOeSYkpMzc5Ofx5YSZoMJRd0ZZW8tJFUDJjceBkcQXOO1unH"
    "6Zx+Eu21qDTGsbUx5s6G3HLDBH/wa3u5fX+DpTnB2qTylxZ4dEh4q2U2U1HxNYedS4oADpt1cNFdgGo8lLHWiONkXU7Q8sxWHKTR"
    "kcZkCxFDbXyG9tmnOPHQXzB74FN0Z09A2EJcEI+GpT9MMi3NMjDpQwuIjBSCR7KqXByMRdmYOsQi4tOTcbrnAiamhX/3A1fw8z+y"
    "jZm6T3NesV4cz6gkY7gzbqOMnEE1HGHUHOPJ4NRLtvXqBmMECVi/BsbGfL4VxazLtISWfiY5RaoOsR5G4Mgn38PT//dP6M2fwPc9"
    "HJZOYCH0k9+J+sOasuhTBrt/CtUpYTQzlP79rGV83OPmfR4vf8E03//PtvG8G8cIFpXWUlzHd4mbkVEpn6yuFC7Jf42BXuBYairi"
    "mTUrCHprWhuRPkiSB390qJBHPQEdLLonwyCsXyXqLvHVP/0ZZh/9JPXJrTH4shAyNu648+YKt906xdW7atQqKdVc40mfNi7NZqzd"
    "lLWTxhH510vwizi4TKxHMjy6WlV2bFGu29vg+r116pMWWkrzTBTjHiYbHDMCih72MZexlClrzAqLSwELiz2skY3nAkiAIBeF2Iz0"
    "IStPxtHVeAcH1sN1lzjwRz/GwlOfpzG9ncXZNtu2Kj/5o7t43d1b2H9VjUotOeEuR8UaVnnTVRJa+wBBQuEWiBwESrenLJ2JMFaw"
    "ni0Ud9LgUvNzFEVWTWwR6fdBOKd4oswtdJhdDPDshqSFO8Jukyjo4dl6QvDUwRl7ZdM+au6/SCFisl6VA3/671k49Hka09tYONXi"
    "275ljHf9/F6uu24c2kKnLTSXHE613xwqRZxocOj0MCG4ITCygsQNn3FvQXw6rZcjh8iQHpJRZd8V6WcCuZjBeIaz80KzrfieWTNy"
    "6BpaAINBktTLxFM6GVG+HVrgkeE9nS7CNrZw9KHf5+yX/ob69HYWznT456/exh/+5734gbB40mFtTPg01mJ0iFB1VIo5vOyspQCx"
    "H6zJsk48P4JQ86mLlDRv2fqUDpYhKsJXn+rQa4dUt3hEbiMpQDK6TaMertdCG1tHmLySP8yeoRlyLJJ83avQOXeMEw+9l2pjjOZs"
    "k2++bYL3//pV0DO0eorv24RRO6LfEB0+BmZEtVBX3e0gI0raMpBhDFT9ZFg8qEVcwsVxSjzj0ONzX+0AZqNyAoVea47O4lk02zsh"
    "ywySzWPuQ05Ekn551XHmHvkorr0A/gTjY1Xe8bNXUQW6HYdJmjH7iNowlqApkTDzcLMZXKgykm1YLOQsP3NuBVLD0HgwP3tGs9jB"
    "M0qwFPHwl9tI1SYubsPxAQwaBgSLZzCen5lLkdWMgNL+RA+VzHQaa5Gwy/xjn8av1WkthrzhNTv5xm+YormkeNbk8H0p2uDVCEBL"
    "PH2VQpu3lHghBWcgssLtlWWnKUsx0i/eTpPGaEHFUm14PHJwiS9+9Rx1P0p6BTciJUwjOmcOIdZkWLau0noU+no0VYAKrbnjNE8d"
    "xDmHlS6vf9UEGmjyGlJqtcrxBiUnYxnReVB2C5KDGktDxIaXJkZ3JLBc+0qOeSRpC3sySyBPntEE+hVf+fADZ+ksBnhWNnJzqNA8"
    "foAoCOMuKNHyKgaWccSFk6PqMGJozR4n6szTCy3XXV3jthsbhB2N++90OThNcqdWB/24rLK1bVWo9WBkoMJwImzhY2uJAJsasH7N"
    "wveUs2dC/uj+Jv54LTn9G5ETqIpXGyecO4rrzCeIoBZm8zwj7rWLCx7BwqkY3o08brxuksmJCr1Ak0bPHKljFMUwLbTkWs9WfEdS"
    "jhXkAkbe5H5fNIfw6Wj8h5gHqAi16SrvuW+WQ4fa1Cusqf9fW0aQOsRW6M6dpH36UAwL58gWz2wYoiT5djJyxauBGHZts3EhJCoz"
    "jWUoW0wZkpzLM+BTXEAZQwo1fR2YIlI0goNk2ChSGnXDwccX+c3fP0ZtTIjWYViEWdtuQEfQOsfpRz+OM36ym0hyHbojPOWQWT4Z"
    "bcu5jMPnGRdjNLoKKaUjWOQ8DuyoycV63jPvS8LWQVwst9PQRQ6REOe6/PAvHuLsXITvrx34s35BoFPErzL/6McI23MxM1b7tOlh"
    "1ZB8KXQY+OZciHNBjgSRp2tJcTmU5lG/HFtoNX5c9XxbEXMEUy3kkpLngaKFOYOD+0TigVeRxoNDGpPCv/2No3z875aYmOjPDFrr"
    "lZVr3hji1SYJZ08w/+iDSHUC58JcHT4HDQ8M7tUB3CTj4CUzeFGNCzUpmaPMSVRy+4B0SBPI6Lm9KWk1DVxjHz38cYsUu491Rdp6"
    "eWSoFtnREr/3MIwYawh+1fGm//Qk77z3DONbLFG4frsGzNp3BUVgLMceeh+91hzG+Ll+fCnFVCVvLQPq0A/0Eop5YdRbjjyZL+vq"
    "Svs5cgKQXMwnUuYMJz06okmKFn8Ve/y03+1D8efiipTLfZ/+303fUzmn+BbGZyocPNbknjcd4F33nmVii8VFbl1XTazDnECHVOp0"
    "Tz3Gqc+8j6te9VME86diu8aIhogSESPfSSRi4wqD6Q930iSy15EArQyQK4tZY3/YdDxw0uUGOgy6JnKzRzV/4vNvfaBmQH93cfbP"
    "SXVfwVqlWjGYmgdGOXGsw/s+9DRv/+BJTp0LmJzyCSM30Fesl8aQKMVvzHDyMx+kvutmZm55FdHiyWTFmwyKS9JeuFzOkAjPWC9j"
    "4WQM3dRzaqEfu7+wcUgFuFCbMJLV2nwPvAm/ZJplGcvBIKaf70XUpLNFSnT1jJCiEEW4Tsip+S5f/EKTv3rwHH/xsTMcO9ajOuYx"
    "MW4Jo+L7kHUaOr1uCqASt4k/8eGfJooCtt/67UStOcRFyUZuLfXqa+HkiZCkgSbuLiZtr0omaOgQUEfzE8OGcEyTyYvpefI9OH66"
    "zbvePRvP6XGun7mkmEHCBnbOFTqJMrKojdNV5+IytCSIKNk28wSxNPGWs8WlDidONzl6MuDwSeXEmQjXDvHrMDHl4yLNJoJdIKHu"
    "Is8JVIcai6hy+M/+I8HccXa98A1Yfzxe+ByGhSlgxR4CE/tQFxVmg/VXvvfHrxa7KAE3nFSjJRTOOcGrGJ4+2+HX3/E1sLmGkSyr"
    "0IwMWkTzpFjpK1DMNEdIsf2Tn/Ebovh+nqFS8WhUDaYWj4ELI13nwbDP6qDI+AEa6yOe4cTHf5fFr32S7Xe8lolr7qQytjUhXPYX"
    "QGRWPcEUbH08nrnba0LYiEkYxsS90svN7B01KUwoMHwhcS8UC0G5eS8JKjmEw5jOAS64BJeNx5mYqcaVyoHk3ZDvJ3VRimgOr5de"
    "0uPiJRvlGmGrDZaOPsLCk5+lMn0l43u/icauG2jM7MGrN1AXFbqJXNjF+DUWnno4zixcL1EUgxiXKM8gu0iHjFwfcAgaI3VhN2D3"
    "dp+3/cz+WMYuP17eFbgf5SHSKQStKeifjLT3PEs79Pjd/3mWxaUuRvqWbTj7TS7qTsFnbVSsuhDjVzGVOlFrjtkv/w2zj3wsBovE"
    "JEJ2/cYIjdAoAGOo1ifp9EhWw41Os3VZqlUe248FHQTKjimft/7wrr4SuVJtIeMCDjmaUdKSlg9AfIha8Ad/dY65uQjjr4QOXNyN"
    "ot6zuhJKNd6nZyt4fq3I/DGmIL1+s4bGCYBNBiUoCdM3jfqlJH0pdPJKaZpoMTYQglDonI2QtL0wWxVfHOcecwBNFsinW0u01Enm"
    "W8fskiMMuqVlM3x9bgwZavZU4xHpUhJcmSCStUYZSMavM8pbihYVYlj3YS6Ny2oUgJf4apPLGSRrCnH9+l2iCBrFTCTxEvq45Dac"
    "IngmTW035r7gizYtfPTgj1G+Or/pO+qnYmnurcVB0OU+Eym1imdj5aXYblZMEUwSv7rs9DsH9YZALVEgY6Ad0W7HfP1U1CrlEfcr"
    "5exy0RdLe8/+TsDRHza/jk1K3EBclIx8t4kQ86zz3BqYPMaYj/qHEEB1yCg6kT4Ipao4hcakxz8eaPH+vzjO8VMtrtnb4Hu/Yyc3"
    "P3ec7oJDbL/MK0ZRwqQ9bXNp1KphjCJyN7yH3hhNKF9SLBaZ/KClYjdqfmOo5CZtZ6vnhMJI+Wysa9L/MT7h+OB9T/PDv3SEVisC"
    "ehDO8fYPzfE/fvka3vCqGTqLLqn0JUCVkf74+dUNmefrfnfwsPQoa9oUA16VuaZmI+Wz+TwDwyCGlRy0uF2MIRU8yX8/djv1uuXg"
    "kRZv/tXH6YZdtkwZJiZrbNleI4iUN//yUxw83KFSJdlqGiubSXYGrcX21K8LBVgN5U58jxOnHRpESSQuuTFrI6rkuQ7fgSlvMrwj"
    "N4WBnVNsFe7/TJvFBY9GzdDrhYRRRBA46jVl/vQS9z1wAlNPdhonk72MJF1Jy2b4urk9fMWxf9kOHsW3jq8cXOTMbI9qxcbQbWpm"
    "tV+i7Zd1dcQuAWVI00/J66QuIeToqWb8kMQrtJu7KMIQ8vSZbkLhjuf5G09o96DVChIQbBSNQzaEOpgNvjI8KwL5XsTRI0t89qtL"
    "2DHTTwZK7KCBfVOUsPwSQUTK0WA6/ktiUOgbrjO4KEb08nsGROIA8fk3NSBy2WZS8ZXDx5ucm+3FNK5i+YjlSIm6qQCjGziMCBoJ"
    "f/zXs2AlWdBIf6iikAym0KxgE8tah+2LTxSrD9MWhoSqYnF0FyPuefE2/smdU8yf0T6KiLJwVnnxXTv49pfO0JsLEY2IohC8iIc+"
    "P0vYUTzrsaomlYsYB2x8Bci5gfpEhT9/YIkvPdKkPm4Jw2RFq7rslEvC3smNAxth54f1axRPaeSg4Vf5yG9fz+u+YzvWhfTaHTwN"
    "+Z5Xz/Anv/kcKraKI+YqWKMEzYg/+egituYndQIZWGwpI6YlXBTX25jaq2s9PXu9LmsNzbbyrc+f4G/e/VxcxxFFkhufbort4DqM"
    "TaGlxdFD5hTmzLw6pWLB+vDoEws8fa7Hldsq7L+mThhAGBmMZ+gGjontlnd94Bxv+pUjTIwrURitH8yzRuPPpTG1163J+9Nnx4N5"
    "FhbOdXjja7fy/rc9l2BR6PUE65k+uyib61dc6ao58qjkllNlk8Nyre7ZpBgXT+ZUlEZDEN9C6Gi1wzg9ldg6jW/z+D//b5FX/psn"
    "CXsOI65QBdygCqDWr235BS6hyzmlWjc8/A9NDh7p8KpvnWZs3CfoudyBdwUksby825TTP6FIL5fiAMl0dFDohDBwhFHfmlQrjtqM"
    "8r8/fo43vPUJFpsRvtXC+npZp60sa3KXxpa9RzGyu/CON6gFyL9Ba2Bxvscd3zjJb/301bz4+RMx2WIpottzRDpsb6XJiCGo5tay"
    "akJTyxWN0gAxHT6ZZAbWChVPMDUBG3H8eJPf+sBJ/vsHz6BiqVXtmnbvrpMCJEUOPSaNqT0PI+aOpPphNroLyH8GzzO0OoIReNkL"
    "Grzu7mlefPsYV11Ri9m2KIQJphsl8aLGwZ0mCqApx9DES5pstq/QxTQAmwDmXjKzN1CePhfyuUe7/OXfnuN//e0sx4+HNCbjGoVz"
    "67CdZO0VwMX9/O6z0pja+xER810aD8Kzl44C9KdnqTqa8wG4kK07PG65fpzn7Z/khqvr7NlRZceMz5YxQ70KVd/QqEC1YjG+QdUk"
    "q6YdLlR6XaEdBHRCR7MZcWaux5n5gOOnlceOdHn0YJOvPN7m6dMhREKlLlQrQhQtv71mgylAJGKsqvszqU3ve6tF3napKkDKzUsb"
    "SbuBo9dVcInj9oVqxVDzFd9Xql7EWEWpNzyq9SpiKogoYRgStAOa7Yh2AEFk6HagHUCv5yBMStEWKj74fjzAoUAWHrq7dJ1KvWug"
    "ABH6UzIxsfsFkTUPJcKXS04BhnV2G8kCvXSTp4s0/tMlX5orNOWGM6VxoJW0qJOkmRKTQ526HGtMV6zqyUaNASCykbvLq9V6X272"
    "ascR2bd8V8Szk5euCXDoyuzwWIgmVwCXEeuAtNycmjB3y9iZbPxS/zKPSATV47Va78vm9OnTSyo8IHHkE3GZXoWe1FSwrvSVXyCi"
    "l+uTIBIRVeGB06dPL8WFLnEfiXt5Lh1oePM6/7hZURFxH0ntmcyMyYOq7gnpVzs2r8vzcoKIqntiZkweTIfp2qNHj7YF84GkGrKp"
    "AJexAiAigvnA0aNH28SxbhwKjY/v2hp53gGB6YtOVNu81o1doTBrw3D/0tKJs6kLUMAsLZ04I/DbIkYu52Dw6/iKRIwI/PbS0okz"
    "qexLc01v8upTi18yIterruFmos3r4vt+EeNUv9aem3gefCVMkyJThKu+0jMqb9G1n0W0eV1k86+gRuUt8JVenpNiSz7CC7rzj3vV"
    "STHGvAQ0uCB4ePPaCFcgYjx1+kut+SPvS6CwaDmk0gJRfWrfx4zIy1RdAPibz/GSFb7vVB9ozx1+eSrblTiBDhAvCl+vqg+LGB8I"
    "N5/lJXeFIsZX1Ye9KHx9ctjdakihCsji4vGzvnJ3ogQeEGw+00vM7Ks+7Ct3Ly4ePztqvpQZCRiAmZ8/PJtTAn9TCS4ds58Kf37+"
    "8CzDpyetSAsvKIFTd3+iBG4TLdygKB+42Oe7+1cjfFYR4Stgut35dthZ+KBXnRQx8pIEMg4vMqV988rV9uOJmiLq9Bfb80d+qNud"
    "76wkfFaZ4qUcARN2Fx70KxN/ryLfZMRckQzWCVezgmHzWo8TrxEYK2KMKo+Ic29sLxx975AtXBekACWcYOGxsLP7PX6t01O4xYid"
    "SPcb5lKMTWVYPzMfpVQmEWMUPQXuN9pzE28Muge/Vs7zWYd2tCyXHBvbsdN51TeJyOtFZD/Fca/R6ldobV7LLxtA4+cu+cGaB1T1"
    "XhN239lsnjpZls16zyVIySPJi11XrU91XwG8RuClwNUiRnTo/LbNa9WPWMgNqXYKHFL4BHBfe676UXi8mxO8O9+FNhfa1m8LQNHO"
    "nWO1Xu1Wg74I5XbgalSvRNh90YfiXTonX1COIXIcOITwOYd8qlPp/CMnTzYpjviJLuR0/X849oscU/eYewAAAABJRU5ErkJggg=="
)
LOGO_28 = (
    "iVBORw0KGgoAAAANSUhEUgAAABwAAAAcCAYAAAByDd+UAAAGE0lEQVR42p2WXYhcZxnHf89z3jlzzsxOdhOTrPnYNNLEftJCElBQ"
    "WwoGpAi1XhSp1I8q3vQqiFpb/LgrooK2VgrqhSK2ICoF77TkRlFKI2jb1HyRmmazm24+dndm58ycc9738eKcmUyyawm+MAwM77z/"
    "5+P/f56/AAqEdMuu3WL6TYyHgJ1UR/j/jtXfFxBeNgnPZFfmzwMqAK3pPQcR/iAic2Y2cX/iiCKyMb5ZANvgPwgigpm9g/Fwf+Xc"
    "MUm37NpN0NdUdNYslEC0LjNRQpFhZV6HYogBItWjrkHUSCvg9Zl6EXXBwkU0HHJi+qSIzobgSwF3Y4RYIPiMdPsHSWdvpdGaQRsp"
    "BliZU/av0F88RX/xJFGcrk8RnJkvVaNZM56UdGb3oiDbzQxZlxlY8Mx94mtsO/Bp1Dk0ahDKosrUDMwI5ZCLr77E/CvPoS7eqCOG"
    "CIa9q4LM1sW5DkxE8cM+nVsOsOMjn+fs75/m9WcfIls6SznoUvauUvaX8YNVzBfsuv8rbL7z4/hBD5Foo0xFkFndmCFgIpgFXGuG"
    "UA7Ie5fJu5cIoUREEY2QyCEagQXM52zaewghoA5U6wrd8KwbE0TGSIhqFY8ZIERxm/2ffQ4LnkbSgVAQZEgIAZsoTOQcgyEMQgnm"
    "iZOIhlMsjGHFXccnVSyU+GwVbSRonLK28BanXjxCCB4RhVCCCDvv+xLNmV1Y3U8RIS8899yW8IG9m1nLCv51ImNpuaSdRoww3ST1"
    "LR8SJVPs+NjjdPYeQuMWweeEYlg9alZljuHS6UoGUtUtUqGfGd/+3A4ee+w2wnLB2YsDHv3GaY69uUbacoRgNaAI5gui1ib2P/pj"
    "OrccrHRnoRbvqNWj6lsVRAgTlKiws6Hh+8Jq17h1T5tnv76X+x9/E6sHg7vGyIzdh4/Q2XOQfGURjRq1sA0zGwt+PEEmGm/BIyqE"
    "cohTI1JwTlhbKbl3X8qd+1r882RGK1UUhOAL4untbL79PspsBRmBiYBoFVkjppm2iZMWcZLSSFIaSYJrNkk6MwyznOzMUQ7ePUMY"
    "+qrSJiRpg53bEkJpiAhORAhFTrLzDppTW/FFfm1mWgBR4vY0yxcX6F29VMvF6hwNar1e+NtveOrwOe69+y56qyUqUhFFhLhxTReu"
    "miYBbbZBoxtkKahGHH/5R+wZ/okPzQV0JK6aQIaS6oAHn+jwqcN30O96tA7YqCZRXthYdq7mNOYLzPyYGhY8zfYMx//4Ux7Z8SI/"
    "/NYBYudgPLTr2AxoROCFtW5x3UaJFLJByfxSjkZVZZwBohFF9xIhH44ZGUWO7soKW1aP8sz370F9QnfNT2DJxHqqfo9U6i1llN6Y"
    "nlZee2OVf5/pkzaVEMBhAXUxg8vvkF3+D+0dt+OzLhInZL1l5rYaaRwxyD1RJGPAhhNU5ZpazDADb4YC7Y6SlyVPP3+eYW5MxYIf"
    "6VBU8cMBC3/9Jfse+QEu3YQqaNzC0Gr3jWpY8YSFSzmDPNQZViRqOCNJIgaF58S5jO/9fJ6jr3aZ6jh8mNChhYBrdlg+/mdOv3SE"
    "bQcepjk1Q//yClaPsiozwxDihvDC7+Z541RGkijBQMRYvFxw6u0cb4GlKyWYMDXlCN7GfZfWzFyt6RHFe5Ve4oRer+CBD2/mlRfu"
    "op9VOpJ6GDhXGZTIQZYb6dYGv/jVPF9+6jTptENVUGSc2Qjw+vVkAdecQuN2VbfIEWx0QcblAxjmQCR84Tun2f/gMRbO9Wkliqjg"
    "nBAC18Am1pPe6F8qQxQwM5qx8taZjMUrOe0ppSwN7ysGeh/w3pMPPUVe0kmN+XeH1Sqy/2n2ZGwxaj5fdzNS6K0FPvnAJn723X3M"
    "vi8eG6dqnQmEkjwv+fvrXT7z1bNcXS2JnNxo4sYWQ1qb534i6BMWfMk6E1Vt7t5aYPes46MHN7Hn/U06qdBwEWuZZ2m15OTbGX/5"
    "RxezilAbOMZSNHJGeP6mbGKkMMyNfBBgXV8qr9dqRfXAfm+beNNGWARUZZ0VH43VEG7OCEeAFsOVC6419VsgqW1+ZyOrb1YlOPmp"
    "neJ7WH37tWn4YrZ8/gSg/wV44R5LAVNdRgAAAABJRU5ErkJggg=="
)

# ------------------------------------------------------------------ syntax highlighting
KW1 = set("as assert async await break continue del elif else except finally for from global "
          "if import nonlocal pass raise return try while with yield".split())
KW2 = set("def class lambda and or not is in True False None".split())
BUILTIN_T = set("int str float list dict set tuple bool bytes bytearray object type range "
                "frozenset complex slice memoryview property".split())
BUILTIN_F = set("print input len sum min max abs sorted enumerate zip map filter open isinstance "
                "issubclass round any all reversed iter next repr format hash id hex oct bin ord "
                "chr divmod pow vars dir getattr setattr hasattr delattr callable eval exec compile "
                "globals locals super staticmethod classmethod".split())
TOKEN = re.compile(
    r"(#[^\n]*)"
    r"|([rRbBfFuU]{0,2}(?:\"{3}[\s\S]*?(?:\"{3}|\Z)|'{3}[\s\S]*?(?:'{3}|\Z)"
    r"|\"(?:\\.|[^\"\\\n])*(?:\"|(?=\n)|\Z)|'(?:\\.|[^'\\\n])*(?:'|(?=\n)|\Z)))"
    r"|(\b0[xXoObB][\da-fA-F_]+\b|\b\d[\d_]*(?:\.\d*)?(?:[eE][+-]?\d+)?\b)"
    r"|(@[A-Za-z_][\w.]*)"
    r"|(\b[A-Za-z_]\w*\b)"
)


def tokenize(src):
    for m in TOKEN.finditer(src):
        t = m.group(0)
        if m.group(1):
            tag = "c"
        elif m.group(2):
            tag = "s"
        elif m.group(3):
            tag = "n"
        elif m.group(4):
            tag = "d"
        elif t in KW1:
            tag = "k"
        elif t in KW2:
            tag = "k2"
        else:
            before = src[max(0, m.start() - 10):m.start()]
            if re.search(r"\bdef\s+$", before):
                tag = "f"
            elif re.search(r"\bclass\s+$", before):
                tag = "t"
            elif t in ("self", "cls"):
                tag = "sf"
            elif t in BUILTIN_T or re.search(r"(Error|Exception|Warning)$", t):
                tag = "t"
            elif src[m.end():m.end() + 1] == "(" or t in BUILTIN_F:
                tag = "f"
            else:
                tag = "v"
        yield tag, m.start(), m.end()


def check_syntax(src):
    """Compile only (nothing is executed). Returns a dict for the first syntax error."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            compile(src, "main.py", "exec")
        except SyntaxError as e:
            ln = e.lineno or 1
            col = e.offset or 1
            return dict(name=type(e).__name__, msg=e.msg or "invalid syntax", line=ln, col=col,
                        end_line=getattr(e, "end_lineno", None) or ln,
                        end_col=getattr(e, "end_offset", None) or col + 1)
        except (ValueError, MemoryError, RecursionError):
            return None
    return None


# ------------------------------------------------------------------ static checks (nothing is executed)
# Finds mistakes that Python would only report when the line runs: wrong number of arguments,
# misspelled names, str + int, len(5), "x" > 3, for i in len(x), module.typo, ...
# It is deliberately cautious: a name's type is only trusted when that name is assigned exactly
# once in the whole file, so correct programs are not flagged.
SAFE_MODULES = {m.__name__: m for m in (math, random, string, time, json, re, datetime, collections, itertools,
                                        functools, statistics, operator)}
SAMPLES = {"int": 3, "float": 2.5, "str": "ab", "bool": True, "NoneType": None, "list": [], "tuple": (),
           "dict": {}, "set": set(), "bytes": b"ab"}
BINOPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
          ast.FloorDiv: operator.floordiv, ast.Pow: operator.pow, ast.Mod: operator.mod}
CMPOPS = {ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge}
RETURNS = {"input": "str", "str": "str", "repr": "str", "chr": "str", "bin": "str", "hex": "str", "oct": "str",
           "int": "int", "len": "int", "ord": "int", "id": "int", "hash": "int", "float": "float",
           "bool": "bool", "list": "list", "dict": "dict", "set": "set", "tuple": "tuple"}
ONE_ARG_BUILTINS = ("len", "abs", "sorted", "sum", "reversed", "any", "all", "enumerate", "list", "tuple",
                    "set", "iter", "round", "chr", "int", "float")
BUILTIN_NAMES = set(dir(builtins))
SPECIAL_NAMES = {"__file__", "__name__", "__doc__", "__builtins__", "__spec__", "__loader__", "__package__",
                 "__path__", "__class__", "__qualname__", "__module__", "__annotations__", "__dict__",
                 "exit", "quit", "copyright", "credits", "license", "help", "WindowsError"}


class _Params:
    def __init__(self, pos, posonly, vararg, kwonly, kwarg):
        self.pos, self.posonly, self.vararg, self.kwonly, self.kwarg = pos, posonly, vararg, kwonly, kwarg


def _params_from_ast(fn):
    a = fn.args
    pos = [x.arg for x in list(a.posonlyargs) + list(a.args)]
    nreq = len(pos) - len(a.defaults)
    return _Params([(n, i < nreq) for i, n in enumerate(pos)], {x.arg for x in a.posonlyargs},
                   a.vararg is not None, [(x.arg, d is None) for x, d in zip(a.kwonlyargs, a.kw_defaults)],
                   a.kwarg is not None)


def _params_for(obj):
    if not isinstance(obj, (types.BuiltinFunctionType, types.FunctionType, types.MethodType)):
        return None
    try:
        sig = inspect.signature(obj)
    except (ValueError, TypeError):
        return None
    pos, posonly, vararg, kwonly, kwarg = [], set(), False, [], False
    for p in sig.parameters.values():
        if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD):
            pos.append((p.name, p.default is p.empty))
            if p.kind == p.POSITIONAL_ONLY:
                posonly.add(p.name)
        elif p.kind == p.VAR_POSITIONAL:
            vararg = True
        elif p.kind == p.KEYWORD_ONLY:
            kwonly.append((p.name, p.default is p.empty))
        else:
            kwarg = True
    return _Params(pos, posonly, vararg, kwonly, kwarg)


def _plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def _names_list(names):
    q = [f"'{n}'" for n in names]
    if len(q) == 1:
        return q[0]
    if len(q) == 2:
        return f"{q[0]} and {q[1]}"
    return ", ".join(q[:-1]) + f", and {q[-1]}"


def _arity_error(label, P, call, builtin):
    """Same wording Python uses, or None when the call is fine (or can't be judged)."""
    if any(isinstance(a, ast.Starred) for a in call.args) or any(k.arg is None for k in call.keywords):
        return None
    npos, kws = len(call.args), [k.arg for k in call.keywords]
    maxpos = len(P.pos)
    req = sum(1 for _, r in P.pos if r)
    if npos > maxpos and not P.vararg:
        if builtin and maxpos == 1 and req == 1 and not P.kwonly and not P.kwarg:
            return f"{label}() takes exactly one argument ({npos} given)"
        took = _plural(maxpos, "positional argument") if req == maxpos else f"from {req} to {maxpos} positional arguments"
        return f"{label}() takes {took} but {npos} {'was' if npos == 1 else 'were'} given"
    allowed = {n for n, _ in P.pos if n not in P.posonly} | {n for n, _ in P.kwonly}
    for k in kws:
        if k not in allowed and not P.kwarg:
            return f"{label}() got an unexpected keyword argument '{k}'"
    first = {n for n, _ in P.pos[:npos]}
    for k in kws:
        if k in first:
            return f"{label}() got multiple values for argument '{k}'"
    filled = first | set(kws)
    missing = [n for n, r in P.pos if r and n not in filled]
    if missing:
        return f"{label}() missing {_plural(len(missing), 'required positional argument')}: {_names_list(missing)}"
    kwmissing = [n for n, r in P.kwonly if r and n not in filled]
    if kwmissing:
        return f"{label}() missing {_plural(len(kwmissing), 'required keyword-only argument')}: {_names_list(kwmissing)}"
    return None


class _Static:
    def __init__(self, src, tree, modules=True):
        self.lines = src.split("\n")
        self.tree = tree
        self.modules = modules      # trust stdlib introspection (only when the user's Python = ours)
        self.out = []
        self.counts = collections.Counter()
        self.defs, self.parents, self.bind_scope = {}, {}, {}
        self.module_alias, self.from_import, self.extra_bound = {}, {}, set()
        self.dynamic = False
        for node in ast.walk(tree):
            for child in ast.iter_child_nodes(node):
                self.parents[child] = node
            self.scan(node)
        self.bound = set(self.counts) | self.extra_bound
        self.types = {}
        assigns = [n for n in ast.walk(tree) if isinstance(n, ast.Assign) and len(n.targets) == 1
                   and isinstance(n.targets[0], ast.Name) and self.counts[n.targets[0].id] == 1]
        for _ in range(3):
            for a in assigns:
                t = self.etype(a.value)
                if t and t != "NoneType":       # `x = None` is usually a placeholder filled in elsewhere
                    self.types[a.targets[0].id] = t

    # ---- bindings (every name remembers the scope it was bound in)
    SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef, ast.Module)

    def scope_of(self, node):
        p = self.parents.get(node)
        while p is not None and not isinstance(p, self.SCOPES):
            p = self.parents.get(p)
        return p

    def visible(self, bound_scope, use):
        """Is a name bound in bound_scope the one that `use` refers to?"""
        s, first = self.scope_of(use), True
        while s is not None:
            if s is bound_scope:
                return first or not isinstance(bound_scope, ast.ClassDef)
            first = False
            s = self.scope_of(s)
        return False

    def bind(self, name, node):
        self.counts[name] += 1
        self.bind_scope.setdefault(name, self.scope_of(node))

    def scan(self, node):
        if isinstance(node, ast.Name):
            if isinstance(node.ctx, (ast.Store, ast.Del)):
                self.bind(node.id, node)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            self.bind(node.name, node)
            if not isinstance(node, ast.ClassDef):
                self.defs[node.name] = node
        elif isinstance(node, ast.arg):
            self.bind(node.arg, node)
        elif isinstance(node, ast.Import):
            for a in node.names:
                nm = a.asname or a.name.split(".")[0]
                self.bind(nm, node)
                if (a.asname is None or "." not in a.name) and a.name.split(".")[0] in SAFE_MODULES and (
                        a.asname is None or a.name in SAFE_MODULES):
                    self.module_alias[nm] = a.name.split(".")[0] if a.asname is None else a.name
        elif isinstance(node, ast.ImportFrom):
            for a in node.names:
                if a.name == "*":
                    self.dynamic = True
                    continue
                nm = a.asname or a.name
                self.bind(nm, node)
                if node.module in SAFE_MODULES and not node.level:
                    self.from_import[nm] = (node.module, a.name)
        elif isinstance(node, ast.ExceptHandler):
            if node.name:
                self.bind(node.name, node)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            self.extra_bound.update(node.names)
        elif isinstance(node, ast.Call):
            f = node.func
            if (isinstance(f, ast.Name) and f.id in ("exec", "globals")) or (
                    isinstance(f, ast.Attribute) and f.attr == "_convert_"):
                self.dynamic = True     # names may be created at run time: stay quiet
        else:
            kind = type(node).__name__
            if kind in ("MatchAs", "MatchStar") and getattr(node, "name", None):
                self.bind(node.name, node)
            elif kind == "MatchMapping" and getattr(node, "rest", None):
                self.bind(node.rest, node)
            elif kind in ("TypeVar", "ParamSpec", "TypeVarTuple") and getattr(node, "name", None):
                self.bind(node.name, node)

    def builtin_ok(self, name):
        return self.counts.get(name, 0) == 0 and name in BUILTIN_NAMES and not self.dynamic

    # ---- types of simple expressions
    def etype(self, n):
        if isinstance(n, ast.Constant):
            nm = type(n.value).__name__
            return nm if nm in SAMPLES else None
        if isinstance(n, ast.JoinedStr):
            return "str"
        if isinstance(n, (ast.List, ast.ListComp)):
            return "list"
        if isinstance(n, ast.Tuple):
            return "tuple"
        if isinstance(n, (ast.Dict, ast.DictComp)):
            return "dict"
        if isinstance(n, (ast.Set, ast.SetComp)):
            return "set"
        if isinstance(n, ast.Name):
            t = self.types.get(n.id)
            return t if t and self.visible(self.bind_scope[n.id], n) else None
        if isinstance(n, ast.BinOp):
            lt, rt = self.etype(n.left), self.etype(n.right)
            if lt and rt and type(n.op) in BINOPS:
                if isinstance(n.op, ast.Mod) and lt in ("str", "bytes"):
                    return lt
                try:
                    return type(BINOPS[type(n.op)](SAMPLES[lt], SAMPLES[rt])).__name__
                except Exception:
                    return None
            return None
        if isinstance(n, ast.UnaryOp):
            if isinstance(n.op, ast.Not):
                return "bool"
            t = self.etype(n.operand)
            return t if t in ("int", "float") and isinstance(n.op, (ast.USub, ast.UAdd)) else None
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and self.builtin_ok(n.func.id):
            return RETURNS.get(n.func.id)
        return None

    # ---- reporting (ast offsets are UTF-8 bytes; the editor counts characters)
    def _col(self, lineno, off):
        line = self.lines[lineno - 1] if 0 < lineno <= len(self.lines) else ""
        return len(line.encode("utf-8")[:off].decode("utf-8", "ignore"))

    def in_old_fstring(self, node):
        if sys.version_info >= (3, 12):
            return False        # before 3.12 positions inside f-strings are unreliable
        p = self.parents.get(node)
        while p is not None:
            if isinstance(p, ast.JoinedStr):
                return True
            p = self.parents.get(p)
        return False

    def report(self, node, name, msg, attr=None):
        if not hasattr(node, "lineno") or self.in_old_fstring(node):
            return
        l1, l2 = node.lineno, getattr(node, "end_lineno", node.lineno)
        c1 = self._col(l1, node.col_offset) + 1
        c2 = self._col(l2, getattr(node, "end_col_offset", node.col_offset + 1)) + 1
        if attr:                                    # underline only the attribute name
            l1, c1 = l2, c2 - len(attr)
        self.out.append(dict(name=name, msg=msg, line=l1, col=c1, end_line=l2, end_col=c2))

    def dym(self, word, pool):
        m = difflib.get_close_matches(word, [p for p in pool if not p.startswith("__")], 1, 0.75)
        return f". Did you mean: '{m[0]}'?" if m else ""

    # ---- the checks
    def run(self):
        for node in ast.walk(self.tree):
            try:
                if isinstance(node, ast.Call):
                    self.check_call(node)
                elif isinstance(node, ast.BinOp):
                    self.check_binop(node)
                elif isinstance(node, ast.Compare):
                    self.check_compare(node)
                elif isinstance(node, ast.Attribute):
                    self.check_attribute(node)
                elif isinstance(node, ast.Subscript):
                    self.check_subscript(node)
                elif isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)):
                    self.check_iter(node.iter)
                elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                    self.check_name(node)
            except Exception:
                continue
        seen, res = set(), []
        for d in sorted(self.out, key=lambda d: (d["line"], d["col"])):
            key = (d["line"], d["col"], d["msg"])
            if key not in seen:
                seen.add(key)
                res.append(d)
        return res[:50]

    def check_name(self, n):
        if self.dynamic or n.id in self.bound or n.id in BUILTIN_NAMES or n.id in SPECIAL_NAMES:
            return
        self.report(n, "NameError", f"name '{n.id}' is not defined" + self.dym(n.id, self.bound | BUILTIN_NAMES))

    def callee(self, f):
        """-> (label, _Params, is_builtin) for calls we can judge, else None."""
        if isinstance(f, ast.Name):
            n, c = f.id, self.counts.get(f.id, 0)
            if c == 1 and n in self.defs:
                fn = self.defs[n]
                if (not fn.decorator_list and not isinstance(self.parents.get(fn), ast.ClassDef)
                        and self.visible(self.bind_scope[n], f)):
                    return n, _params_from_ast(fn), False
            elif c == 1 and n in self.from_import and self.modules and self.visible(self.bind_scope[n], f):
                mod, attr = self.from_import[n]
                P = _params_for(getattr(SAFE_MODULES[mod], attr, None))
                return (f"{mod}.{attr}", P, True) if P else None
            elif c == 0 and n in BUILTIN_NAMES and not self.dynamic:
                obj = getattr(builtins, n)
                if isinstance(obj, types.BuiltinFunctionType):
                    P = _params_for(obj)
                    return (n, P, True) if P else None
        elif isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and self.modules:
            alias = f.value.id
            if (self.counts.get(alias, 0) == 1 and alias in self.module_alias
                    and self.visible(self.bind_scope[alias], f)):
                mod = SAFE_MODULES[self.module_alias[alias]]
                P = _params_for(getattr(mod, f.attr, None))
                return (f"{mod.__name__}.{f.attr}", P, True) if P else None
        return None

    def check_call(self, call):
        f = call.func
        ft = self.etype(f) if isinstance(f, ast.Name) else None
        if ft:
            self.report(f, "TypeError", f"'{ft}' object is not callable")
            return
        info = self.callee(f)
        if info:
            label, P, builtin = info
            msg = _arity_error(label, P, call, builtin)
            if msg:
                self.report(call, "TypeError", msg)
                return
        if isinstance(f, ast.Name) and self.builtin_ok(f.id):
            plain = not call.keywords and not any(isinstance(a, ast.Starred) for a in call.args)
            if f.id in ONE_ARG_BUILTINS and plain and len(call.args) == 1:
                t = self.etype(call.args[0])
                if t:
                    try:
                        getattr(builtins, f.id)(SAMPLES[t])
                    except TypeError as e:
                        self.report(call.args[0], "TypeError", str(e))
                    except Exception:
                        pass            # e.g. int("ab") is a ValueError, which depends on the value
            elif f.id == "range" and plain:
                for a in call.args:
                    t = self.etype(a)
                    if t:
                        try:
                            range(SAMPLES[t])
                        except TypeError as e:
                            self.report(a, "TypeError", str(e))
                        except Exception:
                            pass

    def check_binop(self, n):
        lt, rt = self.etype(n.left), self.etype(n.right)
        if not (lt and rt and type(n.op) in BINOPS) or (isinstance(n.op, ast.Mod) and lt in ("str", "bytes")):
            return
        try:
            BINOPS[type(n.op)](SAMPLES[lt], SAMPLES[rt])
        except TypeError as e:
            self.report(n, "TypeError", str(e))
        except Exception:
            pass

    def check_compare(self, n):
        if len(n.ops) != 1 or type(n.ops[0]) not in CMPOPS:
            return
        lt, rt = self.etype(n.left), self.etype(n.comparators[0])
        if lt and rt:
            try:
                CMPOPS[type(n.ops[0])](SAMPLES[lt], SAMPLES[rt])
            except TypeError as e:
                self.report(n, "TypeError", str(e))

    def check_attribute(self, n):
        if not isinstance(n.ctx, ast.Load) or not isinstance(n.value, ast.Name):
            return
        name = n.value.id
        t = self.etype(n.value)
        if (self.modules and self.counts.get(name, 0) == 1 and name in self.module_alias
                and self.visible(self.bind_scope[name], n)):
            mod = SAFE_MODULES[self.module_alias[name]]
            if not hasattr(mod, n.attr):
                self.report(n, "AttributeError", f"module '{mod.__name__}' has no attribute '{n.attr}'"
                            + self.dym(n.attr, dir(mod)), attr=n.attr)
        elif t:
            if not hasattr(SAMPLES[t], n.attr):
                self.report(n, "AttributeError", f"'{t}' object has no attribute '{n.attr}'"
                            + self.dym(n.attr, dir(SAMPLES[t])), attr=n.attr)

    def check_subscript(self, n):
        if not isinstance(n.ctx, ast.Load):
            return
        vt = self.etype(n.value)
        sl = n.slice
        if hasattr(ast, "Index") and isinstance(sl, getattr(ast, "Index")):   # Python 3.8
            sl = sl.value
        if vt in ("int", "float", "bool", "NoneType", "set"):
            try:
                SAMPLES[vt][0]
            except TypeError as e:
                self.report(n, "TypeError", str(e))
        elif vt in ("str", "list", "tuple") and not isinstance(sl, ast.Slice):
            it = self.etype(sl)
            if it and it not in ("int", "bool"):
                try:
                    SAMPLES[vt][SAMPLES[it]]
                except TypeError as e:
                    self.report(sl, "TypeError", str(e))
                except Exception:
                    pass

    def check_iter(self, it):
        t = self.etype(it)
        if t in ("int", "float", "bool", "NoneType"):
            self.report(it, "TypeError", f"'{t}' object is not iterable")


def static_check(src, modules=True):
    """List of problems found without running anything. Never raises."""
    try:
        tree = ast.parse(src)
        return _Static(src, tree, modules).run()
    except Exception:
        return []


# ------------------------------------------------------------------ plain-language explanations
EXPLAIN_RULES = [
    (r"IndentationError: expected an indented block after (.+?) on line (\d+)",
     "After a line that ends with ':' ({0}, line {1}) Python needs the next line pushed in (indented). "
     "The highlighted line is not, so Python sees an empty block.",
     "Add 4 spaces at the start of the highlighted line so it sits inside the block. "
     "If the block should do nothing, write 'pass' there."),
    (r"IndentationError: unexpected indent",
     "This line starts further to the right than the line above it, but nothing above opened a block.",
     "Remove the extra spaces so it lines up with the line above."),
    (r"IndentationError: unindent does not match",
     "Indentation must come in matching levels. The spaces on this line do not match any earlier line.",
     "Use 4 spaces per level and make this line line up exactly with an earlier line."),
    (r"TabError",
     "The code mixes tab characters and spaces to indent, and Python cannot tell how deep the lines are.",
     "Use only spaces (4 per level). The Fix button turns every tab into 4 spaces."),
    (r"SyntaxError: expected ':'",
     "Lines that start a block (if, elif, else, for, while, def, class, try, except, with) must end with a colon.",
     "Add ':' at the end of the highlighted line."),
    (r"SyntaxError: '([(\[{])' was never closed",
     "A bracket '{0}' was opened but never closed.",
     "Add the matching closing bracket, usually at the end of that line."),
    (r"SyntaxError: unterminated string literal",
     "A string started with a quote mark, but the closing quote is missing on that line.",
     "Add the same quote mark at the end of the string."),
    (r"SyntaxError: unterminated triple-quoted string",
     "A string that started with three quotes is never closed.",
     "Add the three closing quotes where the string should end."),
    (r"SyntaxError: unmatched '(.)'",
     "There is a closing bracket '{0}' with no matching opening bracket before it.",
     "Remove it, or add the missing opening bracket."),
    (r"SyntaxError: Missing parentheses in call to 'print'",
     "In Python 3, print is a function, so what you print goes inside brackets.",
     "Write print(...) with your text between the brackets."),
    (r"SyntaxError: .*Maybe you meant '==' ",
     "A single '=' stores a value in a variable. To compare two values (in if or while) you need '=='.",
     "Change '=' to '==' in the highlighted part."),
    (r"SyntaxError: invalid syntax\. Perhaps you forgot a comma",
     "Two things sit next to each other where Python expected a comma between them.",
     "Add a comma between the items in the highlighted part, or check for a missing operator such as + ."),
    (r"(?:Syntax|Indentation)Error",
     "Python could not understand this line.",
     "Look at the highlighted part and at the line above it. A missing bracket, quote, comma or colon on the "
     "line above often causes this error."),
    (r"NameError: name '(\w+)' is not defined\. Did you mean: '(\w+)'",
     "'{0}' is used here, but there is no variable, function or import with that name. It looks like a typo.",
     "Python suggests '{1}'. The Fix button applies it."),
    (r"NameError: name '(\w+)' is not defined",
     "'{0}' is used here, but nothing with that name exists at this point in the program.",
     "Check the spelling, give it a value before using it (for example {0} = 0), or add 'import {0}' if it is a module."),
    (r"UnboundLocalError",
     "A variable was used inside a function before it was given a value there.",
     "Assign the variable before you use it, or pass it into the function as an argument."),
    (r"TypeError: [\w.]+\(\) takes exactly one argument",
     "This function measures or converts one thing, but you gave it more than one value.",
     "Remove the extra argument. The Fix button does that for you."),
    (r"TypeError: [\w.]+\(\) takes .*positional arguments? but",
     "The function was called with more values than it accepts.",
     "Remove the extra argument(s), or add a parameter to the function definition."),
    (r"TypeError: [\w.]+\(\) missing \d+ required",
     "The function needs more values than you gave it.",
     "Add the missing argument(s) named in the message."),
    (r"TypeError: [\w.]+\(\) got an unexpected keyword argument '(\w+)'",
     "The function has no parameter called '{0}'.",
     "Check the parameter names where the function is defined."),
    (r"TypeError: [\w.]+\(\) got multiple values for argument '(\w+)'",
     "The value for '{0}' was given twice: once by position and once by name.",
     "Give it only once."),
    (r'TypeError: can only concatenate str \(not "(\w+)"\) to str',
     "You cannot join text and a {0} with +.",
     "Turn the number into text first: \"Age: \" + str(age), or use an f-string: f\"Age: {{age}}\"."),
    (r"TypeError: unsupported operand type\(s\) for (.+?): '(\w+)' and '(\w+)'",
     "The operator {0} does not work between a '{1}' and a '{2}'.",
     "Convert one side so both are the same kind, for example int(...) or str(...)."),
    (r"TypeError: '(<|<=|>|>=)' not supported between instances of '(\w+)' and '(\w+)'",
     "You compared a '{1}' with a '{2}'. input() always gives text, even when the user types digits.",
     "Convert the text first: int(input(...)), or int(age)."),
    (r"TypeError: object of type '(\w+)' has no len\(\)",
     "len() counts the items in text, lists and so on. A '{0}' has no length.",
     "Check which variable you meant, or turn the number into text first: len(str(n))."),
    (r"TypeError: 'NoneType' object is not (?:subscriptable|iterable|callable)",
     "A variable holds None (nothing). This often happens when a function has no return, or when a method "
     "such as list.sort() is assigned to a variable.",
     "Check where the variable gets its value and make sure it is not None."),
    (r"TypeError: '(\w+)' object is not iterable",
     "A for loop needs something it can go through, like a list, text or range(...). A '{0}' cannot be looped over.",
     "To repeat N times write: for i in range(N). To go through positions write: for i in range(len(x))."),
    (r"TypeError: 'float' object cannot be interpreted as an integer",
     "range() needs whole numbers, but / always gives a decimal (3 / 2 is 1.5).",
     "Use // for whole-number division, or wrap the value in int(...)."),
    (r"TypeError: 'str' object cannot be interpreted as an integer",
     "range() needs a number, but got text. input() always returns text.",
     "Convert it first with int(...)."),
    (r"TypeError: '(\w+)' object is not callable",
     "A '{0}' value is written like a function call name(...), but it is not a function.",
     "Rename the variable that hides the function, or remove the brackets."),
    (r"TypeError: '(\w+)' object is not subscriptable",
     "[...] picks items out of text, lists, tuples and dictionaries. A '{0}' has no items to pick.",
     "Check which variable you meant, and what type it holds."),
    (r"TypeError: (?:list|string|tuple) indices must be integers",
     "A position in a list or text must be a whole number.",
     "Use an int, for example items[int(i)]."),
    (r"AttributeError: module '(\w+)' has no attribute '(\w+)'",
     "The module '{0}' does not contain '{1}'. This is usually a typo.",
     "Check the spelling. If Python suggests a name in the message, the Fix button applies it."),
    (r"AttributeError: 'NoneType' object has no attribute '(\w+)'",
     "A variable holds None (nothing), so it has no '{0}'. A function without return, or a method such as "
     "list.sort(), gave None.",
     "Check where the variable gets its value."),
    (r"AttributeError: '(\w+)' object has no attribute '(\w+)'",
     "A {0} value has no '{1}'.",
     "Check the spelling and what type the variable really holds."),
    (r"ZeroDivisionError",
     "You divided by zero. When this line ran, the number on the right of /, // or % was 0.",
     "Check the value before dividing, for example: if b != 0: ..."),
    (r"IndexError",
     "You asked for a position that does not exist. Positions start at 0, so the last one is len(x) - 1.",
     "Check the length first, or loop with for item in x."),
    (r"KeyError",
     "The dictionary has no entry with that key.",
     "Check the spelling of the key, or use d.get(key) which gives None instead of stopping."),
    (r"ValueError: invalid literal for int\(\)",
     "int() was given text that is not a whole number (letters, spaces or a decimal point).",
     "Check what was typed, use float() for decimals, or catch it with try / except ValueError."),
    (r"ValueError: could not convert string to float",
     "float() was given text that is not a number.",
     "Check what was typed, or catch it with try / except ValueError."),
    (r"ModuleNotFoundError: No module named '([\w.]+)'",
     "Python cannot find a module called '{0}'. It is not installed, or the name is misspelled.",
     "If it is a package, install it with: python -m pip install {0}"),
    (r"FileNotFoundError",
     "There is no file with that name in the folder the program runs from.",
     "Check the name and save your script in the same folder as the file."),
    (r"EOFError",
     "input() was called but there was no more input to read.",
     "Type your answer in the Input box under the output and press Enter when the program asks."),
    (r"RecursionError",
     "A function kept calling itself and never stopped.",
     "Add a stopping condition so the function eventually returns without calling itself."),
]


def explain(d):
    """(why, how) in plain words for a problem dict."""
    text = f"{d['name']}: {d['msg']}"
    for rx, why, how in EXPLAIN_RULES:
        m = re.match(rx, text, re.S)
        if m:
            g = m.groups()
            try:
                return why.format(*g), how.format(*g)
            except (IndexError, KeyError):
                return why, how
    return (f"Python stopped with a {d['name']}.",
            "Read the message above. The highlighted line is where it happened.")


# ------------------------------------------------------------------ one-click fixes
STD_IMPORTS = {"math", "random", "os", "sys", "json", "re", "time", "datetime", "string", "collections",
               "itertools", "functools", "statistics", "operator", "copy", "csv"}


def line_starts(src):
    return [0] + [m.end() for m in re.finditer("\n", src)]


def to_offset(src, line, col0, starts=None):
    starts = starts or line_starts(src)
    line = min(max(line, 1), len(starts))
    return min(starts[line - 1] + max(col0, 0), len(src))


def apply_edits(src, edits):
    """edits: (start, end, replacement) offsets into src; applied back to front."""
    for a, b, t in sorted(edits, key=lambda e: e[0], reverse=True):
        src = src[:a] + t + src[b:]
    return src


def _indent_of(line):
    return len(line) - len(line.lstrip(" \t"))


def _code_end(line):
    """Index just after the last code character, ignoring a trailing # comment."""
    q, i = None, 0
    while i < len(line):
        c = line[i]
        if q:
            if c == "\\":
                i += 2
                continue
            if c == q:
                q = None
        elif c in "\"'":
            q = c
        elif c == "#":
            return len(line[:i].rstrip())
        i += 1
    return len(line.rstrip())


def _open_stack(line):
    st, q, i = [], None, 0
    while i < len(line):
        c = line[i]
        if q:
            if c == "\\":
                i += 2
                continue
            if c == q:
                q = None
        elif c in "\"'":
            q = c
        elif c == "#":
            break
        elif c in "([{":
            st.append(c)
        elif c in ")]}" and st:
            st.pop()
        i += 1
    return st


def _fx(desc, edits):
    return {"desc": desc, "edits": edits}


def _wrap(a, b, fn):
    return [(a, a, fn + "("), (b, b, ")")]


def _import_pos(src):
    try:
        body = ast.parse(src).body
    except SyntaxError:
        return 0
    i = 0
    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
            and isinstance(body[0].value.value, str):
        i = 1
    while i < len(body) and isinstance(body[i], ast.ImportFrom) and body[i].module == "__future__":
        i += 1
    if i >= len(body):
        return len(src)
    first = body[i]
    ln = min([first.lineno] + [x.lineno for x in getattr(first, "decorator_list", [])])
    return to_offset(src, ln, 0)


def make_fix(src, d):
    """A dict {desc, edits} that repairs the problem, or None. Never raises."""
    try:
        return _make_fix(src, d)
    except Exception:
        return None


def _make_fix(src, d):
    S, lines = line_starts(src), src.split("\n")
    name, msg, ln = d["name"], d["msg"], d["line"]
    L = lines[ln - 1] if 1 <= ln <= len(lines) else ""

    def off(l, c):
        return to_offset(src, l, c, S)

    span = None
    if d.get("col"):
        a = off(ln, d["col"] - 1)
        b = off(d.get("end_line", ln), max(d.get("end_col", d["col"] + 1) - 1, 0))
        span = (a, max(a, b))

    if name == "ModuleNotFoundError":
        m = re.match(r"No module named '([\w.]+)'", msg)
        pkg = pip_package(m.group(1)) if m else None
        return {"desc": f"install '{pkg}' with pip", "edits": [], "pip": pkg} if pkg else None

    # ---------- syntax and indentation
    if name in ("SyntaxError", "IndentationError", "TabError"):
        if msg == "expected ':'":
            end = off(ln, _code_end(L))
            return _fx(f"add ':' at the end of line {ln}", [(end, end, ":")])
        m = re.match(r"expected an indented block after (.+?) on line (\d+)", msg)
        if m:
            ref = int(m.group(2))
            want = _indent_of(lines[ref - 1] if 1 <= ref <= len(lines) else "") + 4
            if ln > len(lines):
                return _fx("add 'pass' inside the block", [(len(src), len(src), "\n" + " " * want + "pass")])
            if not L.strip():
                return _fx(f"add 'pass' inside the block (line {ln})", [(off(ln, 0), off(ln, len(L)), " " * want + "pass")])
            return _fx(f"indent line {ln} by 4 spaces", [(off(ln, 0), off(ln, _indent_of(L)), " " * want)])
        if msg == "unexpected indent":
            prev = next((x for x in reversed(lines[:ln - 1]) if x.strip() and not x.lstrip().startswith("#")), "")
            return _fx(f"remove the extra indentation on line {ln}",
                       [(off(ln, 0), off(ln, _indent_of(L)), " " * _indent_of(prev))])
        if msg.startswith("unindent does not match"):
            cur = _indent_of(L)
            cands = sorted({_indent_of(x) for x in lines[:ln - 1] if x.strip() and not x.lstrip().startswith("#")})
            want = max([c for c in cands if c <= cur] or [0])
            if want == cur:
                want = max([c for c in cands if c < cur] or [0])
            return _fx(f"line up line {ln} with an earlier line", [(off(ln, 0), off(ln, cur), " " * want)])
        if name == "TabError" or "inconsistent use of tabs" in msg:
            edits = []
            for i, x in enumerate(lines, 1):
                ws = re.match(r"[ \t]*", x).group(0)
                if "\t" in ws:
                    edits.append((off(i, 0), off(i, len(ws)), ws.replace("\t", "    ")))
            return _fx("replace tabs with 4 spaces", edits) if edits else None
        m = re.match(r"'([(\[{])' was never closed", msg)
        if m and _open_stack(L) == [m.group(1)]:
            closer = {"(": ")", "[": "]", "{": "}"}[m.group(1)]
            end = off(ln, _code_end(L))
            return _fx(f"add '{closer}' at the end of line {ln}", [(end, end, closer)])
        if msg.startswith("unterminated string literal") and span:
            q = next((c for c in L[d["col"] - 1:] if c in "\"'"), None)
            if q:
                end = off(ln, len(L.rstrip()))
                return _fx(f"add the closing {q} at the end of line {ln}", [(end, end, q)])
        m = re.match(r"unmatched '([)\]}])'", msg)
        if m and span and src[span[0]:span[0] + 1] == m.group(1):
            return _fx(f"remove the extra '{m.group(1)}'", [(span[0], span[0] + 1, "")])
        if msg.startswith("Missing parentheses in call to 'print'"):
            m = re.match(r"^(\s*)print\s+(.*\S)\s*$", L)
            if m and "#" not in m.group(2):
                return _fx("add brackets: print(...)", [(off(ln, 0), off(ln, len(L)), f"{m.group(1)}print({m.group(2)})")])
        if "Maybe you meant '==' " in msg and span:
            seg = src[span[0]:span[1]]
            pos = [x.start() for x in re.finditer(r"(?<![=!<>:])=(?!=)", seg)]
            if len(pos) == 1:
                return _fx("change '=' to '=='", [(span[0] + pos[0], span[0] + pos[0] + 1, "==")])
        return None

    # ---------- names and attributes
    def word_at(word, prefix=""):
        if span and src[span[0]:span[1]] == word:
            return span[0]
        m = re.search(prefix + r"\b" + re.escape(word) + r"\b", L)
        return off(ln, m.end() - len(word)) if m else None

    if name == "NameError":
        m = re.match(r"name '(\w+)' is not defined(?:\. Did you mean: '(\w+)'\?)?", msg)
        if m:
            bad, good = m.group(1), m.group(2)
            if good:
                a = word_at(bad)
                if a is not None:
                    return _fx(f"change '{bad}' to '{good}'", [(a, a + len(bad), good)])
            elif import_line_for(bad):
                p = _import_pos(src)
                line = import_line_for(bad)
                return _fx(f"add '{line}' at the top", [(p, p, line + "\n")])
        return None
    if name == "AttributeError":
        m = re.search(r"has no attribute '(\w+)'\. Did you mean: '(\w+)'\?", msg)
        if m:
            bad, good = m.group(1), m.group(2)
            a = word_at(bad, r"\.")
            if a is not None:
                return _fx(f"change '{bad}' to '{good}'", [(a, a + len(bad), good)])
        return None

    # ---------- type mistakes (need the exact expression)
    if name == "TypeError" and span:
        tree = ast.parse(src)

        def nspan(n):
            return (off(n.lineno, _char_col(lines, n.lineno, n.col_offset)),
                    off(n.end_lineno, _char_col(lines, n.end_lineno, n.end_col_offset)))

        def find(*classes):
            for n in ast.walk(tree):
                if (not classes or isinstance(n, classes)) and hasattr(n, "end_lineno") and nspan(n) == span:
                    return n
            return None

        m = re.match(r"[\w.]+\(\) takes (?:exactly one argument \((\d+) given\)|(?:from \d+ to )?(\d+) "
                     r"positional arguments? but (\d+) (?:was|were) given)", msg)
        if m:
            keep = 1 if m.group(1) else int(m.group(2))
            call = find(ast.Call)
            if call and len(call.args) > keep and not any(isinstance(a, ast.Starred) for a in call.args):
                extra = len(call.args) - keep
                start = nspan(call.args[keep - 1])[1] if keep else nspan(call.args[0])[0]
                return _fx(f"remove the {extra} extra argument{'s' if extra > 1 else ''}",
                           [(start, nspan(call.args[-1])[1], "")])
            return None
        if re.match(r'can only concatenate str \(not "\w+"\) to str', msg):
            n = find(ast.BinOp)
            if n:
                return _fx("convert the number with str(...)", _wrap(*nspan(n.right), "str"))
        m = re.match(r"unsupported operand type\(s\) for \+: '(\w+)' and 'str'", msg)
        if m:
            n = find(ast.BinOp)
            if n:
                return _fx("convert the number with str(...)", _wrap(*nspan(n.left), "str"))
        m = re.match(r"'(<|<=|>|>=)' not supported between instances of '(\w+)' and '(\w+)'", msg)
        if m:
            n = find(ast.Compare)
            lt, rt = m.group(2), m.group(3)
            if n and lt == "str" and rt in ("int", "float"):
                fn = "float" if rt == "float" else "int"
                return _fx(f"convert the text with {fn}(...)", _wrap(*nspan(n.left), fn))
            if n and rt == "str" and lt in ("int", "float"):
                fn = "float" if lt == "float" else "int"
                return _fx(f"convert the text with {fn}(...)", _wrap(*nspan(n.comparators[0]), fn))
        if msg == "'int' object is not iterable":
            return _fx("loop with range(...)", _wrap(span[0], span[1], "range"))
        if msg == "'float' object cannot be interpreted as an integer":
            n = find()
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div):
                lb, ra = nspan(n.left)[1], nspan(n.right)[0]
                i = src[lb:ra].find("/")
                if i >= 0:
                    return _fx("use // for whole-number division", [(lb + i, lb + i + 1, "//")])
            return _fx("convert with int(...)", _wrap(span[0], span[1], "int"))
        if msg == "'str' object cannot be interpreted as an integer":
            return _fx("convert with int(...)", _wrap(span[0], span[1], "int"))
    return None


def _char_col(lines, lineno, byte_off):
    line = lines[lineno - 1] if 0 < lineno <= len(lines) else ""
    return len(line.encode("utf-8")[:byte_off].decode("utf-8", "ignore"))


# ------------------------------------------------------------------ step-by-step recorder
# Run in a separate Python process (so a runaway loop cannot freeze the IDE). It records, for every
# line that runs, the line number, the variables and the output so far, and writes them as JSON.
TRACER_SRC = r'''
import sys, json, reprlib, types, builtins, traceback, linecache
script, out_path, inputs_json, display = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
USER = "<user>"
MAX_STEPS, MAX_OUT = 3000, 20000
with open(script, encoding="utf-8") as f:
    src = f.read()
linecache.cache[USER] = (len(src), None, src.splitlines(True), USER)
inputs = json.loads(inputs_json)
R = reprlib.Repr()
R.maxstring = R.maxother = 40
R.maxlist = R.maxtuple = R.maxset = R.maxfrozenset = R.maxdeque = R.maxarray = 8
R.maxdict = 6
R.maxlevel = 2
def rp(v):
    try:
        return R.repr(v)
    except BaseException:
        return "<unprintable>"
steps, out, outlen, hit = [], [], [0], [False]
class Out:
    def write(self, s):
        s = str(s)
        if outlen[0] < MAX_OUT:
            out.append(s)
            outlen[0] += len(s)
        return len(s)
    def flush(self):
        pass
    def isatty(self):
        return False
sys.stdout = sys.stderr = Out()
def fake_input(prompt=""):
    sys.stdout.write(str(prompt))
    if not inputs:
        raise EOFError("EOF when reading a line")
    v = inputs.pop(0)
    sys.stdout.write(v + "\n")
    return v
builtins.input = fake_input
class StepLimit(BaseException):
    pass
SKIP = (types.ModuleType, types.FunctionType, types.BuiltinFunctionType, type)
def snap(d):
    res = {}
    for k, v in list(d.items()):
        if k.startswith("__") or k.startswith(".") or isinstance(v, SKIP):
            continue
        res[k] = rp(v)
    return res
g = {"__name__": "__main__", "__file__": display, "__builtins__": builtins}
def stack_of(frame):
    names, f = [], frame
    while f is not None:
        if f.f_code.co_filename == USER:
            names.append([f.f_code.co_name, f.f_lineno])
        f = f.f_back
    return names[::-1]
pending = [False]
def tracer(frame, event, arg):
    if frame.f_code.co_filename != USER:
        return None
    if event == "exception":
        pending[0] = True
        return tracer
    if event == "line":
        pending[0] = False
    if event == "line" or event == "return":
        is_mod = frame.f_code.co_name == "<module>"
        if event == "return" and pending[0]:
            return tracer
        if len(steps) >= MAX_STEPS:
            hit[0] = True
            raise StepLimit()
        st = {"line": frame.f_lineno, "ev": "end" if (event == "return" and is_mod) else event, "fn": frame.f_code.co_name,
              "vars": snap(frame.f_locals), "stack": stack_of(frame), "outlen": outlen[0]}
        if not is_mod:
            st["globals"] = snap(g)
        if event == "return":
            st["ret"] = rp(arg)
        steps.append(st)
    return tracer
err = None
try:
    code = compile(src, USER, "exec")
except SyntaxError as e:
    err = {"name": type(e).__name__, "msg": e.msg, "line": e.lineno or 1,
           "text": "".join(traceback.format_exception_only(type(e), e)).replace('File "<user>"', 'File "' + display + '"')}
else:
    sys.settrace(tracer)
    try:
        exec(code, g)
    except StepLimit:
        pass
    except SystemExit:
        pass
    except BaseException:
        sys.settrace(None)
        et, ev, tb = sys.exc_info()
        line, t = None, tb
        while t is not None:
            if t.tb_frame.f_code.co_filename == USER:
                line = t.tb_lineno
            t = t.tb_next
        ents = [x for x in traceback.extract_tb(tb)[1:] if x.filename != "<string>"]
        text = ("Traceback (most recent call last):\n" + "".join(traceback.format_list(ents)) +
                "".join(traceback.format_exception_only(et, ev))).replace('File "<user>"', 'File "' + display + '"')
        err = {"name": et.__name__, "msg": str(ev), "line": line or 1, "text": text}
    finally:
        sys.settrace(None)
sys.stdout = sys.__stdout__
with open(out_path, "w", encoding="utf-8") as f:
    json.dump({"steps": steps, "output": "".join(out), "error": err, "truncated": hit[0]}, f)
'''


# ------------------------------------------------------------------ examples
ISBN_OK = '''def calc_check_digit(digits, length):
    if length == 10:
        total = sum(d * (10 - i) for i, d in enumerate(digits))
        check = (11 - total % 11) % 11
        return 'X' if check == 10 else str(check)
    total = sum(d * (1 if i % 2 == 0 else 3) for i, d in enumerate(digits))
    return str((10 - total % 10) % 10)


def validate_isbn(isbn, length):
    if len(isbn) != length:
        print(f'ISBN-{length} code should be {length} digits long.')
        return
    main_digits = [int(c) for c in isbn[:length - 1]]
    given_check_digit = isbn[length - 1].upper()
    expected = calc_check_digit(main_digits, length)
    if given_check_digit == expected:
        print(f'ISBN-{length} {isbn} is valid.')
    else:
        print(f'Invalid. Expected check digit {expected}, got {given_check_digit}.')


isbn = input('Enter an ISBN: ').replace('-', '')
length = len(isbn)
if length in (10, 13):
    validate_isbn(isbn, length)
else:
    print('An ISBN must have 10 or 13 digits.')
'''
STARTER = '''# Write or paste any Python code here, then press F5 (or Run).
name = input("Your name: ")
print(f"Hello, {name}!")
'''
EXAMPLES = [
    ("IndentationError (ISBN checker)",
     ISBN_OK.replace("    validate_isbn(isbn, length)\nelse:", "validate_isbn(isbn, length)\nelse:")),
    ("SyntaxError: missing colon",
     'def greet(name)\n    print(f"Hello, {name}!")\n\n\ngreet("World")\n'),
    ("TypeError: len() with two arguments",
     "def validate_isbn(isbn, length):\n    if len(isbn, length) != length:\n"
     "        print(f'ISBN-{length} code should be {length} digits long.')\n        return\n"
     "    print('Length is fine.')\n\n\nvalidate_isbn(\"0306406152\", 10)\n"),
    ("NameError: misspelled variable",
     'total = 0\nfor n in range(1, 6):\n    total += n\nprint("Sum:", totl)\n'),
    ("ZeroDivisionError across functions",
     "def average(values):\n    return sum(values) / len(values)\n\n\ndef report(groups):\n"
     "    for name, values in groups.items():\n        print(name, average(values))\n\n\n"
     'report({"a": [1, 2, 3], "b": []})\n'),
    ("Step-by-step demo (loop and function)",
     "def total_price(prices, tax):\n    total = 0\n    for p in prices:\n        total = total + p\n"
     "    return total * (1 + tax)\n\n\ncart = [12.5, 8, 3.25]\nresult = total_price(cart, 0.1)\n"
     "print(\"Total:\", round(result, 2))\n"),
    ("Working program (ISBN checker)", ISBN_OK),
]


def _works(p):
    try:
        r = subprocess.run([p, "-c", "import sys;print(sys.version_info[0])"], capture_output=True, text=True,
                           timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.returncode == 0 and r.stdout.strip() == "3"
    except Exception:
        return False


def bundled_python():
    """The Python that the Windows installer ships next to PyIDE.exe."""
    return os.path.join(os.path.dirname(sys.executable), "python", "python.exe")


def _registered_pythons():
    """Pythons that Windows knows about even when they are not on PATH yet (for example one that
    was installed a moment ago by the PyIDE installer). Newest first."""
    out = []
    if sys.platform != "win32":
        return out
    try:
        import winreg
    except ImportError:
        return out
    found = []
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, r"SOFTWARE\Python\PythonCore") as k:
                i = 0
                while True:
                    try:
                        ver = winreg.EnumKey(k, i)
                    except OSError:
                        break
                    i += 1
                    try:
                        with winreg.OpenKey(k, ver + r"\InstallPath") as ip:
                            try:
                                exe = winreg.QueryValueEx(ip, "ExecutablePath")[0]
                            except OSError:
                                exe = os.path.join(winreg.QueryValueEx(ip, "")[0], "python.exe")
                    except OSError:
                        continue
                    found.append((ver, exe))
        except OSError:
            pass
    local = os.environ.get("LOCALAPPDATA")
    if local:
        import glob
        for exe in glob.glob(os.path.join(local, "Programs", "Python", "Python3*", "python.exe")):
            found.append((os.path.basename(os.path.dirname(exe))[6:], exe))

    def key(item):
        nums = re.findall(r"\d+", item[0])
        return [int(n) for n in nums[:2]] or [0]
    for ver, exe in sorted(found, key=key, reverse=True):
        if ver.startswith("3") and os.path.isfile(exe) and "WindowsApps" not in exe and exe not in out:
            out.append(exe)
    return out


def _mac_stub(p):
    """Apple's /usr/bin/python3 is only a stub until the developer tools are installed; running it pops up an installer."""
    return (sys.platform == "darwin" and p == "/usr/bin/python3"
            and not os.path.exists("/Library/Developer/CommandLineTools/usr/bin/python3")
            and not os.path.exists("/Applications/Xcode.app"))


def find_python():
    """Which interpreter runs the user's code.

    From source: the one running the IDE. Installed .exe: a Python already on the
    computer (it has pip and tkinter), otherwise the one bundled by the installer."""
    if not getattr(sys, "frozen", False):
        return sys.executable
    cands = []
    for name in ("python", "python3", "py"):
        p = shutil.which(name)
        if p and "WindowsApps" not in p and not _mac_stub(p):   # skip the Microsoft Store / Apple stubs
            cands.append(p)
    cands += _registered_pythons()
    if sys.platform != "win32":
        cands += ["/usr/bin/python3", "/usr/local/bin/python3", "/opt/homebrew/bin/python3",
                  "/Library/Frameworks/Python.framework/Versions/Current/bin/python3"]
    cands.append(bundled_python())
    for c in cands:
        if os.path.isfile(c) and not _mac_stub(c) and _works(c):
            return c
    return None


def pump(stream, kind, q, rid):
    dec = codecs.getincrementaldecoder("utf-8")("replace")
    while True:
        chunk = stream.read1(4096) if hasattr(stream, "read1") else stream.read(1)
        if not chunk:
            break
        s = dec.decode(chunk)
        if s:
            q.put((rid, kind, s))
    tail = dec.decode(b"", True)
    if tail:
        q.put((rid, kind, tail))


AC_BASE = set(keyword.kwlist) | {n for n in dir(builtins) if not n.startswith("_")}

# ------------------------------------------------------------------ 1.2 logic: packages, symbols, hints
PIP_NAMES = {
    "cv2": "opencv-python", "PIL": "pillow", "sklearn": "scikit-learn", "yaml": "pyyaml", "bs4": "beautifulsoup4",
    "dotenv": "python-dotenv", "dateutil": "python-dateutil", "serial": "pyserial", "Crypto": "pycryptodome",
    "skimage": "scikit-image", "docx": "python-docx", "pptx": "python-pptx", "git": "gitpython", "jwt": "pyjwt",
    "OpenSSL": "pyopenssl", "magic": "python-magic", "attr": "attrs", "telegram": "python-telegram-bot",
    "discord": "discord.py", "wx": "wxpython", "usb": "pyusb", "win32api": "pywin32", "win32com": "pywin32",
    "psycopg2": "psycopg2-binary", "MySQLdb": "mysqlclient", "fitz": "pymupdf", "zmq": "pyzmq", "lxml": "lxml",
}


def pip_package(module):
    top = module.split(".")[0]
    pkg = PIP_NAMES.get(top, top)
    return pkg if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", pkg) else None


def symbols(src):
    """[(kind, name, line, indent)] for every def and class in the text."""
    out = []
    for i, line in enumerate(src.split("\n"), 1):
        m = re.match(r"([ \t]*)(?:async\s+)?(def|class)\s+([A-Za-z_]\w*)", line)
        if m:
            out.append((m.group(2), m.group(3), i, len(m.group(1).expandtabs(4))))
    return out


def merge_fixes(fixes):
    """Combine several fixes into one edit list, skipping any that would touch the same text."""
    taken, edits, seen, n = [], [], set(), 0
    for fx in fixes:
        e = fx["edits"]
        key = tuple(e)
        if not e or key in seen:
            continue
        seen.add(key)
        if any(a <= d and c <= b for a, b, _ in e for c, d, _ in taken):
            continue
        taken.extend(e)
        edits.extend(e)
        n += 1
    return n, edits


KW_SET = set(keyword.kwlist)


def call_context(before):
    """The call the caret is inside: (callee name, index of the argument being typed), or None."""
    stack, i, n = [], 0, len(before)
    while i < n:
        c = before[i]
        if c == "#":
            j = before.find("\n", i)
            i = n if j < 0 else j
            continue
        if c in "\"'":
            if before.startswith(c * 3, i):
                j = before.find(c * 3, i + 3)
                if j < 0:
                    return None
                i = j + 3
                continue
            j = i + 1
            while j < n and before[j] != c and before[j] != "\n":
                j += 2 if before[j] == "\\" else 1
            if j >= n:
                return None
            i = j + 1
            continue
        if c in "([{":
            stack.append([c, i, 0])
        elif c in ")]}":
            if stack:
                stack.pop()
        elif c == "," and stack:
            stack[-1][2] += 1
        i += 1
    for ch, pos, commas in reversed(stack):
        if ch != "(":
            continue
        head = before[:pos]
        if re.search(r"\b(?:def|class)\s+\w+\s*$", head):
            return None
        m = re.search(r"([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\s*$", head)
        if not m or m.group(1).split(".")[-1] in KW_SET:
            continue
        return m.group(1), commas
    return None


def _params_from_def(src, start):
    depth, q, i, cur, out, n = 0, None, start, [], [], len(src)
    while i < n:
        c = src[i]
        if q:
            cur.append(c)
            if c == "\\" and i + 1 < n:
                cur.append(src[i + 1])
                i += 2
                continue
            if c == q:
                q = None
        elif c in "\"'":
            q = c
            cur.append(c)
        elif c == "#":
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        elif c in "([{":
            depth += 1
            cur.append(c)
        elif c in ")]}":
            if depth == 0:
                if c != ")":
                    return None
                last = re.sub(r"\s+", " ", "".join(cur)).strip()
                if last:
                    out.append(last)
                return out
            depth -= 1
            cur.append(c)
        elif c == "," and depth == 0:
            out.append(re.sub(r"\s+", " ", "".join(cur)).strip())
            cur = []
        else:
            cur.append(c)
        i += 1
    return None


def _object_params(obj):
    sig = inspect.signature(obj)
    out, star, posonly = [], False, False
    for p in sig.parameters.values():
        if posonly and p.kind != p.POSITIONAL_ONLY:
            out.append("/")
            posonly = False
        if p.kind == p.KEYWORD_ONLY and not star:
            out.append("*")
            star = True
        if p.kind == p.VAR_POSITIONAL:
            star = True
        out.append(str(p))
        posonly = p.kind == p.POSITIONAL_ONLY
    if posonly:
        out.append("/")
    return out


def signature_for(callee, src):
    """(callee, [parameter text]) for a function defined in the file, a built-in, or a safe module's function."""
    if "." not in callee:
        m = re.search(r"(?m)^[ \t]*(?:async\s+)?def\s+%s\s*\(" % re.escape(callee), src)
        if m:
            ps = _params_from_def(src, m.end())
            if ps is not None:
                return callee, ps
        obj = getattr(builtins, callee, None)
    else:
        mod, _, fn = callee.rpartition(".")
        obj = None
        if mod in SAFE_MODULES and re.search(r"(?m)^\s*import\s+[^\n#]*\b%s\b" % re.escape(mod), src):
            try:
                obj = getattr(__import__(mod), fn, None)
            except Exception:
                obj = None
    if obj is None or not callable(obj):
        return None
    try:
        return callee, _object_params(obj)
    except (ValueError, TypeError):
        return None


def active_param(params, idx):
    real = [i for i, p in enumerate(params) if p not in ("/", "*")]
    if not real:
        return None
    if idx < len(real):
        return real[idx]
    return real[-1] if params[real[-1]].startswith("*") else None


# ------------------------------------------------------------------ 1.4 logic: line editing, support, recovery
_DOC_N = itertools.count(1)


def _split_lines(src):
    trail = src.endswith("\n")
    body = src[:-1] if trail else src
    return body.split("\n"), trail


def _join_lines(lines, trail):
    return "\n".join(lines) + ("\n" if trail else "")


def move_block(src, la, lb, d):
    """Move lines la..lb (1-based, inclusive) up (d < 0) or down. -> (new_src, la, lb) or None."""
    lines, trail = _split_lines(src)
    n = len(lines)
    la, lb = max(1, la), min(n, lb)
    if la > lb:
        return None
    if d < 0:
        if la <= 1:
            return None
        lines[la - 2:lb] = lines[la - 1:lb] + [lines[la - 2]]
        return _join_lines(lines, trail), la - 1, lb - 1
    if lb >= n:
        return None
    lines[la - 1:lb + 1] = [lines[lb]] + lines[la - 1:lb]
    return _join_lines(lines, trail), la + 1, lb + 1


def _range_or_all(src, la, lb, whole):
    lines, trail = _split_lines(src)
    n = len(lines)
    if whole:
        la, lb = 1, n
    la, lb = max(1, la), min(n, lb)
    return lines, trail, la, lb


def sort_block(src, la, lb, rev=False, whole=False):
    """Sort lines la..lb (A to Z, ignoring case). -> (new_src, la, lb) or None."""
    lines, trail, la, lb = _range_or_all(src, la, lb, whole)
    if la >= lb:
        return None
    seg = sorted(lines[la - 1:lb], key=lambda x: (x.lower(), x), reverse=rev)
    if seg == lines[la - 1:lb]:
        return None
    lines[la - 1:lb] = seg
    return _join_lines(lines, trail), la, lb


def unique_block(src, la, lb, whole=False):
    """Drop repeated lines (blank lines are kept). -> (new_src, la, new last line) or None."""
    lines, trail, la, lb = _range_or_all(src, la, lb, whole)
    if la > lb:
        return None
    seen, seg = set(), []
    for x in lines[la - 1:lb]:
        if x.strip() and x in seen:
            continue
        seen.add(x)
        seg.append(x)
    if len(seg) == lb - la + 1:
        return None
    lines[la - 1:lb] = seg
    return _join_lines(lines, trail), la, max(la, la + len(seg) - 1)


def join_block(src, la, lb, whole=False):
    """Join lines la..lb into one line separated by single spaces. -> (new_src, la, la) or None."""
    lines, trail, la, lb = _range_or_all(src, la, lb, whole)
    if lb <= la:
        lb = min(la + 1, len(lines))
    if lb <= la:
        return None
    parts = [lines[la - 1].rstrip()] + [x.strip() for x in lines[la:lb]]
    lines[la - 1:lb] = [" ".join(p for p in parts if p)]
    return _join_lines(lines, trail), la, la


def trim_block(src, la, lb, whole=False):
    """Remove spaces and tabs at the end of lines. -> (new_src, la, lb) or None."""
    lines, trail, la, lb = _range_or_all(src, la, lb, whole)
    new = [x.rstrip(" \t") for x in lines[la - 1:lb]]
    if new == lines[la - 1:lb]:
        return None
    lines[la - 1:lb] = new
    return _join_lines(lines, trail), la, lb


def duplicate_block(src, la, lb):
    """Copy lines la..lb just below themselves. -> (new_src, first, last line of the copy)."""
    lines, trail = _split_lines(src)
    n = len(lines)
    la, lb = max(1, la), min(n, lb)
    if la > lb:
        return None
    k = lb - la + 1
    lines[lb:lb] = lines[la - 1:lb]
    return _join_lines(lines, trail), la + k, lb + k


def delete_block(src, la, lb):
    """Remove lines la..lb. -> (new_src, line the cursor goes to, same)."""
    lines, trail = _split_lines(src)
    n = len(lines)
    la, lb = max(1, la), min(n, lb)
    if la > lb:
        return None
    del lines[la - 1:lb]
    if not lines:
        return ("", 1, 1)
    return _join_lines(lines, trail), min(la, len(lines)), min(la, len(lines))


def support_info(py_version=None):
    import platform
    return "\n".join([
        f"PyIDE {APP_VERSION}",
        f"Python: {py_version or 'not found'}",
        f"System: {platform.platform()}",
        f"Theme: {CURRENT.get('name', '')}",
        f"Installed app: {'yes' if getattr(sys, 'frozen', False) else 'no (running from source)'}",
    ])


def issue_url(repo, title, body):
    q = urllib.parse.urlencode({"title": title, "body": body[:2500]}, quote_via=urllib.parse.quote)
    return f"https://github.com/{repo}/issues/new?{q}"


def report_body(kind, extra=""):
    if kind == "feature":
        head = "**What would you like PyIDE to do?**\n\n\n**Why would it help?**\n\n\n"
    else:
        head = "**What happened?**\n\n\n**What did you expect?**\n\n\n**Steps to reproduce**\n1. \n\n"
    if extra:
        head += "**Error**\n```\n" + extra.strip()[-1200:] + "\n```\n\n"
    return head + "---\n" + support_info()


def log_path():
    return os.path.join(os.path.dirname(settings_path()), "errors.log")


def log_error(text):
    try:
        p = log_path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        old = ""
        if os.path.exists(p):
            with open(p, encoding="utf-8", errors="replace") as f:
                old = f.read()[-150000:]
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        with open(p, "w", encoding="utf-8") as f:
            f.write(old + f"\n=== {stamp}  PyIDE {APP_VERSION}\n{text.rstrip()}\n")
    except OSError:
        pass


def recovery_dir():
    return os.path.join(os.path.dirname(settings_path()), "recovery")


def write_recovery(items, folder=None):
    """items = [(key, path or None, text)]. One file each; files of anything not listed are removed."""
    folder = folder or recovery_dir()
    keep = set()
    try:
        os.makedirs(folder, exist_ok=True)
        for key, path, text in items:
            fn = f"{key}.json"
            keep.add(fn)
            with open(os.path.join(folder, fn), "w", encoding="utf-8") as f:
                json.dump({"path": path, "text": text}, f)
        for fn in os.listdir(folder):
            if fn.endswith(".json") and fn not in keep:
                os.remove(os.path.join(folder, fn))
    except OSError:
        pass


def read_recovery(folder=None):
    folder = folder or recovery_dir()
    out = []
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return out
    for fn in names:
        if not fn.endswith(".json"):
            continue
        try:
            with open(os.path.join(folder, fn), encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict) and isinstance(d.get("text"), str) and d["text"].strip():
                p = d.get("path")
                out.append((p if isinstance(p, str) else None, d["text"]))
        except (OSError, ValueError):
            continue
    return out


def clear_recovery(folder=None):
    write_recovery([], folder)


# ------------------------------------------------------------------ 1.5 logic: projects, search, rename, lint, format, snippets, explain
IGNORE_DIRS = {".git", "__pycache__", ".venv", "venv", "env", "node_modules", ".idea", ".vscode", "build", "dist",
               ".mypy_cache", ".pytest_cache", "site-packages", ".tox", ".ruff_cache"}
BINARY_EXT = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".pdf", ".zip", ".gz", ".tar", ".7z", ".exe", ".dll",
              ".so", ".pyc", ".pyd", ".class", ".jar", ".mp3", ".mp4", ".wav", ".avi", ".mov", ".ttf", ".otf",
              ".woff", ".woff2", ".sqlite", ".db", ".bin", ".dat", ".docx", ".xlsx", ".pptx", ".whl"}


def _skip_dir(name):
    return name in IGNORE_DIRS or name.endswith(".egg-info")


def scan_tree(root, expanded):
    """Rows for the sidebar: [(path, depth, is_dir)]. Folders come first; only open folders are listed."""
    rows = []

    def walk(folder, depth):
        try:
            names = os.listdir(folder)
        except OSError:
            return
        dirs, files = [], []
        for n in names:
            p = os.path.join(folder, n)
            if os.path.isdir(p):
                if not n.startswith(".") and not _skip_dir(n):
                    dirs.append(n)
            elif n != ".DS_Store" and not n.endswith(".pyc"):
                files.append(n)
        for n in sorted(dirs, key=str.lower):
            p = os.path.join(folder, n)
            rows.append((p, depth, True))
            if p in expanded:
                walk(p, depth + 1)
        for n in sorted(files, key=str.lower):
            rows.append((os.path.join(folder, n), depth, False))
    walk(root, 0)
    return rows


def project_files(root, limit=5000):
    """Relative paths of every text-like file in the project (for Quick open)."""
    out = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not _skip_dir(d))
        for n in sorted(files):
            if os.path.splitext(n)[1].lower() in BINARY_EXT or n == ".DS_Store":
                continue
            out.append(os.path.relpath(os.path.join(folder, n), root).replace("\\", "/"))
            if len(out) >= limit:
                return out
    return out


def fuzzy_score(q, s):
    """Lower is better; None when the letters of q do not appear in order in s."""
    q, sl = q.lower(), s.lower()
    pos, score = -1, 0.0
    for ch in q:
        j = sl.find(ch, pos + 1)
        if j < 0:
            return None
        score += j - pos - 1
        if j == 0 or sl[j - 1] in "/\\_-. ":
            score -= 2
        pos = j
    base = sl.rsplit("/", 1)[-1]
    if base.startswith(q):
        score -= 5
    elif q in base:
        score -= 3
    return score + len(sl) * 0.01


def fuzzy_filter(q, items, limit=80):
    q = q.strip()
    if not q:
        return list(items)[:limit]
    scored = [(fuzzy_score(q, s), s) for s in items]
    return [s for sc, s in sorted((x for x in scored if x[0] is not None), key=lambda x: (x[0], x[1]))][:limit]


def search_project(root, query, case=False, regex=False, whole=False, max_results=400, max_files=4000):
    """-> ([(relative path, line, text)], truncated). Raises ValueError for a bad regular expression."""
    if not query:
        return [], False
    pat = query if regex else re.escape(query)
    if whole:
        pat = r"\b(?:" + pat + r")\b"
    try:
        rx = re.compile(pat, 0 if case else re.IGNORECASE)
    except re.error as ex:
        raise ValueError(str(ex))
    out, seen = [], 0
    for rel in project_files(root, max_files):
        p = os.path.join(root, rel)
        try:
            if os.path.getsize(p) > 1_000_000:
                continue
            with open(p, "rb") as f:
                raw = f.read()
        except OSError:
            continue
        if b"\0" in raw[:2048]:
            continue
        seen += 1
        for i, line in enumerate(raw.decode("utf-8", "replace").splitlines(), 1):
            if rx.search(line):
                out.append((rel, i, line.strip()[:200]))
                if len(out) >= max_results:
                    return out, True
    return out, False


def valid_name(s):
    return bool(s) and s.isidentifier() and not keyword.iskeyword(s)


def rename_in_source(src, old, new, include_attrs=True):
    """Rename every identifier `old` (never inside strings or comments). -> (new_src, count)."""
    import io
    import tokenize
    if not valid_name(new) or old == new:
        return src, 0
    starts = line_starts(src)
    hits = []
    prev = None
    try:
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type == tokenize.NAME and tok.string == old:
                if include_attrs or not (prev is not None and prev.string == "."):
                    r, c = tok.start
                    hits.append(starts[r - 1] + c)
            if tok.type not in (tokenize.NL, tokenize.COMMENT):
                prev = tok
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return src, 0
    for h in reversed(hits):
        src = src[:h] + new + src[h + len(old):]
    return src, len(hits)


def lint_source(src):
    """Unused imports and unused local variables, found without running anything.
    -> [dict(kind, line, col, end_col, name, msg)] sorted by position."""
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError, RecursionError):
        return []
    used = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Load, ast.Del)):
            used.add(n.id)
        elif isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__all__" for t in n.targets):
            for c in ast.walk(n.value):
                if isinstance(c, ast.Constant) and isinstance(c.value, str):
                    used.add(c.value)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and len(n.value) < 80:
            if re.fullmatch(r"[A-Za-z_][\w.\[\], ]*", n.value):     # names inside string annotations
                used.update(re.findall(r"[A-Za-z_]\w*", n.value))
    out = []
    lines = src.split("\n")

    def where(node, word):
        seg = ast.get_source_segment(src, node) or ""
        m = re.search(r"\b%s\b" % re.escape(word), seg)
        if not m:
            return node.lineno, node.col_offset, node.col_offset + len(word)
        before = seg[:m.start()]
        ln = node.lineno + before.count("\n")
        col = (len(before) - before.rfind("\n") - 1) if "\n" in before else node.col_offset + len(before)
        return ln, col, col + len(word)

    def visit(node, in_try):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, (ast.Import, ast.ImportFrom)) and not in_try:
                if isinstance(ch, ast.ImportFrom) and ch.module == "__future__":
                    continue
                for a in ch.names:
                    if a.name == "*":
                        continue
                    name = a.asname or a.name.split(".")[0]
                    if name not in used:
                        ln, c0, c1 = where(ch, name)
                        out.append(dict(kind="import", line=ln, col=c0, end_col=c1, name=name,
                                        msg=f"'{a.name}' is imported but never used"))
            visit(ch, in_try or isinstance(ch, ast.Try))
    visit(tree, False)
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        loads, skip, assigned = set(), set(), {}
        dynamic = False
        for n in ast.walk(fn):
            if isinstance(n, ast.Name):
                if isinstance(n.ctx, (ast.Load, ast.Del)):
                    loads.add(n.id)
                    if n.id in ("locals", "eval", "exec", "vars"):
                        dynamic = True
            elif isinstance(n, (ast.Global, ast.Nonlocal)):
                skip.update(n.names)
        for n in ast.walk(fn):
            targets = []
            if isinstance(n, ast.Assign):
                targets = [t for t in n.targets if isinstance(t, ast.Name)]
            elif isinstance(n, ast.AnnAssign) and n.value is not None and isinstance(n.target, ast.Name):
                targets = [n.target]
            elif isinstance(n, (ast.With, ast.AsyncWith)):
                targets = [i.optional_vars for i in n.items if isinstance(i.optional_vars, ast.Name)]
            for t in targets:
                assigned.setdefault(t.id, t)
        if dynamic:
            continue
        for name, t in assigned.items():
            if name not in loads and name not in skip and not name.startswith("_"):
                out.append(dict(kind="var", line=t.lineno, col=t.col_offset, end_col=t.col_offset + len(name),
                                name=name, msg=f"'{name}' is assigned but never used"))
    del lines
    return sorted(out, key=lambda d: (d["line"], d["col"]))


def remove_unused_imports(src):
    """Delete unused imports (whole lines, or just the unused names). Returns the new source."""
    bad = {(d["line"], d["name"]) for d in lint_source(src) if d["kind"] == "import"}
    if not bad:
        return src
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        return src
    lines = src.split("\n")
    edits = []
    for n in ast.walk(tree):
        if not isinstance(n, (ast.Import, ast.ImportFrom)):
            continue
        dead = []
        for a in n.names:
            name = a.asname or a.name.split(".")[0]
            if any(ln for (ln, nm) in bad if nm == name and n.lineno <= ln <= n.end_lineno):
                dead.append(a)
        if not dead:
            continue
        first, last = n.lineno - 1, n.end_lineno - 1
        if lines[first][:n.col_offset].strip() or lines[last][n.end_col_offset:].strip().lstrip(";").strip():
            continue                                  # shares its line with other code: leave it alone
        indent = lines[first][:n.col_offset]
        keep = [a for a in n.names if a not in dead]
        if not keep:
            edits.append((first, last, None))
            continue
        parts = [a.name + (f" as {a.asname}" if a.asname else "") for a in keep]
        if isinstance(n, ast.Import):
            text = indent + "import " + ", ".join(parts)
        else:
            text = indent + "from " + "." * n.level + (n.module or "") + " import " + ", ".join(parts)
        edits.append((first, last, text))
    for first, last, text in sorted(edits, reverse=True):
        lines[first:last + 1] = [] if text is None else [text]
    new = "\n".join(lines)
    try:
        ast.parse(new)
    except SyntaxError:
        return src
    return new


def style_titlebar(win, chrome, text, dark):
    """Colour the window title bar like the theme (Windows 10/11 only; harmless elsewhere)."""
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
        dwm = ctypes.windll.dwmapi.DwmSetWindowAttribute

        def put(attr, val):
            v = ctypes.c_int(val)
            dwm(ctypes.c_void_p(hwnd), ctypes.c_uint(attr), ctypes.byref(v), ctypes.sizeof(v))

        def bgr(h):
            h = str(h).lstrip("#")
            return int(h[4:6], 16) << 16 | int(h[2:4], 16) << 8 | int(h[0:2], 16)
        put(20, 1 if dark else 0)                 # dark title bar (Windows 10 20H1 and later)
        put(19, 1 if dark else 0)                 # same switch on older builds
        if len(str(chrome)) == 7:
            put(35, bgr(chrome))                  # title bar colour (Windows 11)
            put(34, bgr(chrome))                  # border colour
        if len(str(text)) == 7:
            put(36, bgr(text))                    # title text colour
    except Exception:
        pass


PRETTY_WIDTH = 88
_ARITH = {"+", "-", "*", "/", "//", "%", "@", "&", "|", "^", "<<", ">>"}


def _is_operand(tok):
    if tok is None:
        return False
    if tok.type in (tokenize_mod.NUMBER, tokenize_mod.STRING) or tok.type == getattr(tokenize_mod, "FSTRING_END", -1):
        return True
    if tok.type == tokenize_mod.NAME:
        return not keyword.iskeyword(tok.string) or tok.string in ("None", "True", "False")
    return tok.type == tokenize_mod.OP and tok.string in (")", "]", "}")


def _double_quotes(tok):
    """Return the double-quoted spelling of a simple single-quoted string token, or None."""
    m = re.fullmatch(r"([A-Za-z]{0,3})'([^'\\\"\n]*)'", tok.string)
    if not m:
        return None
    return m.group(1) + '"' + m.group(2) + '"'


def wrap_long_lines(text, width=PRETTY_WIDTH):
    """Prettier-style: a long one-line call or list is split so each item sits on its own line."""
    import tokenize
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return text
    lines = text.split("\n")
    fstart = getattr(tokenize, "FSTRING_START", -1)
    skip = (tokenize.NL, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER)
    edits = []
    cur = []
    for tok in toks:
        if tok.type in skip:
            continue
        if tok.type != tokenize.NEWLINE:
            cur.append(tok)
            continue
        group, cur = cur, []
        if not group:
            continue
        ln = tok.start[0]
        line = lines[ln - 1]
        if len(line) <= width or any(t.start[0] != ln or t.end[0] != ln for t in group):
            continue
        if any(t.type in (tokenize.COMMENT, fstart) for t in group):
            continue
        spot = None
        stack = []
        for i, t in enumerate(group):
            if t.type != tokenize.OP:
                continue
            if t.string in "([{":
                stack.append(i)
            elif t.string in ")]}" and stack:
                o = stack.pop()
                if stack:
                    continue
                inner = group[o + 1:i]
                if any(x.type == tokenize.NAME and x.string in ("for", "lambda") for x in inner):
                    continue
                d, commas = 0, []
                for j, x in enumerate(inner):
                    if x.type == tokenize.OP and x.string in "([{":
                        d += 1
                    elif x.type == tokenize.OP and x.string in ")]}":
                        d -= 1
                    elif x.type == tokenize.OP and x.string == "," and d == 0:
                        commas.append(j)
                if commas and spot is None:
                    spot = (o, i, commas)
        if not spot:
            continue
        o, c, commas = spot
        inner = group[o + 1:c]
        cuts = [-1] + commas + [len(inner)]
        items = []
        for a, b in zip(cuts, cuts[1:]):
            seg = inner[a + 1:b]
            if seg:
                items.append(line[seg[0].start[1]:seg[-1].end[1]])
        if len(items) < 2:
            continue
        ind = line[:len(line) - len(line.lstrip())]
        new = [line[:group[o].end[1]]]
        new += [ind + "    " + it + "," for it in items]
        new.append(ind + line[group[c].start[1]:])
        edits.append((ln, "\n".join(new)))
    for ln, rep_text in sorted(edits, reverse=True):
        lines[ln - 1] = rep_text
    return "\n".join(lines)


def format_source(src):
    """Tidy the layout of Python code without changing what it does.
    -> (new_source, status) with status "ok", "syntax" (code has an error) or "unsafe" (left alone)."""
    import io
    import tokenize
    text = src.replace("\r\n", "\n")
    try:
        before = ast.dump(ast.parse(text))
    except (SyntaxError, ValueError, RecursionError):
        return src, "syntax"
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return src, "syntax"
    starts = line_starts(text)

    def off(pos):
        return starts[pos[0] - 1] + pos[1]
    edits = []                                    # (start offset, end offset, replacement)
    depth = 0
    stack = []
    skip_types = (tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER)
    logical = []
    for i, tok in enumerate(toks):
        if tok.type == tokenize.NEWLINE or i == len(toks) - 1:
            logical = []
        else:
            logical.append(tok.string)
        prev = toks[i - 1] if i else None
        nxt = toks[i + 1] if i + 1 < len(toks) else None
        if tok.type == tokenize.OP:
            if tok.string in "([{":
                depth += 1
                stack.append(tok.string)
            elif tok.string in ")]}":
                depth = max(0, depth - 1)
                if stack:
                    stack.pop()
        if tok.type == tokenize.COMMENT:
            if prev is not None and prev.type not in skip_types and prev.end[0] == tok.start[0]:
                edits.append((off(prev.end), off(tok.start), "  "))
            body = tok.string
            if len(body) > 1 and body[1] not in " !:#\t" and not body.startswith("#!"):
                edits.append((off(tok.start) + 1, off(tok.start) + 1, " "))
            continue
        if tok.type == tokenize.STRING and tok.start[0] == tok.end[0]:
            dq = _double_quotes(tok)
            if dq:
                edits.append((off(tok.start), off(tok.end), dq))
            continue
        if tok.type != tokenize.OP:
            continue
        s = tok.string
        same_prev = prev is not None and prev.type not in skip_types and prev.end[0] == tok.start[0]
        same_next = nxt is not None and nxt.type not in skip_types and nxt.type != tokenize.COMMENT \
            and nxt.start[0] == tok.end[0]
        if s == ":" and stack and stack[-1] == "{" and "lambda" not in logical:
            if same_prev:
                edits.append((off(prev.end), off(tok.start), ""))
            if same_next and nxt.string not in "}":
                edits.append((off(tok.end), off(nxt.start), " "))
            continue
        if s == ",":
            if same_prev:
                edits.append((off(prev.end), off(tok.start), ""))
            if same_next and nxt.string not in ")]}":
                edits.append((off(tok.end), off(nxt.start), " "))
            continue
        spaced = s in ("==", "!=", "<=", ">=", "<", ">", "->", ":=", "+=", "-=", "*=", "/=", "//=", "%=", "**=",
                       "@=", "&=", "|=", "^=", ">>=", "<<=")
        if s == "=" and depth == 0 and "lambda" not in logical:
            spaced = True
        if s in _ARITH and _is_operand(prev) and "lambda" not in logical:
            spaced = True
        if spaced:
            if same_prev:
                edits.append((off(prev.end), off(tok.start), " "))
            if same_next:
                edits.append((off(tok.end), off(nxt.start), " "))
    out = text
    seen = set()
    for a, b, rep in sorted(edits, key=lambda e: (e[0], e[1]), reverse=True):
        if (a, b) in seen or out[a:b] == rep:
            continue
        seen.add((a, b))
        out = out[:a] + rep + out[b:]
    prot = set()
    try:
        for tok in tokenize.generate_tokens(io.StringIO(out).readline):
            if tok.type == tokenize.STRING and tok.end[0] > tok.start[0]:
                prot.update(range(tok.start[0], tok.end[0] + 1))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return src, "unsafe"
    res = []                                       # (text, inside a multi-line string)
    for i, line in enumerate(out.split("\n")):
        p = (i + 1) in prot
        if not p:
            line = line.rstrip()
            m = re.match(r"\t+(?! )", line)
            if m:
                line = "    " * len(m.group(0)) + line[len(m.group(0)):]
            if line == "" and len(res) >= 2 and res[-1] == ("", False) and res[-2] == ("", False):
                continue
        res.append((line, p))
    final = []
    top_def = False
    for line, p in res:
        s = line.lstrip()
        if not p and s and len(line) == len(s) and not re.match(r"[)\]}]|(else|elif|except|finally)\b", s):
            if top_def and not re.match(r"(async\s+def\s|def\s|class\s|@)", s) and final:
                j = len(final)
                while j > 0 and final[j - 1] == ("", False):
                    j -= 1
                if j > 0 and final[j - 1][0][:1] in (" ", "\t"):
                    final[j:] = [("", False), ("", False)]
            top_def = bool(re.match(r"(async\s+def\s|def\s|class\s|@)", s))
        if not p and final and re.match(r"(async\s+def\s|def\s|class\s|@)", s):
            ind = len(line) - len(s)
            j = len(final)
            while j > 0 and not final[j - 1][1] and final[j - 1][0].lstrip().startswith("#") \
                    and len(final[j - 1][0]) - len(final[j - 1][0].lstrip()) == ind:
                j -= 1
            blanks = 0
            while j - blanks > 0 and final[j - blanks - 1] == ("", False):
                blanks += 1
            k = j - blanks
            if k > 0:
                prev = final[k - 1][0]
                if prev.lstrip().startswith("@") or (ind > 0 and prev.rstrip().endswith(":")):
                    want = 0
                else:
                    want = 2 if ind == 0 else 1
                if blanks < want:
                    final[j:j] = [("", False)] * (want - blanks)
                elif blanks > want and want == 0:
                    del final[k:j]
        final.append((line, p))
    out = "\n".join(t for t, _p in final).rstrip("\n")
    out = out + "\n" if out.strip() else ""
    try:
        plain = ast.dump(ast.parse(out))
    except (SyntaxError, ValueError, RecursionError):
        return src, "unsafe"
    if plain != before:
        return src, "unsafe"
    wrapped = wrap_long_lines(out)
    if wrapped != out:
        try:
            if ast.dump(ast.parse(wrapped)) == before:
                out = wrapped
        except (SyntaxError, ValueError, RecursionError):
            pass
    return out, "ok"


# ================================================================ 1.6.1: Python Learning Mode
EXERCISES = [
    {"id": "double", "level": "Beginner", "title": "Double a number",
     "prompt": "Write a function double(n) that returns the number n multiplied by 2.",
     "starter": "def double(n):\n    # return the number times 2\n    pass\n",
     "tests": [["double(4)", 8], ["double(-3)", -6], ["double(0)", 0]],
     "solution": "def double(n):\n    return n * 2\n",
     "why": "return sends a value back to the caller. n * 2 multiplies, so double(4) gives back 8."},
    {"id": "greet", "level": "Beginner", "title": "Greet someone",
     "prompt": "Write greet(name) that returns the text 'Hello, NAME!' with the real name in it.\nExample: greet('Sam') returns 'Hello, Sam!'",
     "starter": "def greet(name):\n    pass\n",
     "tests": [["greet('Sam')", "Hello, Sam!"], ["greet('Ana')", "Hello, Ana!"]],
     "solution": "def greet(name):\n    return f'Hello, {name}!'\n",
     "why": "An f-string (f'...') puts the value of name inside the braces. Joining with + also works: 'Hello, ' + name + '!'."},
    {"id": "iseven", "level": "Beginner", "title": "Even or odd",
     "prompt": "Write is_even(n) that returns True when n is even and False when it is odd.",
     "starter": "def is_even(n):\n    pass\n",
     "tests": [["is_even(4)", True], ["is_even(7)", False], ["is_even(0)", True]],
     "solution": "def is_even(n):\n    return n % 2 == 0\n",
     "why": "% gives the remainder after division. An even number has remainder 0 when divided by 2. The comparison itself is already True or False, so we can return it directly."},
    {"id": "tempf", "level": "Beginner", "title": "Celsius to Fahrenheit",
     "prompt": "Write celsius_to_f(c) that converts degrees Celsius to Fahrenheit.\nFormula: F = C * 9 / 5 + 32",
     "starter": "def celsius_to_f(c):\n    pass\n",
     "tests": [["celsius_to_f(0)", 32], ["celsius_to_f(100)", 212], ["celsius_to_f(-40)", -40]],
     "solution": "def celsius_to_f(c):\n    return c * 9 / 5 + 32\n",
     "why": "Python follows the usual maths order: multiply and divide first, then add. The result 32.0 equals 32, so the test passes."},
    {"id": "sumlist", "level": "Beginner", "title": "Add up a list",
     "prompt": "Write total(nums) that adds all numbers in the list and returns the sum. Use a for loop (do not use sum()).",
     "starter": "def total(nums):\n    result = 0\n    # loop over nums and add each one to result\n    return result\n",
     "tests": [["total([1, 2, 3])", 6], ["total([])", 0], ["total([10, -4])", 6]],
     "solution": "def total(nums):\n    result = 0\n    for n in nums:\n        result += n\n    return result\n",
     "why": "Start from 0, then add every item as the loop visits it. For an empty list the loop does nothing and 0 comes back."},
    {"id": "vowels", "level": "Easy", "title": "Count the vowels",
     "prompt": "Write count_vowels(text) that returns how many vowels (a, e, i, o, u) the text has. Ignore upper or lower case.",
     "starter": "def count_vowels(text):\n    pass\n",
     "tests": [["count_vowels('hello')", 2], ["count_vowels('PYTHON')", 1], ["count_vowels('xyz')", 0]],
     "solution": "def count_vowels(text):\n    count = 0\n    for ch in text.lower():\n        if ch in 'aeiou':\n            count += 1\n    return count\n",
     "why": "text.lower() makes every letter small so we only check 5 letters. 'ch in \"aeiou\"' asks whether the letter is one of them."},
    {"id": "biggest", "level": "Easy", "title": "Find the biggest number",
     "prompt": "Write biggest(nums) that returns the largest number in a list that has at least one item. Do not use max().",
     "starter": "def biggest(nums):\n    pass\n",
     "tests": [["biggest([3, 9, 2])", 9], ["biggest([-5, -2, -8])", -2], ["biggest([7])", 7]],
     "solution": "def biggest(nums):\n    best = nums[0]\n    for n in nums:\n        if n > best:\n            best = n\n    return best\n",
     "why": "Start with the first number as the best so far, then replace it whenever a bigger one shows up. Starting from 0 would be wrong for lists of negative numbers."},
    {"id": "reverse", "level": "Easy", "title": "Reverse a text",
     "prompt": "Write reverse_text(text) that returns the text backwards. reverse_text('abc') returns 'cba'.",
     "starter": "def reverse_text(text):\n    pass\n",
     "tests": [["reverse_text('abc')", "cba"], ["reverse_text('')", ""], ["reverse_text('Python')", "nohtyP"]],
     "solution": "def reverse_text(text):\n    return text[::-1]\n",
     "why": "A slice text[start:stop:step] with step -1 walks the text from the end to the start."},
    {"id": "fizzbuzz", "level": "Easy", "title": "FizzBuzz",
     "prompt": "Write fizzbuzz(n): return 'FizzBuzz' if n divides by 3 and 5, 'Fizz' if only by 3, 'Buzz' if only by 5, otherwise the number as text (str(n)).",
     "starter": "def fizzbuzz(n):\n    pass\n",
     "tests": [["fizzbuzz(15)", "FizzBuzz"], ["fizzbuzz(9)", "Fizz"], ["fizzbuzz(10)", "Buzz"], ["fizzbuzz(7)", "7"]],
     "solution": "def fizzbuzz(n):\n    if n % 15 == 0:\n        return 'FizzBuzz'\n    if n % 3 == 0:\n        return 'Fizz'\n    if n % 5 == 0:\n        return 'Buzz'\n    return str(n)\n",
     "why": "Check the most special case (both) first. If you test 3 first, 15 would answer 'Fizz' and never reach 'FizzBuzz'."},
    {"id": "wordcount", "level": "Easy", "title": "Count the words",
     "prompt": "Write word_count(text) that returns how many words are in the text. Words are separated by spaces.",
     "starter": "def word_count(text):\n    pass\n",
     "tests": [["word_count('one two three')", 3], ["word_count('')", 0], ["word_count('  hi   there ')", 2]],
     "solution": "def word_count(text):\n    return len(text.split())\n",
     "why": "split() with no argument cuts the text at any amount of spaces and ignores the empty parts, so len() of the result is the number of words."},
    {"id": "average", "level": "Easy", "title": "Average of numbers",
     "prompt": "Write average(nums) that returns the average rounded to 2 decimals. For an empty list return 0.",
     "starter": "def average(nums):\n    pass\n",
     "tests": [["average([1, 2, 3, 4])", 2.5], ["average([])", 0], ["average([1, 2])", 1.5], ["average([1, 1, 2])", 1.33]],
     "solution": "def average(nums):\n    if not nums:\n        return 0\n    return round(sum(nums) / len(nums), 2)\n",
     "why": "Dividing by len(nums) when it is 0 raises ZeroDivisionError, so handle the empty list first. round(x, 2) keeps 2 decimals."},
    {"id": "palindrome", "level": "Medium", "title": "Palindrome check",
     "prompt": "Write is_palindrome(text) that returns True if the text reads the same forwards and backwards. Ignore spaces and upper or lower case.\nExample: 'Never odd or even' is a palindrome.",
     "starter": "def is_palindrome(text):\n    pass\n",
     "tests": [["is_palindrome('level')", True], ["is_palindrome('Never odd or even')", True], ["is_palindrome('python')", False]],
     "solution": "def is_palindrome(text):\n    clean = text.replace(' ', '').lower()\n    return clean == clean[::-1]\n",
     "why": "First clean the text (no spaces, all small letters), then compare it with its reversed copy."},
    {"id": "factorial", "level": "Medium", "title": "Factorial",
     "prompt": "Write factorial(n) that returns n! = 1 * 2 * 3 * ... * n. factorial(0) is 1.",
     "starter": "def factorial(n):\n    pass\n",
     "tests": [["factorial(0)", 1], ["factorial(1)", 1], ["factorial(5)", 120], ["factorial(10)", 3628800]],
     "solution": "def factorial(n):\n    result = 1\n    for i in range(2, n + 1):\n        result *= i\n    return result\n",
     "why": "range(2, n + 1) gives 2 up to n. Multiply them all together, starting from 1. For 0 and 1 the loop is empty so 1 comes back."},
    {"id": "unique", "level": "Medium", "title": "Remove duplicates",
     "prompt": "Write unique(items) that returns a new list without repeated items, keeping the first time each item appears (same order).",
     "starter": "def unique(items):\n    pass\n",
     "tests": [["unique([1, 2, 2, 3, 1])", [1, 2, 3]], ["unique([])", []], ["unique(['b', 'a', 'b'])", ["b", "a"]]],
     "solution": "def unique(items):\n    seen = []\n    for item in items:\n        if item not in seen:\n            seen.append(item)\n    return seen\n",
     "why": "Keep a list of what you have already seen. Only add an item when it is new. Using set() alone would lose the order."},
    {"id": "fib", "level": "Medium", "title": "Fibonacci numbers",
     "prompt": "Write fibonacci(n) that returns a list with the first n Fibonacci numbers: 0, 1, 1, 2, 3, 5, 8 ...\nEach number is the sum of the two before it.",
     "starter": "def fibonacci(n):\n    pass\n",
     "tests": [["fibonacci(0)", []], ["fibonacci(1)", [0]], ["fibonacci(7)", [0, 1, 1, 2, 3, 5, 8]]],
     "solution": "def fibonacci(n):\n    nums = []\n    a, b = 0, 1\n    for _ in range(n):\n        nums.append(a)\n        a, b = b, a + b\n    return nums\n",
     "why": "Keep two numbers a and b. Save a, then move both forward: the new a is the old b, the new b is the sum. 'a, b = b, a + b' does both in one step."},
]

PREDICTS = [
    {"id": "p1", "title": "Order of operations", "code": "print(2 + 3 * 4)", "out": "14",
     "why": "Multiplication happens before addition: 3 * 4 = 12, then 2 + 12 = 14."},
    {"id": "p2", "title": "Text times a number", "code": "x = '5'\nprint(x * 3)", "out": "555",
     "why": "x is text, not a number. Text times 3 repeats the text three times."},
    {"id": "p3", "title": "Append and length", "code": "nums = [1, 2, 3]\nnums.append(4)\nprint(len(nums))", "out": "4",
     "why": "append adds one item at the end, so the list has 4 items."},
    {"id": "p4", "title": "Counting with range", "code": "for i in range(3):\n    print(i)", "out": "0\n1\n2",
     "why": "range(3) gives 0, 1, 2. It starts at 0 and stops before 3."},
    {"id": "p5", "title": "Division tricks", "code": "print(10 // 3, 10 % 3)", "out": "3 1",
     "why": "// is whole-number division (3) and % is the remainder (1). print puts a space between the values."},
    {"id": "p6", "title": "Two names, one list", "code": "a = [1, 2, 3]\nb = a\nb.append(4)\nprint(a)", "out": "[1, 2, 3, 4]",
     "why": "b = a does not copy the list. Both names point to the same list, so changing it through b changes a too."},
    {"id": "p7", "title": "Slicing text", "code": "s = 'python'\nprint(s[1:4])", "out": "yth",
     "why": "Positions start at 0: p=0 y=1 t=2 h=3. A slice [1:4] takes positions 1, 2 and 3."},
    {"id": "p8", "title": "True or False?", "code": "print(bool(''), bool('0'))", "out": "False True",
     "why": "An empty text is False. Any text with something in it is True, even the text '0'."},
    {"id": "p9", "title": "A variable inside a function", "code": "x = 5\n\n\ndef f():\n    x = 10\n\n\nf()\nprint(x)", "out": "5",
     "why": "The x inside f is a new local variable. It disappears when f ends and does not change the outer x."},
    {"id": "p10", "title": "Floating point", "code": "print(0.1 + 0.2 == 0.3)", "out": "False",
     "why": "Computers store decimals in binary, so 0.1 + 0.2 is 0.30000000000000004. Compare with round() or math.isclose()."},
    {"id": "p11", "title": "Safe dictionary lookup", "code": "d = {'a': 1}\nprint(d.get('b', 0))", "out": "0",
     "why": "get returns the second value when the key is missing, instead of raising KeyError."},
    {"id": "p12", "title": "A while loop", "code": "i = 0\nwhile i < 3:\n    i += 1\nprint(i)", "out": "3",
     "why": "The loop adds 1 until i is 3. Then i < 3 is False, the loop stops, and 3 is printed."},
    {"id": "p13", "title": "Sorting changes the list", "code": "n = [3, 1, 2]\nprint(n.sort())\nprint(n)", "out": "None\n[1, 2, 3]",
     "why": "sort() sorts the list in place and returns None. That is why the first print shows None."},
    {"id": "p14", "title": "Strings are fixed", "code": "word = 'cat'\nword.upper()\nprint(word)", "out": "cat",
     "why": "upper() returns a new text and leaves the old one alone. The result was thrown away, so word is still 'cat'."},
]

ERROR_LESSONS = [
    {"id": "e_syntax", "name": "SyntaxError: missing colon", "exc": "SyntaxError",
     "says": "SyntaxError: expected ':'",
     "means": "Python found a line that starts a block (def, if, for, while, class, else) but the line does not end with a colon.",
     "fix": "Add a colon : at the very end of that line.",
     "code": "def greet(name)\n    print('Hello,', name)\n\n\ngreet('Sam')\n",
     "fixed": "def greet(name):\n    print('Hello,', name)\n\n\ngreet('Sam')\n"},
    {"id": "e_indent", "name": "IndentationError: expected an indented block", "exc": "IndentationError",
     "says": "IndentationError: expected an indented block after 'if' statement",
     "means": "After a line that ends with a colon, the next lines must be pushed in (indented) by 4 spaces. They were not.",
     "fix": "Indent the lines that belong inside the if, for, def or while.",
     "code": "age = 20\nif age >= 18:\nprint('adult')\n",
     "fixed": "age = 20\nif age >= 18:\n    print('adult')\n"},
    {"id": "e_name", "name": "NameError: name is not defined", "exc": "NameError",
     "says": "NameError: name 'totl' is not defined",
     "means": "You used a name that Python has never seen. Usually a typo, or the variable is created later or somewhere else.",
     "fix": "Check the spelling, and make sure the variable is created before the line that uses it.",
     "code": "total = 0\nfor n in range(1, 6):\n    total += n\nprint('Sum:', totl)\n",
     "fixed": "total = 0\nfor n in range(1, 6):\n    total += n\nprint('Sum:', total)\n"},
    {"id": "e_type", "name": "TypeError: text + number", "exc": "TypeError",
     "says": "TypeError: can only concatenate str (not \"int\") to str",
     "means": "You tried to join text with a number using +. Python does not guess how to mix them.",
     "fix": "Turn the number into text with str(), or use an f-string.",
     "code": "age = 12\nprint('I am ' + age + ' years old')\n",
     "fixed": "age = 12\nprint('I am ' + str(age) + ' years old')\n"},
    {"id": "e_args", "name": "TypeError: wrong number of arguments", "exc": "TypeError",
     "says": "TypeError: add() takes 2 positional arguments but 3 were given",
     "means": "You called a function with more (or fewer) values than it was made to accept.",
     "fix": "Count the parameters in the def line and give exactly that many values.",
     "code": "def add(a, b):\n    return a + b\n\n\nprint(add(1, 2, 3))\n",
     "fixed": "def add(a, b):\n    return a + b\n\n\nprint(add(1, 2))\n"},
    {"id": "e_index", "name": "IndexError: list index out of range", "exc": "IndexError",
     "says": "IndexError: list index out of range",
     "means": "You asked for a position that does not exist. A list with 3 items has positions 0, 1 and 2.",
     "fix": "Use a position smaller than len(list). The last item is list[-1] or list[len(list) - 1].",
     "code": "colors = ['red', 'green', 'blue']\nprint(colors[3])\n",
     "fixed": "colors = ['red', 'green', 'blue']\nprint(colors[2])\n"},
    {"id": "e_key", "name": "KeyError: missing dictionary key", "exc": "KeyError",
     "says": "KeyError: 'phone'",
     "means": "You looked up a key that is not in the dictionary.",
     "fix": "Check the spelling of the key, or use .get('phone') which gives None (or a default) instead of an error.",
     "code": "person = {'name': 'Ana', 'age': 30}\nprint(person['phone'])\n",
     "fixed": "person = {'name': 'Ana', 'age': 30}\nprint(person.get('phone', 'no phone'))\n"},
    {"id": "e_value", "name": "ValueError: bad number", "exc": "ValueError",
     "says": "ValueError: invalid literal for int() with base 10: 'abc'",
     "means": "The right kind of value (text) but with the wrong content: 'abc' cannot become a whole number.",
     "fix": "Make sure the text really holds digits, or catch the error with try / except and ask again.",
     "code": "text = 'abc'\nnumber = int(text)\nprint(number + 1)\n",
     "fixed": "text = '42'\nnumber = int(text)\nprint(number + 1)\n"},
    {"id": "e_zero", "name": "ZeroDivisionError", "exc": "ZeroDivisionError",
     "says": "ZeroDivisionError: division by zero",
     "means": "A division (/, // or %) had 0 on the right side. Nobody can divide by zero.",
     "fix": "Check for 0 before dividing. Empty lists are a common cause: len([]) is 0.",
     "code": "scores = []\naverage = sum(scores) / len(scores)\nprint(average)\n",
     "fixed": "scores = []\nif scores:\n    average = sum(scores) / len(scores)\nelse:\n    average = 0\nprint(average)\n"},
    {"id": "e_attr", "name": "AttributeError: wrong method", "exc": "AttributeError",
     "says": "AttributeError: 'str' object has no attribute 'append'",
     "means": "You used a method that this kind of value does not have. append belongs to lists, not to text.",
     "fix": "Check the type of the value and use a method it really has. Use + to join text.",
     "code": "name = 'Sam'\nname.append('!')\nprint(name)\n",
     "fixed": "name = 'Sam'\nname = name + '!'\nprint(name)\n"},
    {"id": "e_module", "name": "ModuleNotFoundError", "exc": "ModuleNotFoundError",
     "says": "ModuleNotFoundError: No module named 'requestz'",
     "means": "Python cannot find the module you import. Either the name is misspelled or the package is not installed.",
     "fix": "Fix the spelling. For a real outside package, install it first (Project > Packages).",
     "code": "import requestz\nprint(requestz.__name__)\n",
     "fixed": "import math\nprint(math.sqrt(16))\n"},
    {"id": "e_unbound", "name": "UnboundLocalError", "exc": "UnboundLocalError",
     "says": "UnboundLocalError: cannot access local variable 'count' where it is not associated with a value",
     "means": "Inside a function you changed a variable that lives outside it. Python then treats it as a new local variable that has no value yet.",
     "fix": "Pass the value in and return the new one (best), or declare it with global.",
     "code": "count = 0\n\n\ndef add_one():\n    count = count + 1\n\n\nadd_one()\nprint(count)\n",
     "fixed": "count = 0\n\n\ndef add_one(value):\n    return value + 1\n\n\ncount = add_one(count)\nprint(count)\n"},
    {"id": "e_file", "name": "FileNotFoundError", "exc": "FileNotFoundError",
     "says": "FileNotFoundError: [Errno 2] No such file or directory: 'notes.txt'",
     "means": "Python looked for a file in the current folder and it is not there.",
     "fix": "Check the file name and folder, or create the file first (open(name, 'w')).",
     "code": "with open('this_file_does_not_exist.txt') as f:\n    print(f.read())\n",
     "fixed": "with open('learn_demo.txt', 'w') as f:\n    f.write('hello')\nwith open('learn_demo.txt') as f:\n    print(f.read())\n"},
]

BEGINNER_EXAMPLES = [
    ("Beginner: variables and print",
     "name = 'Sam'\nage = 12\nprint('My name is', name)\nprint('Next year I will be', age + 1)\n"),
    ("Beginner: if and else",
     "temperature = 28\n\nif temperature > 30:\n    print('Hot day')\nelif temperature > 20:\n    print('Nice day')\nelse:\n    print('Cold day')\n"),
    ("Beginner: loops",
     "for number in range(1, 6):\n    print(number, 'x 2 =', number * 2)\n\ncount = 3\nwhile count > 0:\n    print('Countdown', count)\n    count -= 1\nprint('Go!')\n"),
    ("Beginner: lists",
     "fruits = ['apple', 'banana', 'cherry']\nfruits.append('mango')\n\nfor fruit in fruits:\n    print(fruit)\n\nprint('First:', fruits[0])\nprint('How many:', len(fruits))\n"),
    ("Beginner: dictionaries",
     "person = {'name': 'Ana', 'age': 30}\nperson['city'] = 'Dhaka'\n\nfor key, value in person.items():\n    print(key, '->', value)\n"),
    ("Beginner: functions",
     "def area(width, height):\n    return width * height\n\n\nprint(area(3, 4))\nprint(area(10, 2.5))\n"),
    ("Beginner: ask the user (input)",
     "name = input('What is your name? ')\nage = int(input('How old are you? '))\nprint('Hello', name + '!', 'In 10 years you will be', age + 10)\n"),
    ("Beginner: guess the number",
     "import random\n\nsecret = random.randint(1, 10)\ntries = 0\nwhile True:\n    guess = int(input('Guess a number from 1 to 10: '))\n    tries += 1\n    if guess == secret:\n        print('Correct! You needed', tries, 'tries.')\n        break\n    print('Too low' if guess < secret else 'Too high')\n"),
]
EXAMPLES.extend(BEGINNER_EXAMPLES)

LEARN_RUNNER = r'''
import json, sys, io, traceback
spec = json.load(open(sys.argv[1], encoding="utf-8"))
out = {"results": [], "error": None, "vars": [], "line": None}
real_out = sys.stdout
sys.stdout = io.StringIO()
ns = {"__name__": spec.get("name", "learner")}
failed = False
try:
    exec(compile(spec["code"], "your_code.py", "exec"), ns)
except BaseException as e:
    failed = True
    out["error"] = traceback.format_exc(limit=-3)
    tb = e.__traceback__
    while tb is not None:
        if tb.tb_frame.f_code.co_filename == "your_code.py":
            out["line"] = tb.tb_lineno
        tb = tb.tb_next
    if isinstance(e, SyntaxError):
        out["line"] = e.lineno
if not failed:
    for expr, want in spec.get("tests", []):
        try:
            got = eval(expr, ns)
            out["results"].append([expr, got == want, repr(got), repr(want)])
        except BaseException as e:
            out["results"].append([expr, False, type(e).__name__ + ": " + str(e), repr(want)])
if spec.get("vars"):
    for k, v in list(ns.items()):
        if k.startswith("__"):
            continue
        try:
            text = repr(v)
        except BaseException:
            text = "<cannot show>"
        if len(text) > 90:
            text = text[:87] + "..."
        try:
            size = len(v) if hasattr(v, "__len__") and not isinstance(v, type) else None
        except BaseException:
            size = None
        t = type(v).__name__
        if callable(v) and not isinstance(v, type) and t == "function":
            text = "def " + k + "(...)"
        out["vars"].append([k, t, text, size])
out["stdout"] = sys.stdout.getvalue()[:4000]
sys.stdout = real_out
json.dump(out, open(sys.argv[2], "w", encoding="utf-8"))
'''


def run_learn_code(code, tests=None, want_vars=False, py=None, timeout=8):
    """Run learner code in a separate Python. -> dict with results, error, line, vars, stdout, status.
    status is "ok", "timeout" or "nopython"."""
    py = py or find_python()
    res = {"results": [], "error": None, "line": None, "vars": [], "stdout": "", "status": "ok"}
    if not py:
        res["status"] = "nopython"
        return res
    tmp = tempfile.mkdtemp(prefix="pyide_learn_")
    try:
        spec_p, out_p, run_p = (os.path.join(tmp, n) for n in ("spec.json", "out.json", "run.py"))
        with open(spec_p, "w", encoding="utf-8") as f:
            json.dump({"code": code, "tests": tests or [], "vars": bool(want_vars)}, f)
        with open(run_p, "w", encoding="utf-8") as f:
            f.write(LEARN_RUNNER)
        try:
            subprocess.run([py, run_p, spec_p, out_p], stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout,
                           cwd=tmp, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired:
            res["status"] = "timeout"
            return res
        except OSError:
            res["status"] = "nopython"
            return res
        try:
            with open(out_p, encoding="utf-8") as f:
                res.update(json.load(f))
        except (OSError, ValueError):
            res["error"] = "The program stopped before it could report back."
        return res
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def same_output(a, b):
    """Compare what a learner typed with the real output, ignoring spaces at the ends of lines."""
    norm = lambda s: "\n".join(x.rstrip() for x in str(s).strip().replace("\r\n", "\n").split("\n"))
    return norm(a) == norm(b)


def last_error_line(tb):
    lines = [x for x in (tb or "").strip().split("\n") if x.strip()]
    return lines[-1] if lines else ""


# ================================================================ 1.6.2: Code Quality Center
QUALITY_LINE = 100
QUALITY_CATS = ["Possible bugs", "Unused code", "Complexity", "Long lines", "Documentation", "Style", "Duplicates"]
_SEV_WEIGHT = {"bug": 5, "warn": 2, "info": 1}


def complexity_of(fn):
    """McCabe complexity: 1 plus one for every decision point in the function."""
    n = 1
    for x in ast.walk(fn):
        if isinstance(x, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.IfExp, ast.Assert)):
            n += 1
        elif isinstance(x, ast.BoolOp):
            n += len(x.values) - 1
        elif isinstance(x, ast.comprehension):
            n += 1 + len(x.ifs)
    return n


def _docstring_free(body):
    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
            and isinstance(body[0].value.value, str):
        return body[1:]
    return body


def _dup_blocks(src, size=4):
    """Runs of at least `size` identical lines that appear in two places -> [(first_start, second_start, length)]."""
    rows = []
    for i, line in enumerate(src.split("\n"), 1):
        t = " ".join(line.split())
        if t and not t.startswith("#"):
            rows.append((i, t))
    seen, found, used = {}, [], set()
    for k in range(len(rows) - size + 1):
        win = tuple(t for _i, t in rows[k:k + size])
        if sum(len(t) >= 12 for t in win) < 2 or all(re.match(r"(import|from)\b", t) for t in win):
            continue
        if win in seen and rows[k][0] not in used and seen[win] + size <= k:
            a = seen[win]
            length = size
            while k + length < len(rows) and a + length < k and rows[a + length][1] == rows[k + length][1]:
                length += 1
            found.append((rows[a][0], rows[k][0], rows[k + length - 1][0] - rows[k][0] + 1))
            used.update(r[0] for r in rows[k:k + length])
        else:
            seen.setdefault(win, k)
    return found


def quality_report(src):
    """Look through Python code for bugs, unused code, complexity, long lines, missing docs, style
    problems and copy-pasted code. -> list of dicts: line, cat, sev (bug/warn/info), code, msg."""
    out = []

    def add(line, cat, sev, code, msg):
        out.append({"line": int(line or 1), "cat": cat, "sev": sev, "code": code, "msg": msg})
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        add(e.lineno or 1, "Possible bugs", "bug", "syntax", "Syntax error: " + (e.msg or "invalid syntax"))
        return out
    except (ValueError, RecursionError):
        return out
    lines = src.split("\n")
    for i, line in enumerate(lines, 1):
        if len(line) > QUALITY_LINE:
            add(i, "Long lines", "warn", "long-line", f"Line is {len(line)} characters long (recommended maximum {QUALITY_LINE})")
        if line != line.rstrip():
            add(i, "Style", "info", "trailing-space", "Spaces at the end of the line")
        if re.match(r"\s*\t", line):
            add(i, "Style", "warn", "tab-indent", "Tab used for indentation (use 4 spaces)")
    if src and not src.endswith("\n"):
        add(len(lines), "Style", "info", "no-final-newline", "The file does not end with a new line")
    for d in lint_source(src):
        what = "import" if d.get("kind") == "import" else "variable"
        add(d["line"], "Unused code", "warn", "unused-" + what, d.get("msg") or f"Unused {what} '{d.get('name', '')}'")
    if not (tree.body and isinstance(tree.body[0], ast.Expr) and isinstance(getattr(tree.body[0], "value", None), ast.Constant)
            and isinstance(tree.body[0].value.value, str)) and len(lines) > 30:
        add(1, "Documentation", "info", "no-module-doc", "The file has no description at the top (a docstring)")
    snake = re.compile(r"_?[a-z][a-z0-9_]*_?$|_$")
    caps = re.compile(r"_?[A-Z][A-Za-z0-9]*$")
    funcs = []
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs.append(n)
            cx = complexity_of(n)
            if cx > 20:
                add(n.lineno, "Complexity", "bug", "very-complex", f"Function '{n.name}' is very complex (score {cx}). Split it into smaller functions")
            elif cx > 10:
                add(n.lineno, "Complexity", "warn", "complex", f"Function '{n.name}' is complex (score {cx}, aim for 10 or less)")
            length = (getattr(n, "end_lineno", n.lineno) or n.lineno) - n.lineno + 1
            if length > 50:
                add(n.lineno, "Complexity", "warn", "long-function", f"Function '{n.name}' is {length} lines long")
            nargs = len(n.args.args) + len(n.args.kwonlyargs)
            if nargs > 6:
                add(n.lineno, "Complexity", "info", "many-args", f"Function '{n.name}' takes {nargs} arguments")
            if not n.name.startswith("_") and not ast.get_docstring(n) and length > 3:
                add(n.lineno, "Documentation", "info", "no-func-doc", f"Function '{n.name}' has no description (docstring)")
            if not snake.match(n.name) and not (n.name.startswith("__") and n.name.endswith("__")):
                add(n.lineno, "Style", "info", "func-name", f"Function name '{n.name}' should be lower_case_with_underscores")
            for dflt in n.args.defaults + [x for x in n.args.kw_defaults if x is not None]:
                if isinstance(dflt, (ast.List, ast.Dict, ast.Set)) or (isinstance(dflt, ast.Call) and isinstance(dflt.func, ast.Name)
                                                                      and dflt.func.id in ("list", "dict", "set")):
                    add(dflt.lineno, "Possible bugs", "bug", "mutable-default",
                        "A list, dict or set as a default value is shared by every call. Use None and create it inside")
        elif isinstance(n, ast.ClassDef):
            if not ast.get_docstring(n) and not n.name.startswith("_"):
                add(n.lineno, "Documentation", "info", "no-class-doc", f"Class '{n.name}' has no description (docstring)")
            if not caps.match(n.name):
                add(n.lineno, "Style", "info", "class-name", f"Class name '{n.name}' should be CapitalizedWords")
        elif isinstance(n, ast.ExceptHandler):
            if n.type is None:
                add(n.lineno, "Possible bugs", "warn", "bare-except", "A bare 'except:' also catches Ctrl+C and real bugs. Name the error, for example 'except ValueError:'")
            elif len(n.body) == 1 and isinstance(n.body[0], ast.Pass):
                add(n.lineno, "Possible bugs", "warn", "swallowed-error", "The error is caught and ignored (pass). Print or handle it")
        elif isinstance(n, ast.Compare):
            for op, right in zip(n.ops, n.comparators):
                if isinstance(op, (ast.Eq, ast.NotEq)) and isinstance(right, ast.Constant):
                    if right.value is None:
                        add(n.lineno, "Possible bugs", "warn", "eq-none", "Compare with None using 'is None' / 'is not None'")
                    elif right.value is True or right.value is False:
                        add(n.lineno, "Style", "info", "eq-bool", "Do not compare to True or False. Use the value itself ('if x:')")
                if isinstance(op, (ast.Is, ast.IsNot)) and isinstance(right, ast.Constant) and isinstance(right.value, (str, int, float, bytes)) \
                        and not isinstance(right.value, bool):
                    add(n.lineno, "Possible bugs", "bug", "is-literal", "'is' compares identity, not value. Use == to compare with a number or text")
        elif isinstance(n, ast.Assert) and isinstance(n.test, ast.Tuple) and n.test.elts:
            add(n.lineno, "Possible bugs", "bug", "assert-tuple", "assert on a tuple is always true. Remove the brackets")
        elif isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names):
            add(n.lineno, "Style", "warn", "star-import", "'import *' hides where names come from. Import only what you need")
        elif isinstance(n, ast.Dict):
            keys = [k.value for k in n.keys if isinstance(k, ast.Constant)]
            for k in {k for k in keys if keys.count(k) > 1}:
                add(n.lineno, "Possible bugs", "bug", "dup-key", f"The dictionary key {k!r} appears more than once")
        elif isinstance(n, ast.Assign) and isinstance(n.value, ast.Lambda) and len(n.targets) == 1 \
                and isinstance(n.targets[0], ast.Name):
            add(n.lineno, "Style", "info", "lambda-name", f"Use 'def {n.targets[0].id}(...)' instead of assigning a lambda")
        if isinstance(n, (ast.If, ast.For, ast.While, ast.With, ast.FunctionDef, ast.ClassDef, ast.Try)) and n.body \
                and n.body[0].lineno == n.lineno and not isinstance(n, ast.Try):
            add(n.lineno, "Style", "info", "one-liner", "The body sits on the same line as the statement. Put it on its own line")
        body = getattr(n, "body", None)
        if isinstance(body, list):
            for a, b in zip(body, body[1:]):
                if isinstance(a, (ast.Return, ast.Raise, ast.Break, ast.Continue)):
                    add(b.lineno, "Possible bugs", "bug", "unreachable", "This code can never run: it comes after return, raise, break or continue")
                    break
    stmts = [n for n in ast.walk(tree) if isinstance(n, ast.stmt)]
    by_line = {}
    for n in stmts:
        by_line.setdefault(n.lineno, 0)
        by_line[n.lineno] += 1
    for ln, c in by_line.items():
        if c > 1 and ";" in lines[ln - 1]:
            add(ln, "Style", "info", "semicolon", "Several statements on one line. Give each its own line")
    # same code in two functions
    seen = {}
    for f in funcs:
        body = _docstring_free(f.body)
        if len(body) >= 2 or (body and (getattr(body[-1], "end_lineno", 0) or 0) - body[0].lineno >= 3):
            key = ast.dump(ast.Module(body=body, type_ignores=[]))
            if key in seen:
                add(f.lineno, "Duplicates", "warn", "dup-function", f"Function '{f.name}' has exactly the same code as '{seen[key][0]}' (line {seen[key][1]})")
            else:
                seen[key] = (f.name, f.lineno)
    for a, b, length in _dup_blocks(src):
        add(b, "Duplicates", "info", "dup-block", f"These {length} lines repeat lines {a}-{a + length - 1}. Move the shared code into a function")
    uniq, keep = set(), []
    for d in out:
        k = (d["line"], d["code"], d["msg"])
        if k not in uniq:
            uniq.add(k)
            keep.append(d)
    keep.sort(key=lambda d: (d["line"], d["cat"]))
    return keep


def quality_score(items, nlines):
    """0-100. Every problem costs points, scaled by file size so big files are not punished unfairly."""
    cost = sum(_SEV_WEIGHT.get(d["sev"], 1) for d in items)
    return max(0, round(100 - 100 * cost / max(40, nlines * 1.5 + 20)))


def parse_ruff(text):
    """Output of `ruff check --output-format=json` -> report items."""
    try:
        data = json.loads(text)
    except ValueError:
        return None
    out = []
    for d in data if isinstance(data, list) else []:
        loc = d.get("location") or {}
        code = d.get("code") or "ruff"
        sev = "bug" if str(code)[:1] in ("E", "F") and str(code)[:2] in ("E9", "F6", "F8") else "warn"
        out.append({"line": int(loc.get("row") or 1), "cat": "Ruff", "sev": sev, "code": str(code),
                    "msg": f"{d.get('message', '')} ({code})"})
    return out


def parse_pylint(text):
    """Output of `pylint --output-format=json` -> report items."""
    try:
        start = text.index("[")
        data = json.loads(text[start:text.rindex("]") + 1])
    except ValueError:
        return None
    out = []
    for d in data if isinstance(data, list) else []:
        typ = d.get("type", "")
        out.append({"line": int(d.get("line") or 1), "cat": "Pylint", "sev": "bug" if typ in ("error", "fatal") else "warn" if typ == "warning" else "info",
                    "code": d.get("message-id", "pylint"), "msg": f"{d.get('message', '')} ({d.get('symbol', '')})"})
    return out


_MC_N = itertools.count(1)


# ================================================================ 1.6.3: editor improvements
FOLD_NODES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.For, ast.AsyncFor, ast.While, ast.If,
              ast.With, ast.AsyncWith, ast.Try, ast.ExceptHandler)


def fold_blocks(src):
    """Blocks that can be folded. -> {first line: (last line that stays visible, last line to hide)}.
    Folding the block starting on line S hides the lines after `stay` up to and including `end`."""
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError, RecursionError):
        return None
    lines = src.split("\n")
    out = {}
    for n in ast.walk(tree):
        if not isinstance(n, FOLD_NODES) or not n.body:
            continue
        start = n.lineno
        first = n.body[0].lineno
        end = getattr(n.body[-1], "end_lineno", None)
        if end is None or first <= start:
            continue
        stay = first - 1
        while stay > start and (not lines[stay - 1].strip() or lines[stay - 1].lstrip().startswith("#")):
            stay -= 1
        if end > stay and start not in out:
            out[start] = (stay, end)
    return out


def symbol_tree(src):
    """Classes and functions with their line ranges, outermost first. -> [(kind, name, start, end)] or None."""
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError, RecursionError):
        return None
    out = []
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.append(("class" if isinstance(n, ast.ClassDef) else "def", n.name, n.lineno,
                        getattr(n, "end_lineno", n.lineno)))
    out.sort(key=lambda x: (x[2], -x[3]))
    return out


def breadcrumb_path(tree, line):
    """The classes and functions that contain `line`, outermost first. -> [(kind, name, start_line)]"""
    chain = [(k, n, s, e) for k, n, s, e in tree or [] if s <= line <= e]
    chain.sort(key=lambda x: (x[2], -x[3]))
    return [(k, n, s) for k, n, s, _e in chain]


IMPORT_TABLE = {
    "Path": "from pathlib import Path", "defaultdict": "from collections import defaultdict",
    "Counter": "from collections import Counter", "deque": "from collections import deque",
    "namedtuple": "from collections import namedtuple", "OrderedDict": "from collections import OrderedDict",
    "dataclass": "from dataclasses import dataclass", "field": "from dataclasses import field",
    "datetime": "from datetime import datetime", "timedelta": "from datetime import timedelta",
    "sleep": "from time import sleep", "randint": "from random import randint", "choice": "from random import choice",
    "shuffle": "from random import shuffle", "sqrt": "from math import sqrt", "floor": "from math import floor",
    "ceil": "from math import ceil", "reduce": "from functools import reduce", "lru_cache": "from functools import lru_cache",
    "partial": "from functools import partial", "Enum": "from enum import Enum", "ABC": "from abc import ABC",
    "abstractmethod": "from abc import abstractmethod", "List": "from typing import List", "Dict": "from typing import Dict",
    "Optional": "from typing import Optional", "Tuple": "from typing import Tuple", "Union": "from typing import Union",
    "Any": "from typing import Any", "Callable": "from typing import Callable", "chain": "from itertools import chain",
    "product": "from itertools import product", "permutations": "from itertools import permutations",
    "combinations": "from itertools import combinations", "dedent": "from textwrap import dedent",
    "Fraction": "from fractions import Fraction", "Decimal": "from decimal import Decimal",
    "mean": "from statistics import mean", "median": "from statistics import median",
}
IMPORT_MODULES = sorted(STD_IMPORTS | {"pathlib", "subprocess", "typing", "threading", "shutil", "glob", "logging", "argparse",
                                       "tempfile", "uuid", "hashlib", "base64", "textwrap", "decimal", "fractions",
                                       "heapq", "bisect", "enum", "dataclasses", "io", "traceback", "pprint"})


def import_line_for(name):
    """The import line that makes `name` available, or None."""
    if name in IMPORT_TABLE:
        return IMPORT_TABLE[name]
    if name in IMPORT_MODULES:
        return "import " + name
    return None


def defined_names(src):
    """Every name the code already defines or imports (loosely, whole file)."""
    names = set()
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError, RecursionError):
        return set(re.findall(r"\b(?:import|def|class)\s+(\w+)", src))
    for n in ast.walk(tree):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                names.add((a.asname or a.name).split(".")[0])
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(n.name)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            names.add(n.id)
        elif isinstance(n, ast.arg):
            names.add(n.arg)
    return names


def import_edit_for(src, name):
    """(offset, text) that adds the import for `name` at the top of the file, or None if not needed."""
    line = import_line_for(name)
    if not line or name in defined_names(src) or name in BUILTIN_NAMES:
        return None
    if re.search(r"(?m)^\s*" + re.escape(line) + r"\s*$", src):
        return None
    return _import_pos(src), line + "\n"


_LITERAL_TYPES = [
    (r"\[|list\(", list), (r"\{[^}]*:|dict\(", dict), (r"\{|set\(", set), (r"[fFrRbBuU]?['\"]|str\(|input\(", str),
    (r"-?\d+\.\d*|float\(", float), (r"-?\d+|int\(", int), (r"\(|tuple\(", tuple), (r"open\(", io.TextIOWrapper),
]


def guess_type(src, name):
    """Guess what kind of value `name` holds from its last simple assignment. -> a type or None."""
    last = None
    for m in re.finditer(r"(?m)^[ \t]*" + re.escape(name) + r"[ \t]*(?::[^=\n]+)?=(?!=)[ \t]*(.+)$", src):
        last = m.group(1)
    if last is None:
        return None
    for pat, typ in _LITERAL_TYPES:
        if re.match(pat, last):
            return typ
    return None


def enclosing_scope_names(src, line):
    """Names (parameters and local variables) of the function that contains `line`."""
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError, RecursionError):
        return set()
    best = None
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.lineno <= line <= (n.end_lineno or n.lineno):
            if best is None or n.lineno >= best.lineno:
                best = n
    if best is None:
        return set()
    out = {a.arg for a in best.args.args + best.args.kwonlyargs}
    for x in ast.walk(best):
        if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store):
            out.add(x.id)
    return out


def class_attributes(src, line):
    """Attributes and methods of the class around `line`, for `self.` completion."""
    names = set()
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError, RecursionError):
        names.update(re.findall(r"\bself\.(\w+)\s*(?:[-+*/]?=(?!=)|:)", src))
        names.update(re.findall(r"def\s+(\w+)\s*\(\s*self", src))
        return names
    cls = None
    for n in ast.walk(tree):
        if isinstance(n, ast.ClassDef) and n.lineno <= line <= (n.end_lineno or n.lineno):
            if cls is None or n.lineno >= cls.lineno:
                cls = n
    if cls is None:
        return names
    for n in ast.walk(cls):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "self" \
                and isinstance(n.ctx, ast.Store):
            names.add(n.attr)
    for n in cls.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names.add(n.name)
        elif isinstance(n, ast.Assign):
            names.update(t.id for t in n.targets if isinstance(t, ast.Name))
    return names


def complete_context(src, before, line):
    """Context-aware completion. `before` is the text of the current line up to the cursor.
    -> (prefix, [names]) or None. Names come best first."""
    m = re.match(r"\s*import\s+(?:[\w., ]*,\s*)?(\w*)$", before) or re.match(r"\s*from\s+(\w*)$", before)
    if m:
        pre = m.group(1)
        mods = sorted(n for n in sys.stdlib_module_names if not n.startswith("_") and n.startswith(pre) and n != pre)
        common = [n for n in IMPORT_MODULES if n in mods]
        return (pre, common + [n for n in mods if n not in common][:80]) if mods else None
    m = re.match(r"\s*from\s+([\w.]+)\s+import\s+(?:[\w, ]*,\s*)?(\w*)$", before)
    if m:
        mod, pre = m.groups()
        if mod in SAFE_MODULES:
            names = sorted(n for n in dir(SAFE_MODULES[mod]) if not n.startswith("_") and n.startswith(pre) and n != pre)
            return (pre, names[:80]) if names else None
        return None
    m = re.search(r"\bself\.(\w*)$", before)
    if m:
        pre = m.group(1)
        names = sorted(n for n in class_attributes(src, line) if n.startswith(pre) and n != pre)
        return (pre, names[:80]) if names else None
    m = re.search(r"\b([A-Za-z_]\w*)\.(\w*)$", before)
    if m:
        var, pre = m.groups()
        typ = guess_type(src, var)
        if typ is not None:
            names = sorted(n for n in dir(typ) if not n.startswith("_") and n.startswith(pre) and n != pre)
            return (pre, names[:80]) if names else None
        return None
    m = re.search(r"([A-Za-z_]\w*)$", before)
    if not m or len(m.group(1)) < 2:
        return None
    pre = m.group(1)
    local = enclosing_scope_names(src, line)
    words = set(re.findall(r"\b[A-Za-z_]\w{2,}\b", src))
    have = defined_names(src)
    pool = {}
    for n in AC_BASE:
        pool[n] = 3
    for n in IMPORT_TABLE:
        if n not in have:
            pool[n] = 4
    for n in words:
        pool[n] = 2
    for n in local:
        pool[n] = 1
    names = sorted((n for n in pool if n.startswith(pre) and n != pre), key=lambda n: (pool[n], n.lower(), n))
    return (pre, names[:60]) if names else None


def block_start(lines, line):
    """Line of the header that owns the block `line` is in (the closest line with smaller indentation)."""
    def ind(s):
        return len(s) - len(s.lstrip(" \t"))
    if not (1 <= line <= len(lines)):
        return line
    k = line
    while k > 1 and not lines[k - 1].strip():
        k -= 1
    cur = ind(lines[k - 1])
    for j in range(k - 1, 0, -1):
        s = lines[j - 1]
        if s.strip() and ind(s) < cur:
            return j
    return line


def block_end(lines, line):
    """Last line of the block that starts on `line` (or that `line` belongs to)."""
    def ind(s):
        return len(s) - len(s.lstrip(" \t"))
    if not (1 <= line <= len(lines)) or not lines[line - 1].strip():
        return line
    base = ind(lines[line - 1])
    nxt = line + 1
    while nxt <= len(lines) and not lines[nxt - 1].strip():
        nxt += 1
    if nxt <= len(lines) and ind(lines[nxt - 1]) > base:
        base_in = ind(lines[nxt - 1])
        last = line
    else:
        base_in = base
        last = line
        for j in range(line - 1, 0, -1):
            if lines[j - 1].strip() and ind(lines[j - 1]) < base:
                return block_end(lines, j)
        return line
    j = line + 1
    while j <= len(lines):
        s = lines[j - 1]
        if s.strip():
            if ind(s) < base_in:
                if ind(s) == base and re.match(r"\s*(else|elif|except|finally)\b", s):
                    base_in = ind(lines[j]) if j < len(lines) and lines[j].strip() else base_in
                else:
                    break
            last = j
        j += 1
    return last


def smart_home_col(text_line, col):
    """Home key: first press goes to the first letter, the next press to column 0."""
    first = len(text_line) - len(text_line.lstrip(" \t"))
    return first if col != first else 0


ENCODINGS = [("UTF-8", "utf-8"), ("UTF-8 with BOM", "utf-8-sig"), ("UTF-16", "utf-16"), ("Windows-1252 (Western)", "cp1252"),
             ("Latin-1 (ISO 8859-1)", "latin-1"), ("ASCII", "ascii")]


def decode_bytes(raw):
    """Read file bytes. -> (text, encoding name). Tries the byte-order mark, then UTF-8, then Windows-1252."""
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", "replace"), "utf-8-sig"
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return raw.decode("utf-16"), "utf-16"
        except UnicodeDecodeError:
            pass
    try:
        return raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        pass
    try:
        return raw.decode("cp1252"), "cp1252"
    except UnicodeDecodeError:
        return raw.decode("latin-1"), "latin-1"


def encode_text(text, enc):
    """Encode for saving. -> (bytes, note). Characters the encoding cannot hold are reported, never lost silently."""
    try:
        return text.encode(enc), ""
    except UnicodeEncodeError as e:
        return text.encode(enc, "replace"), f"Some characters (like {text[e.start]!r}) do not exist in {enc}"


def encoding_label(enc):
    for label, name in ENCODINGS:
        if name == enc:
            return label.split(" (")[0]
    return enc.upper()


_MD_INLINE = re.compile(r"(`[^`\n]+`)|(\*\*[^*\n]+\*\*)|(__[^_\n]+__)|(\*[^*\n]+\*)|(_[^_\n]+_)|(\[[^\]\n]+\]\([^)\n]+\))")


def _md_inline(text, base=()):
    out, pos = [], 0
    for m in _MD_INLINE.finditer(text):
        if m.start() > pos:
            out.append((text[pos:m.start()], base))
        s = m.group(0)
        if s.startswith("`"):
            out.append((s[1:-1], base + ("code",)))
        elif s.startswith(("**", "__")):
            out.append((s[2:-2], base + ("bold",)))
        elif s.startswith(("*", "_")):
            out.append((s[1:-1], base + ("italic",)))
        else:
            label, url = re.match(r"\[([^\]]+)\]\(([^)]+)\)", s).groups()
            out.append((label, base + ("link", "url:" + url.strip())))
        pos = m.end()
    if pos < len(text):
        out.append((text[pos:], base))
    return out


def render_markdown(src):
    """Turn Markdown into [(text, (tags...))] pieces a Text widget can show."""
    out = []
    lines = src.replace("\r\n", "\n").split("\n")
    i, in_code = 0, False
    while i < len(lines):
        line = lines[i]
        i += 1
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            out.append((line + "\n", ("codeblock",)))
            continue
        if not line.strip():
            out.append(("\n", ()))
            continue
        m = re.match(r"(#{1,6})\s+(.*?)\s*#*\s*$", line)
        if m:
            out += _md_inline(m.group(2), ("h%d" % len(m.group(1)),)) + [("\n", ("h%d" % len(m.group(1)),))]
            continue
        if re.match(r"\s*([-*_])(\s*\1){2,}\s*$", line):
            out.append(("\u2500" * 48 + "\n", ("rule",)))
            continue
        if line.startswith("|") and i < len(lines) and re.match(r"\s*\|?[\s:|-]+\|[\s:|-]*$", lines[i]):
            rows = [line]
            i += 1
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(lines[i])
                i += 1
            cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
            w = [max(len(r[k]) if k < len(r) else 0 for r in cells) for k in range(max(len(r) for r in cells))]
            for ri, r in enumerate(cells):
                out.append(("  ".join((r[k] if k < len(r) else "").ljust(w[k]) for k in range(len(w))).rstrip() + "\n",
                            ("table", "bold") if ri == 0 else ("table",)))
            continue
        m = re.match(r"(\s*)>\s?(.*)", line)
        if m:
            out += [("\u2502 ", ("quote",))] + _md_inline(m.group(2), ("quote",)) + [("\n", ())]
            continue
        m = re.match(r"(\s*)([-*+]|\d+[.)])\s+(.*)", line)
        if m:
            mark = "\u2022" if m.group(2) in "-*+" else m.group(2)
            out += [(" " * (len(m.group(1)) + 2) + mark + " ", ())] + _md_inline(m.group(3)) + [("\n", ())]
            continue
        out += _md_inline(line) + [("\n", ())]
    return out


SNIPPETS = {
    "ifmain": ('if __name__ == "__main__":\n    ${1:main()}', "run code only when the file is started directly"),
    "forr": ("for ${1:i} in range(${2:10}):\n    ${3:pass}", "loop over numbers"),
    "fore": ("for ${1:item} in ${2:items}:\n    ${3:pass}", "loop over a list"),
    "foren": ("for ${1:i}, ${2:item} in enumerate(${3:items}):\n    ${4:pass}", "loop with a counter"),
    "whilet": ("while ${1:True}:\n    ${2:pass}", "while loop"),
    "deff": ("def ${1:name}(${2:args}):\n    ${3:pass}", "function"),
    "clss": ("class ${1:Name}:\n    def __init__(self${2}):\n        ${3:pass}", "class with a constructor"),
    "tryex": ("try:\n    ${1:pass}\nexcept ${2:Exception} as ${3:e}:\n    ${4:raise}", "try / except"),
    "withopen": ('with open(${1:"file.txt"}) as ${2:f}:\n    ${3:data = f.read()}', "read a file safely"),
    "ifelse": ("if ${1:condition}:\n    ${2:pass}\nelse:\n    ${3:pass}", "if / else"),
    "lcomp": ("[${1:x} for ${2:x} in ${3:items}]", "list comprehension"),
    "inpint": ('${1:n} = int(input(${2:"Enter a number: "}))', "ask for a whole number"),
    "argp": ("import argparse\n\nparser = argparse.ArgumentParser(description=${1:\"What it does\"})\n"
             "parser.add_argument(${2:\"name\"})\nargs = parser.parse_args()", "command-line arguments"),
    "dataclass": ("from dataclasses import dataclass\n\n\n@dataclass\nclass ${1:Name}:\n    ${2:field}: ${3:int}",
                  "a simple data class"),
    "unit": ("import unittest\n\n\nclass ${1:Test}(unittest.TestCase):\n    def test_${2:name}(self):\n"
             "        self.assertEqual(${3:1 + 1}, 2)\n\n\nif __name__ == \"__main__\":\n    unittest.main()",
             "a unit test"),
}


def parse_snippet(body, indent=""):
    """-> (text, stops): the text to insert and [(start, end)] offsets of the places to fill in, in Tab order."""
    out, stops, last = [], {}, 0
    for m in re.finditer(r"\$\{(\d+):([^}]*)\}|\$\{(\d+)\}|\$(\d+)", body):
        out.append(body[last:m.start()])
        n = int(m.group(1) or m.group(3) or m.group(4))
        default = m.group(2) or ""
        pre = "".join(out)
        start = len(pre) + pre.count("\n") * len(indent)
        stops.setdefault(n, (start, start + len(default)))
        out.append(default)
        last = m.end()
    out.append(body[last:])
    text = "".join(out).replace("\n", "\n" + indent)
    # offsets above were measured after adding the indent for each earlier newline
    order = sorted(k for k in stops if k != 0) + ([0] if 0 in stops else [])
    res = [stops[k] for k in order]
    if 0 not in stops:
        res.append((len(text), len(text)))
    return text, res


def load_snippets():
    """Built-in snippets plus the ones in snippets.json next to the settings file."""
    snips = {k: v[0] for k, v in SNIPPETS.items()}
    desc = {k: v[1] for k, v in SNIPPETS.items()}
    try:
        with open(os.path.join(os.path.dirname(settings_path()), "snippets.json"), encoding="utf-8-sig") as f:
            data = json.load(f)
        if isinstance(data, dict):
            for k, v in data.items():
                body = v.get("body") if isinstance(v, dict) else v
                if isinstance(k, str) and re.fullmatch(r"\w+", k) and isinstance(body, str):
                    snips[k] = body
                    desc[k] = v.get("desc", "your snippet") if isinstance(v, dict) else "your snippet"
    except (OSError, ValueError):
        pass
    return snips, desc


_OPS = {ast.Add: "plus", ast.Sub: "minus", ast.Mult: "times", ast.Div: "divided by", ast.FloorDiv: "divided by (whole part)",
        ast.Mod: "remainder of dividing by", ast.Pow: "to the power of"}
_CMP = {ast.Eq: "equals", ast.NotEq: "is not equal to", ast.Lt: "is less than", ast.Gt: "is greater than",
        ast.LtE: "is at most", ast.GtE: "is at least", ast.In: "is in", ast.NotIn: "is not in",
        ast.Is: "is", ast.IsNot: "is not"}
_AUG = {ast.Add: "Adds {v} to", ast.Sub: "Subtracts {v} from", ast.Mult: "Multiplies", ast.Div: "Divides",
        ast.FloorDiv: "Divides (keeping the whole part)", ast.Mod: "Takes the remainder of", ast.Pow: "Raises"}


def explain_source(src, la=None, lb=None, limit=400):
    """Plain-language, line-by-line description of Python code. -> [(line, depth, text)]; [] for broken code."""
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError, RecursionError):
        return []

    def seg(n):
        s = ast.get_source_segment(src, n) or "?"
        s = " ".join(s.split())
        return s if len(s) <= 70 else s[:67] + "..."

    def q(n):
        return "`" + seg(n) + "`"

    def value(v):
        if isinstance(v, ast.Constant):
            if isinstance(v.value, str):
                return f"the text {seg(v)}"
            if isinstance(v.value, bool) or v.value is None:
                return f"`{v.value}`"
            return f"the number {v.value}"
        if isinstance(v, ast.Name):
            return f"the value of `{v.id}`"
        if isinstance(v, ast.Call):
            f = seg(v.func)
            if f == "input":
                return "what the user types in"
            if f in ("int", "float") and v.args:
                inner = value(v.args[0]) if isinstance(v.args[0], ast.Call) else q(v.args[0])
                return f"{inner}, turned into a {'whole number' if f == 'int' else 'decimal number'}"
            if f == "len":
                return f"the length of {seg(v.args[0])}" if v.args else "a length"
            return f"the result of calling `{f}`" + (f" with {', '.join(q(a) for a in v.args[:3])}" if v.args else "")
        if isinstance(v, ast.BinOp):
            return f"the result of {q(v)}"
        if isinstance(v, (ast.List, ast.Tuple, ast.Set)):
            kind = {"List": "list", "Tuple": "tuple", "Set": "set"}[type(v).__name__]
            return f"a {kind} with {len(v.elts)} item{'s' if len(v.elts) != 1 else ''}" if v.elts else f"an empty {kind}"
        if isinstance(v, ast.Dict):
            return f"a dictionary with {len(v.keys)} entr{'ies' if len(v.keys) != 1 else 'y'}" if v.keys else "an empty dictionary"
        if isinstance(v, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
            return f"a collection built by looping: {q(v)}"
        if isinstance(v, ast.JoinedStr):
            return "a text built from pieces and values"
        if isinstance(v, ast.Compare):
            return f"True or False, depending on whether {cond(v)}"
        if isinstance(v, ast.Subscript):
            return f"the item {q(v)}"
        if isinstance(v, ast.Attribute):
            return f"the value of {q(v)}"
        if isinstance(v, ast.Lambda):
            return "a small unnamed function"
        if isinstance(v, ast.IfExp):
            return f"one of two values, chosen by whether {cond(v.test)}"
        return q(v)

    def cond(e):
        if isinstance(e, ast.Compare):
            parts, left = [], e.left
            for op, right in zip(e.ops, e.comparators):
                parts.append(f"{q(left)} {_CMP.get(type(op), '?')} {q(right)}")
                left = right
            return " and ".join(parts)
        if isinstance(e, ast.BoolOp):
            word = " and " if isinstance(e.op, ast.And) else " or "
            return word.join(cond(v) for v in e.values)
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.Not):
            return f"it is not true that {cond(e.operand)}"
        return f"{q(e)} is true"

    rows = []

    def add(node, depth, text, line=None):
        ln = line or node.lineno
        if la is not None and not (la <= ln <= lb):
            return
        rows.append((ln, depth, text))

    def body(stmts, depth):
        for s in stmts:
            stmt(s, depth)

    def stmt(s, d):
        if len(rows) >= limit:
            return
        if isinstance(s, (ast.Import, ast.ImportFrom)):
            if isinstance(s, ast.Import):
                add(s, d, "Loads " + ", ".join(f"`{a.name}`" for a in s.names) + " so the program can use it.")
            else:
                add(s, d, f"Takes {', '.join('`' + a.name + '`' for a in s.names)} from `{'.' * s.level}{s.module or ''}`.")
        elif isinstance(s, ast.Assign):
            names = ", ".join(q(t) for t in s.targets)
            add(s, d, f"Stores {value(s.value)} in {names}.")
        elif isinstance(s, ast.AnnAssign):
            add(s, d, f"Stores {value(s.value) if s.value else 'nothing yet'} in {q(s.target)} (a {seg(s.annotation)}).")
        elif isinstance(s, ast.AugAssign):
            verb = _AUG.get(type(s.op), "Changes").format(v=q(s.value))
            tail = "" if "{v}" in _AUG.get(type(s.op), "") else f" by {q(s.value)}"
            add(s, d, f"{verb} {q(s.target)}{tail}, and stores the result back.".replace("  ", " "))
        elif isinstance(s, ast.Expr):
            v = s.value
            if isinstance(v, ast.Constant) and isinstance(v.value, str):
                add(s, d, "A note that describes the code (it does nothing when run).")
            elif isinstance(v, ast.Call) and seg(v.func) == "print":
                add(s, d, f"Shows {', '.join(q(a) for a in v.args) or 'an empty line'} on the screen.")
            else:
                add(s, d, f"Runs {q(v)}.")
        elif isinstance(s, ast.If):
            add(s, d, f"Checks whether {cond(s.test)}. If so, runs the indented lines below.")
            body(s.body, d + 1)
            if s.orelse:
                if len(s.orelse) == 1 and isinstance(s.orelse[0], ast.If) and s.orelse[0].col_offset == s.col_offset + 0 \
                        and s.orelse[0].lineno != s.orelse[0].body[0].lineno:
                    el = s.orelse[0]
                    add(el, d, f"Otherwise, checks whether {cond(el.test)}. If so, runs the lines below it.")
                    body(el.body, d + 1)
                    rest = el.orelse
                    while rest:
                        if len(rest) == 1 and isinstance(rest[0], ast.If) and rest[0].lineno != rest[0].body[0].lineno:
                            el = rest[0]
                            add(el, d, f"Otherwise, checks whether {cond(el.test)}. If so, runs the lines below it.")
                            body(el.body, d + 1)
                            rest = el.orelse
                        else:
                            add(rest[0], d, "Otherwise (when none of the checks above were true), runs the lines below.",
                                max(rest[0].lineno - 1, 1))
                            body(rest, d + 1)
                            break
                else:
                    add(s.orelse[0], d, "Otherwise (when that was not true), runs the lines below.",
                        max(s.orelse[0].lineno - 1, 1))
                    body(s.orelse, d + 1)
        elif isinstance(s, (ast.For, ast.AsyncFor)):
            it = s.iter
            if isinstance(it, ast.Call) and seg(it.func) == "range" and it.args:
                a = [seg(x) for x in it.args]
                span = f"from 0 up to (not including) {a[0]}" if len(a) == 1 else f"from {a[0]} up to (not including) {a[1]}"
                add(s, d, f"Repeats the indented lines for each number {span}, calling the number {q(s.target)}.")
            else:
                add(s, d, f"Repeats the indented lines once for each item in {q(it)}, calling the item {q(s.target)}.")
            body(s.body, d + 1)
            if s.orelse:
                add(s.orelse[0], d, "When the loop ends normally, runs the lines below.", max(s.orelse[0].lineno - 1, 1))
                body(s.orelse, d + 1)
        elif isinstance(s, ast.While):
            add(s, d, f"Keeps repeating the indented lines for as long as {cond(s.test)}.")
            body(s.body, d + 1)
        elif isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = [a.arg for a in s.args.args + s.args.kwonlyargs]
            if s.args.vararg:
                args.append("*" + s.args.vararg.arg)
            if s.args.kwarg:
                args.append("**" + s.args.kwarg.arg)
            take = f"takes {', '.join('`' + a + '`' for a in args)}" if args else "takes nothing"
            add(s, d, f"Defines a function called `{s.name}` that {take}. Nothing runs yet; the lines inside run "
                      f"each time the function is called.")
            body(s.body, d + 1)
        elif isinstance(s, ast.ClassDef):
            bases = f" (based on {', '.join(q(b) for b in s.bases)})" if s.bases else ""
            add(s, d, f"Defines a class called `{s.name}`{bases}, a blueprint for making objects.")
            body(s.body, d + 1)
        elif isinstance(s, ast.Return):
            add(s, d, f"Sends {value(s.value)} back to whoever called the function, and stops the function."
                if s.value else "Stops the function and gives back nothing.")
        elif isinstance(s, ast.Pass):
            add(s, d, "Does nothing here (a placeholder).")
        elif isinstance(s, ast.Break):
            add(s, d, "Leaves the loop right now.")
        elif isinstance(s, ast.Continue):
            add(s, d, "Skips the rest of this round and starts the next one.")
        elif isinstance(s, ast.Try):
            add(s, d, "Tries to run the indented lines. If an error happens, the matching `except` block runs instead.")
            body(s.body, d + 1)
            for h in s.handlers:
                kind = f"a `{seg(h.type)}` error" if h.type else "any error"
                add(h, d, f"If {kind} happens above, runs the lines below" + (f" (the error is called `{h.name}`)." if h.name else "."))
                body(h.body, d + 1)
            if s.orelse:
                add(s.orelse[0], d, "If there was no error, runs the lines below.", max(s.orelse[0].lineno - 1, 1))
                body(s.orelse, d + 1)
            if s.finalbody:
                add(s.finalbody[0], d, "Always runs the lines below, error or not.", max(s.finalbody[0].lineno - 1, 1))
                body(s.finalbody, d + 1)
        elif isinstance(s, (ast.With, ast.AsyncWith)):
            items = ", ".join(q(i.context_expr) + (f" as `{seg(i.optional_vars)}`" if i.optional_vars else "") for i in s.items)
            add(s, d, f"Opens {items} for the indented lines and cleans up afterwards.")
            body(s.body, d + 1)
        elif isinstance(s, ast.Raise):
            add(s, d, f"Stops with an error: {q(s.exc)}." if s.exc else "Raises the error again.")
        elif isinstance(s, ast.Assert):
            add(s, d, f"Checks that {cond(s.test)}; stops with an error if it is not.")
        elif isinstance(s, ast.Delete):
            add(s, d, "Removes " + ", ".join(q(t) for t in s.targets) + ".")
        elif isinstance(s, (ast.Global, ast.Nonlocal)):
            add(s, d, f"Says the name{'s' if len(s.names) > 1 else ''} {', '.join('`' + n + '`' for n in s.names)} "
                      f"belong{'' if len(s.names) > 1 else 's'} to the outer scope.")
        else:
            add(s, d, f"Runs {q(s)}.")
    body(tree.body, 0)
    return sorted(rows, key=lambda r: (r[0], r[1]))[:limit]


def parse_pip_list(text):
    """Output of `pip list --format=json` -> [(name, version)] sorted by name."""
    try:
        data = json.loads(text)
        return sorted(((d["name"], d["version"]) for d in data), key=lambda x: x[0].lower())
    except (ValueError, KeyError, TypeError):
        return []


def venv_python(root):
    """The Python inside the project's virtual environment (.venv or venv), or None."""
    for d in (".venv", "venv"):
        for rel in (("Scripts", "python.exe"), ("bin", "python")):
            p = os.path.join(root, d, *rel)
            if os.path.isfile(p):
                return p
    return None


def read_project(root):
    try:
        with open(os.path.join(root, ".pyide.json"), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def write_project(root, cfg):
    try:
        with open(os.path.join(root, ".pyide.json"), "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
        return True
    except OSError:
        return False




# ------------------------------------------------------------------ 1.5 runners: debugger and console (run in their own Python)
DEBUG_SRC = r'''
import bdb, sys, os, re, json, socket, reprlib, traceback, types, collections

PORT = int(sys.argv[1])
SCRIPT = os.path.abspath(sys.argv[2])
ROOT = os.path.dirname(SCRIPT) + os.sep
ME = os.path.abspath(__file__)
sys.argv = [sys.argv[2]] + sys.argv[3:]
sock = socket.create_connection(("127.0.0.1", PORT))
rf = sock.makefile("r", encoding="utf-8", newline="\n")
wf = sock.makefile("w", encoding="utf-8", newline="\n")
R = reprlib.Repr()
R.maxstring = 80
R.maxother = 80
R.maxlist = 8
R.maxdict = 6
R.maxtuple = 8
R.maxset = 8
R.maxlevel = 2


def send(o):
    wf.write(json.dumps(o) + "\n")
    wf.flush()


def short(v):
    try:
        s = R.repr(v)
    except Exception:
        s = "<cannot show>"
    return s if len(s) <= 160 else s[:157] + "..."


def names_of(d):
    out = []
    for k, v in list(d.items()):
        if k.startswith("__") or isinstance(v, (types.ModuleType, types.FunctionType, type, types.BuiltinFunctionType)):
            continue
        out.append([k, type(v).__name__, short(v)])
        if len(out) >= 60:
            break
    return out


class Dbg(bdb.Bdb):
    def __init__(self):
        super().__init__()
        self.watches = []
        self.frames = []
        self.cur = None
        self.sel = 0
        self.first = True
        self.run_free = True
        self.exc_mode = "uncaught"
        self.logs = {}
        self.seen = set()
        self.keep = []
        self.exc_text = None

    def mine(self, f):
        fn = os.path.abspath(f.f_code.co_filename)
        if fn == ME or "site-packages" in fn or os.sep + ".venv" + os.sep in fn or os.sep + "venv" + os.sep in fn:
            return False
        return fn == SCRIPT or fn.startswith(ROOT)

    def stop_here(self, frame):
        return self.mine(frame) and super().stop_here(frame)

    def set_continue(self):
        if self.exc_mode == "all":
            self._set_stopinfo(self.botframe, None, -1)
        else:
            super().set_continue()

    def break_anywhere(self, frame):
        if self.exc_mode == "all" and self.mine(frame):
            return True
        return super().break_anywhere(frame)

    def apply_breaks(self, breaks, bpx=None):
        self.clear_all_breaks()
        self.logs = {}
        for path, lines in (breaks or {}).items():
            ap = os.path.abspath(path)
            extra = (bpx or {}).get(path) or {}
            for n in lines:
                info = extra.get(str(n)) or {}
                cond = (info.get("cond") or "").strip() or None
                try:
                    self.set_break(ap, int(n), False, cond)
                except Exception:
                    continue
                msg = (info.get("log") or "").strip()
                if msg:
                    self.logs[(self.canonic(ap), int(n))] = msg

    def log_line(self, frame, msg):
        def one(m):
            try:
                return short(eval(m.group(1), frame.f_globals, frame.f_locals))
            except Exception as e:
                return "<%s>" % type(e).__name__
        text = re.sub(r"\{([^{}]+)\}", one, msg)
        sys.stdout.write("[log %s:%d] %s\n" % (os.path.basename(frame.f_code.co_filename), frame.f_lineno, text))
        sys.stdout.flush()

    def break_here(self, frame):
        hit = super().break_here(frame)
        if hit and self.logs:
            msg = self.logs.get((self.canonic(frame.f_code.co_filename), frame.f_lineno))
            if msg is not None:
                self.log_line(frame, msg)
                return False
        return hit

    def state(self, new=False):
        f = self.frames[self.sel]
        stack = [[os.path.abspath(x.f_code.co_filename), x.f_lineno, x.f_code.co_name] for x in self.frames]
        loc = names_of(f.f_locals) if f.f_locals is not f.f_globals else []
        glo = names_of(f.f_globals)
        watch = []
        for w in self.watches:
            try:
                watch.append([w, short(eval(w, f.f_globals, f.f_locals))])
            except Exception as e:
                watch.append([w, "<%s: %s>" % (type(e).__name__, e)])
        return {"t": "pause", "new": new, "exc": self.exc_text, "stack": stack, "frame": self.sel,
                "locals": loc, "globals": glo, "watch": watch}

    def expandable(self, v):
        if isinstance(v, (str, bytes, int, float, bool, complex, type(None), types.ModuleType, types.FunctionType,
                          types.BuiltinFunctionType, type)):
            return False
        if isinstance(v, (dict, list, tuple, set, frozenset, collections.deque)):
            return len(v) > 0
        try:
            return bool(vars(v)) or bool(getattr(type(v), "__slots__", None))
        except TypeError:
            return bool(getattr(type(v), "__slots__", None))

    def inspect(self, expr):
        f = self.frames[self.sel]
        try:
            v = eval(expr, f.f_globals, f.f_locals)
        except Exception as e:
            return {"t": "inspect", "expr": expr, "error": "%s: %s" % (type(e).__name__, e)}
        kids = []
        LIM = 100

        def add(label, cexpr, val):
            kids.append([label, cexpr, type(val).__name__, short(val), self.expandable(val)])

        def literal(k):
            return isinstance(k, (str, int, float, bool, type(None))) or (
                isinstance(k, tuple) and all(isinstance(x, (str, int, float, bool, type(None))) for x in k))

        try:
            if isinstance(v, dict):
                for i, (k, x) in enumerate(list(v.items())[:LIM]):
                    ce = "%s[%r]" % (expr, k) if literal(k) else "list(%s.values())[%d]" % (expr, i)
                    add(repr(k)[:40], ce, x)
            elif isinstance(v, (list, tuple, collections.deque)):
                for i, x in enumerate(list(v)[:LIM]):
                    add("[%d]" % i, "%s[%d]" % (expr, i), x)
            elif isinstance(v, (set, frozenset)):
                for i, x in enumerate(list(v)[:LIM]):
                    add("{%d}" % i, "list(%s)[%d]" % (expr, i), x)
            else:
                names = []
                try:
                    names += list(vars(v).keys())
                except TypeError:
                    pass
                for c in type(v).__mro__:
                    sl = c.__dict__.get("__slots__", ())
                    names += [sl] if isinstance(sl, str) else list(sl)
                for nme in names[:LIM]:
                    if nme.startswith("__"):
                        continue
                    try:
                        add(nme, "%s.%s" % (expr, nme), getattr(v, nme))
                    except Exception:
                        pass
        except Exception:
            pass
        try:
            full = repr(v)
        except Exception as e:
            full = "<cannot show: %s>" % type(e).__name__
        size = None
        try:
            size = len(v)
        except Exception:
            pass
        more = 0
        try:
            if isinstance(v, (dict, list, tuple, set, frozenset, collections.deque)):
                more = max(0, len(v) - LIM)
        except Exception:
            pass
        return {"t": "inspect", "expr": expr, "type": type(v).__name__, "len": size, "full": full[:4000],
                "more": more, "children": kids}

    def chain_of(self, frame):
        chain, f = [], frame
        while f is not None:
            if self.mine(f):
                chain.append(f)
            f = f.f_back
        return chain

    def pause(self, chain, exc=None, final=False):
        self.frames, self.sel, self.exc_text = chain, 0, exc
        send(self.state(True))
        while True:
            line = rf.readline()
            if not line:
                os._exit(0)
            m = json.loads(line)
            if "watches" in m:
                self.watches = m["watches"]
            if "exc_mode" in m:
                self.exc_mode = m["exc_mode"]
            if "breaks" in m:
                self.apply_breaks(m["breaks"], m.get("bpx"))
            c = m.get("cmd")
            if c == "frame":
                self.sel = max(0, min(int(m.get("i", 0)), len(self.frames) - 1))
                send(self.state())
            elif c == "watch":
                send(self.state())
            elif c == "inspect":
                send(self.inspect(m.get("expr", "")))
            elif c in ("continue", "over", "into", "out", "to"):
                self.exc_text = None
                if not final:
                    if c == "continue":
                        self.set_continue()
                    elif c == "over":
                        self.set_next(self.cur)
                    elif c == "into":
                        self.set_step()
                    elif c == "out":
                        self.set_return(self.cur)
                    else:
                        try:
                            self.set_break(os.path.abspath(m["path"]), int(m["line"]), True)
                        except Exception:
                            pass
                        self.set_continue()
                return
            elif c == "stop":
                sys.stdout.flush()
                sys.stderr.flush()
                os._exit(1)

    def user_line(self, frame):
        if self.first:
            self.first = False
            if self.run_free and not self.break_here(frame):
                self.set_continue()
                return
        self.cur = frame
        self.pause(self.chain_of(frame))

    def dispatch_exception(self, frame, arg):
        if self.exc_mode == "all" and self.mine(frame):
            et, ev = arg[0], arg[1]
            if (not issubclass(et, (StopIteration, StopAsyncIteration, GeneratorExit, KeyboardInterrupt, bdb.BdbQuit))
                    and id(ev) not in self.seen):
                self.seen.add(id(ev))
                self.keep.append(ev)
                self.cur = frame
                self.pause(self.chain_of(frame), "%s: %s" % (et.__name__, ev))
        return super().dispatch_exception(frame, arg)

    def post_mortem(self, e):
        frames, tb = [], e.__traceback__
        while tb is not None:
            frames.append(tb.tb_frame)
            tb = tb.tb_next
        chain = [f for f in reversed(frames) if self.mine(f)]
        if chain:
            self.pause(chain, "%s: %s" % (type(e).__name__, e), True)


def main():
    first = json.loads(rf.readline())
    d = Dbg()
    d.watches = first.get("watches", [])
    d.exc_mode = first.get("exc_mode", "uncaught")
    d.apply_breaks(first.get("breaks"), first.get("bpx"))
    to = first.get("to")
    if to:
        try:
            d.set_break(os.path.abspath(to[0]), int(to[1]), True)
        except Exception:
            pass
    d.run_free = not first.get("stop_first")
    g = {"__name__": "__main__", "__file__": SCRIPT, "__builtins__": __builtins__, "__doc__": None,
         "__package__": None, "__spec__": None}
    sys.path.insert(0, os.path.dirname(SCRIPT))
    status = 0
    try:
        with open(SCRIPT, encoding="utf-8") as fh:
            code = compile(fh.read(), SCRIPT, "exec")
        d.run(code, g)
    except SystemExit as e:
        status = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    except bdb.BdbQuit:
        status = 1
    except BaseException as e:
        tb = e.__traceback__
        while tb is not None and tb.tb_frame.f_code.co_filename != SCRIPT:
            tb = tb.tb_next
        traceback.print_exception(type(e), e, tb)
        status = 1
        sys.settrace(None)
        if d.exc_mode in ("uncaught", "all") and id(e) not in d.seen and not isinstance(e, KeyboardInterrupt):
            sys.stdout.flush()
            sys.stderr.flush()
            try:
                d.post_mortem(e)
            except Exception:
                pass
    sys.settrace(None)
    sys.stdout.flush()
    sys.stderr.flush()
    try:
        send({"t": "end"})
    except Exception:
        pass
    os._exit(status)

main()
'''

REPL_SRC = r'''
import code, sys, os
sys.path.insert(0, os.getcwd())


class Console(code.InteractiveConsole):
    def write(self, data):
        sys.stderr.write(data)
        sys.stderr.flush()


c = Console({"__name__": "__console__", "__doc__": None})
sys.stdout.write("Python %s. Type code and press Enter.\n" % sys.version.split()[0])
more = False
while True:
    sys.stdout.write("... " if more else ">>> ")
    sys.stdout.flush()
    line = sys.stdin.readline()
    if not line:
        break
    try:
        more = c.push(line.rstrip("\r\n"))
    except SystemExit:
        break
'''




# ------------------------------------------------------------------ 1.5 extras logic: outline, todos, tests, git, run history
def outline_source(src):
    """[(depth, kind, name, line)] for classes, functions and methods (kind: class, def, method, const)."""
    out = []
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        for n, line in enumerate(src.splitlines(), 1):
            m = re.match(r"^(\s*)(class|def|async\s+def)\s+(\w+)", line)
            if m:
                depth = len(m.group(1).replace("\t", "    ")) // 4
                out.append((min(depth, 3), "class" if m.group(2) == "class" else "def", m.group(3), n))
        return out

    def walk(body, depth, in_class):
        for n in body:
            if isinstance(n, ast.ClassDef):
                out.append((depth, "class", n.name, n.lineno))
                if depth < 3:
                    walk(n.body, depth + 1, True)
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out.append((depth, "method" if in_class else "def", n.name, n.lineno))
                if depth < 3:
                    walk(n.body, depth + 1, False)
            elif depth == 0 and isinstance(n, ast.Assign):
                for t in n.targets:
                    if isinstance(t, ast.Name) and t.id.isupper() and len(t.id) > 1:
                        out.append((0, "const", t.id, n.lineno))
            elif isinstance(n, (ast.If, ast.Try, ast.With, ast.For, ast.While)) and depth == 0:
                for field in ("body", "orelse", "finalbody"):
                    walk(getattr(n, field, []) or [], depth, in_class)
                for h in getattr(n, "handlers", []) or []:
                    walk(h.body, depth, in_class)
    walk(tree.body, 0, False)
    out.sort(key=lambda r: r[3])
    return out


_TODO = re.compile(r"#\s*(TODO|FIXME|HACK|XXX|BUG|NOTE)\b[:\s\-]*(.*)", re.I)


def todo_scan(src):
    """[(line, TAG, text)] for TODO/FIXME/... comments (only real comments, not text inside strings)."""
    found = []
    try:
        for tok in tokenize_mod.generate_tokens(io.StringIO(src).readline):
            if tok.type == tokenize_mod.COMMENT:
                m = _TODO.match(tok.string)
                if m:
                    found.append((tok.start[0], m.group(1).upper(), m.group(2).strip()))
    except (tokenize_mod.TokenError, IndentationError, SyntaxError):
        found = []
        for n, line in enumerate(src.splitlines(), 1):
            i = line.find("#")
            if i >= 0:
                m = _TODO.match(line[i:])
                if m:
                    found.append((n, m.group(1).upper(), m.group(2).strip()))
    return found


def todo_project(root, limit=300):
    """[(relative path, line, TAG, text)] over the project's Python files."""
    res = []
    for rel in project_files(root, 3000):
        if not rel.lower().endswith((".py", ".pyw")):
            continue
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as f:
                s = f.read()
        except (OSError, UnicodeDecodeError):
            continue
        if "#" not in s:
            continue
        for ln, tag, text in todo_scan(s):
            res.append((rel, ln, tag, text))
            if len(res) >= limit:
                return res
    return res


# ---- tests
def build_test_cmd(py, use_pytest, target=None):
    if use_pytest:
        cmd = [py, "-m", "pytest", "-v", "--tb=short", "-p", "no:cacheprovider"]
        return cmd + ([target] if target else [])
    if target:
        return [py, "-m", "unittest", "-v", target]
    return [py, "-m", "unittest", "discover", "-v"]


def wants_pytest(root):
    for n in ("pytest.ini", "conftest.py", "tox.ini", "tests/conftest.py"):
        if os.path.isfile(os.path.join(root, n)):
            return True
    try:
        with open(os.path.join(root, "pyproject.toml"), encoding="utf-8") as f:
            return "pytest" in f.read()
    except OSError:
        return False


def parse_test_output(text):
    """[(name, status)] with status pass/fail/error/skip, from unittest -v or pytest -v output."""
    res = []
    for line in text.splitlines():
        m = re.match(r"^(\w+ \([\w.]+\)).* \.\.\. (ok|FAIL|ERROR|skipped.*|expected failure|unexpected success)\s*$", line)
        if m:
            st = m.group(2)
            res.append((m.group(1), "pass" if st in ("ok", "expected failure") else
                        "fail" if st in ("FAIL", "unexpected success") else
                        "error" if st == "ERROR" else "skip"))
            continue
        m = re.match(r"^(\S+::\S+)\s+(PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS)\b", line)
        if m:
            st = m.group(2)
            res.append((m.group(1), {"PASSED": "pass", "XFAIL": "pass", "FAILED": "fail", "XPASS": "fail",
                                     "ERROR": "error", "SKIPPED": "skip"}[st]))
    return res


def test_counts(results):
    c = {"pass": 0, "fail": 0, "error": 0, "skip": 0}
    for _n, s in results:
        c[s] += 1
    return c


# ---- git
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def git_available():
    return shutil.which("git") is not None


def git_find(path):
    """The folder that holds .git, searching upwards from path (a file or folder), or None."""
    p = os.path.abspath(path)
    if os.path.isfile(p):
        p = os.path.dirname(p)
    for _ in range(40):
        if os.path.exists(os.path.join(p, ".git")):
            return p
        up = os.path.dirname(p)
        if up == p:
            break
        p = up
    return None


def run_git(repo, args, timeout=30):
    """(exit code, output). 127 when git is not installed."""
    try:
        r = subprocess.run(["git"] + list(args), cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=timeout, creationflags=_NOWIN, stdin=subprocess.DEVNULL,
                           env=dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C"))
    except FileNotFoundError:
        return 127, "Git is not installed (or not on PATH). Install it from git-scm.com."
    except subprocess.TimeoutExpired:
        return 124, "Git took too long and was stopped."
    except OSError as ex:
        return 126, str(ex)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def parse_git_status(text):
    """(branch line, [(x, y, path)]) from `git status --porcelain -b`."""
    branch, rows = "", []
    for line in text.splitlines():
        if line.startswith("## "):
            branch = line[3:]
        elif len(line) > 3:
            x, y, path = line[0], line[1], line[3:]
            if " -> " in path:
                path = path.split(" -> ", 1)[1]
            rows.append((x, y, path.strip('"')))
    return branch, rows


def git_word(x, y):
    if x == "?" and y == "?":
        return "new"
    if "U" in (x, y) or (x, y) in (("A", "A"), ("D", "D")):
        return "conflict"
    c = x if x not in " ?" else y
    return {"M": "changed", "A": "added", "D": "deleted", "R": "renamed", "C": "copied", "T": "changed"}.get(c, c)


def diff_line_marks(old, new, limit=4000):
    """Which lines of `new` were added or changed compared with `old`: ({added}, {changed}, {deleted_before})."""
    a, b = old.splitlines(), new.splitlines()
    if len(a) > limit or len(b) > limit:
        return set(), set(), set()
    added, changed, deleted = set(), set(), set()
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "insert":
            added.update(range(j1 + 1, j2 + 1))
        elif tag == "replace":
            changed.update(range(j1 + 1, j2 + 1))
        elif tag == "delete":
            deleted.add(min(j1 + 1, max(len(b), 1)))
    return added, changed, deleted


# ------------------------------------------------------------------ settings, versions, welcome guide
def settings_dir():
    home = os.path.expanduser("~")
    base = os.environ.get("APPDATA")
    if not base:
        if sys.platform == "darwin" and not os.path.isdir(os.path.join(home, ".config", "PyIDE")):
            base = os.path.join(home, "Library", "Application Support")
        else:
            base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
    return os.path.join(base, "PyIDE")


def settings_path():
    return os.path.join(settings_dir(), "settings.json")


def load_settings():
    try:
        with open(settings_path(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_settings(d):
    try:
        os.makedirs(os.path.dirname(settings_path()), exist_ok=True)
        with open(settings_path(), "w", encoding="utf-8") as f:
            json.dump(d, f)
    except OSError:
        pass


def update_plan(assets, plat, frozen, exe, script, machine, have_pkexec):
    """How can this copy of PyIDE update itself? `assets` is [(name, url)].
    Returns {"mode", "name", "url", "app"?, "target"?} or None (then the release page is opened)."""
    by = {n.lower(): (n, u) for n, u in assets}

    def pick(pred):
        for low, (n, u) in by.items():
            if pred(low):
                return {"name": n, "url": u}
        return None

    def writable(path):
        return os.access(path, os.W_OK)

    if plat == "win32":
        a = pick(lambda n: n.endswith(".exe") and "setup" in n)
        return dict(a, mode="win") if a else None
    norm = (exe or "").replace("\\", "/")
    if plat == "darwin" and frozen and ".app/Contents/MacOS" in norm:
        app = norm.split(".app/Contents/MacOS")[0] + ".app"
        arch = "arm64" if machine in ("arm64", "aarch64") else "x86_64"
        a = pick(lambda n: n.endswith(".dmg") and arch in n)
        if a:
            return dict(a, mode="mac-app" if writable(os.path.dirname(app)) else "mac-open", app=app)
        return None
    if plat.startswith("linux") and frozen and norm.startswith("/opt/pyide/"):
        a = pick(lambda n: n.endswith(".deb") and ("amd64" in n or "x86_64" in n))
        return dict(a, mode="deb") if (a and have_pkexec and machine in ("x86_64", "amd64")) else None
    if not frozen and script and writable(os.path.dirname(script)) and not os.path.exists(
            os.path.join(os.path.dirname(script), ".git")):
        a = pick(lambda n: n == "pyide.py")
        if a:
            return dict(a, mode="script", target=script)
    return None


def installer_args(exe, env):
    """Command line for the update installer, so it does not ask again: same install mode as the current copy, no wizard."""
    pf = [env.get(k, "") for k in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432")]
    low = os.path.normcase(exe or "")
    system_wide = any(p and low.startswith(os.path.normcase(p)) for p in pf)
    return ["/SILENT", "/NORESTART", "/CLOSEAPPLICATIONS", "/ALLUSERS" if system_wide else "/CURRENTUSER"]


def parse_hashes(text):
    """{file name: sha256} from sha256sum / shasum output."""
    out = {}
    for line in (text or "").splitlines():
        m = re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+?)\s*$", line)
        if m:
            out[os.path.basename(m.group(2))] = m.group(1).lower()
    return out


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def apply_script_update(new_path, target, current_version):
    """Replace the program file with a downloaded one. Returns an error text, or None when it worked."""
    try:
        with open(new_path, encoding="utf-8") as f:
            src = f.read()
        compile(src, "pyide.py", "exec")
    except (OSError, SyntaxError, ValueError) as ex:
        return f"The downloaded file is not a working PyIDE: {ex}"
    m = re.search(r'^APP_VERSION = "([^"]+)"', src, re.M)
    if not m or parse_version(m.group(1)) <= parse_version(current_version):
        return "The downloaded file is not newer than this version."
    try:
        shutil.copy2(target, target + ".bak")
        tmp = target + ".new"
        shutil.copyfile(new_path, tmp)
        os.replace(tmp, target)
    except OSError as ex:
        return f"Could not replace the program file: {ex}"
    return None


MAC_UPDATE_SH = """#!/bin/bash
# PyIDE update helper: waits for PyIDE to quit, swaps the app from the disk image, starts it again.
PID="$1"; DMG="$2"; APP="$3"
while kill -0 "$PID" 2>/dev/null; do sleep 0.3; done
MNT="$(mktemp -d)"
if hdiutil attach -nobrowse -readonly -noverify -mountpoint "$MNT" "$DMG" >/dev/null 2>&1; then
  if [ -d "$MNT/PyIDE.app" ]; then
    rm -rf "$APP.new" && cp -R "$MNT/PyIDE.app" "$APP.new" && xattr -cr "$APP.new" 2>/dev/null
    if [ -d "$APP.new" ]; then rm -rf "$APP" && mv "$APP.new" "$APP"; fi
  fi
  hdiutil detach "$MNT" -quiet >/dev/null 2>&1
  rm -f "$DMG"
else
  open "$DMG"; exit 1
fi
open "$APP"
"""


def parse_version(v):
    n = [int(x) for x in re.findall(r"\d+", v or "")[:3]]
    return tuple(n + [0] * (3 - len(n)))


WHATS_NEW = {
    "1.6.4": (
        "\u2022  Conditional breakpoints: right-click the line numbers, choose Edit breakpoint, and type a condition such as i == 3. It only stops when that is true\n"
        "\u2022  Logpoints: print a message like \"total is {total}\" every time a line runs, without stopping the program\n"
        "\u2022  Break on exceptions (Run menu): stop when an error is not handled (default), on every raised error, or never. You can look at the variables right where it failed\n"
        "\u2022  Variable history: values that changed since the last pause are marked, and click any variable to see every value it had\n"
        "\u2022  Better inspection: click a variable to open lists, dictionaries and objects as an expandable tree\n"
        "\u2022  Run to cursor (Ctrl+F10), a breakpoint list in the debug panel, and a clearer exception banner"),
    "1.6.3": (
        "\u2022  Multi-cursor editing: Ctrl+D picks the next match of a word, Ctrl+Alt+Down/Up adds a cursor on the next/previous line, Alt+Click adds one anywhere. Esc goes back to one cursor\n"
        "\u2022  Code folding: click the small arrow in the line-number column to fold functions, classes, loops and ifs (View \u25B8 Fold all)\n"
        "\u2022  Breadcrumbs above the editor show where you are (file \u203A class \u203A function). Click one to jump there\n"
        "\u2022  Smarter autocomplete: self. attributes, methods of lists/strings/dicts, imports, and your own local names first\n"
        "\u2022  Missing imports are added for you: pick Path, sleep or defaultdict from the list and the import line appears at the top\n"
        "\u2022  Markdown preview (View menu), file encoding selector in the status bar, smart Home key, Ctrl+[ and Ctrl+] to jump to the start or end of a block"),
    "1.6.2": (
        "\u2022  Code Quality Center (Project menu, Ctrl+Alt+Q): one panel with a score, likely bugs, unused code, complexity, long lines, missing docs, style and copy-pasted code\n"
        "\u2022  Check this file or the whole folder, click a finding to jump to it, optional Ruff and Pylint buttons\n"
        "\u2022  Focus mode (Ctrl+Alt+F) and Zen mode (Ctrl+Alt+Z) hide everything except your code\n"
        "\u2022  Run \u25B8 Save output to file"),
    "1.6.1": (
        "\u2022  New Learn menu (Learn Python): practice exercises with test cases and solution explanations\n"
        "\u2022  Predict the output challenges, and interactive error lessons you can run and fix\n"
        "\u2022  Variable visualizer: see every variable with its type and value\n"
        "\u2022  8 new beginner examples in the Examples menu"),
    "1.6.0": (
        "\u2022  PyPretty, our own Prettier-style formatter (Alt+Shift+F): clean spacing, double quotes, two blank lines between functions, and long calls split one item per line\n"
        "\u2022  Format on save: turn it on in Edit \u25B8 Format on save\n"
        "\u2022  A file panel on the left like VS Code: Open Folder, your folder's files, and the files you have open\n"
        "\u2022  The command palette now opens at the top of the window\n"
        "\u2022  The window title bar follows your theme (dark themes get a dark title bar on Windows)"),
    "1.5.6": (
        "\u2022  Jump to the matching bracket: Ctrl+Shift+M (Edit menu). Works with ( ) [ ] and { }\n"
        "\u2022  Save all: File \u25B8 Save all (Ctrl+Alt+S) saves every changed file in one go\n"
        "\u2022  Close all tabs: File \u25B8 Close all tabs"),
    "1.5.5": (
        "\u2022  New Edit \u25B8 Lines tools: sort lines A\u2192Z or Z\u2192A, remove duplicate lines, join lines, trim trailing spaces\n"
        "\u2022  They work on the selected lines, or on the whole file when nothing is selected\n"
        "\u2022  All of them are also in the command palette (Ctrl+Shift+P)"),
    "1.5.4": (
        "\u2022  Reopen a closed tab: File \u25B8 Reopen closed tab (Ctrl+Shift+T). It also remembers where your cursor was\n"
        "\u2022  Close other tabs: use File \u25B8 Close other tabs to keep only the current file\n"
        "\u2022  Copy file path: File \u25B8 Copy file path puts the full path of the current file on the clipboard"),
    "1.5.3": (
        "\u2022  9 new themes: Gruvbox Dark, Tokyo Night, One Dark, Catppuccin Mocha, Solarized Dark, Ayu Mirage, GitHub Light, Paper, Catppuccin Latte\n"
        "\u2022  Make your own theme with colour pickers: View \u25B8 Theme \u25B8 Theme editor. No code or files needed\n"
        "\u2022  See the change live in the whole app, then Save. Edit or delete your themes any time"),
    "1.5.2": (
        "\u2022  PyIDE now looks for new versions by itself while it stays open, so the Update button appears without a manual check\n"
        "\u2022  Windows: the update installs quietly and does not ask the same questions again; PyIDE restarts when it is done\n"
        "\u2022  macOS and Linux: the Update button installs the new version by itself and restarts"),
    "1.5.1": (
        "\u2022  Outline and TODO list panel (Ctrl+Shift+L), tests runner (F7), Git panel (Ctrl+Shift+G)\n"
        "\u2022  Split view (Ctrl+\\) and a minimap. Green and orange bars in the gutter show lines changed since the last commit\n"
        "\u2022  Run history (Run menu)\n"
        "\u2022  Installers for macOS and Linux (disk image, .deb and an install script)\n"
        "\u2022  Works better on Mac and Linux: Cmd shortcuts, Python detection, pip help for system Python"),
    "1.5.0": (
        "\u2022  Projects: open a folder (Ctrl+Shift+O) and browse it in a sidebar (Ctrl+B). Quick open: Ctrl+P\n"
        "\u2022  Search in all files (Ctrl+Shift+F) and rename a name everywhere (F2)\n"
        "\u2022  A real debugger: click the gutter or press F9 for a breakpoint, F6 to debug. Over / Into / Out / Watch\n"
        "\u2022  An interactive Python console (Ctrl+`) to try code line by line\n"
        "\u2022  Virtual environments and a package manager (Project menu)\n"
        "\u2022  Unused imports and variables are dimmed. Remove them, or format the file (Alt+Shift+F)\n"
        "\u2022  Explain this code in plain words (F1) and snippets: type 'forr' then Tab\n"
        "\u2022  Settings window (Ctrl+,)"),
    "1.4.0": (
        "\u2022  A Support button: report a problem or suggest a feature with the details filled in\n"
        "\u2022  Unsaved work is recovered if PyIDE or your computer crashes\n"
        "\u2022  Line editing: move (Alt+Up/Down), duplicate (Ctrl+Shift+D), delete (Ctrl+Shift+K), go to line (Ctrl+G)\n"
        "\u2022  Word wrap (View menu) and a Copy button for the output\n"
        "\u2022  Your zoom level is remembered\n"
        "\u2022  Unexpected errors are saved to a log and can be reported in one click"),
    "1.3.0": (
        "\u2022  8 built-in themes: Dark, Light, Midnight, Dracula, Nord, Monokai, Solarized Light, High Contrast\n"
        "\u2022  Pick one in View \u25B8 Theme, or click the theme name in the bottom bar. It changes instantly\n"
        "\u2022  Make your own theme: View \u25B8 Theme \u25B8 Create your own theme (it updates live as you save)\n"
        "\u2022  A cleaner look: thin separators, an accent stripe on problems, roomier editor lines"),
    "1.2.0": (
        "\u2022  Install missing packages with one click (a Fix button appears for ModuleNotFoundError)\n"
        "\u2022  Your open files and cursor positions come back when you restart. File \u25B8 Open Recent\n"
        "\u2022  Parameter hints appear while you type a function call\n"
        "\u2022  Light and dark themes (View menu)\n"
        "\u2022  Go to symbol (Ctrl+R) and go to definition (F12 or Ctrl+click)\n"
        "\u2022  \"Fix all\" repairs every fixable problem at once\n"
        "\u2022  Run with command-line arguments (Run menu)"),
}

GUIDE = [
    ("Welcome to PyIDE",
     "A light, fast Python editor that tells you what went wrong, in plain words, and often fixes it "
     "with one click.\n\nThis quick tour takes about a minute. You can open it again any time from "
     "Help \u25B8 Welcome guide.",
     None),
    ("1.  Write and run",
     "Type your code in the editor and press F5 (or the green Run button). The result appears on the right.\n\n"
     "If your program asks a question with input(), type the answer in the Input box under the output "
     "and press Enter. Shift+F5 stops a running program.",
     'name = input("Your name? ")\nprint("Hello,", name)'),
    ("2.  Mistakes explained, and fixed",
     "PyIDE underlines problems while you type, before you run anything. The bar under the editor says why "
     "it is wrong and how to fix it. Often a green Fix button repairs it in one click (Ctrl+Z undoes it).",
     'print "Hello"        \u2192  Fix  \u2192   print("Hello")'),
    ("3.  Watch your code run",
     "Press F8 to run your program one line at a time. A table shows every variable and highlights the "
     "ones that just changed, and the output builds up as you go.\n\n"
     "Use Back, Next or Play, or drag the slider. Press Esc to leave.",
     None),
    ("4.  Work faster",
     "Several files:   Ctrl+O open (pick many)   Ctrl+N new   Ctrl+W close   Ctrl+Tab switch\n"
     "Find / replace:   Ctrl+F   Ctrl+H\n"
     "Everything:   Ctrl+Shift+P opens the command palette\n"
     "Comment lines:   Ctrl+/        Zoom:   Ctrl + and Ctrl -\n"
     "Tabs:    Ctrl+Shift+T reopen the last closed tab   Ctrl+Alt+S save all\n"
     "Brackets:   Ctrl+Shift+M jumps to the matching bracket\n"
     "Jump:   Ctrl+R symbols in this file   F12 or Ctrl+click go to definition   Ctrl+G go to line\n"
     "Lines:   Alt+Up / Alt+Down move   Ctrl+Shift+D duplicate   Ctrl+Shift+K delete\n"
     "Stuck?   The Support button reports a problem for you.\n"
     "Suggestions pop up as you type: Up/Down to choose, Enter or Tab to accept.",
     None),
    ("5.  Projects, debugging, console",
     "Open a folder with Ctrl+Shift+O. Its files appear in a sidebar (Ctrl+B hides it). Ctrl+P jumps to any file, "
     "Ctrl+Shift+F searches all of them, F2 renames a name everywhere.\n\n"
     "Debugging: click beside a line number (or press F9) to put a red dot there, then press F6. The program "
     "stops on that line. F10 steps over, F11 steps into, Shift+F11 steps out, F6 continues. Type a Watch to follow any value.\n\n"
     "The Console tab (Ctrl+`) runs Python one line at a time. Snippets: type forr, deff, tryex... then press Tab.\n\n"
     "More tabs beside Output: Outline (functions and TODOs), Tests (F7) and Git (commit your work).",
     None),
    ("6.  Make it yours",
     "PyIDE has 17 themes. Pick one in View \u25B8 Theme, or click the theme name in the bottom bar. "
     "The whole app changes at once.\n\n"
     "To make your own, choose View \u25B8 Theme \u25B8 Theme editor: click a colour box, pick a colour, and watch the app change. Press Save when you like it. "
     "(Advanced: View \u25B8 Theme \u25B8 Create a theme as a file lets you write the colours in a text file.) "
     "Change a colour, press Ctrl+S, and the app updates right away. Your themes live in the folder "
     "View \u25B8 Theme \u25B8 Open themes folder shows. The full guide is THEMES.md on the project page.",
     '{ "name": "Ocean", "base": "dark",\n  "colors": { "bg": "#0b1d2a", "accent": "#4cc9f0" } }'),
]


# ------------------------------------------------------------------ the app
class Doc:
    """One open file (one tab): its own editor widget, undo history and problems."""
    def __init__(self):
        self.key = f"d{next(_DOC_N)}"
        self.text = None
        self.path = None
        self.dirty = False
        self.diags = []
        self.run_diag = None
        self.run_src = ""
        self._diag_src = ""
        self.args = ""
        self.mc = []
        self.fmap = {}
        self.syms = []
        self.enc = "utf-8"
        self.bpx = {}


def _doc_attr(name):
    return property(lambda self: getattr(self.doc, name), lambda self, v: setattr(self.doc, name, v))


class IDE:
    # The code was written for one file, so these always refer to the file in the active tab.
    text = _doc_attr("text")
    path = _doc_attr("path")
    dirty = _doc_attr("dirty")
    diags = _doc_attr("diags")
    run_diag = _doc_attr("run_diag")
    run_src = _doc_attr("run_src")
    _diag_src = _doc_attr("_diag_src")
    mc = _doc_attr("mc")

    def __init__(self, root, path=None):
        self.root = root
        self.settings = load_settings()
        self.theme_name = apply_theme(self.settings.get("theme", "Dark"))
        self._tw = 0
        self._tw_sig = None
        self._theme_win = None
        self._support_win = None
        self._ar = 0
        self._rec_sig = None
        self._rec_pending = False
        self.recent = [x for x in self.settings.get("recent", []) if isinstance(x, str)][:10]
        self._sig_on = False
        self.doc = Doc()
        self.docs = [self.doc]
        self.run_doc = None
        self.trace_doc = None
        self._keys_ready = False
        self._tab_sig = None
        self.path = None
        self.dirty = False
        self.diags = []           # live problems found without running the code
        self.shown = None         # index of the problem shown in the strip
        self.same_py = True       # does the interpreter that runs user code match the IDE's?
        self.run_diag = None      # error found in the last run's traceback
        self.proc = None
        self.rid = 0
        self.q = queue.Queue()
        self.err_buf = ""
        self.out_len = 0
        self.script_name = "main.py"
        self.tmpdir = None
        self.py = None            # found in a background thread (see detect_version)
        self.py_version = ""
        self._hl_job = self._chk_job = None
        self._problem_shown = False
        self._ver = None
        self._ver_shown = False
        self._upd = None          # result of the update check (set by a thread, read by poll)
        self.update_info = None
        self._dl = None           # progress of an update download
        self._relaunch = None     # command to start after quitting (self-update)
        self._guide = None
        self.stepping = False     # step-by-step replay is showing
        self._tracing = False     # a step recording is in progress
        self.trace = None
        self.step_i = 0
        self.step_line = None
        self.step_src = ""
        self._play_job = None
        self._scale_busy = False
        self.run_src = ""        # source text of the last run (its error is valid for this text only)
        self._diag_src = ""      # source text the live problems were computed from
        self._cur_diag = None
        self._fx_cache = {}
        self._find_open = False
        self._ac_on = False
        self._ac_pre = ""
        self.project = None
        self.expanded = set()
        self.tree_rows = []
        self.tree_lb = None
        self.tree_menu = None
        self.sidebar_on = False
        self.side = None
        self.side_title = None
        self.pw = None
        self.left_pane = None
        self.dbg_on = False
        self.dbg_paused = False
        self.dbg_conn = None
        self.dbg_data = None
        self.dbg_sel = 0
        self.dbg_line = None
        self.dbg_lbl = None
        self.dbg_btn_list = []
        self.dbg_txt = None
        self.dbg_entry = None
        self.dbg_frame = None
        self.dbg_btn = None
        self.watches = []
        self.exc_mode = self.settings.get("exc_mode", "uncaught")
        if self.exc_mode not in ("off", "uncaught", "all"):
            self.exc_mode = "uncaught"
        self.dbg_hist = {}
        self.dbg_n = 0
        self.dbg_pending = None
        self.insp = None
        self.pane = "out"
        self.tab_out = self.tab_con = None
        self.con = self.con_frame = self.con_entry = self.con_proc = None
        self.crid = 0
        self.con_hist = []
        self.con_hi = 0
        self._pkg_win = None
        self._pkg_cbs = {}
        self._pkg_n = 0
        self._search_win = None
        self._search_entry = None
        self._settings_win = None
        self._snip = None
        self.st_lint = None
        self.snips, self.snip_desc = load_snippets()
        self.tools = {}
        self.tabs = {}
        self.history = []
        self.git_base = {}
        self.git_marks = None
        self.git_repo = None
        self.git_rows = []
        self._git_repos = {}
        self.tst_busy = False
        self.tst_proc = None
        self.tst_cwd = None
        self.split_doc = None
        self.split_old_ysc = ""
        self.mm = None
        self.mm_on = True
        self._mm_job = None
        self._mm_n = 1
        self._mm_scale = 1.0

        mono = "TkFixedFont"
        fams = set(tkfont.families())
        for f in ("Cascadia Code", "Consolas", "JetBrains Mono", "DejaVu Sans Mono", "Menlo", "SF Mono", "Ubuntu Mono", "Liberation Mono", "Noto Sans Mono", "Monaco", "Courier New"):
            if f in fams:
                mono = f
                break
        if self.settings.get("font_family") in fams:
            mono = self.settings["font_family"]
        self.font = tkfont.Font(family=mono, size=self.saved_size())
        self.ui_font = tkfont.Font(family="Segoe UI" if "Segoe UI" in fams else "TkDefaultFont", size=10)

        root.title(APP)
        try:
            self.logo128 = tk.PhotoImage(data=LOGO_128)
            root.iconphoto(True, self.logo128)
            self.logo28 = tk.PhotoImage(data=LOGO_28)
        except tk.TclError:
            self.logo28 = None
        root.geometry("1240x780")
        root.minsize(760, 480)
        root.configure(bg=C["bg"])
        self.build_menu()
        self.build_ui()
        self._tw_sig = self.theme_sig()
        self.bind_keys()
        root.protocol("WM_DELETE_WINDOW", self.quit)
        files = [path] if isinstance(path, str) else list(path or [])
        files = [f for f in files if os.path.isfile(f)]
        if files:
            for f in files:
                self.open_path(f)
        elif not self.restore_session():
            self.set_text(STARTER)
        self._det = threading.Thread(target=self.detect_version, daemon=True)
        self._det.start()
        self.poll()
        first = not self.settings.get("guide_seen")
        newer = self.settings.get("version") != APP_VERSION
        self.settings["guide_seen"] = True
        self.settings["version"] = APP_VERSION
        save_settings(self.settings)
        if first:                                         # first launch after installing
            root.after(600, self.show_guide)
        elif newer and APP_VERSION in WHATS_NEW:          # first launch after an update
            root.after(600, self.show_whats_new)
        root.after(900, self.offer_recovery)
        root.after(120, self.apply_titlebar)
        root.after(2500, self.check_update)
        self._upd_last = time.time()
        root.after(20 * 60 * 1000, self.update_loop)
        root.bind("<FocusIn>", self.update_on_focus, add="+")
        pj = self.settings.get("project")
        if isinstance(pj, str) and os.path.isdir(pj):
            self.open_folder(pj)
        elif self.settings.get("sidebar", True):
            self.set_sidebar(True)

    # ---- UI construction
    def build_menu(self):
        m = tk.Menu(self.root)
        f = tk.Menu(m, tearoff=0)
        f.add_command(label="New", accelerator="Ctrl+N", command=self.new_file)
        f.add_command(label="Open…", accelerator="Ctrl+O", command=self.open_dialog)
        f.add_command(label="Save", accelerator="Ctrl+S", command=self.save)
        f.add_command(label="Save As…", accelerator="Ctrl+Shift+S", command=self.save_as)
        self.recent_menu = tk.Menu(f, tearoff=0)
        f.add_cascade(label="Open Recent", menu=self.recent_menu)
        f.add_command(label="Reopen closed tab", accelerator="Ctrl+Shift+T", command=self.reopen_closed)
        f.add_command(label="Close other tabs", command=self.close_others)
        f.add_command(label="Close all tabs", command=self.close_all)
        f.add_command(label="Save all", accelerator="Ctrl+Alt+S", command=self.save_all)
        f.add_command(label="Copy file path", command=self.copy_path)
        f.add_separator()
        f.add_command(label="Open folder\u2026", accelerator="Ctrl+Shift+O", command=self.open_folder)
        f.add_command(label="Settings\u2026", accelerator="Ctrl+,", command=self.open_settings)
        f.add_separator()
        f.add_command(label="Exit", command=self.quit)
        m.add_cascade(label="File", menu=f)
        ed = tk.Menu(m, tearoff=0)
        ed.add_command(label="Find", accelerator="Ctrl+F", command=self.open_find)
        ed.add_command(label="Replace", accelerator="Ctrl+H", command=lambda: self.open_find(True))
        ed.add_command(label="Toggle comment", accelerator="Ctrl+/", command=self.toggle_comment)
        ed.add_command(label="Fix all problems", command=self.fix_all)
        ed.add_separator()
        ed.add_command(label="Move line up", accelerator="Alt+Up", command=self.move_up)
        ed.add_command(label="Move line down", accelerator="Alt+Down", command=self.move_down)
        ed.add_command(label="Duplicate line", accelerator="Ctrl+Shift+D", command=self.dup_lines)
        ed.add_command(label="Delete line", accelerator="Ctrl+Shift+K", command=self.del_lines)
        ed.add_command(label="Go to matching bracket", accelerator="Ctrl+Shift+M", command=self.goto_bracket)
        ed.add_command(label="Jump to start of block", accelerator="Ctrl+[", command=self.goto_block_start)
        ed.add_command(label="Jump to end of block", accelerator="Ctrl+]", command=self.goto_block_end)
        ed.add_command(label="Select block", command=self.select_block)
        ed.add_separator()
        ed.add_command(label="Select next match (multi-cursor)", accelerator="Ctrl+D", command=self.mc_next_occurrence)
        ed.add_command(label="Add cursor below", accelerator="Ctrl+Alt+Down", command=lambda: self.mc_add_line(1))
        ed.add_command(label="Add cursor above", accelerator="Ctrl+Alt+Up", command=lambda: self.mc_add_line(-1))
        lt = tk.Menu(ed, tearoff=0)
        lt.add_command(label="Sort lines A to Z", command=self.sort_lines)
        lt.add_command(label="Sort lines Z to A", command=lambda: self.sort_lines(True))
        lt.add_command(label="Remove duplicate lines", command=self.unique_lines)
        lt.add_command(label="Join lines", command=self.join_lines)
        lt.add_command(label="Trim trailing spaces", command=self.trim_lines)
        ed.add_cascade(label="Lines tools", menu=lt)
        ed.add_separator()
        ed.add_command(label="Rename symbol\u2026", accelerator="F2", command=self.rename_symbol)
        ed.add_command(label="Format code (PyPretty)", accelerator="Alt+Shift+F", command=self.format_code)
        self.fos_var = tk.BooleanVar(value=bool(self.settings.get("format_on_save")))
        ed.add_checkbutton(label="Format on save", variable=self.fos_var, command=self.toggle_format_on_save)
        ed.add_command(label="Remove unused imports", command=self.remove_imports)
        ed.add_command(label="Explain this code", accelerator="F1", command=self.explain_code)
        ed.add_command(label="Insert snippet\u2026", command=self.insert_snippet_menu)
        ed.add_separator()
        ed.add_command(label="Go to line\u2026", accelerator="Ctrl+G", command=self.ask_goto_line)
        ed.add_command(label="Go to symbol\u2026", accelerator="Ctrl+R", command=self.open_symbols)
        ed.add_command(label="Go to definition", accelerator="F12", command=self.goto_definition)
        ed.add_separator()
        ed.add_command(label="Command palette", accelerator="Ctrl+Shift+P", command=self.open_palette)
        m.add_cascade(label="Edit", menu=ed)
        vw = tk.Menu(m, tearoff=0)
        self.theme_var = tk.StringVar(value=self.theme_name)
        self.theme_menu = tk.Menu(vw, tearoff=0, postcommand=self.fill_theme_menu)
        vw.add_cascade(label="Theme", menu=self.theme_menu)
        vw.add_separator()
        self.wrap_var = tk.BooleanVar(value=bool(self.settings.get("wrap")))
        vw.add_checkbutton(label="Word wrap", variable=self.wrap_var, command=self.toggle_wrap)
        vw.add_command(label="Toggle sidebar", accelerator="Ctrl+B", command=self.toggle_sidebar)
        vw.add_command(label="Show console", accelerator="Ctrl+`", command=lambda: self.show_pane("con"))
        vw.add_command(label="Show output", command=lambda: self.show_pane("out"))
        vw.add_command(label="Show outline and TODOs", accelerator="Ctrl+Shift+L", command=lambda: self.show_pane("outline"))
        vw.add_command(label="Show tests", command=lambda: self.show_pane("tests"))
        vw.add_command(label="Show Git", accelerator="Ctrl+Shift+G", command=lambda: self.show_pane("git"))
        vw.add_separator()
        vw.add_command(label="Split view / close split", accelerator="Ctrl+\\", command=self.split_choose)
        vw.add_command(label="Show or hide minimap", command=self.mm_toggle)
        vw.add_separator()
        vw.add_command(label="Fold block at cursor", accelerator="Ctrl+Alt+[", command=lambda: self.fold_here(True))
        vw.add_command(label="Unfold block at cursor", accelerator="Ctrl+Alt+]", command=lambda: self.fold_here(False))
        vw.add_command(label="Fold all", command=lambda: self.fold_all(True))
        vw.add_command(label="Unfold all", command=lambda: self.fold_all(False))
        vw.add_command(label="Markdown preview", command=self.open_md_preview)
        vw.add_separator()
        vw.add_command(label="Focus mode", accelerator="Ctrl+Alt+F", command=lambda: self.set_focus_mode("focus"))
        vw.add_command(label="Zen mode (full screen)", accelerator="Ctrl+Alt+Z", command=lambda: self.set_focus_mode("zen"))
        vw.add_separator()
        vw.add_command(label="Zoom in", accelerator="Ctrl++", command=lambda: self.zoom(1))
        vw.add_command(label="Zoom out", accelerator="Ctrl+-", command=lambda: self.zoom(-1))
        m.add_cascade(label="View", menu=vw)
        r = tk.Menu(m, tearoff=0)
        r.add_command(label="Run", accelerator="F5", command=self.run)
        r.add_command(label="Stop", accelerator="Shift+F5", command=self.stop)
        r.add_command(label="Run tests", accelerator="F7", command=self.run_tests)
        r.add_command(label="Run tests in this file", command=lambda: self.run_tests(True))
        r.add_command(label="Run history\u2026", command=self.open_history)
        r.add_command(label="Save output to file\u2026", command=self.save_output)
        r.add_separator()
        r.add_command(label="Debug", accelerator="F6", command=self.start_debug)
        r.add_command(label="Toggle breakpoint", accelerator="F9", command=self.toggle_breakpoint)
        r.add_command(label="Step over", accelerator="F10", command=lambda: self.dbg_step("over"))
        r.add_command(label="Step into", accelerator="F11", command=lambda: self.dbg_step("into"))
        r.add_command(label="Step out", accelerator="Shift+F11", command=lambda: self.dbg_step("out"))
        r.add_command(label="Run to cursor", accelerator="Ctrl+F10", command=self.run_to_cursor)
        r.add_command(label="Edit breakpoint (condition or log message)\u2026", accelerator="Ctrl+F9", command=self.edit_breakpoint)
        r.add_command(label="Clear all breakpoints", command=self.clear_breakpoints)
        xm = tk.Menu(r, tearoff=0)
        self.exc_var = tk.StringVar(value=self.exc_mode)
        for lab, val in (("Stop on unhandled errors", "uncaught"), ("Stop on every error raised", "all"), ("Never stop on errors", "off")):
            xm.add_radiobutton(label=lab, value=val, variable=self.exc_var, command=lambda: self.set_exc_mode(self.exc_var.get()))
        r.add_cascade(label="When the debugger sees an error", menu=xm)
        r.add_separator()
        r.add_command(label="Step through (next step)", accelerator="F8", command=self.start_step)
        r.add_command(label="Previous step", accelerator="Shift+F8", command=lambda: self.step_by(-1))
        r.add_command(label="Exit stepping", accelerator="Esc", command=self.exit_step)
        r.add_separator()
        r.add_command(label="Command-line arguments\u2026", command=self.set_args)
        m.add_cascade(label="Run", menu=r)
        pj = tk.Menu(m, tearoff=0)
        pj.add_command(label="Open folder\u2026", accelerator="Ctrl+Shift+O", command=self.open_folder)
        pj.add_command(label="Close folder", command=self.close_project)
        pj.add_separator()
        pj.add_command(label="Quick open file\u2026", accelerator="Ctrl+P", command=self.quick_open)
        pj.add_command(label="Search in files\u2026", accelerator="Ctrl+Shift+F", command=self.open_search)
        pj.add_separator()
        pj.add_command(label="Run main file", command=self.run_main)
        pj.add_command(label="Set this file as the main file", command=self.set_main)
        pj.add_separator()
        pj.add_command(label="Create virtual environment", command=self.create_venv)
        pj.add_command(label="Packages\u2026", command=self.open_packages)
        pj.add_command(label="Code Quality Center\u2026", accelerator="Ctrl+Alt+Q", command=self.open_quality)
        m.add_cascade(label="Project", menu=pj)
        e = tk.Menu(m, tearoff=0)
        for name, code in EXAMPLES:
            e.add_command(label=name, command=lambda c=code: self.load_example(c))
        m.add_cascade(label="Examples", menu=e)
        ln = tk.Menu(m, tearoff=0)
        ln.add_command(label="Practice exercises\u2026", command=lambda: self.open_learn("practice"))
        ln.add_command(label="Predict the output\u2026", command=lambda: self.open_learn("predict"))
        ln.add_command(label="Error lessons\u2026", command=lambda: self.open_learn("errors"))
        ln.add_command(label="Variable visualizer\u2026", command=lambda: self.open_learn("vars"))
        m.add_cascade(label="Learn", menu=ln)
        h = tk.Menu(m, tearoff=0)
        h.add_command(label="Welcome guide", command=self.show_guide)
        h.add_command(label="What's new", command=self.show_whats_new)
        h.add_command(label="Support\u2026", command=self.open_support)
        h.add_command(label="How to make your own theme", command=self.show_theme_guide)
        h.add_command(label="Check for updates\u2026", command=lambda: self.check_update(True))
        h.add_separator()
        h.add_command(label="About PyIDE", command=self.show_about)
        m.add_cascade(label="Help", menu=h)
        self.root.config(menu=m)
        self.refresh_recent()

    def btn(self, parent, text, cmd, bg=None, fg=None, bold=False, hover=None):
        base = bg or C["panel"]
        hover = hover or (C["run_hi"] if bg == C["run"] else C["btn"])
        b = tk.Button(parent, text=text, command=cmd, bd=0, relief="flat", padx=14, pady=5,
                      bg=base, fg=fg or C["text"], activebackground=hover,
                      activeforeground="#fff" if bg else C["text"], disabledforeground=C["disabled"], cursor="hand2",
                      font=(self.ui_font.actual("family"), 10, "bold" if bold else "normal"))
        def tint(c):
            k = getattr(c, "key", "")
            return C[k] if k in C else c
        b.bind("<Enter>", lambda e: b.cget("state") == "normal" and b.config(bg=tint(hover)))
        b.bind("<Leave>", lambda e: b.cget("state") == "normal" and b.config(bg=tint(base)))
        return b

    def build_ui(self):
        r = self.root
        self.style_ttk()

        top = tk.Frame(r, bg=C["chrome"], padx=10, pady=7)
        top.pack(fill="x")
        tk.Frame(r, height=1, bg=C["line"]).pack(fill="x")
        if self.logo28:
            tk.Label(top, image=self.logo28, bg=C["chrome"]).pack(side="left", padx=(2, 8))
        tk.Label(top, text="PyIDE", bg=C["chrome"], fg=C["text"], font=(self.ui_font.actual("family"), 11, "bold")).pack(side="left", padx=(0, 14))
        self.btn(top, "New", self.new_file).pack(side="left", padx=(0, 6))
        self.btn(top, "Open", self.open_dialog).pack(side="left", padx=(0, 6))
        self.btn(top, "Folder", self.open_folder).pack(side="left", padx=(0, 6))
        self.btn(top, "Learn", lambda: self.open_learn("practice")).pack(side="left", padx=(0, 6))
        self.btn(top, "Save", self.save).pack(side="left", padx=(0, 6))
        self.run_btn = self.btn(top, "\u25B6  Run  (F5)", self.run, bg=C["run"], fg="#fff", bold=True)
        self.run_btn.pack(side="right")
        self.stop_btn = self.btn(top, "Stop", self.stop)
        self.stop_btn.pack(side="right", padx=(0, 8))
        self.stop_btn.config(state="disabled")
        self.upd_btn = self.btn(top, "", self.do_update, bg="#b7791f", fg="#fff", bold=True, hover="#d69e2e")
        self.step_btn = self.btn(top, "Step through  (F8)", self.start_step)
        self.step_btn.pack(side="right", padx=(0, 8))
        self.dbg_btn = self.btn(top, "Debug  (F6)", self.start_debug)
        self.dbg_btn.pack(side="right", padx=(0, 8))
        self.support_btn = self.btn(top, "Support", self.open_support)
        self.support_btn.pack(side="right", padx=(0, 8))
        self.title_lbl = tk.Label(top, text="", bg=C["chrome"], fg=C["dim"], font=self.ui_font)
        self.title_lbl.pack(side="left", padx=14)

        status = tk.Frame(r, bg=C["status"], pady=2)
        status.pack(side="bottom", fill="x")
        tk.Frame(r, height=1, bg=C["line"]).pack(side="bottom", fill="x")
        self.st_problem = tk.Label(status, text="No syntax errors", bg=C["status"], fg=C["dim"], font=self.ui_font, anchor="w", padx=10)
        self.st_problem.pack(side="left")
        self.st_ver = tk.Label(status, text="Python", bg=C["status"], fg=C["dim"], font=self.ui_font, padx=10)
        self.st_ver.pack(side="right")
        self.st_lint = tk.Label(status, text="", bg=C["status"], fg=C["dim"], font=self.ui_font, padx=10, cursor="hand2")
        self.st_lint.pack(side="left")
        self.st_lint.bind("<Button-1>", lambda e: self.show_lint())
        self.st_pos = tk.Label(status, text="Ln 1, Col 1", bg=C["status"], fg=C["dim"], font=self.ui_font, padx=10)
        self.st_pos.pack(side="right")
        self.st_enc = tk.Label(status, text="UTF-8", bg=C["status"], fg=C["dim"], font=self.ui_font, padx=10, cursor="hand2")
        self.st_enc.pack(side="right")
        self.st_enc.bind("<Button-1>", self.enc_menu)
        self.st_enc.bind("<Enter>", lambda e: self.st_enc.config(fg=C["text"]))
        self.st_enc.bind("<Leave>", lambda e: self.st_enc.config(fg=C["dim"]))
        self.st_theme = tk.Label(status, text="\u25D0 " + self.theme_name, bg=C["status"], fg=C["dim"],
                                 font=self.ui_font, padx=10, cursor="hand2")
        self.st_theme.pack(side="right")
        self.st_theme.bind("<Button-1>", lambda e: self.choose_theme())
        self.st_theme.bind("<Enter>", lambda e: self.st_theme.config(fg=C["text"]))
        self.st_theme.bind("<Leave>", lambda e: self.st_theme.config(fg=C["dim"]))

        pw = tk.PanedWindow(r, orient="horizontal", bg=C["line"], sashwidth=5, sashrelief="flat", bd=0, opaqueresize=True)
        pw.pack(fill="both", expand=True)
        self.pw = pw

        # editor side
        left = tk.Frame(pw, bg=C["bg"])
        self.left_pane = left
        pw.add(left, stretch="always", minsize=300, width=720)
        self.build_sidebar()
        PB = C["pb_bg"]
        ui_bold = tkfont.Font(family=self.ui_font.actual("family"), size=10, weight="bold")
        self.problem = tk.Frame(left, bg=PB)
        tk.Frame(self.problem, width=4, bg=C["err"]).pack(side="left", fill="y")
        self.pb_title = tk.Label(self.problem, text="", bg=PB, fg=C["pb_title"], anchor="w", justify="left",
                                 font=ui_bold, cursor="hand2", wraplength=640)
        self.pb_title.pack(fill="x", padx=12, pady=(8, 2))
        self.pb_title.bind("<Button-1>", lambda e: self.goto_diag())
        self.pb_text = tk.Label(self.problem, text="", bg=PB, fg=C["pb_text"], anchor="w", justify="left",
                                font=self.ui_font, wraplength=640)
        self.pb_text.pack(fill="x", padx=12)
        pb_row = tk.Frame(self.problem, bg=PB)
        pb_row.pack(fill="x", padx=12, pady=(6, 9))
        self.pb_fix = tk.Button(pb_row, text="", command=self.apply_fix, bd=0, relief="flat", padx=12, pady=4,
                                bg=C["run"], fg="#fff", activebackground=C["run_hi"], activeforeground="#fff",
                                cursor="hand2", font=ui_bold)
        self.pb_next = tk.Button(pb_row, text="", command=self.goto_diag, bd=0, relief="flat", padx=12, pady=4,
                                 bg=C["pb_btn"], fg=C["pb_btn_fg"], activebackground=C["pb_btn_act"], activeforeground=C["pb_btn_fg"],
                                 cursor="hand2", font=self.ui_font)
        self.pb_all = tk.Button(pb_row, text="", command=self.fix_all, bd=0, relief="flat", padx=12, pady=4,
                                bg=C["btn"], fg=C["text"], activebackground=C["btn_act"], activeforeground=C["text"],
                                cursor="hand2", font=ui_bold)
        left.bind("<Configure>", lambda e: [w.config(wraplength=max(220, e.width - 30))
                                             for w in (self.pb_title, self.pb_text)])
        self.problem_pack = dict(side="bottom", fill="x")
        self.tabbar = tk.Frame(left, bg=C["chrome"])
        self.tabbar.pack(side="top", fill="x")
        body = tk.Frame(left, bg=C["bg"])
        body.pack(side="top", fill="both", expand=True)
        self.body = body
        self.crumb = tk.Frame(left, bg=C["bg"])
        self.crumb.pack(side="top", fill="x", before=body)
        self.lnums = tk.Canvas(body, width=58, bg=C["bg"], highlightthickness=0, bd=0)
        self.lnums.pack(side="left", fill="y")
        self.lnums.bind("<Button-1>", self.on_gutter_click)
        self.lnums.bind("<Button-3>", self.gutter_menu)
        self.lnums.bind("<Control-Button-1>", self.gutter_menu)
        tk.Frame(body, width=1, bg=C["line"]).pack(side="left", fill="y")
        self.vs = ttk.Scrollbar(body, orient="vertical", style="Dark.Vertical.TScrollbar")
        self.hs = ttk.Scrollbar(left, orient="horizontal", style="Dark.Horizontal.TScrollbar")
        self.vs.pack(side="right", fill="y")
        self.hs.pack(side="bottom", fill="x", in_=left)
        self.build_minimap()
        self.build_split()
        self.doc.text = self.make_text()
        self.show_text(self.doc.text)

        self.build_find_bar(left)
        self.build_ac()

        # output side
        right = tk.Frame(pw, bg=C["term"])
        pw.add(right, stretch="always", minsize=260)
        self.right_pane = right
        head = tk.Frame(right, bg=C["chrome"])
        head.pack(fill="x")
        self._head = head
        tf = (self.ui_font.actual("family"), 9, "bold")
        for key, text in (("out", "OUTPUT"), ("con", "CONSOLE"), ("outline", "OUTLINE"), ("tests", "TESTS"), ("git", "GIT")):
            lab = tk.Label(head, text=text, bg=C["chrome"], fg=C["text"] if key == "out" else C["dim"], font=tf,
                           padx=8, pady=8, cursor="hand2")
            lab.pack(side="left")
            lab.bind("<Button-1>", lambda e, k=key: self.show_pane(k))
            self.tabs[key] = lab
        self.tab_out, self.tab_con = self.tabs["out"], self.tabs["con"]
        clr = tk.Label(head, text="Clear", bg=C["chrome"], fg=C["dim"], font=self.ui_font, padx=12, cursor="hand2")
        clr.pack(side="right")
        clr.bind("<Button-1>", lambda e: self.clear_out())
        cpy = tk.Label(head, text="Copy", bg=C["chrome"], fg=C["dim"], font=self.ui_font, padx=12, cursor="hand2")
        cpy.pack(side="right")
        cpy.bind("<Button-1>", lambda e: self.copy_out())

        self.inp = inp = tk.Frame(right, bg=C["chrome"], padx=10, pady=8)
        inp.pack(side="bottom", fill="x")
        tk.Label(inp, text="Input \u25B8", bg=C["chrome"], fg=C["cyan"], font=self.ui_font).pack(side="left", padx=(0, 8))
        self.entry = tk.Entry(inp, bg=C["bg"], fg=C["outfg"], insertbackground=C["caret_col"], relief="flat",
                              highlightthickness=1, highlightbackground=C["btn_act"], highlightcolor=C["accent"], font=self.font)
        self.entry.pack(side="left", fill="x", expand=True, ipady=4)
        self.entry.bind("<Return>", self.send_input)
        self.entry.bind("<Control-d>", self.close_stdin)

        self.ovs = ovs = ttk.Scrollbar(right, orient="vertical", style="Dark.Vertical.TScrollbar")
        ovs.pack(side="right", fill="y")
        self.out = tk.Text(right, wrap="char", state="disabled", font=self.font, bg=C["term"], fg=C["outfg"],
                           bd=0, highlightthickness=0, padx=12, pady=8, selectbackground=C["sel"],
                           yscrollcommand=ovs.set, cursor="arrow")
        ovs.config(command=self.out.yview)
        self.out.pack(side="left", fill="both", expand=True)
        o = self.out
        o.tag_configure("err", foreground=C["o_err"])
        o.tag_configure("caret", foreground=C["o_caret"])
        o.tag_configure("name", foreground=C["red2"], font=self.font_bold())
        o.tag_configure("in", foreground=C["cyan"])
        o.tag_configure("cmd", foreground=C["o_meta"])
        o.tag_configure("meta", foreground=C["o_meta"])
        o.tag_configure("bad", foreground=C["o_bad"])
        o.tag_configure("good", foreground=C["o_good"])
        o.tag_configure("link", underline=True, foreground=C["o_link"])
        o.tag_bind("link", "<Button-1>", self.on_link)
        o.tag_bind("link", "<Enter>", lambda e: o.config(cursor="hand2"))
        o.tag_bind("link", "<Leave>", lambda e: o.config(cursor="arrow"))
        self.build_step_panel(right)
        self.build_debug_panel(right)
        self.build_console(right)
        self.build_tool_panes(right)
        self.refresh_buttons()

    def build_step_panel(self, right):
        SB = C["step_bg"]
        f = self.ui_font
        bold = tkfont.Font(family=f.actual("family"), size=10, weight="bold")
        sf = tk.Frame(right, bg=SB)
        self.step_frame = sf

        def sbtn(parent, text, cmd):
            return tk.Button(parent, text=text, command=cmd, bd=0, relief="flat", padx=10, pady=3,
                             bg=C["step_btn"], fg=C["step_btn_fg"], activebackground=C["step_btn_act"], activeforeground=C["step_btn_fg"],
                             cursor="hand2", font=f)
        r1 = tk.Frame(sf, bg=SB)
        r1.pack(fill="x", padx=10, pady=(8, 2))
        self.step_lbl = tk.Label(r1, text="", bg=SB, fg=C["amber"], font=bold)
        self.step_lbl.pack(side="left")
        sbtn(r1, "Exit \u2715", self.exit_step).pack(side="right")
        self.play_btn = sbtn(r1, "\u25B6 Play", self.toggle_play)
        self.play_btn.pack(side="right", padx=(0, 6))
        sbtn(r1, "Next \u25B8", lambda: self.step_by(1)).pack(side="right", padx=(0, 6))
        sbtn(r1, "\u25C2 Back", lambda: self.step_by(-1)).pack(side="right", padx=(0, 6))
        self.step_scale = tk.Scale(sf, from_=1, to=2, orient="horizontal", showvalue=0, bd=0, highlightthickness=0,
                                   bg=SB, troughcolor=C["step_in"], activebackground=C["amber"], sliderrelief="flat",
                                   command=self._on_scale)
        self.step_scale.pack(fill="x", padx=10)
        self.step_info = tk.Label(sf, text="", bg=SB, fg=C["step_fg"], font=f, anchor="w", justify="left", wraplength=400)
        self.step_info.pack(fill="x", padx=10, pady=(2, 4))
        sf.bind("<Configure>", lambda e: self.step_info.config(wraplength=max(150, e.width - 24)))
        self.vars_txt = tk.Text(sf, height=10, wrap="word", state="disabled", bg=C["step_in"], fg=C["vars_fg"], bd=0,
                                highlightthickness=0, padx=10, pady=6, font=self.font, cursor="arrow")
        self.vars_txt.pack(fill="x", padx=10, pady=(0, 8))
        v = self.vars_txt
        v.tag_configure("h", foreground=C["vars_h"], font=bold)
        v.tag_configure("n", foreground=SYN["v"])
        v.tag_configure("v", foreground=SYN["s"])
        v.tag_configure("chg", background=C["chg_bg"], foreground=C["amber"])
        v.tag_configure("dim", foreground=C["vars_dim"])

    def font_bold(self):
        f = self.font.copy()
        f.configure(weight="bold")
        self._bold = f
        return f

    def saved_size(self):
        try:
            return min(32, max(8, int(self.settings.get("font_size", 12))))
        except (TypeError, ValueError):
            return 12

    def apply_font(self):
        for d in self.docs:
            if d.text is not None:
                d.text.configure(font=self.font, tabs=(self.font.measure(" " * 4),))

    def bind_keys(self):
        r = self.root
        self._both = []

        # Bound on the editors too, because Tk's built-in Text shortcuts
        # (Ctrl+O opens a line, Ctrl+Enter inserts a newline) would run first.
        def both(seq, fn):
            seqs = [seq]
            if sys.platform == "darwin" and "Control-" in seq:
                seqs.append(seq.replace("Control-", "Command-"))     # Cmd works like Ctrl on a Mac
            for sq in seqs:
                self._both.append((sq, fn))
                r.bind(sq, lambda e, fn=fn: (fn(), "break")[1])

        both("<F5>", self.run)
        both("<Control-Return>", self.run)
        both("<Shift-F5>", self.stop)
        both("<F8>", self.start_step)
        both("<F6>", self.start_debug)
        both("<F7>", self.run_tests)
        both("<Control-L>", lambda: self.show_pane("outline"))
        both("<Control-G>", lambda: self.show_pane("git"))
        both("<Control-backslash>", self.split_choose)
        both("<F9>", self.toggle_breakpoint)
        both("<Control-F9>", self.edit_breakpoint)
        both("<Control-F10>", self.run_to_cursor)
        both("<F10>", lambda: self.dbg_step("over"))
        both("<F11>", lambda: self.dbg_step("into"))
        both("<Shift-F11>", lambda: self.dbg_step("out"))
        both("<Control-p>", self.quick_open)
        both("<Control-F>", self.open_search)
        both("<Control-b>", self.toggle_sidebar)
        both("<Control-O>", self.open_folder)
        both("<Control-comma>", self.open_settings)
        both("<F2>", self.rename_symbol)
        both("<F1>", self.explain_code)
        both("<Alt-F>", self.format_code)
        both("<Control-grave>", lambda: self.show_pane("con"))
        both("<Control-g>", self.ask_goto_line)
        both("<Control-r>", self.open_symbols)
        both("<F12>", self.goto_definition)
        both("<Control-f>", self.open_find)
        both("<Control-h>", lambda: self.open_find(True))
        both("<Control-P>", self.open_palette)
        both("<Shift-F8>", lambda: self.step_by(-1))
        r.bind("<Escape>", lambda e: self.exit_step(), add="+")
        both("<Control-s>", self.save)
        both("<Control-S>", self.save_as)
        both("<Control-o>", self.open_dialog)
        both("<Control-n>", self.new_file)
        both("<Control-w>", self.close_tab)
        both("<Control-T>", self.reopen_closed)
        both("<Control-M>", self.goto_bracket)
        both("<Control-bracketleft>", self.goto_block_start)
        both("<Control-bracketright>", self.goto_block_end)
        both("<Control-d>", self.mc_next_occurrence)
        both("<Control-Alt-Down>", lambda: self.mc_add_line(1))
        both("<Control-Alt-Up>", lambda: self.mc_add_line(-1))
        both("<Control-Alt-bracketleft>", lambda: self.fold_here(True))
        both("<Control-Alt-bracketright>", lambda: self.fold_here(False))
        both("<Control-Alt-q>", self.open_quality)
        both("<Control-Alt-f>", lambda: self.set_focus_mode("focus"))
        both("<Control-Alt-z>", lambda: self.set_focus_mode("zen"))
        both("<Control-Alt-s>", self.save_all)
        both("<Control-Tab>", lambda: self.cycle_tab(1))
        both("<Control-Shift-Tab>", lambda: self.cycle_tab(-1))
        both("<Control-ISO_Left_Tab>", lambda: self.cycle_tab(-1))
        for seq in ("<Control-equal>", "<Control-plus>"):
            both(seq, lambda: self.zoom(1))
        both("<Control-minus>", lambda: self.zoom(-1))
        self._keys_ready = True
        for d in self.docs:
            if d.text is not None:
                self.bind_text(d.text)

    def bind_text(self, t):
        t.bind("<<Modified>>", self.on_modified)
        t.bind("<Return>", self.on_return)
        t.bind("<Tab>", self.on_tab)
        t.bind("<Shift-Tab>", self.on_shift_tab)
        t.bind("<ISO_Left_Tab>", self.on_shift_tab)
        t.bind("<BackSpace>", self.on_backspace)
        t.bind("<KeyPress>", self.on_keypress, add="+")
        t.bind("<KeyRelease>", lambda e: self.update_cursor())
        t.bind("<KeyRelease>", self.on_ac_key, add="+")
        t.bind("<Up>", lambda e: self.ac_nav(-1))
        t.bind("<Down>", lambda e: self.ac_nav(1))
        t.bind("<Escape>", self.on_text_escape)
        t.bind("<ButtonPress-1>", lambda e: (self.ac_hide(), self.snip_end(), self.mc_clear()), add="+")
        t.bind("<Alt-Button-1>", self.mc_click)
        t.bind("<Control-Alt-Button-1>", self.mc_click)
        t.bind("<Delete>", self.on_delete)
        t.bind("<Home>", self.on_home)
        t.bind("<<Paste>>", self.mc_paste)
        t.bind("<ButtonRelease-1>", lambda e: self.update_cursor())
        t.bind("<Configure>", lambda e: self.redraw_lnums())
        t.bind("<Control-slash>", self.toggle_comment)
        t.bind("<Alt-Up>", self.move_up)
        t.bind("<Alt-Down>", self.move_down)
        t.bind("<Control-D>", self.dup_lines)
        t.bind("<Control-K>", self.del_lines)
        t.bind("<Control-Button-1>", self.on_ctrl_click)
        t.bind("<Control-MouseWheel>", lambda e: (self.zoom(1 if e.delta > 0 else -1), "break")[1])
        t.bind("<Control-Button-4>", lambda e: (self.zoom(1), "break")[1])
        t.bind("<Control-Button-5>", lambda e: (self.zoom(-1), "break")[1])
        for seq, fn in self._both:
            t.bind(seq, lambda e, fn=fn: (fn(), "break")[1])

    # ---- tabs (several open files)
    def make_text(self):
        t = tk.Text(self.body, wrap="word" if self.settings.get("wrap") else "none", undo=True, maxundo=-1, autoseparators=True, font=self.font,
                    bg=C["bg"], fg=C["text"], insertbackground=C["caret_col"], selectbackground=C["sel"],
                    selectforeground=C["sel_fg"], inactiveselectbackground=C["inactive_sel"], bd=0, highlightthickness=0,
                    padx=8, pady=6, spacing1=1, spacing3=1, insertwidth=2, tabs=(self.font.measure(" " * 4),))

        def ysc(a, b):
            if self.doc.text is t:
                self.vs.set(a, b)
                self.redraw_lnums()

        def xsc(a, b):
            if self.doc.text is t:
                self.hs.set(a, b)
        t.config(yscrollcommand=ysc, xscrollcommand=xsc)
        t.tag_configure("curline", background=C["curline"])
        t.tag_configure("errline", background=C["errline"])
        t.tag_configure("stepline", background=C["stepline"])
        t.tag_configure("findmatch", background=C["findmatch"])
        t.tag_configure("bmatch", background=C["bmatch"])
        for k, col in SYN.items():
            t.tag_configure("syn_" + k, foreground=col)
        t.tag_configure("syn_c", foreground=SYN["c"])
        t.tag_configure("errrange", background=C["errrange"], underline=True)
        t.tag_configure("unused", foreground=C["disabled"])
        t.tag_configure("bp")
        t.tag_configure("fold", elide=True)
        t.tag_configure("mc_sel", background=C["sel"])
        t.tag_configure("mc_cur", background=C["accent"], foreground=C["bg"])
        t.tag_raise("sel")
        if self._keys_ready:
            self.bind_text(t)
        return t

    def show_text(self, t):
        self.vs.config(command=t.yview)
        self.hs.config(command=t.xview)
        t.pack(side="left", fill="both", expand=True)
        self.vs.set(*t.yview())
        self.hs.set(*t.xview())

    def doc_name(self, d):
        return os.path.basename(d.path) if d.path else "Untitled"

    def is_pristine(self, d):
        return d.path is None and not d.dirty and d.text.get("1.0", "end-1c") in ("", STARTER)

    def new_doc(self, src, path=None):
        d = Doc()
        d.path = path
        d.text = self.make_text()
        d.text.insert("1.0", src)
        d.text.edit_reset()
        d.text.edit_modified(False)
        self.docs.append(d)
        self.switch_to(d)
        self.highlight()
        self.live_check()
        d.text.mark_set("insert", "1.0")
        self.update_cursor()
        self.update_title()
        return d

    def switch_to(self, d):
        if d is self.doc and d.text.winfo_ismapped():
            return
        self.exit_step()
        self.ac_hide()
        self.snip_end()
        if self._hl_job or self._chk_job:            # finish the checks of the file we are leaving
            for job in (self._hl_job, self._chk_job):
                if job:
                    self.root.after_cancel(job)
            self._hl_job = self._chk_job = None
            self.highlight()
            self.live_check()
        if self.split_doc is d:
            self.split_close()
        old = self.doc.text
        self.doc = d
        if old is not d.text:
            old.pack_forget()
        self.show_text(d.text)
        d.text.focus_set()
        self.mark_error()
        self.mark_unused()
        self.update_lint_label()
        self.git_marks_update()
        self.outline_refresh()
        self.mm_schedule()
        self.update_cursor()
        self.update_title()
        if self._find_open:
            self.find_changed()

    def cycle_tab(self, step):
        if len(self.docs) > 1:
            i = self.docs.index(self.doc)
            self.switch_to(self.docs[(i + step) % len(self.docs)])

    def close_tab(self, d=None):
        if not isinstance(d, Doc):
            d = self.doc
        if d.dirty:
            self.switch_to(d)
            ans = messagebox.askyesnocancel(APP, f"Save changes to {self.doc_name(d)}?")
            if ans is None or (ans and not self.save()):
                return False
        if d.path:
            try:
                cur = d.text.index("insert")
            except Exception:
                cur = "1.0"
            self._closed = [x for x in getattr(self, "_closed", []) if x[0] != d.path][-19:] + [(d.path, cur)]
        if len(self.docs) == 1:
            self.new_doc(STARTER)                    # always keep one tab open
        elif d is self.doc:
            i = self.docs.index(d)
            self.switch_to(self.docs[i + 1] if i + 1 < len(self.docs) else self.docs[i - 1])
        self.docs.remove(d)
        d.text.destroy()
        self._tab_sig = None
        self.refresh_tabs()
        return True

    def reopen_closed(self, e=None):
        stack = getattr(self, "_closed", [])
        while stack:
            p, cur = stack.pop()
            if os.path.isfile(p):
                self.open_path(p)
                try:
                    self.text.mark_set("insert", cur)
                    self.text.see(cur)
                except Exception:
                    pass
                return "break"
        return "break"

    def goto_bracket(self, e=None):
        t = self.text
        self.match_bracket()
        r = t.tag_ranges("bmatch")
        pos = []
        for i in range(0, len(r) - 1, 2):
            p = t.index(r[i])
            while t.compare(p, "<", r[i + 1]):
                pos.append(p)
                p = t.index(p + "+1c")
        if len(pos) == 2:
            here = t.index("insert")
            at = {here, t.index(here + "-1c")}
            other = pos[1] if pos[0] in at else pos[0]
            t.tag_remove("sel", "1.0", "end")
            t.mark_set("insert", t.index(other + "+1c"))
            t.see("insert")
            self.update_cursor()
            self.match_bracket()
        return "break"

    def save_all(self, e=None):
        for d in list(self.docs):
            if d.dirty:
                self.switch_to(d)
                if not self.save():
                    break
        return "break"

    def close_all(self):
        for d in list(self.docs):
            if not self.close_tab(d):
                break

    def close_others(self):
        keep = self.doc
        for d in list(self.docs):
            if d is not keep and not self.close_tab(d):
                break

    def copy_path(self):
        p = self.doc.path
        if not p:
            messagebox.showinfo(APP, "This file has not been saved yet, so it has no path.")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(p)

    def maybe_save_all(self):
        for d in list(self.docs):
            if d.dirty:
                self.switch_to(d)
                ans = messagebox.askyesnocancel(APP, f"Save changes to {self.doc_name(d)}?")
                if ans is None or (ans and not self.save()):
                    return False
        return True

    def refresh_tabs(self):
        self.split_check()
        sig = tuple((id(d), self.doc_name(d), d.dirty, d is self.doc) for d in self.docs)
        if sig == self._tab_sig:
            return
        self._tab_sig = sig
        bar = self.tabbar
        for w in bar.winfo_children():
            w.destroy()
        for d in self.docs:
            cur = d is self.doc
            bg = C["bg"] if cur else C["chrome"]
            fr = tk.Frame(bar, bg=bg, cursor="hand2")
            fr.pack(side="left", padx=(0, 1))
            tk.Frame(fr, height=2, bg=C["accent"] if cur else bg).pack(side="bottom", fill="x")
            lab = tk.Label(fr, text=("\u25CF " if d.dirty else "") + self.doc_name(d), bg=bg,
                           fg=C["text"] if cur else C["dim"], font=self.ui_font, padx=12, pady=6)
            lab.pack(side="left")
            x = tk.Label(fr, text="\u2715", bg=bg, fg=C["dim"], font=self.ui_font, padx=6)
            x.pack(side="left", padx=(0, 4))
            for w in (fr, lab):
                w.bind("<Button-1>", lambda e, d=d: self.switch_to(d))
                w.bind("<ButtonRelease-2>", lambda e, d=d: self.close_tab(d))
            x.bind("<Button-1>", lambda e, d=d: self.close_tab(d))
            x.bind("<Enter>", lambda e, x=x: x.config(fg=C["err"]))
            x.bind("<Leave>", lambda e, x=x: x.config(fg=C["dim"]))
        self.refresh_open_files()
        plus = tk.Label(bar, text="+", bg=C["chrome"], fg=C["dim"], font=self.ui_font, padx=12, pady=6, cursor="hand2")
        plus.pack(side="left")
        plus.bind("<Button-1>", lambda e: self.new_file())

    def zoom(self, d):
        self.font.configure(size=min(32, max(8, self.font.cget("size") + d)))
        self.sigfont.configure(size=self.font.cget("size"))
        self.settings["font_size"] = int(self.font.cget("size"))
        save_settings(self.settings)
        self.apply_font()
        self.redraw_lnums()

    # ---- editing behaviour
    def on_return(self, e):
        if self.mc:
            self.mc_apply(text=self.mc_newline)
            return "break"
        if self._ac_on:
            self.ac_accept()
            return "break"
        self.sig_hide()
        t = self.text
        if t.tag_ranges("sel"):
            t.delete("sel.first", "sel.last")
        line = t.get("insert linestart", "insert")
        indent = re.match(r"[ \t]*", line).group(0)
        code = re.sub(r"#.*$", "", line).rstrip()
        if code.endswith(":"):
            indent += "    "
        elif (re.match(r"\s*(pass|break|continue|return\b.*|raise\b.*)$", code)
              and not re.search(r"[(\[{,\\]$", code) and len(indent) >= 4):
            indent = indent[:-4]
        t.insert("insert", "\n" + indent)
        t.see("insert")
        return "break"

    def sel_lines(self):
        t = self.text
        if t.tag_ranges("sel"):
            a, b = t.index("sel.first"), t.index("sel.last")
            la, lb = int(a.split(".")[0]), int(b.split(".")[0])
            if b.endswith(".0") and lb > la:
                lb -= 1
            return la, lb, True
        ln = int(t.index("insert").split(".")[0])
        return ln, ln, False

    def on_tab(self, e):
        if self.mc:
            self.mc_apply(text=self.mc_tab)
            return "break"
        if self._ac_on:
            self.ac_accept()
            return "break"
        if self.snip_tab():
            return "break"
        t = self.text
        la, lb, has_sel = self.sel_lines()
        if has_sel and la != lb:
            for ln in range(la, lb + 1):
                if t.get(f"{ln}.0", f"{ln}.end"):
                    t.insert(f"{ln}.0", "    ")
            return "break"
        if has_sel:
            t.delete("sel.first", "sel.last")
        col = int(t.index("insert").split(".")[1])
        t.insert("insert", " " * (4 - col % 4))
        return "break"

    def on_shift_tab(self, e):
        t = self.text
        la, lb, _ = self.sel_lines()
        for ln in range(la, lb + 1):
            m = re.match(r"( {1,4}|\t)", t.get(f"{ln}.0", f"{ln}.end"))
            if m:
                t.delete(f"{ln}.0", f"{ln}.{len(m.group(0))}")
        return "break"

    def on_backspace(self, e):
        if self.mc:
            self.mc_apply(back=True)
            return "break"
        t = self.text
        if t.tag_ranges("sel"):
            return None
        pre = t.get("insert linestart", "insert")
        if len(pre) > 1 and set(pre) == {" "}:
            k = len(pre) % 4 or 4
            t.delete(f"insert-{k}c", "insert")
            return "break"
        prev, nxt = t.get("insert-1c", "insert"), t.get("insert", "insert+1c")
        if prev and prev in PAIRS and PAIRS[prev] == nxt:
            t.delete("insert-1c", "insert+1c")
            return "break"
        return None

    def on_keypress(self, e):
        if self.mc and self.mc_key(e):
            return "break"
        ch = e.char
        if not ch or len(ch) != 1 or ch < " " or (e.state & 0x4):
            return None
        if not self.settings.get("autoclose", True):
            return None
        t = self.text
        nxt = t.get("insert", "insert+1c")
        if ch in CLOSERS and nxt == ch and not t.tag_ranges("sel"):
            t.mark_set("insert", "insert+1c")
            return "break"
        if ch in PAIRS:
            if t.tag_ranges("sel"):
                s = t.get("sel.first", "sel.last")
                t.delete("sel.first", "sel.last")
                t.insert("insert", ch + s + PAIRS[ch])
                return "break"
            prev = t.get("insert-1c", "insert")
            quote = ch in "\"'"
            if quote and (re.match(r"\w", prev or " ") or re.match(r"\w", nxt or " ") or prev == ch):
                return None
            if not quote and nxt and not re.match(r"[\s)\]}:,]", nxt):
                return None
            t.insert("insert", ch + PAIRS[ch])
            t.mark_set("insert", "insert-1c")
            return "break"
        return None

    # ---- find / replace
    def build_find_bar(self, left):
        FB = C["panel"]
        f = self.ui_font
        fb = tk.Frame(left, bg=FB)
        self.find_bar = fb

        def ent(w):
            return tk.Entry(fb, width=w, bg=C["bg"], fg=C["text"], insertbackground=C["caret_col"], relief="flat",
                            highlightthickness=1, highlightbackground=C["line"], highlightcolor=C["accent"],
                            font=self.font)

        def fbtn(text, cmd):
            b = tk.Button(fb, text=text, command=cmd, bd=0, relief="flat", padx=9, pady=2, bg=C["btn"],
                          fg=C["text"], activebackground=C["btn_act"], activeforeground=C["text"], cursor="hand2", font=f)
            return b
        tk.Label(fb, text="Find", bg=FB, fg=C["dim"], font=f).pack(side="left", padx=(12, 4), pady=7)
        self.find_e = ent(18)
        self.find_e.pack(side="left", ipady=2)
        fbtn("\u25B2", lambda: self.find_next(-1)).pack(side="left", padx=(6, 2))
        fbtn("\u25BC", lambda: self.find_next(1)).pack(side="left", padx=2)
        tk.Label(fb, text="Replace", bg=FB, fg=C["dim"], font=f).pack(side="left", padx=(14, 4))
        self.repl_e = ent(16)
        self.repl_e.pack(side="left", ipady=2)
        fbtn("Replace", self.replace_one).pack(side="left", padx=(6, 2))
        fbtn("All", self.replace_all).pack(side="left", padx=2)
        self.find_count = tk.Label(fb, text="", bg=FB, fg=C["dim"], font=f)
        self.find_count.pack(side="left", padx=10)
        x = tk.Label(fb, text="\u2715", bg=FB, fg=C["dim"], cursor="hand2", padx=12, font=f)
        x.pack(side="right")
        x.bind("<Button-1>", lambda e: self.close_find())
        self.find_e.bind("<Return>", lambda e: (self.find_next(1), "break")[1])
        self.find_e.bind("<Shift-Return>", lambda e: (self.find_next(-1), "break")[1])
        self.find_e.bind("<KeyRelease>", self.find_changed)
        self.repl_e.bind("<Return>", lambda e: (self.replace_one(), "break")[1])
        for w in (self.find_e, self.repl_e):
            w.bind("<Escape>", lambda e: (self.close_find(), "break")[1])

    def open_find(self, replace=False):
        t = self.text
        if not self._find_open:
            self.find_bar.pack(side="top", fill="x", before=t.master)
            self._find_open = True
        if t.tag_ranges("sel"):
            sel = t.get("sel.first", "sel.last")
            if sel and "\n" not in sel:
                self.find_e.delete(0, "end")
                self.find_e.insert(0, sel)
        (self.repl_e if replace else self.find_e).focus_set()
        self.find_e.select_range(0, "end")
        self.find_changed()

    def close_find(self):
        if self._find_open:
            self.find_bar.pack_forget()
            self._find_open = False
        self.text.tag_remove("findmatch", "1.0", "end")
        self.text.focus_set()

    def find_changed(self, e=None):
        if e is not None and e.keysym in ("Return", "Escape", "Tab", "Shift_L", "Shift_R"):
            return
        t = self.text
        t.tag_remove("findmatch", "1.0", "end")
        q = self.find_e.get()
        if not q:
            self.find_count.config(text="")
            return
        n, idx = 0, "1.0"
        while n < 2000:
            idx = t.search(q, idx, "end", nocase=True)
            if not idx:
                break
            end = f"{idx}+{len(q)}c"
            t.tag_add("findmatch", idx, end)
            idx = end
            n += 1
        self.find_count.config(text=("No matches" if n == 0 else f"{n}{'+' if n >= 2000 else ''} match{'es' if n != 1 else ''}"))

    def find_next(self, d=1):
        q = self.find_e.get()
        if not q:
            return
        t = self.text
        fwd = d > 0
        start = t.index(("sel.last" if fwd else "sel.first") if t.tag_ranges("sel") else "insert")
        idx = t.search(q, start, "end" if fwd else "1.0", nocase=True, backwards=not fwd)
        if not idx:
            idx = t.search(q, "1.0" if fwd else "end", "end" if fwd else "1.0", nocase=True, backwards=not fwd)
        if not idx:
            self.find_count.config(text="No matches")
            return
        end = f"{idx}+{len(q)}c"
        t.tag_remove("sel", "1.0", "end")
        t.tag_add("sel", idx, end)
        t.mark_set("insert", end if fwd else idx)
        t.see(idx)
        self.update_cursor()

    def replace_one(self):
        q, r = self.find_e.get(), self.repl_e.get()
        if not q:
            return
        t = self.text
        if t.tag_ranges("sel") and t.get("sel.first", "sel.last").lower() == q.lower():
            a = t.index("sel.first")
            t.delete("sel.first", "sel.last")
            t.insert(a, r)
            t.mark_set("insert", f"{a}+{len(r)}c")
            t.tag_remove("sel", "1.0", "end")
        self.find_next(1)
        self.find_changed()

    def replace_all(self):
        q, r = self.find_e.get(), self.repl_e.get()
        if not q:
            return
        old = self.get_src()
        new, n = re.subn(re.escape(q), lambda m: r, old, flags=re.I)
        if n:
            self.replace_buffer(old, new)
        self.find_changed()
        self.find_count.config(text=f"Replaced {n}")

    # ---- bracket matching
    def match_bracket(self):
        t = self.text
        t.tag_remove("bmatch", "1.0", "end")
        if t.tag_ranges("sel"):
            return
        pair = {"(": ")", "[": "]", "{": "}"}
        rev = {v: k for k, v in pair.items()}
        for where in ("insert", "insert-1c"):
            ch = t.get(where, where + "+1c")
            if ch in pair or ch in rev:
                break
        else:
            return
        idx = t.index(where)
        if {"syn_s", "syn_c"} & set(t.tag_names(idx)):
            return
        fwd = ch in pair
        op, cl = (ch, pair[ch]) if fwd else (rev[ch], ch)
        depth, found = 0, None
        if fwd:
            seg = t.get(f"{idx}+1c", f"{idx}+4001c")
            walk = ((i, c, f"{idx}+{i}c") for i, c in enumerate(seg, 1))
        else:
            seg = t.get(f"{idx}-4000c", idx)
            walk = ((i, seg[i], f"{idx}-{len(seg) - i}c") for i in range(len(seg) - 1, -1, -1))
        for _, c, pos in walk:
            if c != op and c != cl:
                continue
            if {"syn_s", "syn_c"} & set(t.tag_names(pos)):
                continue
            depth += 1 if c == (op if fwd else cl) else -1
            if depth < 0:
                found = pos
                break
        if found:
            t.tag_add("bmatch", idx, idx + "+1c")
            t.tag_add("bmatch", found, found + "+1c")
            t.tag_raise("sel")

    # ---- autocomplete
    def build_ac(self):
        self.ac = tk.Listbox(self.body.master, height=1, bg=C["panel"], fg=C["text"], selectbackground=C["sel"],
                             selectforeground=C["sel_fg"], activestyle="none", bd=0, highlightthickness=1,
                             highlightbackground=C["line"], font=self.font, exportselection=False, takefocus=0)
        self.ac.bind("<ButtonRelease-1>", lambda e: (self.ac_accept(), "break")[1])
        self.sigfont = self.font.copy()
        self.sigfont.configure(weight="bold")
        self.sig = tk.Text(self.body.master, height=1, wrap="none", bd=0, highlightthickness=1,
                           highlightbackground=C["accent"], bg=C["panel"], fg=C["text"], font=self.font,
                           padx=8, pady=2, cursor="arrow", takefocus=0)
        self.sig.tag_configure("act", font=self.sigfont, foreground=C["accent"])
        self.sig.tag_configure("dim", foreground=C["dim"])
        self.sig.config(state="disabled")

    def ac_candidates(self):
        t = self.text
        if {"syn_s", "syn_c"} & set(t.tag_names("insert-1c")):
            return None
        line = t.get("insert linestart", "insert")
        src = self.get_src()
        m = re.search(r"([A-Za-z_]\w*)\.(\w*)$", line)
        if m:
            mod, pre = m.groups()
            if mod in SAFE_MODULES and re.search(r"(?m)^\s*import\s+[^\n#]*\b%s\b" % re.escape(mod), src):
                try:
                    names = [n for n in dir(__import__(mod)) if not n.startswith("_")]
                except Exception:
                    return None
                c = sorted(n for n in names if n.startswith(pre) and n != pre)
                return (pre, c[:60]) if c else None
        return complete_context(src, line, int(t.index("insert").split(".")[0]))

    def on_ac_key(self, e):
        ks = e.keysym
        if ks in ("Up", "Down", "Return", "Tab", "ISO_Left_Tab", "Escape", "Shift_L", "Shift_R", "Control_L",
                  "Control_R", "Alt_L", "Alt_R", "Caps_Lock"):
            return
        if (e.state & 0x4) or self.stepping:
            self.ac_hide()
            return
        if ks in ("Left", "Right", "Home", "End", "Prior", "Next"):
            self.ac_hide()
            if ks in ("Left", "Right"):
                self.update_sig()
            return
        res = self.ac_candidates()
        if not res:
            self.ac_hide()
            self.update_sig()
            return
        self.sig_hide()
        self.ac_show(*res)

    def update_sig(self):
        t = self.text
        ctx = call_context(t.get("insert-3000c", "insert"))
        res = signature_for(ctx[0], self.get_src()) if ctx else None
        bb = t.bbox("insert")
        if not res or not bb:
            self.sig_hide()
            return
        callee, params = res
        act = active_param(params, ctx[1])
        sg = self.sig
        sg.config(state="normal")
        sg.delete("1.0", "end")
        sg.insert("end", callee + "(", "dim")
        for i, ptxt in enumerate(params):
            if i:
                sg.insert("end", ", ", "dim")
            if i == act:
                sg.insert("end", ptxt, "act")
            else:
                sg.insert("end", ptxt)
        sg.insert("end", ")", "dim")
        sg.config(state="disabled", width=min(110, len(sg.get("1.0", "end-1c")) + 2))
        x, y, w, h = bb
        sg.update_idletasks()
        y2 = y - sg.winfo_reqheight() - 4
        if y2 < 0:
            y2 = y + h + 4
        sg.place(in_=t, x=max(0, x - 8), y=y2)
        sg.lift()
        self._sig_on = True

    def sig_hide(self):
        if self._sig_on:
            self.sig.place_forget()
            self._sig_on = False

    def ac_show(self, pre, cands):
        ac, t = self.ac, self.text
        bb = t.bbox("insert")
        if not bb:
            self.ac_hide()
            return
        ac.delete(0, "end")
        for c in cands:
            ac.insert("end", c)
        ac.config(height=min(8, len(cands)), width=max(14, max(len(c) for c in cands) + 2))
        ac.selection_clear(0, "end")
        ac.selection_set(0)
        ac.activate(0)
        ac.see(0)
        x, y, w, h = bb
        ac.update_idletasks()
        y2 = y + h + 2
        if y2 + ac.winfo_reqheight() > t.winfo_height():
            y2 = max(0, y - ac.winfo_reqheight() - 2)
        ac.place(in_=t, x=max(0, x - len(pre) * self.font.measure("0")), y=y2)
        ac.lift()
        self._ac_pre, self._ac_on = pre, True

    def ac_hide(self):
        if self._ac_on:
            self.ac.place_forget()
            self._ac_on = False
        self.sig_hide()

    def ac_nav(self, d):
        if not self._ac_on:
            return None
        ac = self.ac
        n = ac.size()
        cur = ac.curselection()
        i = ((cur[0] if cur else 0) + d) % n
        ac.selection_clear(0, "end")
        ac.selection_set(i)
        ac.activate(i)
        ac.see(i)
        return "break"

    def ac_accept(self):
        ac, t = self.ac, self.text
        cur = ac.curselection()
        if cur:
            word = ac.get(cur[0])
            pre = self._ac_pre
            t.delete(f"insert-{len(pre)}c", "insert")
            t.insert("insert", word)
            self.add_import_for(word)
        self.ac_hide()
        t.focus_set()

    def add_import_for(self, word):
        """After picking a name like Path or sleep, add its import at the top if the file lacks it."""
        old = self.get_src()
        edit = import_edit_for(old, word)
        if not edit:
            return
        t = self.text
        ln, col = self.mc_pos("insert")
        new = apply_edits(old, [(edit[0], edit[0], edit[1])])
        self.replace_buffer(old, new)
        k = edit[1].count("\n")
        t.mark_set("insert", f"{ln + k}.{col}")
        t.see("insert")
        self.st_problem.config(text="Added: " + edit[1].strip())

    def on_text_escape(self, e):
        if self.mc:
            self.mc_clear()
            return "break"
        self.snip_end()
        if self._ac_on or self._sig_on:
            self.ac_hide()
            return "break"
        return None

    # ---- command palette
    def open_palette(self, items=None):
        r = self.root
        cmds = [("Run", "F5", self.run), ("Stop", "Shift+F5", self.stop),
                ("Step through", "F8", self.start_step), ("Save", "Ctrl+S", self.save),
                ("Save as\u2026", "Ctrl+Shift+S", self.save_as), ("Open file\u2026", "Ctrl+O", self.open_dialog),
                ("New file", "Ctrl+N", self.new_file), ("Reopen closed tab", "Ctrl+Shift+T", self.reopen_closed),
                ("Find", "Ctrl+F", self.open_find),
                ("Find and replace", "Ctrl+H", lambda: self.open_find(True)),
                ("Toggle comment", "Ctrl+/", self.toggle_comment),
                ("Zoom in", "Ctrl++", lambda: self.zoom(1)), ("Zoom out", "Ctrl+-", lambda: self.zoom(-1)),
                ("Clear output", "", self.clear_out), ("Go to symbol", "Ctrl+R", self.open_symbols),
                ("Go to definition", "F12", self.goto_definition), ("Fix all problems", "", self.fix_all),
                ("Support", "", self.open_support), ("Duplicate line", "Ctrl+Shift+D", self.dup_lines),
                ("Move line up", "Alt+Up", self.move_up), ("Move line down", "Alt+Down", self.move_down),
                ("Sort lines A to Z", "", self.sort_lines), ("Sort lines Z to A", "", lambda: self.sort_lines(True)),
                ("Go to matching bracket", "Ctrl+Shift+M", self.goto_bracket), ("Save all", "Ctrl+Alt+S", self.save_all),
                ("Run to cursor", "Ctrl+F10", self.run_to_cursor), ("Edit breakpoint (condition or log message)", "Ctrl+F9", self.edit_breakpoint),
                ("Stop on unhandled errors", "", lambda: self.set_exc_mode("uncaught")), ("Stop on every error raised", "", lambda: self.set_exc_mode("all")),
                ("Never stop on errors", "", lambda: self.set_exc_mode("off")),
                ("Jump to start of block", "Ctrl+[", self.goto_block_start), ("Jump to end of block", "Ctrl+]", self.goto_block_end),
                ("Select block", "", self.select_block), ("Select next match (multi-cursor)", "Ctrl+D", self.mc_next_occurrence),
                ("Fold all", "", lambda: self.fold_all(True)), ("Unfold all", "", lambda: self.fold_all(False)),
                ("Markdown preview", "", self.open_md_preview),
                ("Close all tabs", "", self.close_all), ("Close other tabs", "", self.close_others),
                ("Remove duplicate lines", "", self.unique_lines), ("Join lines", "", self.join_lines),
                ("Trim trailing spaces", "", self.trim_lines),
                ("Delete line", "Ctrl+Shift+K", self.del_lines), ("Go to line\u2026", "Ctrl+G", self.ask_goto_line),
                ("Word wrap", "", lambda: (self.wrap_var.set(not self.wrap_var.get()), self.toggle_wrap())),
                ("Copy output", "", self.copy_out),
                ("Choose theme\u2026", "", self.choose_theme),
                ("Create your own theme\u2026", "", self.new_theme),
                ("Open themes folder", "", self.open_themes_folder),
                ("Reload themes", "", self.reload_themes),
                ("Command-line arguments\u2026", "", self.set_args), ("Welcome guide", "", self.show_guide),
                ("Debug", "F6", self.start_debug), ("Toggle breakpoint", "F9", self.toggle_breakpoint),
                ("Clear all breakpoints", "", self.clear_breakpoints),
                ("Open folder\u2026", "Ctrl+Shift+O", self.open_folder), ("Close folder", "", self.close_project),
                ("Quick open file", "Ctrl+P", self.quick_open), ("Search in files", "Ctrl+Shift+F", self.open_search),
                ("Toggle sidebar", "Ctrl+B", self.toggle_sidebar), ("Run main file", "", self.run_main),
                ("Set this file as the main file", "", self.set_main),
                ("Create virtual environment", "", self.create_venv), ("Packages", "", self.open_packages),
                ("Show console", "Ctrl+`", lambda: self.show_pane("con")), ("Show output", "", lambda: self.show_pane("out")),
                ("Rename symbol", "F2", self.rename_symbol), ("Format code (PyPretty)", "Alt+Shift+F", self.format_code), ("Format on save: turn on or off", "", lambda: (self.fos_var.set(not self.fos_var.get()), self.toggle_format_on_save())),
                ("Remove unused imports", "", self.remove_imports), ("Explain this code", "F1", self.explain_code),
                ("Insert snippet", "", self.insert_snippet_menu), ("Settings", "Ctrl+,", self.open_settings),
                ("What's new", "", self.show_whats_new),
                ("Run tests", "F7", self.run_tests), ("Run tests in this file", "", lambda: self.run_tests(True)),
                ("Run history", "", self.open_history), ("Show outline", "Ctrl+Shift+L", lambda: self.show_pane("outline")),
                ("Show TODO list", "", lambda: (self.show_pane("outline"), self.outline_mode("todo"))),
                ("Show Git", "Ctrl+Shift+G", lambda: self.show_pane("git")), ("Show tests", "", lambda: self.show_pane("tests")),
                ("Split view", "Ctrl+\\", self.split_choose), ("Show or hide minimap", "", self.mm_toggle)]
        cmds += [("Theme editor (colour pickers)", "", self.open_theme_editor)]
        cmds += [("Code Quality Center", "Ctrl+Alt+Q", self.open_quality),
                 ("Focus mode", "Ctrl+Alt+F", lambda: self.set_focus_mode("focus")),
                 ("Zen mode", "Ctrl+Alt+Z", lambda: self.set_focus_mode("zen")),
                 ("Save output to file", "", self.save_output)]
        cmds += [("Learn: practice exercises", "", lambda: self.open_learn("practice")),
                 ("Learn: predict the output", "", lambda: self.open_learn("predict")),
                 ("Learn: error lessons", "", lambda: self.open_learn("errors")),
                 ("Learn: variable visualizer", "", lambda: self.open_learn("vars"))]
        cmds += [("Theme: " + n, "", lambda n=n: self.set_theme(n)) for n, _k, _p in list_themes()]
        cmds += [("Example: " + n, "", lambda c=c: self.load_example(c)) for n, c in EXAMPLES]
        if items is not None:
            cmds = items
        win = tk.Toplevel(r, bg=C["accent"])
        win.withdraw()
        win.overrideredirect(True)
        w = min(640, max(420, r.winfo_width() - 40))
        win.geometry(f"{w}x340+{r.winfo_rootx() + max(0, (r.winfo_width() - w) // 2)}+{r.winfo_rooty() + 6}")
        inner = tk.Frame(win, bg=C["panel"])
        inner.pack(fill="both", expand=True, padx=1, pady=1)
        ent = tk.Entry(inner, bg=C["bg"], fg=C["text"], insertbackground=C["caret_col"], relief="flat", font=self.font,
                       highlightthickness=0)
        ent.pack(fill="x", padx=10, pady=10, ipady=6)
        lb = tk.Listbox(inner, bg=C["panel"], fg=C["text"], selectbackground=C["sel"], selectforeground=C["sel_fg"],
                        activestyle="none", bd=0, highlightthickness=0, font=self.ui_font, exportselection=False)
        lb.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        shown = []

        def close(e=None):
            try:
                win.destroy()
            except tk.TclError:
                return
            self.text.focus_set()

        def refresh(e=None):
            words = ent.get().lower().split()
            lb.delete(0, "end")
            shown.clear()
            for name, key, fn in cmds:
                if all(x in name.lower() for x in words):
                    shown.append(fn)
                    lb.insert("end", name + (f"        {key}" if key else ""))
            if shown:
                lb.selection_set(0)

        def go(e=None):
            sel = lb.curselection()
            if sel:
                fn = shown[sel[0]]
                close()
                r.after(10, fn)
            return "break"

        def move(d):
            if not shown:
                return "break"
            cur = lb.curselection()
            i = ((cur[0] if cur else 0) + d) % len(shown)
            lb.selection_clear(0, "end")
            lb.selection_set(i)
            lb.see(i)
            return "break"

        def focus_lost(e):
            def chk():
                try:
                    f = win.focus_get()
                except (tk.TclError, KeyError):
                    f = None
                if f is None or not str(f).startswith(str(win)):
                    close()
            win.after(150, chk)
        refresh()
        ent.bind("<KeyRelease>", lambda e: refresh() if e.keysym not in ("Up", "Down", "Return", "Escape") else None)
        ent.bind("<Return>", go)
        ent.bind("<Escape>", lambda e: (close(), "break")[1])
        ent.bind("<Up>", lambda e: move(-1))
        ent.bind("<Down>", lambda e: move(1))
        ent.bind("<FocusOut>", focus_lost)
        lb.bind("<Double-Button-1>", go)
        win.update_idletasks()
        win.deiconify()
        ent.focus_force()

    def toggle_comment(self, e=None):
        t = self.text
        la, lb, _ = self.sel_lines()
        lines = [t.get(f"{n}.0", f"{n}.end") for n in range(la, lb + 1)]
        nonblank = [l for l in lines if l.strip()]
        uncomment = bool(nonblank) and all(l.lstrip().startswith("#") for l in nonblank)
        for n, l in zip(range(la, lb + 1), lines):
            if not l.strip():
                continue
            if uncomment:
                new = re.sub(r"^(\s*)# ?", r"\1", l, count=1)
            else:
                ind = len(l) - len(l.lstrip())
                new = l[:ind] + "# " + l[ind:]
            t.delete(f"{n}.0", f"{n}.end")
            t.insert(f"{n}.0", new)
        return "break"

    # ---- change tracking, highlighting, diagnostics
    def on_modified(self, e=None):
        if not self.text.edit_modified():
            return
        self.text.edit_modified(False)
        self.exit_step()
        self.dirty = True
        self.run_diag = None
        self.update_title()
        for job in (self._hl_job, self._chk_job):
            if job:
                self.root.after_cancel(job)
        self._hl_job = self.root.after(40, self.highlight)
        self._chk_job = self.root.after(350, self.live_check)
        self.update_cursor()

    def get_src(self):
        return self.text.get("1.0", "end-1c")

    def highlight(self):
        self._hl_job = None
        t = self.text
        src = self.get_src()
        starts = [0] + [m.end() for m in re.finditer("\n", src)]

        def ix(o):
            ln = bisect.bisect_right(starts, o) - 1
            return f"{ln + 1}.{o - starts[ln]}"

        buckets = {}
        for tag, s, e in tokenize(src):
            buckets.setdefault(tag, []).extend((ix(s), ix(e)))
        for k in SYN:
            t.tag_remove("syn_" + k, "1.0", "end")
        for tag, rng in buckets.items():
            for i in range(0, len(rng), 800):
                t.tag_add("syn_" + tag, *rng[i:i + 800])
        self.mark_error()
        self.redraw_lnums()

    def live_check(self):
        self._chk_job = None
        src = self.get_src()
        self._diag_src = src
        if self.path and not self.path.lower().endswith((".py", ".pyw")):
            self.diags = []
        else:
            d = check_syntax(src)
            self.diags = [d] if d else static_check(src, self.same_py)
        self.mark_error()
        self.mark_unused()
        self.git_marks_update()
        self.outline_refresh()
        self.mm_schedule()
        self.update_problem()
        if not self.path or self.path.lower().endswith((".py", ".pyw")):
            fm = fold_blocks(src)
            if fm is not None:
                self.doc.fmap = fm
                self.doc.syms = symbol_tree(src) or []
                self.prune_folds()
        else:
            self.doc.fmap, self.doc.syms = {}, []
        self.redraw_lnums()
        self.crumb_update()

    def all_diags(self):
        out = list(self.diags)
        r = self.run_diag
        if r and all(d["line"] != r["line"] for d in out):
            out.append(r)
        return sorted(out, key=lambda d: (d["line"], d.get("col") or 0))

    def mark_error(self):
        t = self.text
        t.tag_remove("errline", "1.0", "end")
        t.tag_remove("errrange", "1.0", "end")
        last = int(t.index("end-1c").split(".")[0])
        for d in self.all_diags():
            ln = min(max(d["line"], 1), last)
            t.tag_add("errline", f"{ln}.0", f"{ln}.0 lineend+1c")
            text = t.get(f"{ln}.0", f"{ln}.end")
            n = len(text)
            if d.get("col"):
                c0 = max(0, d["col"] - 1)
                c1 = n if d.get("end_line", ln) != d["line"] else max(c0 + 1, d.get("end_col", c0 + 2) - 1)
                if c0 >= n:
                    c0, c1 = max(0, n - 1), n
            else:
                c0, c1 = len(text) - len(text.lstrip()), n
            c1 = min(c1, n)
            if c1 > c0:
                t.tag_add("errrange", f"{ln}.{c0}", f"{ln}.{c1}")
        t.tag_raise("errrange")
        t.tag_raise("sel")

    def caret_line(self):
        return int(self.text.index("insert").split(".")[0])

    def update_problem(self):
        ds = self.all_diags()
        if not ds:
            self.shown = None
            self._cur_diag = None
            if self._problem_shown:
                self.problem.pack_forget()
                self._problem_shown = False
            self.st_problem.config(text="No problems")
            return
        cur = self.caret_line()
        i = next((k for k, d in enumerate(ds) if d["line"] == cur), 0)
        self.shown = i
        d = ds[i]
        self._cur_diag = d
        col = d.get("col")
        where = f"Ln {d['line']}" + (f", Col {col}" if col else "")
        self.pb_title.config(text=f"\u2715  {d['name']}: {d['msg']}      ({where})")
        why, how = explain(d)
        self.pb_text.config(text=f"Why: {why}\nHow to fix: {how}")
        fx = self.fix_for(d)
        self.pb_fix.pack_forget()
        self.pb_all.pack_forget()
        self.pb_next.pack_forget()
        if fx:
            self.pb_fix.config(text="\u2713  Fix: " + fx["desc"])
            self.pb_fix.pack(side="left", padx=(0, 8))
        nfix = merge_fixes(self.fixes_for(ds))[0]
        if nfix > 1:
            self.pb_all.config(text=f"Fix all ({nfix})")
            self.pb_all.pack(side="left", padx=(0, 8))
        if len(ds) > 1:
            self.pb_next.config(text=f"Next problem \u25B8   ({len(ds)} found)")
            self.pb_next.pack(side="left")
        if not self._problem_shown:
            self.problem.pack(**self.problem_pack, before=self.text.master)
            self._problem_shown = True
        n = len(ds)
        self.st_problem.config(text=f"\u2715 {n} problem{'s' if n != 1 else ''}: {d['name']} on line {d['line']}")

    # ---- one-click fixes
    def fix_for(self, d):
        """A fix for problem d, only while the text is exactly what the problem was found in."""
        if d is None or self.stepping or self._tracing:
            return None
        src = self.get_src()
        base = self._diag_src if any(d is x for x in self.diags) else self.run_src
        if src != base:
            return None
        key = (d["name"], d["msg"], d["line"], d.get("col"), d.get("end_col"), hash(src))
        if key not in self._fx_cache:
            if len(self._fx_cache) > 60:
                self._fx_cache.clear()
            self._fx_cache[key] = make_fix(src, d)
        fx = self._fx_cache[key]
        return fx if fx and (fx["edits"] or fx.get("pip")) else None

    def fixes_for(self, ds):
        out = []
        for d in ds:
            fx = self.fix_for(d)
            if fx and fx["edits"]:
                out.append(fx)
        return out

    def fix_all(self):
        n, edits = merge_fixes(self.fixes_for(self.all_diags()))
        old = self.get_src()
        new = apply_edits(old, edits) if edits else old
        if new == old:
            self.root.bell()
            return
        self.replace_buffer(old, new)

    def apply_fix(self):
        fx = self.fix_for(self._cur_diag)
        if not fx:
            self.root.bell()
            return
        if fx.get("pip"):
            self.pip_install(fx["pip"])
            return
        old = self.get_src()
        new = apply_edits(old, fx["edits"])
        if new == old:
            self.root.bell()
            return
        self.replace_buffer(old, new)

    def replace_buffer(self, old, new):
        """Swap the editor text for `new` by changing only the part that differs (one undo step)."""
        t = self.text
        self.mc_clear()
        n = min(len(old), len(new))
        a = 0
        while a < n and old[a] == new[a]:
            a += 1
        b = 0
        while b < n - a and old[len(old) - 1 - b] == new[len(new) - 1 - b]:
            b += 1

        def ix(starts, off):
            ln = bisect.bisect_right(starts, off) - 1
            return f"{ln + 1}.{off - starts[ln]}"
        os_, ns = line_starts(old), line_starts(new)
        i0, i1 = ix(os_, a), ix(os_, len(old) - b)
        mid = new[a:len(new) - b]
        t.config(autoseparators=False)      # delete + insert = ONE undo step
        t.edit_separator()
        if i1 != i0:
            t.delete(i0, i1)
        if mid:
            t.insert(i0, mid)
        t.edit_separator()
        t.config(autoseparators=True)
        t.mark_set("insert", ix(ns, a + len(mid)))
        t.see("insert")
        t.focus_set()
        self.update_cursor()

    def goto_diag(self):
        """Click on the red strip: jump to the problem, and to the next one on the next click."""
        ds = self.all_diags()
        if not ds:
            return
        cur = self.caret_line()
        i = self.shown if self.shown is not None and self.shown < len(ds) else 0
        for _ in range(len(ds)):
            if ds[i]["line"] != cur:
                break
            i = (i + 1) % len(ds)
        d = ds[i]
        self.goto_line(d["line"], d.get("col") or 1)

    def goto_line(self, line, col=1):
        t = self.text
        last = int(t.index("end-1c").split(".")[0])
        line = min(max(line, 1), last)
        t.focus_set()
        self.unfold_line(line)
        t.mark_set("insert", f"{line}.{max(col - 1, 0)}")
        t.see("insert")
        self.update_cursor()

    def update_cursor(self):
        t = self.text
        if "fold" in t.tag_names("insert"):
            self.unfold_line(int(t.index("insert").split(".")[0]))
        t.tag_remove("curline", "1.0", "end")
        if not t.tag_ranges("sel"):
            t.tag_add("curline", "insert linestart", "insert lineend+1c")
        ln, col = t.index("insert").split(".")
        self.st_pos.config(text=f"Ln {ln}, Col {int(col) + 1}")
        self.update_problem()
        self.match_bracket()
        self.redraw_lnums()
        self.crumb_update()

    def redraw_lnums(self):
        c, t = self.lnums, self.text
        c.delete("all")
        cur = int(t.index("insert").split(".")[0])
        errlines = {d["line"] for d in self.all_diags()}
        bps = set(self.bp_lines())
        bpx = self.bp_extra()
        fmap = self.doc.fmap
        i = t.index("@0,0")
        prev = None
        while i != prev:
            info = t.dlineinfo(i)
            if info is None:
                break
            y = info[1]
            n = int(i.split(".")[0])
            color = C["red2"] if n in errlines else (C["gutter_cur"] if n == cur else C["gutter"])
            c.create_text(50, y + 2, anchor="ne", text=str(n), fill=color, font=self.font)
            r = info[3] // 2 + y
            if n in errlines:
                c.create_oval(10, r - 4, 18, r + 4, fill=C["err"], outline="")
            gm = self.git_marks
            if gm:
                if n in gm[0]:
                    c.create_rectangle(0, y, 3, y + info[3], fill=C["o_good"], outline="")
                elif n in gm[1]:
                    c.create_rectangle(0, y, 3, y + info[3], fill=C["amber"], outline="")
                if n in gm[2]:
                    c.create_polygon(0, y - 3, 7, y, 0, y + 3, fill=C["err"], outline="")
            if n in bps:
                x = bpx.get(n)
                if x and x.get("log"):
                    c.create_polygon(8, r - 6, 14, r, 8, r + 6, 2, r, fill=C["cyan"], outline=C["text"])
                elif x and x.get("cond"):
                    c.create_oval(3, r - 5, 13, r + 5, fill=C["amber"], outline=C["text"])
                    c.create_text(8, r, text="?", fill=C["bg"], font=(self.font.actual("family"), 7, "bold"))
                else:
                    c.create_oval(3, r - 5, 13, r + 5, fill=C["err"], outline=C["text"])
            if n in fmap:
                if self.is_folded(n):
                    c.create_polygon(53, r - 4, 53, r + 4, 59, r, fill=C["dim"], outline="")
                else:
                    c.create_polygon(52, r - 2, 60, r - 2, 56, r + 3, fill=C["gutter"], outline="")
            if self.stepping and n == self.step_line:
                c.create_polygon(6, r - 6, 6, r + 6, 17, r, fill=C["amber"], outline="")
            if self.dbg_line == n and self.dbg_paused:
                c.create_polygon(18, r - 6, 18, r + 6, 29, r, fill=C["amber"], outline="")
            prev = i
            i = t.index(f"{i}+1line")
            while i != prev and "fold" in t.tag_names(i):
                nxt = t.index(f"{i}+1line")
                if nxt == i:
                    break
                i = nxt
        self.mm_view()

    # ---- files
    def update_title(self):
        name = os.path.basename(self.path) if self.path else "Untitled"
        mark = "\u25CF " if self.dirty else ""
        self.root.title(f"{mark}{name} \u2014 {APP}")
        self.title_lbl.config(text=self.path or "Untitled (runs as main.py)")
        self.enc_label()
        self.refresh_tabs()

    def set_text(self, s, path=None):
        self.exit_step()
        self.mc_clear()
        t = self.text
        t.delete("1.0", "end")
        t.insert("1.0", s)
        t.edit_reset()
        t.edit_modified(False)
        self.path = path
        self.dirty = False
        self.diags = []
        self.run_diag = None
        self.highlight()
        self.live_check()
        t.mark_set("insert", "1.0")
        t.see("1.0")
        self.update_cursor()
        self.update_title()

    def new_file(self):
        self.new_doc(STARTER)

    def load_example(self, code):
        if self.is_pristine(self.doc):
            self.set_text(code)
        else:
            self.new_doc(code)

    def open_dialog(self):
        ps = filedialog.askopenfilenames(filetypes=[("Python files", "*.py *.pyw"), ("All files", "*.*")])
        if isinstance(ps, str):
            ps = self.root.tk.splitlist(ps)
        for p in ps:
            self.open_path(p)

    def open_path(self, p, remember=True):
        p = os.path.abspath(p)
        for d in self.docs:
            if d.path and os.path.normcase(d.path) == os.path.normcase(p):
                self.switch_to(d)
                return
        try:
            with open(p, "rb") as f:
                s, enc = decode_bytes(f.read())
        except OSError as ex:
            messagebox.showerror(APP, f"Could not open file:\n{ex}")
            self.recent = [x for x in self.recent if os.path.normcase(x) != os.path.normcase(p)]
            self.refresh_recent()
            return
        s = s.replace("\r\n", "\n")
        if self.is_pristine(self.doc):
            self.set_text(s, p)
        else:
            self.new_doc(s, p)
        self.doc.enc = enc
        self.enc_label()
        if enc not in ("utf-8", "utf-8-sig"):
            self.st_problem.config(text=f"Opened as {encoding_label(enc)}. Click the encoding in the status bar to change it")
        if remember:
            self.add_recent(p)

    def save(self):
        if self.settings.get("format_on_save") and (not self.path or self.path.lower().endswith((".py", ".pyw"))):
            self.format_code(quiet=True)
        if not self.path:
            return self.save_as()
        return self.write_file(self.path)

    def save_as(self):
        p = filedialog.asksaveasfilename(defaultextension=".py", filetypes=[("Python files", "*.py"), ("All files", "*.*")])
        if not p:
            return False
        if self.write_file(p):
            self.path = os.path.abspath(p)
            self.update_title()
            return True
        return False

    def write_file(self, p):
        data, note = encode_text(self.get_src() + "\n", self.doc.enc)
        if note and not messagebox.askyesno(APP, f"{note}. They would be saved as '?'.\n\nSave anyway? (Choose UTF-8 in the status bar to keep every character.)"):
            return False
        try:
            with open(p, "wb") as f:
                f.write(data)
        except OSError as ex:
            messagebox.showerror(APP, f"Could not save file:\n{ex}")
            return False
        self.dirty = False
        self.update_title()
        self.add_recent(p)
        return True

    # ---- running
    def detect_version(self):
        v = ""
        self.py = find_python()
        if self.py:
            try:
                if self.py == sys.executable:
                    v = ".".join(map(str, sys.version_info[:3]))
                else:
                    r = subprocess.run([self.py, "-c", "import sys;print('.'.join(map(str,sys.version_info[:3])))"],
                                       capture_output=True, text=True, timeout=10,
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                    v = r.stdout.strip()
                try:
                    self.same_py = tuple(int(x) for x in v.split(".")[:2]) == tuple(sys.version_info[:2])
                except ValueError:
                    self.same_py = False
                if getattr(sys, "frozen", False) and os.path.normcase(self.py) == os.path.normcase(bundled_python()):
                    v += " (bundled)"
            except Exception:
                pass
        self.py_version = v
        self._ver = v or "-"   # shown by poll(), which runs on the Tk thread

    def child_env(self):
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONUNBUFFERED="1")
        if getattr(sys, "frozen", False):   # don't leak the packaged app's own Python settings into user code
            for k in [k for k in env if k.startswith("_PYI") or k in ("PYTHONHOME", "PYTHONPATH", "_MEIPASS2")]:
                env.pop(k)
        return env

    # ---- step-by-step run
    def start_step(self):
        """F8: record the run, then replay it one line at a time. While replaying, F8 = next step."""
        if self.stepping:
            self.step_by(1)
            return
        if self._tracing or (self.proc is not None and self.proc.poll() is None):
            self.root.bell()
            return
        if self._det.is_alive():
            self._det.join()
        if not self.py:
            messagebox.showerror(APP, "Python was not found. Install Python from python.org (Windows, Mac) or with your package manager (Linux) and try again.")
            return
        src = self.get_src()
        inputs = []
        if re.search(r"\binput\s*\(", src):
            ans = simpledialog.askstring(
                APP, "This program asks for input.\n\nType your answers in the order it asks for them, "
                     "separated by |\n(for example: Ana|25). Leave empty for none.", parent=self.root)
            if ans is None:
                return
            inputs = ans.split("|") if ans != "" else []
        if self.tmpdir is None:
            self.tmpdir = tempfile.mkdtemp(prefix="pyide_")
        script = os.path.join(self.tmpdir, "_step_src.py")
        out_json = os.path.join(self.tmpdir, "_step_out.json")
        with open(script, "w", encoding="utf-8", newline="\n") as f:
            f.write(src + "\n")
        folder = os.path.dirname(self.path) if self.path else self.tmpdir
        display = os.path.basename(self.path) if self.path else "main.py"
        self.script_name, self.script_dir = display, folder
        self.step_src = src
        self.trace_doc = self.doc
        self.rid += 1
        rid = self.rid
        self._tracing = True
        self.refresh_buttons()
        self.st_problem.config(text="Recording the run\u2026")
        env, py = self.child_env(), self.py
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

        def worker():
            try:
                if os.path.exists(out_json):
                    os.remove(out_json)
                r = subprocess.run([py, "-c", TRACER_SRC, script, out_json, json.dumps(inputs), display],
                                   cwd=folder, env=env, creationflags=flags, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=25)
                if os.path.exists(out_json):
                    with open(out_json, encoding="utf-8") as fh:
                        res = json.load(fh)
                else:
                    res = {"fail": "The program ended before the steps could be recorded.\n"
                                   + r.stderr.decode("utf-8", "replace")[-500:]}
            except subprocess.TimeoutExpired:
                res = {"fail": "The program ran for more than 25 seconds, so recording was stopped "
                               "(is something waiting or looping forever?)."}
            except Exception as ex:   # noqa
                res = {"fail": f"Could not record the run: {ex}"}
            self.q.put((rid, "trace", res))
        threading.Thread(target=worker, daemon=True).start()

    def got_trace(self, res):
        self._tracing = False
        self.refresh_buttons()
        if "fail" in res:
            messagebox.showerror(APP, res["fail"])
            self.update_problem()
            return
        if self.doc is not self.trace_doc or self.get_src() != self.step_src:   # edited or switched while recording
            self.update_problem()
            return
        steps, err = res["steps"], res["error"]
        if not steps:
            self.clear_out()
            if res["output"]:
                self.out_write("out", res["output"])
            if err:
                self.out_write("err", err["text"])
                self.run_src = self.step_src
                self.run_diag = dict(name=err["name"], msg=err["msg"], line=err["line"], col=None)
            else:
                self.out_write("meta", "[Nothing to step through]\n")
            self.mark_error()
            self.update_problem()
            self.redraw_lnums()
            return
        self.run_diag = None
        self.trace = res
        self.stepping = True
        self.step_frame.pack(side="top", fill="x", after=self._head)
        self.step_scale.config(to=max(2, len(steps)))
        self.step_btn.config(text="Next step  (F8)")
        self.mark_error()
        self.update_problem()
        self.step_to(0)

    def _on_scale(self, v):
        if not self._scale_busy and self.stepping:
            self.stop_play()
            self.step_to(int(float(v)) - 1)

    def step_by(self, d, keep=False):
        if not self.stepping:
            return
        if not keep:
            self.stop_play()
        self.step_to(self.step_i + d)

    def step_to(self, i):
        tr = self.trace
        if not tr:
            return
        steps = tr["steps"]
        n = len(steps)
        i = max(0, min(n - 1, i))
        self.step_i = i
        s = steps[i]
        self.step_line = s["line"]
        self.step_lbl.config(text=f"Step {i + 1} of {n}")
        self._scale_busy = True
        self.step_scale.set(i + 1)
        self._scale_busy = False
        if s["ev"] == "end":
            info = "Program finished \u2014 these are the final values."
        elif s["ev"] == "return":
            info = f"Line {s['line']}: {s['fn']}() is about to return {s.get('ret', 'None')}"
        else:
            info = f"Next line to run: {s['line']}"
        if len(s["stack"]) > 1:
            info += "\nCall stack:  " + "  \u203A  ".join(x[0] for x in s["stack"])
        color = C["step_fg"]
        if i == n - 1 and tr["error"]:
            e = tr["error"]
            info += f"\n\u2715 The program stopped here:  {e['name']}: {e['msg']}"
            color = C["pb_title"]
        elif i == n - 1 and tr["truncated"]:
            info += "\nRecording stopped after 3000 steps (a long loop), so this is not the end of the program."
        self.step_info.config(text=info, fg=color)
        self.render_vars(i)
        self.show_step_output(i)
        t = self.text
        t.tag_remove("stepline", "1.0", "end")
        t.tag_add("stepline", f"{s['line']}.0", f"{s['line']}.0 lineend+1c")
        t.see(f"{s['line']}.0")
        self.redraw_lnums()

    def render_vars(self, i):
        steps = self.trace["steps"]
        s = steps[i]
        prev = steps[i - 1] if i else None
        same = bool(prev) and prev["fn"] == s["fn"] and len(prev["stack"]) == len(s["stack"])
        v = self.vars_txt
        v.config(state="normal")
        v.delete("1.0", "end")

        def block(title, d, old):
            v.insert("end", title + "\n", "h")
            if not d:
                v.insert("end", "  (none yet)\n", "dim")
            for k, val in d.items():
                changed = old is not None and old.get(k) != val
                v.insert("end", "  " + k, "n")
                v.insert("end", " = ", "dim")
                v.insert("end", val, "chg" if changed else "v")
                v.insert("end", "\n")
        mod = s["fn"] == "<module>"
        when = "final values" if s["ev"] == "end" else "before this line runs"
        block(f"Variables ({when})" if mod else f"Variables in {s['fn']}() ({when})", s["vars"],
              prev["vars"] if same else None)
        if not mod and s.get("globals"):
            v.insert("end", "\n")
            block("Global variables", s["globals"], None)
        if s["ev"] == "return":
            v.insert("end", "\n  returns ", "dim")
            v.insert("end", s.get("ret", "None"), "chg")
            v.insert("end", "\n")
        v.config(state="disabled")

    def show_step_output(self, i):
        tr = self.trace
        self.clear_out()
        text = tr["output"][:tr["steps"][i]["outlen"]]
        if text:
            self.out_write("out", text)
        if i == len(tr["steps"]) - 1 and tr["error"]:
            if text and not text.endswith("\n"):
                self.out_write("out", "\n")
            self.out_write("err", tr["error"]["text"])

    def toggle_play(self):
        if self._play_job:
            self.stop_play()
            return
        if not self.stepping:
            return
        if self.step_i >= len(self.trace["steps"]) - 1:
            self.step_to(0)
        self.play_btn.config(text="\u23F8 Pause")
        self._play_job = self.root.after(450, self._play_tick)

    def _play_tick(self):
        self._play_job = None
        if not self.stepping:
            return
        self.step_by(1, keep=True)
        if self.step_i < len(self.trace["steps"]) - 1:
            self._play_job = self.root.after(450, self._play_tick)
        else:
            self.stop_play()

    def stop_play(self):
        if self._play_job:
            self.root.after_cancel(self._play_job)
            self._play_job = None
        self.play_btn.config(text="\u25B6 Play")

    def exit_step(self):
        if not self.stepping:
            return
        self.stop_play()
        self.stepping = False
        self.trace = None
        self.step_line = None
        self.step_frame.pack_forget()
        self.text.tag_remove("stepline", "1.0", "end")
        self.step_btn.config(text="Step through  (F8)")
        self.clear_out()
        self.redraw_lnums()
        self.update_problem()

    # ---- welcome guide
    def show_guide(self, page=0):
        if self._guide is not None:
            try:
                self._guide.lift()
                return
            except tk.TclError:
                self._guide = None
        r = self.root
        win = tk.Toplevel(r)
        self._guide = win
        win.title("Welcome to PyIDE")
        win.configure(bg=C["bg"])
        win.transient(r)
        win.resizable(False, False)
        w, h = 700, 480
        win.geometry(f"{w}x{h}+{r.winfo_rootx() + max(0, (r.winfo_width() - w) // 2)}"
                     f"+{r.winfo_rooty() + max(0, (r.winfo_height() - h) // 2)}")
        fam = self.ui_font.actual("family")
        head = tk.Frame(win, bg=C["chrome"])
        head.pack(fill="x")
        if self.logo28:
            tk.Label(head, image=self.logo28, bg=C["chrome"]).pack(side="left", padx=(18, 8), pady=14)
        title = tk.Label(head, text="", bg=C["chrome"], fg=C["text"], font=(fam, 17, "bold"))
        title.pack(side="left", pady=14)
        body = tk.Label(win, text="", bg=C["bg"], fg=C["text"], font=(fam, 11), justify="left", anchor="nw",
                        wraplength=w - 70)
        body.pack(fill="x", padx=35, pady=(24, 10))
        code = tk.Label(win, text="", bg=C["panel"], fg=SYN["s"], font=self.font, justify="left", anchor="w",
                        padx=16, pady=12)
        foot = tk.Frame(win, bg=C["chrome"])
        foot.pack(side="bottom", fill="x")
        dots = tk.Label(foot, text="", bg=C["chrome"], fg=C["accent"], font=(fam, 12))
        dots.pack(side="left", padx=20, pady=12)
        nxt = tk.Button(foot, text="", bd=0, relief="flat", padx=18, pady=5, bg=C["run"], fg="#fff",
                        activebackground=C["run_hi"], activeforeground="#fff", cursor="hand2",
                        font=(fam, 10, "bold"))
        nxt.pack(side="right", padx=(6, 18), pady=10)
        back = tk.Button(foot, text="Back", bd=0, relief="flat", padx=14, pady=5, bg=C["btn"], fg=C["text"],
                         activebackground=C["btn_act"], activeforeground=C["text"], cursor="hand2", font=(fam, 10))
        back.pack(side="right", pady=10)
        st = {"i": page}

        def close(e=None):
            self._guide = None
            try:
                win.destroy()
            except tk.TclError:
                pass
            self.text.focus_set()

        def render():
            i = st["i"]
            t, b, c = GUIDE[i]
            title.config(text=t)
            body.config(text=b)
            if c:
                code.config(text=c)
                code.pack(fill="x", padx=35, pady=(4, 0), after=body)
            else:
                code.pack_forget()
            dots.config(text="  ".join("\u25CF" if k == i else "\u25CB" for k in range(len(GUIDE))))
            back.config(state="normal" if i else "disabled")
            nxt.config(text="Start coding" if i == len(GUIDE) - 1 else "Next \u25B8")

        def go(d):
            i = st["i"] + d
            if i >= len(GUIDE):
                close()
                return
            st["i"] = max(0, i)
            render()
        nxt.config(command=lambda: go(1))
        back.config(command=lambda: go(-1))
        win.protocol("WM_DELETE_WINDOW", close)
        win.bind("<Right>", lambda e: go(1))
        win.bind("<Return>", lambda e: go(1))
        win.bind("<Left>", lambda e: go(-1))
        win.bind("<Escape>", close)
        render()
        win.focus_set()

    def show_about(self):
        repo = f"\nhttps://github.com/{GITHUB_REPO}" if GITHUB_REPO else ""
        messagebox.showinfo(APP, f"PyIDE {APP_VERSION}\nPython: {self.py_version or 'not found'}{repo}")

    # ---- updates
    def update_loop(self):
        """While PyIDE stays open, look for a new release every 20 minutes."""
        if self._dl is None:
            self.check_update()
        self._upd_last = time.time()
        self.root.after(20 * 60 * 1000, self.update_loop)

    def update_on_focus(self, e):
        """Coming back to the window after 10 minutes also checks (the user may have just published a release)."""
        if e.widget is self.root and time.time() - self._upd_last > 600 and not self.update_info and self._dl is None:
            self._upd_last = time.time()
            self.check_update()

    def check_update(self, manual=False):
        """Ask GitHub for the newest release (in a thread). If it is newer, an Update button appears."""
        if not GITHUB_REPO:
            if manual:
                messagebox.showinfo(APP, "Update checking is not set up in this build.")
            return

        def work():
            try:
                req = urllib.request.Request(
                    f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest",
                    headers={"User-Agent": "PyIDE", "Accept": "application/vnd.github+json"})
                with urllib.request.urlopen(req, timeout=8) as resp:
                    data = json.load(resp)
                assets = [(a["name"], a["browser_download_url"]) for a in data.get("assets", [])]
                plan = update_plan(assets, sys.platform, bool(getattr(sys, "frozen", False)), sys.executable,
                                   os.path.abspath(globals().get("__file__", "")), platform.machine().lower(),
                                   shutil.which("pkexec") is not None and shutil.which("apt-get") is not None)
                res = {"tag": data.get("tag_name", ""), "url": data.get("html_url", ""),
                       "plan": plan, "assets": dict(assets), "manual": manual}
            except Exception as ex:   # noqa: offline, rate limit, no release yet ...
                res = {"error": str(ex), "manual": manual}
            self._upd = res
        threading.Thread(target=work, daemon=True).start()

    def on_update_info(self, r):
        manual = r.get("manual")
        if "error" in r:
            if manual:
                messagebox.showinfo(APP, "Could not check for updates. Are you online?\n\n" + r["error"][:200])
            return
        if parse_version(r["tag"]) > parse_version(APP_VERSION):
            self.update_info = r
            self.upd_btn.config(text=f"\u2191  Update to {r['tag']}", state="normal")
            self.upd_btn.pack(side="right", padx=(0, 8))
            if manual and messagebox.askyesno(APP, f"PyIDE {r['tag']} is available (you have {APP_VERSION}).\n\nUpdate now?"):
                self.do_update()
        elif manual:
            messagebox.showinfo(APP, f"You have the latest version ({APP_VERSION}).")

    def do_update(self):
        r = self.update_info
        if not r or self._dl is not None:
            return
        plan = r.get("plan")
        if not plan:
            webbrowser.open(r["url"])
            return
        mode = plan["mode"]
        if mode == "win":
            text = (f"PyIDE {r['tag']} will be downloaded and its installer will open.\n"
                    "PyIDE closes first (you will be asked about unsaved files).\n\nContinue?")
        elif mode == "deb":
            text = (f"PyIDE {r['tag']} will be downloaded and installed. Your computer asks for your password.\n"
                    "PyIDE then restarts (unsaved files are saved first).\n\nContinue?")
        elif mode == "mac-open":
            text = (f"PyIDE {r['tag']} will be downloaded and its disk image opened.\n"
                    "Drag PyIDE into Applications to finish.\n\nContinue?")
        else:
            text = (f"PyIDE {r['tag']} will be downloaded and installed.\n"
                    "PyIDE then restarts (unsaved files are saved first).\n\nContinue?")
        if not messagebox.askokcancel(APP, text):
            return
        if mode != "win" and not self.maybe_save_all():
            return
        path = os.path.join(tempfile.gettempdir(), plan["name"])
        st = self._dl = {"pct": 0, "done": None, "error": None, "path": path, "mode": mode, "note": ""}
        self.upd_btn.config(state="disabled", text="Downloading\u2026 0%")

        def work():
            try:
                req = urllib.request.Request(plan["url"], headers={"User-Agent": "PyIDE"})
                with urllib.request.urlopen(req, timeout=30) as resp, open(path, "wb") as f:
                    total, got = int(resp.headers.get("Content-Length") or 0), 0
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        f.write(chunk)
                        got += len(chunk)
                        if total:
                            st["pct"] = int(got * 100 / total)
                self.verify_download(r, plan, path)
                if mode == "deb":
                    st["note"] = "Installing\u2026"
                    p = subprocess.run(["pkexec", "apt-get", "install", "-y", path], stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT, text=True, timeout=600)
                    if p.returncode != 0:
                        raise RuntimeError("The installation did not finish.\n" + (p.stdout or "")[-300:])
                st["done"] = True
            except Exception as ex:   # noqa
                st["error"] = str(ex)
        threading.Thread(target=work, daemon=True).start()

    def verify_download(self, r, plan, path):
        """Compare with the published checksum when the release has one."""
        for hn in (plan["name"] + ".sha256", "SHA256SUMS-linux.txt"):
            url = r.get("assets", {}).get(hn)
            if not url:
                continue
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "PyIDE"}), timeout=20) as resp:
                want = parse_hashes(resp.read().decode("utf-8", "replace")).get(plan["name"])
            if want:
                if sha256_file(path) != want:
                    raise RuntimeError("The download is damaged (its checksum does not match). Please try again.")
                return

    def dl_tick(self):
        st = self._dl
        if st["error"] or st["done"]:
            self._dl = None
            tag = self.update_info["tag"]
            if st["error"]:
                messagebox.showerror(APP, "The update could not be installed:\n" + st["error"][:300])
                self.upd_btn.config(state="normal", text=f"\u2191  Update to {tag}")
                return
            mode = st["mode"]
            if mode == "win":
                if not self.maybe_save_all():                     # unsaved files: the user may cancel
                    self.upd_btn.config(state="normal", text=f"\u2191  Update to {tag}")
                    return
                try:
                    subprocess.Popen([st["path"]] + installer_args(sys.executable, os.environ))   # replaces this version
                except Exception as ex:   # noqa
                    messagebox.showerror(APP, f"Could not start the installer:\n{ex}")
                    self.upd_btn.config(state="normal", text=f"\u2191  Update to {tag}")
                    return
                self.save_session()
                self.stop()
                self.root.after(500, self.root.destroy)
                return
            if mode == "mac-open":
                subprocess.Popen(["open", st["path"]])
                self.upd_btn.config(state="normal", text=f"\u2191  Update to {tag}")
                return
            relaunch = None
            if mode == "script":
                target = self.update_info["plan"]["target"]
                err = apply_script_update(st["path"], target, APP_VERSION)
                if err:
                    messagebox.showerror(APP, err)
                    self.upd_btn.config(state="normal", text=f"\u2191  Update to {tag}")
                    return
                relaunch = [sys.executable, target] + sys.argv[1:]
            elif mode == "deb":
                relaunch = [sys.executable] + sys.argv[1:]
            elif mode == "mac-app":
                helper = os.path.join(tempfile.gettempdir(), "pyide_update.sh")
                with open(helper, "w", encoding="utf-8") as f:
                    f.write(MAC_UPDATE_SH)
                os.chmod(helper, 0o755)
                relaunch = ["/bin/bash", helper, str(os.getpid()), st["path"], self.update_info["plan"]["app"]]
            self._relaunch = relaunch
            self.quit()
        else:
            self.upd_btn.config(text=st["note"] or f"Downloading\u2026 {st['pct']}%")

    # ---- recent files and session
    def refresh_recent(self):
        m = self.recent_menu
        m.delete(0, "end")
        if not self.recent:
            m.add_command(label="(none yet)", state="disabled")
            return
        for pth in self.recent:
            m.add_command(label=f"{os.path.basename(pth)}      {os.path.dirname(pth)}",
                          command=lambda pth=pth: self.open_path(pth))
        m.add_separator()
        m.add_command(label="Clear list", command=self.clear_recent)

    def add_recent(self, p):
        p = os.path.abspath(p)
        self.recent = [x for x in self.recent if os.path.normcase(x) != os.path.normcase(p)]
        self.recent.insert(0, p)
        del self.recent[10:]
        self.settings["recent"] = self.recent
        save_settings(self.settings)
        self.refresh_recent()

    def clear_recent(self):
        self.recent = []
        self.settings["recent"] = []
        save_settings(self.settings)
        self.refresh_recent()

    def save_session(self):
        files, active = [], 0
        for d in self.docs:
            if d.path:
                if d is self.doc:
                    active = len(files)
                files.append([d.path, int(d.text.index("insert").split(".")[0])])
        self.settings["session"] = {"files": files, "active": active}
        save_settings(self.settings)

    def restore_session(self):
        sess = self.settings.get("session")
        if not isinstance(sess, dict):
            return False
        opened = []
        for item in sess.get("files", []):
            try:
                pth, line = item[0], int(item[1])
            except (TypeError, ValueError, IndexError, KeyError):
                continue
            if isinstance(pth, str) and os.path.isfile(pth):
                self.open_path(pth, remember=False)
                self.doc.text.mark_set("insert", f"{max(line, 1)}.0")
                self.doc.text.see("insert")
                opened.append(self.doc)
        if not opened:
            return False
        try:
            self.switch_to(opened[min(max(int(sess.get("active", 0)), 0), len(opened) - 1)])
        except (TypeError, ValueError):
            pass
        self.update_cursor()
        return True

    def show_whats_new(self):
        messagebox.showinfo(f"What's new in PyIDE {APP_VERSION}", WHATS_NEW[APP_VERSION])

    # ---- theme (restarts the app: the open files come back)
    # ---- themes
    def theme_sig(self):
        p = CURRENT.get("path")
        if not p:
            return None
        try:
            st = os.stat(p)
            return (st.st_mtime_ns, st.st_size)
        except OSError:
            return ("gone",)

    def style_ttk(self):
        st = ttk.Style()
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        for o in ("Vertical", "Horizontal"):
            name = f"Dark.{o}.TScrollbar"
            st.configure(name, troughcolor=C["bg"], background=C["scroll"], bordercolor=C["bg"],
                         arrowcolor=C["scroll_arrow"], lightcolor=C["scroll"], darkcolor=C["scroll"])
            st.map(name, background=[("active", C["scroll_arrow"])])

    def retheme(self):
        """Re-colour every widget from the active palette, without a restart."""
        self.style_ttk()

        def lookup(key):
            return SYN[key[4:]] if key.startswith("syn:") else C[key]

        def paint(w):
            d = w.__dict__
            for _opt, (key, spell) in list(d.get("_tkey", {}).items()):
                try:
                    w.configure(**{spell: lookup(key)})
                except (tk.TclError, KeyError):
                    pass
            if isinstance(w, tk.Text):
                for tag, opts in list(d.get("_ttag", {}).items()):
                    for opt, key in list(opts.items()):
                        try:
                            w.tag_configure(tag, **{opt: lookup(key)})
                        except (tk.TclError, KeyError):
                            pass
            try:
                kids = w.winfo_children()
            except tk.TclError:
                return
            for k in kids:
                paint(k)
        paint(self.root)
        self.apply_titlebar()
        self._tab_sig = None
        self.refresh_tabs()
        self.redraw_lnums()
        self.mm_draw()

    def apply_titlebar(self):
        try:
            h = str(C["bg"]).lstrip("#")
            dark = (int(h[0:2], 16) * 299 + int(h[2:4], 16) * 587 + int(h[4:6], 16) * 114) / 1000 < 128
            style_titlebar(self.root, C["chrome"], C["text"], dark)
        except Exception:
            pass

    def set_theme(self, name, save=True):
        self.theme_name = apply_theme(name)
        self.theme_var.set(self.theme_name)
        self.retheme()
        self.st_theme.config(text="\u25D0 " + self.theme_name)
        self._tw_sig = self.theme_sig()
        if save:
            self.settings["theme"] = self.theme_name
            save_settings(self.settings)

    def custom_name_for(self, path):
        customs, _ = load_custom_themes()
        for n, v in customs.items():
            if os.path.normcase(v["path"]) == os.path.normcase(path):
                return n
        return None

    def fill_theme_menu(self):
        m = self.theme_menu
        m.delete(0, "end")
        self.theme_var.set(self.theme_name)
        rows = list_themes()
        for name, _kind, path in rows:
            if path is None:
                m.add_radiobutton(label=name, variable=self.theme_var, value=name,
                                  command=lambda n=name: self.set_theme(n))
        mine = [r for r in rows if r[2]]
        if mine:
            m.add_separator()
            for name, _kind, path in mine:
                m.add_radiobutton(label=name, variable=self.theme_var, value=name,
                                  command=lambda n=name: self.set_theme(n))
        m.add_separator()
        m.add_command(label="Choose theme\u2026", command=self.choose_theme)
        m.add_command(label="Theme editor (colour pickers)\u2026", command=self.open_theme_editor)
        m.add_command(label="Create a theme as a file\u2026", command=self.new_theme)
        m.add_command(label="Open themes folder", command=self.open_themes_folder)
        m.add_command(label="Reload themes", command=self.reload_themes)
        m.add_command(label="How to make a theme\u2026", command=self.show_theme_guide)

    def choose_theme(self):
        if self._theme_win is not None:
            try:
                self._theme_win.lift()
                return
            except tk.TclError:
                self._theme_win = None
        r = self.root
        keep = self.theme_name
        rows = list_themes()
        names = [n for n, _k, _p in rows]
        win = tk.Toplevel(r)
        self._theme_win = win
        win.title("Choose a theme")
        win.configure(bg=C["bg"])
        win.transient(r)
        win.resizable(False, False)
        w, h = 460, 460
        win.geometry(f"{w}x{h}+{r.winfo_rootx() + max(0, (r.winfo_width() - w) // 2)}"
                     f"+{r.winfo_rooty() + max(0, (r.winfo_height() - h) // 2)}")
        fam = self.ui_font.actual("family")
        tk.Label(win, text="Choose a theme", bg=C["bg"], fg=C["text"], font=(fam, 15, "bold"),
                 anchor="w").pack(fill="x", padx=22, pady=(18, 0))
        tk.Label(win, text="The app changes as you move through the list. Enter keeps a theme, Esc goes back.",
                 bg=C["bg"], fg=C["dim"], font=self.ui_font, anchor="w", justify="left",
                 wraplength=w - 44).pack(fill="x", padx=22, pady=(2, 10))
        sw = tk.Frame(win, bg=C["bg"])
        sw.pack(fill="x", padx=22, pady=(0, 10))
        for col in (C["chrome"], C["panel"], C["accent"], C["run"], C["err"],
                    SYN["k"], SYN["s"], SYN["n"], SYN["f"], SYN["t"]):
            tk.Frame(sw, width=34, height=18, bg=col).pack(side="left", padx=(0, 4))
        lb = tk.Listbox(win, bg=C["panel"], fg=C["text"], selectbackground=C["sel"], selectforeground=C["sel_fg"],
                        activestyle="none", bd=0, highlightthickness=0, font=(fam, 11), exportselection=False,
                        height=10)
        lb.pack(fill="both", expand=True, padx=22)
        for n, k, p in rows:
            lb.insert("end", f"   {n}      ({k}{', yours' if p else ''})")
        if keep in names:
            lb.selection_set(names.index(keep))
            lb.see(names.index(keep))
            lb.activate(names.index(keep))

        def close():
            self._theme_win = None
            try:
                win.destroy()
            except tk.TclError:
                pass

        def preview(e=None):
            s = lb.curselection()
            if s and names[s[0]] != self.theme_name:
                self.set_theme(names[s[0]], save=False)

        def accept(e=None):
            s = lb.curselection()
            self.set_theme(names[s[0]] if s else self.theme_name)
            close()

        def cancel(e=None):
            if self.theme_name != keep:
                self.set_theme(keep, save=False)
            close()
        lb.bind("<<ListboxSelect>>", preview)
        lb.bind("<Double-Button-1>", accept)
        foot = tk.Frame(win, bg=C["bg"])
        foot.pack(fill="x", padx=22, pady=14)
        ok = tk.Button(foot, text="Use this theme", command=accept, bd=0, relief="flat", padx=16, pady=6,
                       bg=C["run"], fg="#fff", activebackground=C["run_hi"], activeforeground="#fff",
                       cursor="hand2", font=(fam, 10, "bold"))
        ok.pack(side="right")
        tk.Button(foot, text="Cancel", command=cancel, bd=0, relief="flat", padx=14, pady=6, bg=C["btn"],
                  fg=C["text"], activebackground=C["btn_act"], activeforeground=C["text"], cursor="hand2",
                  font=(fam, 10)).pack(side="right", padx=(0, 8))
        tk.Button(foot, text="Edit colours\u2026", command=lambda: (cancel(), self.open_theme_editor()), bd=0, relief="flat",
                  padx=14, pady=6, bg=C["btn"], fg=C["text"], activebackground=C["btn_act"],
                  activeforeground=C["text"], cursor="hand2", font=(fam, 10)).pack(side="left")
        win.bind("<Return>", accept)
        win.bind("<Escape>", cancel)
        win.protocol("WM_DELETE_WINDOW", cancel)
        lb.focus_set()

    # ---- 1.5.3: theme editor with colour pickers
    def open_theme_editor(self, start=None):
        if getattr(self, "_te_win", None) is not None:
            try:
                self._te_win.lift()
                return
            except tk.TclError:
                self._te_win = None
        if self._theme_win is not None:
            try:
                self._theme_win.destroy()
            except tk.TclError:
                pass
            self._theme_win = None
        r = self.root
        keep = self.theme_name
        kind0, core0, syn0, path0 = theme_values(start or self.theme_name)
        st = {"path": path0, "kind": kind0}
        names = [n for n, _k, _p in list_themes()]
        win = tk.Toplevel(r)
        self._te_win = win
        win.title("Theme editor")
        win.configure(bg=C["bg"])
        win.transient(r)
        fam = self.ui_font.actual("family")
        w, h = 800, 640
        win.geometry(f"{w}x{h}+{r.winfo_rootx() + max(0, (r.winfo_width() - w) // 2)}"
                     f"+{r.winfo_rooty() + max(0, (r.winfo_height() - h) // 2)}")
        win.resizable(False, False)
        tk.Label(win, text="Theme editor", bg=C["bg"], fg=C["text"], font=(fam, 15, "bold"),
                 anchor="w").pack(fill="x", padx=22, pady=(16, 0))
        tk.Label(win, text="Click a colour box to pick a colour, or type a code like #1e1e2e. The whole app changes while you choose.",
                 bg=C["bg"], fg=C["dim"], font=self.ui_font, anchor="w", justify="left").pack(fill="x", padx=22, pady=(2, 8))

        top = tk.Frame(win, bg=C["bg"])
        top.pack(fill="x", padx=22, pady=(0, 8))
        tk.Label(top, text="Name", bg=C["bg"], fg=C["dim"], font=self.ui_font).pack(side="left")
        name_var = tk.StringVar(value=start or self.theme_name if path0 else "My theme")
        ne = tk.Entry(top, textvariable=name_var, width=22, bg=C["panel"], fg=C["text"], insertbackground=C["caret_col"],
                      relief="flat", highlightthickness=1, highlightbackground=C["line"], highlightcolor=C["accent"],
                      font=self.ui_font)
        ne.pack(side="left", padx=(8, 16), ipady=3)
        kind_var = tk.StringVar(value=kind0)
        for label, val in (("Dark", "dark"), ("Light", "light")):
            tk.Radiobutton(top, text=label, variable=kind_var, value=val, bg=C["bg"], fg=C["text"],
                           selectcolor=C["panel"], activebackground=C["bg"], activeforeground=C["text"],
                           highlightthickness=0, font=self.ui_font, command=lambda: st.update(kind=kind_var.get())
                           ).pack(side="left", padx=(0, 6))
        tk.Label(top, text="Start from", bg=C["bg"], fg=C["dim"], font=self.ui_font).pack(side="left", padx=(16, 6))
        start_var = tk.StringVar(value=start or self.theme_name)
        om = tk.OptionMenu(top, start_var, *names, command=lambda n: load(n))
        om.config(bg=C["btn"], fg=C["text"], activebackground=C["btn_act"], activeforeground=C["text"],
                  highlightthickness=0, bd=0, font=self.ui_font)
        om["menu"].config(bg=C["panel"], fg=C["text"], font=self.ui_font)
        om.pack(side="left")

        body = tk.Frame(win, bg=C["bg"])
        body.pack(fill="x", padx=22)
        vals, sw, ents = {}, {}, {}

        def column(parent, title, rows, keys_syn):
            col = tk.Frame(parent, bg=C["bg"])
            col.pack(side="left", fill="y", padx=(0, 26), anchor="n")
            tk.Label(col, text=title, bg=C["bg"], fg=C["accent"], font=(fam, 10, "bold"), anchor="w").pack(fill="x", pady=(0, 4))
            for key, label in rows:
                row = tk.Frame(col, bg=C["bg"])
                row.pack(fill="x", pady=2)
                tk.Label(row, text=label, width=26, bg=C["bg"], fg=C["text"], font=self.ui_font, anchor="w").pack(side="left")
                box = tk.Label(row, width=4, height=1, bg="#000000", cursor="hand2", relief="solid", bd=1)
                box.pack(side="left", padx=(0, 6))
                box.bind("<Button-1>", lambda e, k=key: pick(k))
                var = tk.StringVar()
                en = tk.Entry(row, textvariable=var, width=9, bg=C["panel"], fg=C["text"], insertbackground=C["caret_col"],
                              relief="flat", highlightthickness=1, highlightbackground=C["line"],
                              highlightcolor=C["accent"], font=self.font)
                en.pack(side="left", ipady=1)
                en.bind("<KeyRelease>", lambda e, k=key: typed(k))
                vals[key], sw[key], ents[key] = var, box, en
        column(body, "Interface", [(k, l) for k, l in CORE_LABELS], False)
        column(body, "Code colours", [("syn:" + k, l) for k, l in SYN_LABELS], True)

        pv = tk.Text(win, height=8, width=60, bd=0, highlightthickness=1, highlightbackground=C["line"], padx=12, pady=8,
                     font=self.font, wrap="none", cursor="arrow")
        pv.pack(fill="x", padx=22, pady=(12, 4))
        sample = [("# A little preview\n", "c"), ("import ", "k"), ("math\n\n", None), ("@", "d"), ("cached\n", "d"),
                  ("def ", "k"), ("area", "f"), ("(radius: ", None), ("float", "t"), ("):\n    ", None),
                  ("return ", "k"), ("round", "k2"), ("(math.pi * radius ** ", None), ("2", "n"), (", ", None),
                  ("2", "n"), (")\n\n", None), ("name = ", None), ("\"Ada\"", "s"), ("\nprint(", None),
                  ("f\"Hello {", "s"), ("name", "sf"), ("}\"", "s"), (")", None)]
        for i, (txt, tag) in enumerate(sample):
            pv.insert("end", txt, (tag,) if tag else ())
        pv.config(state="disabled")
        info = tk.Label(win, text="", bg=C["bg"], fg=C["dim"], font=self.ui_font, anchor="w")
        info.pack(fill="x", padx=22)

        def read():
            core = {k: vals[k].get() for k in CORE_KEYS}
            syn = {k: vals["syn:" + k].get() for k in SYN_KEYS}
            return core, syn

        def refresh_preview(core, syn):
            pv.config(bg=core["bg"], fg=core["text"], insertbackground=core["text"])
            pv.tag_configure("sel", background=core["sel"])
            for k in SYN_KEYS:
                pv.tag_configure(k, foreground=syn[k])
            ratio = contrast(core["text"], core["bg"])
            msg = ("Text is easy to read" if ratio >= 7 else "Text is readable" if ratio >= 4.5 else
                   "Text may be hard to read: make the text or the background lighter or darker")
            info.config(text=f"{msg}  ({ratio:.1f} : 1)", fg=C["dim"] if ratio >= 4.5 else C["err"])

        def changed():
            core, syn = read()
            apply_palette(name_var.get().strip() or "Preview", st["kind"], core, syn)
            self.retheme()
            refresh_preview(core, syn)

        def setv(key, hx):
            hx = norm_hex(hx)
            if not hx:
                return
            vals[key].set(hx)
            sw[key].config(bg=hx)

        def pick(key):
            from tkinter import colorchooser
            res = colorchooser.askcolor(color=vals[key].get(), parent=win, title="Pick a colour")
            if res and res[1]:
                setv(key, res[1])
                changed()

        def typed(key):
            hx = norm_hex(vals[key].get())
            ents[key].config(highlightbackground=C["line"] if hx else C["err"])
            if hx:
                sw[key].config(bg=hx)
                changed()

        def load(name):
            kind, core, syn, path = theme_values(name)
            st["kind"], st["path"] = kind, path
            kind_var.set(kind)
            for k in CORE_KEYS:
                setv(k, core[k])
            for k in SYN_KEYS:
                setv("syn:" + k, syn[k])
            name_var.set(name if path else "My " + name)
            changed()

        def close():
            self._te_win = None
            try:
                win.destroy()
            except tk.TclError:
                pass

        def cancel(e=None):
            self.set_theme(keep, save=False)
            close()

        def save():
            nm = name_var.get().strip()[:40]
            if not nm:
                messagebox.showinfo(APP, "Give your theme a name first.", parent=win)
                return
            if nm.lower() in {b.lower() for b in BUILTIN_ORDER}:
                messagebox.showinfo(APP, f"\"{nm}\" is the name of a built-in theme. Choose another name.", parent=win)
                return
            customs, _p = load_custom_themes()
            for other, v in customs.items():
                if other.lower() == nm.lower() and os.path.normcase(v["path"]) != os.path.normcase(st["path"] or ""):
                    messagebox.showinfo(APP, f"You already have a theme called \"{other}\". Choose another name.", parent=win)
                    return
            core, syn = read()
            if not all(norm_hex(v) for v in list(core.values()) + list(syn.values())):
                messagebox.showinfo(APP, "One of the colour codes is not a colour like #1e1e2e (shown in red).", parent=win)
                return
            folder = themes_dir()
            path = st["path"] or new_theme_path(folder, nm)
            try:
                os.makedirs(folder, exist_ok=True)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(theme_file_text(nm, st["kind"], core, syn))
            except OSError as ex:
                messagebox.showerror(APP, f"Could not save the theme:\n{ex}", parent=win)
                return
            real = self.custom_name_for(path) or "Dark"
            close()
            self.set_theme(real)
            self.st_problem.config(text=f"Theme \"{real}\" saved")

        def delete():
            if st["path"] and messagebox.askyesno(APP, "Delete this theme for good?", parent=win):
                try:
                    os.remove(st["path"])
                except OSError as ex:
                    messagebox.showerror(APP, str(ex), parent=win)
                    return
                close()
                self.set_theme("Dark")

        foot = tk.Frame(win, bg=C["bg"])
        foot.pack(side="bottom", fill="x", padx=22, pady=14)
        tk.Button(foot, text="Save theme", command=save, bd=0, relief="flat", padx=16, pady=6, bg=C["run"], fg="#fff",
                  activebackground=C["run_hi"], activeforeground="#fff", cursor="hand2",
                  font=(fam, 10, "bold")).pack(side="right")
        tk.Button(foot, text="Cancel", command=cancel, bd=0, relief="flat", padx=14, pady=6, bg=C["btn"], fg=C["text"],
                  activebackground=C["btn_act"], activeforeground=C["text"], cursor="hand2",
                  font=(fam, 10)).pack(side="right", padx=(0, 8))
        if path0:
            tk.Button(foot, text="Delete this theme", command=delete, bd=0, relief="flat", padx=14, pady=6,
                      bg=C["btn"], fg=C["err"], activebackground=C["btn_act"], activeforeground=C["err"],
                      cursor="hand2", font=(fam, 10)).pack(side="left")
        win.bind("<Escape>", cancel)
        win.protocol("WM_DELETE_WINDOW", cancel)
        for k in CORE_KEYS:
            setv(k, core0[k])
        for k in SYN_KEYS:
            setv("syn:" + k, syn0[k])
        refresh_preview(core0, syn0)
        ne.focus_set()

    def new_theme(self):
        name = simpledialog.askstring(APP, "Name for your new theme:", parent=self.root, initialvalue="My theme")
        if not name or not name.strip():
            return
        name = name.strip()[:40]
        folder = themes_dir()
        stem = re.sub(r"[^A-Za-z0-9 _-]+", "", name).strip().replace(" ", "-").lower() or "my-theme"
        path = os.path.join(folder, stem + ".json")
        n = 2
        while os.path.exists(path):
            path = os.path.join(folder, f"{stem}-{n}.json")
            n += 1
        try:
            os.makedirs(folder, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(theme_template(name, CURRENT["kind"]))
        except OSError as ex:
            messagebox.showerror(APP, f"Could not create the theme file:\n{ex}")
            return
        real = self.custom_name_for(path)
        if real:
            self.set_theme(real)
        self.open_path(path)
        self.st_problem.config(text="Change a colour and press Ctrl+S. The theme updates as you save")

    def open_themes_folder(self):
        folder = themes_dir()
        try:
            os.makedirs(folder, exist_ok=True)
            if sys.platform.startswith("win"):
                os.startfile(folder)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", folder])
            else:
                subprocess.Popen(["xdg-open", folder])
        except (OSError, AttributeError):
            messagebox.showinfo(APP, f"Your themes folder:\n\n{folder}")

    def reload_themes(self):
        _customs, problems = load_custom_themes()
        self.set_theme(self.theme_name, save=False)
        if problems:
            lines = [f"{fn}: {msg}" for fn, msg in problems[:12]]
            messagebox.showwarning(APP, "Some theme files have problems:\n\n" + "\n".join(lines))
        else:
            self.st_problem.config(text="Themes reloaded")

    def show_theme_guide(self):
        self.show_guide(page=len(GUIDE) - 1)

    def watch_theme(self):
        """Called about once a second: if the active custom theme file changed on disk, apply it."""
        p = CURRENT.get("path")
        if not p:
            return
        sig = self.theme_sig()
        if sig == self._tw_sig:
            return
        self._tw_sig = sig
        try:
            with open(p, "r", encoding="utf-8-sig") as fh:
                data = json.load(fh)
            _n, _k, _c, _s, warns = parse_theme(data, os.path.splitext(os.path.basename(p))[0])
        except (OSError, ValueError) as ex:
            self.st_problem.config(text=f"Theme file problem (keeping the old look): {ex}")
            return
        real = self.custom_name_for(p)
        if real:
            self.set_theme(real)
            note = f" (ignored: {warns[0]})" if warns else ""
            self.st_problem.config(text=f"Theme updated{note}")

    # ---- 1.4: line editing, wrap, output copy, recovery, support
    def line_op(self, fn):
        t = self.text
        la, lb, had = self.sel_lines()
        col = int(t.index("insert").split(".")[1])
        old = self.get_src()
        r = fn(old, la, lb)
        if r:
            new, a, b = r
            self.replace_buffer(old, new)
            t.tag_remove("sel", "1.0", "end")
            if had:
                t.tag_add("sel", f"{a}.0", f"{b}.end")
                t.mark_set("insert", f"{b}.end")
            else:
                t.mark_set("insert", f"{a}.{col}")
            t.see("insert")
        return "break"

    def lines_tool(self, fn):
        """Run a line tool on the selected lines, or on the whole file when nothing is selected."""
        had = bool(self.text.tag_ranges("sel"))
        return self.line_op(lambda s, a, b: fn(s, a, b, whole=not had))

    def sort_lines(self, rev=False):
        return self.lines_tool(lambda s, a, b, whole: sort_block(s, a, b, rev, whole))

    def unique_lines(self):
        return self.lines_tool(unique_block)

    def join_lines(self):
        return self.lines_tool(join_block)

    def trim_lines(self):
        return self.lines_tool(trim_block)

    def move_up(self, e=None):
        return self.line_op(lambda s, a, b: move_block(s, a, b, -1))

    def move_down(self, e=None):
        return self.line_op(lambda s, a, b: move_block(s, a, b, 1))

    def dup_lines(self, e=None):
        return self.line_op(duplicate_block)

    def del_lines(self, e=None):
        return self.line_op(delete_block)

    def ask_goto_line(self):
        n = simpledialog.askinteger(APP, "Go to line:", parent=self.root, minvalue=1)
        if n:
            self.goto_line(n)

    def toggle_wrap(self):
        on = bool(self.wrap_var.get())
        self.settings["wrap"] = on
        save_settings(self.settings)
        for d in self.docs:
            d.text.config(wrap="word" if on else "none")
        self.redraw_lnums()

    def copy_out(self):
        s = self.out.get("1.0", "end-1c")
        self.root.clipboard_clear()
        self.root.clipboard_append(s)
        self.st_problem.config(text="Output copied")

    def autosave(self):
        if self._rec_pending:
            return
        items = [(d.key, d.path, d.text.get("1.0", "end-1c")) for d in self.docs if d.dirty]
        sig = tuple((k, hash(t)) for k, _p, t in items)
        if sig == self._rec_sig:
            return
        self._rec_sig = sig
        write_recovery(items)

    def offer_recovery(self):
        items = read_recovery()
        if not items:
            return
        self._rec_pending = True
        names = ", ".join(os.path.basename(p) if p else "Untitled" for p, _t in items[:5])
        ok = messagebox.askyesno(APP, f"PyIDE did not close normally last time.\n\n"
                                      f"Restore {len(items)} unsaved file(s)?\n{names}")
        if ok:
            for path, text in items:
                same = next((d for d in self.docs if path and d.path and
                             os.path.normcase(d.path) == os.path.normcase(path)), None)
                if same:
                    self.switch_to(same)
                    self.replace_buffer(self.get_src(), text)
                else:
                    d = self.new_doc(text, path)
                    d.dirty = True
            self.update_title()
        clear_recovery()
        self._rec_pending = False

    def open_support(self):
        if self._support_win is not None:
            try:
                self._support_win.lift()
                return
            except tk.TclError:
                self._support_win = None
        r = self.root
        win = tk.Toplevel(r)
        self._support_win = win
        win.title("PyIDE Support")
        win.configure(bg=C["bg"])
        win.transient(r)
        win.resizable(False, False)
        w, h = 520, 500
        win.geometry(f"{w}x{h}+{r.winfo_rootx() + max(0, (r.winfo_width() - w) // 2)}"
                     f"+{r.winfo_rooty() + max(0, (r.winfo_height() - h) // 2)}")
        fam = self.ui_font.actual("family")

        def close(e=None):
            self._support_win = None
            try:
                win.destroy()
            except tk.TclError:
                pass
        tk.Label(win, text="Need a hand?", bg=C["bg"], fg=C["text"], font=(fam, 16, "bold"),
                 anchor="w").pack(fill="x", padx=24, pady=(20, 0))
        tk.Label(win, text="Pick what fits. Reports open in your browser with the details already filled in.",
                 bg=C["bg"], fg=C["dim"], font=self.ui_font, anchor="w", justify="left",
                 wraplength=w - 48).pack(fill="x", padx=24, pady=(2, 12))
        rows = [
            ("Report a problem", "Something broke or looks wrong", lambda: self.send_report("bug")),
            ("Suggest a feature", "Tell us what PyIDE should do next", lambda: self.send_report("feature")),
            ("Copy system info", "Paste it into any message to us", self.copy_info),
            ("Show the error log", "Unexpected errors are saved here", self.show_log),
            ("Welcome guide", "The quick tour and the keys", lambda: (close(), self.show_guide())),
            ("Check for updates", "See if a newer version is out", lambda: (close(), self.check_update(True))),
            ("Open settings folder", "Settings, your themes, the error log", self.open_data_folder),
        ]
        for label, desc, fn in rows:
            row = tk.Frame(win, bg=C["bg"])
            row.pack(fill="x", padx=24, pady=3)
            tk.Button(row, text=label, command=fn, bd=0, relief="flat", padx=12, pady=6, width=20, anchor="w",
                      bg=C["btn"], fg=C["text"], activebackground=C["btn_act"], activeforeground=C["text"],
                      cursor="hand2", font=(fam, 10, "bold")).pack(side="left")
            tk.Label(row, text=desc, bg=C["bg"], fg=C["dim"], font=self.ui_font, anchor="w",
                     padx=12).pack(side="left", fill="x")
        tk.Label(win, text=support_info(self.py_version), bg=C["panel"], fg=C["dim"], font=self.font,
                 anchor="w", justify="left", padx=14, pady=10).pack(fill="x", padx=24, pady=(14, 0))
        win.protocol("WM_DELETE_WINDOW", close)
        win.bind("<Escape>", close)

    def send_report(self, kind):
        if not GITHUB_REPO:
            messagebox.showinfo(APP, "This copy of PyIDE was not built with a GitHub address, so it cannot open "
                                     "a report page. Use \"Copy system info\" and send it with your message.")
            return
        title = "Feature request: " if kind == "feature" else "Problem: "
        webbrowser.open(issue_url(GITHUB_REPO, title, report_body(kind)))

    def copy_info(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(support_info(self.py_version))
        self.st_problem.config(text="System info copied")

    def show_log(self):
        p = log_path()
        if not os.path.exists(p):
            messagebox.showinfo(APP, "No unexpected errors have been recorded. That is good news.")
            return
        self.open_path(p, remember=False)

    def open_data_folder(self):
        folder = os.path.dirname(settings_path())
        try:
            os.makedirs(folder, exist_ok=True)
            if sys.platform.startswith("win"):
                os.startfile(folder)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", folder])
            else:
                subprocess.Popen(["xdg-open", folder])
        except (OSError, AttributeError):
            messagebox.showinfo(APP, f"Your settings folder:\n\n{folder}")

    # ================================================================ 1.5: project, debugger, console, tools
    # ---- project sidebar
    def build_sidebar(self):
        fam = self.ui_font.actual("family")
        s = tk.Frame(self.pw, bg=C["chrome"])
        self.side = s
        head = tk.Frame(s, bg=C["chrome"])
        head.pack(fill="x")
        self.side_title = tk.Label(head, text="", bg=C["chrome"], fg=C["dim"], font=(fam, 9, "bold"), anchor="w",
                                   padx=12, pady=9)
        self.side_title.pack(side="left", fill="x", expand=True)
        for txt, fn in (("\u2715", self.side_close), ("\u27F3", self.refresh_tree), ("Open", self.open_folder)):
            b = tk.Label(head, text=txt, bg=C["chrome"], fg=C["dim"], font=self.ui_font, padx=7, cursor="hand2")
            b.pack(side="right")
            b.bind("<Button-1>", lambda e, fn=fn: fn())
            b.bind("<Enter>", lambda e, b=b: b.config(fg=C["text"]))
            b.bind("<Leave>", lambda e, b=b: b.config(fg=C["dim"]))
        tk.Frame(s, height=1, bg=C["line"]).pack(fill="x")
        sc = ttk.Scrollbar(s, orient="vertical", style="Dark.Vertical.TScrollbar")
        self.side_sc = sc
        self.side_empty = tk.Frame(s, bg=C["chrome"])
        tk.Label(self.side_empty, text="No folder opened", bg=C["chrome"], fg=C["text"], font=(fam, 10, "bold"),
                 anchor="w").pack(fill="x", padx=12, pady=(14, 2))
        tk.Label(self.side_empty, text="Open a folder to see all its files here, like in VS Code.", bg=C["chrome"],
                 fg=C["dim"], font=self.ui_font, anchor="w", justify="left", wraplength=210).pack(fill="x", padx=12)
        self.btn(self.side_empty, "Open Folder", self.open_folder, bg=C["accent"], fg="#fff", bold=True).pack(
            fill="x", padx=12, pady=10)
        tk.Label(self.side_empty, text="OPEN FILES", bg=C["chrome"], fg=C["dim"], font=(fam, 9, "bold"), anchor="w").pack(
            fill="x", padx=12, pady=(10, 2))
        self.open_lb = tk.Listbox(self.side_empty, bg=C["chrome"], fg=C["text"], selectbackground=C["sel"],
                                  selectforeground=C["sel_fg"], activestyle="none", bd=0, highlightthickness=0,
                                  font=self.ui_font, exportselection=False)
        self.open_lb.pack(fill="both", expand=True, padx=4)
        self.open_lb.bind("<ButtonRelease-1>", self.on_open_files_click)
        self.open_rows = []
        lb = tk.Listbox(s, bg=C["chrome"], fg=C["text"], selectbackground=C["sel"], selectforeground=C["sel_fg"],
                        activestyle="none", bd=0, highlightthickness=0, font=self.ui_font, exportselection=False,
                        yscrollcommand=sc.set)
        sc.config(command=lb.yview)
        lb.bind("<Button-1>", self.on_tree_click)
        lb.bind("<Button-3>", self.on_tree_menu)
        if sys.platform == "darwin":
            lb.bind("<Button-2>", self.on_tree_menu)
            lb.bind("<Control-Button-1>", self.on_tree_menu)
        self.tree_lb = lb
        self.tree_menu = tk.Menu(self.root, tearoff=0)
        self.side_mode()

    def side_mode(self):
        """Show the folder tree when a folder is open, otherwise the Open Folder panel."""
        if self.project:
            self.side_empty.pack_forget()
            self.side_sc.pack(side="right", fill="y")
            self.tree_lb.pack(side="left", fill="both", expand=True)
        else:
            self.side_sc.pack_forget()
            self.tree_lb.pack_forget()
            self.side_empty.pack(fill="both", expand=True)
            self.side_title.config(text="EXPLORER")
            self.refresh_open_files()

    def refresh_open_files(self):
        lb = getattr(self, "open_lb", None)
        if lb is None or self.project or not getattr(self, "docs", None):
            return
        self.open_rows = list(self.docs)
        lb.delete(0, "end")
        for d in self.open_rows:
            lb.insert("end", "  " + ("\u25CF " if d.dirty else "") + self.doc_name(d))

    def on_open_files_click(self, e):
        i = self.open_lb.nearest(e.y)
        if 0 <= i < len(self.open_rows):
            self.switch_to(self.open_rows[i])

    def side_close(self):
        if self.project:
            self.close_project()
        else:
            self.set_sidebar(False)

    def in_project(self, p):
        if not self.project or not p:
            return False
        a, b = os.path.normcase(os.path.abspath(p)), os.path.normcase(self.project)
        return a == b or a.startswith(b + os.sep)

    def set_sidebar(self, on):
        if on and not self.sidebar_on:
            self.pw.add(self.side, before=self.left_pane, minsize=150, width=240, stretch="never")
        elif not on and self.sidebar_on:
            self.pw.forget(self.side)
        self.sidebar_on = bool(on)

    def toggle_sidebar(self):
        self.set_sidebar(not self.sidebar_on)
        self.settings["sidebar"] = self.sidebar_on
        save_settings(self.settings)

    def open_folder(self, path=None):
        if not path:
            path = filedialog.askdirectory(parent=self.root, title="Open a project folder",
                                           initialdir=self.project or os.path.expanduser("~"))
        if not path or not os.path.isdir(path):
            return
        self.project = os.path.abspath(path)
        self.expanded = set()
        self.settings["project"] = self.project
        save_settings(self.settings)
        self.side_title.config(text=os.path.basename(self.project).upper() or self.project)
        self.side_mode()
        self.set_sidebar(True)
        self.refresh_tree()
        self.root.title(f"{APP} - {os.path.basename(self.project)}")

    def close_project(self):
        self.project = None
        self.side_mode()
        self.settings.pop("project", None)
        save_settings(self.settings)
        self.root.title(APP)

    def project_main(self):
        if not self.project:
            return None
        m = read_project(self.project).get("main")
        if m and os.path.isfile(os.path.join(self.project, m)):
            return os.path.join(self.project, m)
        for cand in ("main.py", "app.py", "__main__.py"):
            if os.path.isfile(os.path.join(self.project, cand)):
                return os.path.join(self.project, cand)
        return None

    def refresh_tree(self):
        if not self.project or self.tree_lb is None:
            return
        if not os.path.isdir(self.project):
            self.close_project()
            return
        lb = self.tree_lb
        top = lb.yview()[0]
        self.tree_rows = scan_tree(self.project, self.expanded)
        main = self.project_main()
        lb.delete(0, "end")
        for p, depth, isdir in self.tree_rows:
            name = os.path.basename(p)
            if isdir:
                mark = "\u25BE " if p in self.expanded else "\u25B8 "
                lb.insert("end", "  " * depth + " " + mark + name)
            else:
                star = "  \u2605" if main and os.path.normcase(p) == os.path.normcase(main) else ""
                lb.insert("end", "  " * depth + "     " + name + star)
        lb.yview_moveto(top)

    def tree_row_at(self, y):
        lb = self.tree_lb
        if not self.tree_rows:
            return None, -1
        i = lb.nearest(y)
        bb = lb.bbox(i) if 0 <= i < len(self.tree_rows) else None
        if not bb or y > bb[1] + bb[3]:
            return None, -1
        return self.tree_rows[i], i

    def on_tree_click(self, e):
        row, i = self.tree_row_at(e.y)
        if row is None:
            return "break"
        path, _depth, isdir = row
        if isdir:
            if path in self.expanded:
                self.expanded.discard(path)
            else:
                self.expanded.add(path)
            self.refresh_tree()
        else:
            if os.path.splitext(path)[1].lower() in BINARY_EXT:
                self.open_external(path)
            else:
                self.open_path(path)
        return "break"

    def open_external(self, path):
        try:
            if sys.platform.startswith("win"):
                os.startfile(path)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", path])
            else:
                subprocess.Popen(["xdg-open", path])
        except (OSError, AttributeError):
            messagebox.showinfo(APP, f"PyIDE cannot show this kind of file:\n{path}")

    def on_tree_menu(self, e):
        row, _i = self.tree_row_at(e.y)
        m = self.tree_menu
        m.delete(0, "end")
        base = (row[0] if row[2] else os.path.dirname(row[0])) if row else self.project
        m.add_command(label="New file\u2026", command=lambda: self.tree_new(base, False))
        m.add_command(label="New folder\u2026", command=lambda: self.tree_new(base, True))
        if row:
            m.add_separator()
            m.add_command(label="Rename\u2026", command=lambda: self.tree_rename(row[0]))
            m.add_command(label="Delete\u2026", command=lambda: self.tree_delete(row[0]))
            if not row[2] and row[0].lower().endswith(".py"):
                m.add_command(label="Set as the project's main file", command=lambda: self.set_main(row[0]))
        m.add_separator()
        m.add_command(label="Show in file manager", command=lambda: self.open_external(base))
        m.tk_popup(e.x_root, e.y_root)
        return "break"

    def tree_new(self, base, isdir):
        name = simpledialog.askstring(APP, "Name of the new folder:" if isdir else "Name of the new file:",
                                      parent=self.root, initialvalue="" if isdir else "new_file.py")
        if not name or not name.strip():
            return
        name = name.strip()
        if any(c in name for c in '\\/:*?"<>|') or name in (".", ".."):
            messagebox.showerror(APP, "A name cannot contain these characters:  \\ / : * ? \" < > |")
            return
        path = os.path.join(base, name)
        if os.path.exists(path):
            messagebox.showerror(APP, f"{name} already exists.")
            return
        try:
            if isdir:
                os.makedirs(path)
            else:
                with open(path, "w", encoding="utf-8", newline="\n"):
                    pass
        except OSError as ex:
            messagebox.showerror(APP, f"Could not create it:\n{ex}")
            return
        self.expanded.add(base)
        self.refresh_tree()
        if not isdir:
            self.open_path(path)

    def tree_rename(self, path):
        old = os.path.basename(path)
        name = simpledialog.askstring(APP, f"Rename {old} to:", parent=self.root, initialvalue=old)
        if not name or not name.strip() or name.strip() == old:
            return
        name = name.strip()
        if any(c in name for c in '\\/:*?"<>|'):
            messagebox.showerror(APP, "A name cannot contain these characters:  \\ / : * ? \" < > |")
            return
        new = os.path.join(os.path.dirname(path), name)
        if os.path.exists(new):
            messagebox.showerror(APP, f"{name} already exists.")
            return
        try:
            os.rename(path, new)
        except OSError as ex:
            messagebox.showerror(APP, f"Could not rename it:\n{ex}")
            return
        for d in self.docs:
            if d.path:
                a, b = os.path.normcase(os.path.abspath(d.path)), os.path.normcase(path)
                if a == b:
                    d.path = new
                elif a.startswith(b + os.sep):
                    d.path = new + d.path[len(path):]
        if path in self.expanded:
            self.expanded = {new + p[len(path):] if p == path or p.startswith(path + os.sep) else p for p in self.expanded}
        self.refresh_tree()
        self.refresh_tabs()
        self.update_title()

    def tree_delete(self, path):
        isdir = os.path.isdir(path)
        what = f"the folder {os.path.basename(path)} and everything in it" if isdir else os.path.basename(path)
        if not messagebox.askyesno(APP, f"Delete {what}?\n\nThis cannot be undone.", icon="warning"):
            return
        try:
            if isdir:
                shutil.rmtree(path)
            else:
                os.remove(path)
        except OSError as ex:
            messagebox.showerror(APP, f"Could not delete it:\n{ex}")
            return
        self.refresh_tree()

    def set_main(self, path=None):
        path = path or self.path
        if not self.project or not path or not self.in_project(path):
            messagebox.showinfo(APP, "Open a project folder first, then choose a file inside it.")
            return
        cfg = read_project(self.project)
        cfg["main"] = os.path.relpath(path, self.project).replace("\\", "/")
        if write_project(self.project, cfg):
            self.refresh_tree()
            self.st_problem.config(text=f"Main file: {cfg['main']}")

    def run_main(self):
        m = self.project_main()
        if not m:
            messagebox.showinfo(APP, "This project has no main file yet. Right-click a .py file in the sidebar and "
                                     "choose \"Set as the project's main file\".")
            return
        self.open_path(m)
        self.run()

    def run_python(self):
        vp = venv_python(self.project) if self.project else None
        if vp and (not self.path or self.in_project(self.path)):
            return vp
        return self.py

    def quick_open(self):
        if not self.project:
            self.open_folder()
            if not self.project:
                return
        items = [(rel, "", lambda rel=rel: self.open_path(os.path.join(self.project, rel)))
                 for rel in project_files(self.project)]
        self.open_palette(items)

    # ---- search in files
    def open_search(self):
        if not self.project:
            self.open_folder()
            if not self.project:
                return
        if self._search_win is not None:
            try:
                self._search_win.lift()
                self._search_entry.focus_set()
                return
            except tk.TclError:
                self._search_win = None
        r = self.root
        win = tk.Toplevel(r)
        self._search_win = win
        win.title("Search in files")
        win.configure(bg=C["bg"])
        win.transient(r)
        w, h = 680, 480
        win.geometry(f"{w}x{h}+{r.winfo_rootx() + 60}+{r.winfo_rooty() + 60}")
        fam = self.ui_font.actual("family")
        top = tk.Frame(win, bg=C["bg"])
        top.pack(fill="x", padx=16, pady=(14, 6))
        ent = tk.Entry(top, bg=C["panel"], fg=C["text"], insertbackground=C["caret_col"], relief="flat",
                       font=(fam, 11), highlightthickness=1, highlightbackground=C["line"], highlightcolor=C["accent"])
        ent.pack(side="left", fill="x", expand=True, ipady=5)
        self._search_entry = ent
        try:
            sel = self.text.get("sel.first", "sel.last")
            if sel and "\n" not in sel:
                ent.insert(0, sel)
        except tk.TclError:
            pass
        opts = tk.Frame(win, bg=C["bg"])
        opts.pack(fill="x", padx=16)
        vcase, vreg, vwhole = tk.BooleanVar(), tk.BooleanVar(), tk.BooleanVar()
        for txt, v in (("Match case", vcase), ("Regular expression", vreg), ("Whole word", vwhole)):
            tk.Checkbutton(opts, text=txt, variable=v, bg=C["bg"], fg=C["dim"], selectcolor=C["panel"],
                           activebackground=C["bg"], activeforeground=C["text"], bd=0, highlightthickness=0,
                           font=self.ui_font).pack(side="left", padx=(0, 14))
        status = tk.Label(win, text="Type something and press Enter.", bg=C["bg"], fg=C["dim"], font=self.ui_font,
                          anchor="w")
        status.pack(fill="x", padx=16, pady=(8, 4))
        sc = ttk.Scrollbar(win, orient="vertical", style="Dark.Vertical.TScrollbar")
        sc.pack(side="right", fill="y", pady=(0, 12), padx=(0, 6))
        lb = tk.Listbox(win, bg=C["panel"], fg=C["text"], selectbackground=C["sel"], selectforeground=C["sel_fg"],
                        activestyle="none", bd=0, highlightthickness=0, font=self.font, exportselection=False,
                        yscrollcommand=sc.set)
        sc.config(command=lb.yview)
        lb.pack(fill="both", expand=True, padx=(16, 0), pady=(0, 12))
        found = []

        def go(e=None):
            q = ent.get()
            if not q:
                return
            status.config(text="Searching\u2026")
            win.update_idletasks()
            try:
                res, trunc = search_project(self.project, q, vcase.get(), vreg.get(), vwhole.get())
            except ValueError as ex:
                status.config(text=f"That is not a valid pattern: {ex}")
                return
            found[:] = res
            lb.delete(0, "end")
            for rel, ln, txt in res:
                lb.insert("end", f"{rel}:{ln}    {txt}")
            files = len({r[0] for r in res})
            status.config(text=(f"{len(res)} matches in {files} file{'s' if files != 1 else ''}"
                                + ("  (showing the first ones)" if trunc else "")) if res else "Nothing found.")

        def open_hit(e=None):
            s = lb.curselection()
            if not s:
                return
            rel, ln, _t = found[s[0]]
            self.open_path(os.path.join(self.project, rel))
            self.goto_line(ln)

        def close(e=None):
            self._search_win = None
            try:
                win.destroy()
            except tk.TclError:
                pass
        ent.bind("<Return>", go)
        lb.bind("<Double-Button-1>", open_hit)
        lb.bind("<Return>", open_hit)
        win.bind("<Escape>", close)
        win.protocol("WM_DELETE_WINDOW", close)
        ent.focus_set()
        if ent.get():
            go()

    # ---- breakpoints and the debugger
    def bp_lines(self, d=None):
        t = (d or self.doc).text
        rng = t.tag_ranges("bp")
        out = set()
        for i in range(0, len(rng), 2):
            a = int(str(rng[i]).split(".")[0])
            b, bc = (int(x) for x in str(rng[i + 1]).split("."))
            out.update(range(a, (b - 1 if bc == 0 else b) + 1))
        return sorted(out)

    def toggle_breakpoint(self, line=None):
        t = self.text
        if line is None:
            line = int(t.index("insert").split(".")[0])
        if line in self.bp_lines():
            t.tag_remove("bp", f"{line}.0", f"{line + 1}.0")
            self.bp_set_extra(line, "", "")
        else:
            t.tag_add("bp", f"{line}.0", f"{line + 1}.0")
        self.redraw_lnums()

    def clear_breakpoints(self):
        for d in self.docs:
            d.text.tag_remove("bp", "1.0", "end")
            for tag in list(d.bpx):
                d.text.tag_delete(tag)
            d.bpx = {}
        self.redraw_lnums()

    # ---- breakpoint conditions and logpoints
    def bp_extra(self, d=None):
        """{line: {"cond": text, "log": text}} for the breakpoints that have a condition or a log message."""
        d = d or self.doc
        t = d.text
        out = {}
        live = set(self.bp_lines(d))
        for tag, info in list(d.bpx.items()):
            r = t.tag_ranges(tag)
            line = int(str(r[0]).split(".")[0]) if r else None
            if line is None or line not in live:
                t.tag_delete(tag)
                del d.bpx[tag]
                continue
            out[line] = info
        return out

    def bp_set_extra(self, line, cond, log, d=None):
        d = d or self.doc
        t = d.text
        for tag in list(d.bpx):
            r = t.tag_ranges(tag)
            if not r or int(str(r[0]).split(".")[0]) == line:
                t.tag_delete(tag)
                del d.bpx[tag]
        cond, log = (cond or "").strip(), (log or "").strip()
        if cond or log:
            if line not in self.bp_lines(d):
                t.tag_add("bp", f"{line}.0", f"{line + 1}.0")
            tag = f"bpx{next(_MC_N)}"
            t.tag_add(tag, f"{line}.0", f"{line + 1}.0")
            d.bpx[tag] = {"cond": cond, "log": log}

    def edit_breakpoint(self, line=None):
        t = self.text
        if line is None:
            line = int(t.index("insert").split(".")[0])
        cur = self.bp_extra().get(line, {})
        fam = self.ui_font.actual("family")
        w = tk.Toplevel(self.root)
        w.title(f"Breakpoint at line {line}")
        w.configure(bg=C["bg"])
        w.transient(self.root)
        w.resizable(False, False)
        body = tk.Frame(w, bg=C["bg"], padx=18, pady=14)
        body.pack(fill="both", expand=True)
        tk.Label(body, text=f"Line {line}", bg=C["bg"], fg=C["text"], font=(fam, 12, "bold")).pack(anchor="w")
        tk.Label(body, text="Only stop when this is true (a condition, for example  i == 3  or  name == 'bob'):",
                 bg=C["bg"], fg=C["dim"], font=(fam, 9)).pack(anchor="w", pady=(10, 3))
        ce = tk.Entry(body, width=58, bg=C["step_in"], fg=C["text"],
                      insertbackground=C["caret_col"], relief="flat", font=self.font)
        ce.pack(fill="x", ipady=4)
        ce.insert(0, cur.get("cond", ""))
        tk.Label(body, text="Or print a message instead of stopping (write values like {total} or {x + 1}):",
                 bg=C["bg"], fg=C["dim"], font=(fam, 9)).pack(anchor="w", pady=(10, 3))
        le = tk.Entry(body, width=58, bg=C["step_in"], fg=C["text"],
                      insertbackground=C["caret_col"], relief="flat", font=self.font)
        le.pack(fill="x", ipady=4)
        le.insert(0, cur.get("log", ""))
        msg = tk.Label(body, text="", bg=C["bg"], fg=C["red2"], font=(fam, 9), anchor="w", justify="left")
        msg.pack(fill="x", pady=(8, 0))

        def ok():
            cond, log = ce.get().strip(), le.get().strip()
            if cond:
                try:
                    compile(cond, "<condition>", "eval")
                except SyntaxError:
                    msg.config(text="The condition is not a valid Python expression.")
                    return
            for expr in re.findall(r"\{([^{}]+)\}", log):
                try:
                    compile(expr.strip(), "<log>", "eval")
                except SyntaxError:
                    msg.config(text="'" + expr + "' is not a valid expression.")
                    return
            self.bp_set_extra(line, cond, log)
            if line not in self.bp_lines():
                t.tag_add("bp", f"{line}.0", f"{line + 1}.0")
            w.destroy()
            self.redraw_lnums()

        def remove():
            t.tag_remove("bp", f"{line}.0", f"{line + 1}.0")
            self.bp_set_extra(line, "", "")
            w.destroy()
            self.redraw_lnums()

        row = tk.Frame(body, bg=C["bg"])
        row.pack(fill="x", pady=(12, 0))
        for txt, fn, bg, fg in (("Save", ok, C["accent"], C["bg"]),
                                ("Cancel", w.destroy, C["step_btn"], C["step_btn_fg"]),
                                ("Remove breakpoint", remove, C["step_btn"], C["step_btn_fg"])):
            tk.Button(row, text=txt, command=fn, bd=0, relief="flat", padx=14, pady=5, bg=bg, fg=fg,
                      activebackground=bg, activeforeground=fg, cursor="hand2", font=(fam, 10)).pack(
                side="left" if txt != "Remove breakpoint" else "right", padx=(0, 8))
        w.bind("<Return>", lambda e: ok())
        w.bind("<Escape>", lambda e: w.destroy())
        w.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - w.winfo_width()) // 2
        y = self.root.winfo_rooty() + 120
        w.geometry(f"+{max(x, 0)}+{y}")
        ce.focus_set()
        w.grab_set()

    def gutter_menu(self, e):
        t = self.text
        try:
            line = int(t.index(f"@0,{e.y}").split(".")[0])
        except (tk.TclError, ValueError):
            return
        has = line in self.bp_lines()
        m = tk.Menu(self.root, tearoff=0, bg=C["chrome"], fg=C["text"], activebackground=C["sel"],
                    activeforeground=C["text"], bd=0)
        m.add_command(label="Remove breakpoint" if has else "Add breakpoint", command=lambda: self.toggle_breakpoint(line))
        m.add_command(label="Edit condition or log message\u2026", command=lambda: self.edit_breakpoint(line))
        if line in self.doc.fmap:
            m.add_separator()
            m.add_command(label="Fold / unfold", command=lambda: self.toggle_fold(line))
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()

    def set_exc_mode(self, mode):
        self.exc_mode = mode
        self.settings["exc_mode"] = mode
        if getattr(self, "exc_var", None) is not None:
            self.exc_var.set(mode)
        self.dbg_exc_refresh()

    def on_gutter_click(self, e):
        t = self.text
        try:
            line = int(t.index(f"@0,{e.y}").split(".")[0])
        except (tk.TclError, ValueError):
            return
        if e.x >= 51 and line in self.doc.fmap:
            self.toggle_fold(line)
            return
        self.toggle_breakpoint(line)

    def bp_path(self, d):
        if d.path:
            return os.path.abspath(d.path)
        if d is self.run_doc and self.tmpdir:
            return os.path.abspath(os.path.join(self.tmpdir, "main.py"))
        return None

    def all_breaks(self):
        out = {}
        for d in self.docs:
            lines = self.bp_lines(d)
            p = self.bp_path(d)
            if lines and p:
                out[p] = lines
        return out

    def all_bpx(self):
        out = {}
        for d in self.docs:
            p = self.bp_path(d)
            extra = self.bp_extra(d)
            if p and extra:
                out[p] = {str(k): v for k, v in extra.items()}
        return out

    def dbg_base(self):
        return {"breaks": self.all_breaks(), "bpx": self.all_bpx(), "watches": list(self.watches),
                "exc_mode": self.exc_mode}

    def start_debug(self):
        if self.dbg_paused:
            return self.dbg_cmd("continue")
        self.run(debug=True)

    def dbg_prepare(self, rid):
        """Open the local port the debugger talks to and return the start of the command line."""
        if self.tmpdir is None:
            self.tmpdir = tempfile.mkdtemp(prefix="pyide_")
        runner = os.path.join(self.tmpdir, "pyide_debug.py")
        with open(runner, "w", encoding="utf-8", newline="\n") as f:
            f.write(DEBUG_SRC)
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        port = srv.getsockname()[1]
        first = {"cmd": "start"}
        first.update(self.dbg_base())
        to, self.dbg_pending = self.dbg_pending, None
        if to is not None:
            p = self.bp_path(self.run_doc)
            if p:
                first["to"] = [p, to]
        first["stop_first"] = not first["breaks"] and "to" not in first
        threading.Thread(target=self.dbg_serve, args=(srv, rid, first), daemon=True).start()
        return runner, str(port)

    def dbg_serve(self, srv, rid, first):
        conn = None
        try:
            srv.settimeout(30)
            conn, _addr = srv.accept()
        except OSError:
            self.q.put((rid, "dbg", {"t": "fail"}))
            return
        finally:
            try:
                srv.close()
            except OSError:
                pass
        conn.settimeout(None)
        self.dbg_conn = conn
        try:
            conn.sendall((json.dumps(first) + "\n").encode("utf-8"))
            for line in conn.makefile("r", encoding="utf-8"):
                try:
                    self.q.put((rid, "dbg", json.loads(line)))
                except ValueError:
                    pass
        except OSError:
            pass

    def dbg_send(self, obj):
        c = self.dbg_conn
        if c is None:
            return False
        try:
            c.sendall((json.dumps(obj) + "\n").encode("utf-8"))
            return True
        except OSError:
            return False

    def dbg_cmd(self, cmd, **extra):
        if not self.dbg_on:
            return
        msg = {"cmd": cmd}
        msg.update(self.dbg_base())
        msg.update(extra)
        if not self.dbg_send(msg):
            return
        if cmd in ("continue", "over", "into", "out", "to"):
            self.dbg_paused = False
            self.clear_dbg_line()
            self.dbg_status("Running\u2026")
            self.dbg_btns_state()

    def run_to_cursor(self):
        line = int(self.text.index("insert").split(".")[0])
        if self.dbg_on and self.dbg_paused:
            p = self.bp_path(self.doc)
            if p:
                self.dbg_cmd("to", path=p, line=line)
            return
        if self.dbg_on:
            return
        self.dbg_pending = line
        self.run(debug=True)

    def dbg_step(self, cmd):
        if self.dbg_paused:
            self.dbg_cmd(cmd)

    def dbg_event(self, m):
        t = m.get("t")
        if t == "pause":
            self.dbg_data = m
            self.dbg_paused = True
            self.dbg_sel = m.get("frame", 0)
            if m.get("new"):
                self.dbg_n += 1
                self.dbg_record(m)
            self.dbg_show()
            if m.get("new") and m.get("exc"):
                self.out_write("err", "Debugger paused on: " + m["exc"] + "\n")
            self.insp_refresh_roots()
        elif t == "inspect":
            self.insp_event(m)
        elif t == "fail":
            self.out_write("err", "The debugger could not connect. Try again, or use Run (F5).\n")
        elif t == "end":
            pass

    # ---- variable history
    def dbg_scope(self, m):
        stack = m.get("stack") or []
        i = min(m.get("frame", 0), len(stack) - 1)
        if i < 0:
            return "?"
        p, ln, fn = stack[i]
        return f"{os.path.basename(p)}:{fn}"

    def dbg_record(self, m):
        scope = self.dbg_scope(m)
        for kind, rows in (("l", m.get("locals") or []), ("g", m.get("globals") or [])):
            for name, typ, val in rows:
                key = (scope if kind == "l" else "<globals>", name)
                h = self.dbg_hist.setdefault(key, [])
                if not h or h[-1][1] != val:
                    h.append((self.dbg_n, val))
                    if len(h) > 200:
                        del h[0]

    def dbg_changed(self, m, name, kind):
        key = (self.dbg_scope(m) if kind == "l" else "<globals>", name)
        h = self.dbg_hist.get(key) or []
        if len(h) >= 2 and h[-1][0] == self.dbg_n:
            return h[-2][1]
        if len(h) == 1 and h[0][0] == self.dbg_n and self.dbg_n > 1:
            return ""
        return None

    def dbg_select(self, i):
        if self.dbg_paused:
            self.dbg_send({"cmd": "frame", "i": i})

    def clear_dbg_line(self):
        self.dbg_line = None
        for d in self.docs:
            d.text.tag_remove("stepline", "1.0", "end")
        self.redraw_lnums()

    def show_location(self, path, line):
        target = None
        for d in self.docs:
            if d.path and os.path.normcase(os.path.abspath(d.path)) == os.path.normcase(os.path.abspath(path)):
                target = d
        if target is None and self.tmpdir and os.path.normcase(os.path.abspath(path)) == os.path.normcase(
                os.path.abspath(os.path.join(self.tmpdir, "main.py"))):
            target = self.run_doc
        if target is None and os.path.isfile(path):
            self.open_path(path, remember=False)
            target = self.doc
        if target is None:
            return
        if target is not self.doc:
            self.switch_to(target)
        for d in self.docs:
            d.text.tag_remove("stepline", "1.0", "end")
        t = target.text
        t.tag_add("stepline", f"{line}.0", f"{line + 1}.0")
        t.mark_set("insert", f"{line}.0")
        t.see(f"{line}.0")
        self.dbg_line = line
        self.redraw_lnums()

    def dbg_show(self):
        m = self.dbg_data
        stack = m.get("stack") or []
        if not stack:
            return
        sel = min(self.dbg_sel, len(stack) - 1)
        path, line, func = stack[sel]
        self.show_location(path, line)
        if m.get("exc"):
            self.dbg_status("Paused on an error")
        else:
            self.dbg_status(f"Paused at line {line}" + (f" in {func}" if func != "<module>" else ""))
        v = self.dbg_txt
        top = v.yview()[0]
        v.config(state="normal")
        v.delete("1.0", "end")
        if m.get("exc"):
            v.insert("end", "\u26A0 " + m["exc"] + "\n\n", "exc")
        v.insert("end", "Call stack\n", "h")
        for i, (p, ln, fn) in enumerate(stack):
            tag = f"stk{i}"
            label = f"  {fn if fn != '<module>' else 'main program'}   {os.path.basename(p)}:{ln}\n"
            v.insert("end", label, (tag, "cur") if i == sel else (tag,))
            v.tag_bind(tag, "<Button-1>", lambda e, i=i: self.dbg_select(i))
            v.tag_configure(tag)
        for title, kind, rows in (("Variables", "l", m.get("locals") or []), ("Globals", "g", m.get("globals") or [])):
            if not rows:
                continue
            v.insert("end", "\n" + title + "   ", "h")
            v.insert("end", "(click a name to inspect it and see its history)\n", "dim")
            for j, (name, typ, val) in enumerate(rows):
                tag = f"var{kind}{j}"
                was = self.dbg_changed(m, name, kind) if m.get("frame", 0) == 0 or kind == "g" else None
                v.insert("end", "  " + ("\u25CF " if was is not None else "  "), ("chg",) if was is not None else ())
                v.insert("end", name, ("n", tag))
                v.insert("end", " = ", "dim")
                v.insert("end", val, "val")
                v.insert("end", "   " + typ, "dim")
                if was:
                    v.insert("end", "   was " + (was if len(was) < 40 else was[:37] + "..."), "dim")
                elif was == "":
                    v.insert("end", "   new", "dim")
                v.insert("end", "\n")
                v.tag_bind(tag, "<Button-1>", lambda e, n=name, k=kind: self.open_inspector(n, k))
        v.insert("end", "\nWatch", "h")
        v.insert("end", "   (type an expression below; click \u2715 to remove one)\n", "dim")
        for i, (expr, val) in enumerate(m.get("watch") or []):
            tag, rm = f"wch{i}", f"wrm{i}"
            bad = val.startswith("<") and "Error" in val
            v.insert("end", "  \u2715 ", ("dim", rm))
            v.insert("end", expr, ("n", tag))
            v.insert("end", " = ", "dim")
            v.insert("end", val + "\n", "err" if bad else "val")
            v.tag_bind(rm, "<Button-1>", lambda e, i=i: self.remove_watch(i))
            v.tag_bind(tag, "<Button-1>", lambda e, x=expr: self.open_inspector(x, "w"))
        bl = self.bp_summary()
        if bl:
            v.insert("end", "\nBreakpoints", "h")
            v.insert("end", "   (click to jump; right-click the line numbers to edit)\n", "dim")
            for i, (d, ln, info) in enumerate(bl):
                tag = f"bpl{i}"
                name = os.path.basename(d.path) if d.path else "main.py"
                v.insert("end", f"  {name}:{ln}", ("n", tag))
                if info.get("cond"):
                    v.insert("end", "   if " + info["cond"], "val")
                if info.get("log"):
                    v.insert("end", "   prints " + info["log"], "log")
                v.insert("end", "\n")
                v.tag_bind(tag, "<Button-1>", lambda e, d=d, ln=ln: self.bp_jump(d, ln))
        v.config(state="disabled")
        v.yview_moveto(top)
        self.dbg_btns_state()

    def bp_summary(self):
        out = []
        for d in self.docs:
            extra = self.bp_extra(d)
            for ln in self.bp_lines(d):
                out.append((d, ln, extra.get(ln, {})))
        return out[:40]

    def bp_jump(self, d, ln):
        if d is not self.doc:
            self.switch_to(d)
        self.goto_line(ln)

    # ---- inspector window (expandable tree + full value + history)
    def open_inspector(self, name, kind):
        if not self.dbg_paused:
            return
        if self.insp is None or not self.insp["win"].winfo_exists():
            self.build_inspector()
        i = self.insp
        i["name"], i["kind"] = name, kind
        i["win"].title(f"Inspect {name}")
        i["win"].deiconify()
        i["win"].lift()
        self.insp_load_root()

    def build_inspector(self):
        fam = self.ui_font.actual("family")
        w = tk.Toplevel(self.root)
        w.configure(bg=C["bg"])
        w.geometry("680x660+140+80")
        st = ttk.Style(w)
        st.configure("Insp.Treeview", background=C["step_in"], fieldbackground=C["step_in"], foreground=C["vars_fg"],
                     borderwidth=0, rowheight=24, font=self.font)
        st.map("Insp.Treeview", background=[("selected", C["sel"])], foreground=[("selected", C["text"])])
        st.configure("Insp.Treeview.Heading", background=C["chrome"], foreground=C["dim"], relief="flat")
        head = tk.Label(w, text="", bg=C["bg"], fg=C["text"], font=(fam, 11, "bold"), anchor="w", padx=12, pady=8)
        head.pack(fill="x")
        tree = ttk.Treeview(w, columns=("value", "type"), style="Insp.Treeview", selectmode="browse", height=12)
        tree.heading("#0", text="Name")
        tree.heading("value", text="Value")
        tree.heading("type", text="Type")
        tree.column("#0", width=200, stretch=False)
        tree.column("value", width=300)
        tree.column("type", width=90, stretch=False)
        tree.pack(fill="both", expand=True, padx=12)
        tk.Label(w, text="Full value", bg=C["bg"], fg=C["dim"], font=(fam, 9), anchor="w", padx=12).pack(fill="x", pady=(8, 0))
        full = tk.Text(w, height=5, wrap="word", bg=C["step_in"], fg=C["vars_fg"], bd=0, highlightthickness=0,
                       padx=8, pady=6, font=self.font, state="disabled")
        full.pack(fill="x", padx=12)
        tk.Label(w, text="History (oldest first)", bg=C["bg"], fg=C["dim"], font=(fam, 9), anchor="w", padx=12).pack(fill="x", pady=(8, 0))
        hist = tk.Text(w, height=6, wrap="none", bg=C["step_in"], fg=C["vars_fg"], bd=0, highlightthickness=0,
                       padx=8, pady=6, font=self.font, state="disabled")
        hist.pack(fill="x", padx=12, pady=(0, 12))
        self.insp = {"win": w, "tree": tree, "head": head, "full": full, "hist": hist, "nodes": {}, "name": "", "kind": "l"}
        tree.bind("<<TreeviewOpen>>", self.insp_open)
        tree.bind("<<TreeviewSelect>>", self.insp_select)
        w.bind("<Escape>", lambda e: w.destroy())

    def insp_load_root(self):
        i = self.insp
        i["tree"].delete(*i["tree"].get_children())
        i["nodes"] = {}
        i["pending"] = {}
        self.insp_req("", i["name"])
        self.insp_history()

    def insp_req(self, parent, expr):
        i = self.insp
        i["pending"][expr] = parent
        self.dbg_send({"cmd": "inspect", "expr": expr})

    def insp_refresh_roots(self):
        i = self.insp
        if i is None or not i["win"].winfo_exists() or not i["name"]:
            return
        if i["win"].state() == "withdrawn":
            return
        self.insp_load_root()

    def insp_event(self, m):
        i = self.insp
        if i is None or not i["win"].winfo_exists():
            return
        expr = m.get("expr")
        parent = i.get("pending", {}).pop(expr, None)
        if parent is None:
            return
        tree = i["tree"]
        if m.get("error"):
            if parent == "":
                i["head"].config(text=f"{i['name']}: {m['error']}")
            return
        if parent == "":
            n = f", {m['len']} items" if m.get("len") is not None else ""
            i["head"].config(text=f"{i['name']}   ({m['type']}{n})")
            i["full_text"] = m.get("full", "")
            self.insp_show_full(m.get("full", ""))
            parent_iid = ""
        else:
            parent_iid = parent
            for c in tree.get_children(parent_iid):
                if c.endswith("dummy"):
                    tree.delete(c)
        for label, cexpr, typ, val, exp in m.get("children", []):
            iid = tree.insert(parent_iid, "end", text=label, values=(val, typ))
            i["nodes"][iid] = cexpr
            if exp:
                tree.insert(iid, "end", iid=iid + "dummy", text="\u2026")
        if m.get("more"):
            tree.insert(parent_iid, "end", text=f"\u2026 {m['more']} more not shown", values=("", ""))

    def insp_open(self, e):
        i = self.insp
        tree = i["tree"]
        iid = tree.focus()
        kids = tree.get_children(iid)
        if iid in i["nodes"] and kids and kids[0].endswith("dummy"):
            self.insp_req(iid, i["nodes"][iid])

    def insp_select(self, e):
        i = self.insp
        sel = i["tree"].selection()
        if not sel:
            return
        item = sel[0]
        if item in i["nodes"]:
            vals = i["tree"].item(item, "values")
            self.insp_show_full(vals[0] if vals else "")

    def insp_show_full(self, text):
        f = self.insp["full"]
        f.config(state="normal")
        f.delete("1.0", "end")
        f.insert("end", text)
        f.config(state="disabled")

    def insp_history(self):
        i = self.insp
        m = self.dbg_data or {}
        name, kind = i["name"], i["kind"]
        if kind == "w":
            rows = []
        else:
            key = ((self.dbg_scope(m) if kind == "l" else "<globals>"), name)
            rows = self.dbg_hist.get(key) or []
        h = i["hist"]
        h.config(state="normal")
        h.delete("1.0", "end")
        if not rows:
            h.insert("end", "No earlier values recorded." if kind != "w" else "History is kept for variables, not watch expressions.")
        for n, val in rows:
            h.insert("end", f"pause {n}:  {val}\n")
        h.config(state="disabled")

    def dbg_exc_refresh(self):
        b = getattr(self, "dbg_exc_btn", None)
        if b is not None:
            names = {"off": "never", "uncaught": "unhandled errors", "all": "every error"}
            b.config(text="Stop on: " + names.get(self.exc_mode, ""))

    def dbg_exc_cycle(self, e=None):
        order = ["uncaught", "all", "off"]
        nxt = order[(order.index(self.exc_mode) + 1) % 3] if self.exc_mode in order else "uncaught"
        self.set_exc_mode(nxt)

    def dbg_status(self, text):
        if self.dbg_lbl is not None:
            self.dbg_lbl.config(text=text)

    def dbg_btns_state(self):
        st = "normal" if self.dbg_paused else "disabled"
        for b in self.dbg_btn_list:
            b.config(state=st)

    def add_watch(self, e=None):
        s = self.dbg_entry.get().strip()
        if s and s not in self.watches:
            self.watches.append(s)
        self.dbg_entry.delete(0, "end")
        if self.dbg_paused:
            self.dbg_send({"cmd": "watch", "watches": list(self.watches)})

    def remove_watch(self, i):
        if 0 <= i < len(self.watches):
            del self.watches[i]
            if self.dbg_paused:
                self.dbg_send({"cmd": "watch", "watches": list(self.watches)})

    def build_debug_panel(self, right):
        fam = self.ui_font.actual("family")
        df = tk.Frame(right, bg=C["step_bg"])
        self.dbg_frame = df
        row = tk.Frame(df, bg=C["step_bg"], padx=10, pady=8)
        row.pack(fill="x")
        self.dbg_lbl = tk.Label(row, text="", bg=C["step_bg"], fg=C["amber"], font=(fam, 10, "bold"), anchor="w")
        self.dbg_lbl.pack(side="left")
        self.dbg_btn_list = []
        for txt, cmd in (("Stop", None), ("To cursor", "to"), ("Out", "out"), ("Into", "into"), ("Over", "over"), ("Continue", "continue")):
            if cmd is None:
                b = tk.Button(row, text=txt, command=self.stop, bd=0, relief="flat", padx=10, pady=3,
                              bg=C["step_btn"], fg=C["step_btn_fg"], activebackground=C["step_btn_act"],
                              activeforeground=C["step_btn_fg"], cursor="hand2", font=(fam, 9))
            else:
                b = tk.Button(row, text=txt, command=(self.run_to_cursor if cmd == "to" else (lambda c=cmd: self.dbg_step(c))), bd=0, relief="flat", padx=10,
                              pady=3, bg=C["step_btn"], fg=C["step_btn_fg"], activebackground=C["step_btn_act"],
                              activeforeground=C["step_btn_fg"], cursor="hand2", font=(fam, 9),
                              disabledforeground=C["disabled"])
                self.dbg_btn_list.append(b)
            b.pack(side="right", padx=(4, 0))
        sc = ttk.Scrollbar(df, orient="vertical", style="Dark.Vertical.TScrollbar")
        txt = tk.Text(df, height=16, wrap="none", state="disabled", font=self.font, bg=C["step_in"], fg=C["vars_fg"],
                      bd=0, highlightthickness=0, padx=10, pady=6, cursor="arrow", yscrollcommand=sc.set,
                      selectbackground=C["sel"])
        sc.config(command=txt.yview)
        ent_row = tk.Frame(df, bg=C["step_bg"], padx=10, pady=6)
        ent_row.pack(side="bottom", fill="x")
        self.dbg_exc_btn = tk.Label(ent_row, text="", bg=C["step_bg"], fg=C["dim"], font=self.ui_font, cursor="hand2", padx=8)
        self.dbg_exc_btn.pack(side="right")
        self.dbg_exc_btn.bind("<Button-1>", self.dbg_exc_cycle)
        self.dbg_exc_refresh()
        tk.Label(ent_row, text="Watch", bg=C["step_bg"], fg=C["dim"], font=self.ui_font).pack(side="left", padx=(0, 8))
        self.dbg_entry = tk.Entry(ent_row, bg=C["bg"], fg=C["outfg"], insertbackground=C["caret_col"], relief="flat",
                                  font=self.font)
        self.dbg_entry.pack(side="left", fill="x", expand=True, ipady=3)
        self.dbg_entry.bind("<Return>", self.add_watch)
        sc.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)
        txt.tag_configure("h", foreground=C["vars_h"], font=self.font_bold())
        txt.tag_configure("n", foreground=SYN["v"])
        txt.tag_configure("val", foreground=SYN["s"])
        txt.tag_configure("dim", foreground=C["vars_dim"])
        txt.tag_configure("err", foreground=C["o_err"])
        txt.tag_configure("cur", background=C["stepline"])
        txt.tag_configure("exc", foreground=C["o_err"], font=self.font_bold())
        txt.tag_configure("chg", foreground=C["amber"])
        txt.tag_configure("log", foreground=C["cyan"])
        self.dbg_txt = txt

    def dbg_end(self):
        was = self.dbg_on
        self.dbg_on = False
        self.dbg_paused = False
        self.dbg_data = None
        c, self.dbg_conn = self.dbg_conn, None
        if c is not None:
            try:
                c.close()
            except OSError:
                pass
        if was:
            self.clear_dbg_line()
            try:
                self.dbg_frame.pack_forget()
            except tk.TclError:
                pass

    def show_debug_panel(self):
        self.dbg_hist = {}
        self.dbg_n = 0
        self.dbg_frame.pack(side="top", fill="x", after=self._head)
        self.dbg_txt.config(state="normal")
        self.dbg_txt.delete("1.0", "end")
        self.dbg_txt.config(state="disabled")
        self.dbg_status("Starting\u2026")
        self.dbg_btns_state()
        self.show_pane("out")

    # ---- console
    def build_console(self, right):
        cf = tk.Frame(right, bg=C["term"])
        self.con_frame = cf
        row = tk.Frame(cf, bg=C["chrome"], padx=10, pady=8)
        row.pack(side="bottom", fill="x")
        tk.Label(row, text=">>>", bg=C["chrome"], fg=C["cyan"], font=self.font).pack(side="left", padx=(0, 8))
        for txt, fn in (("Restart", self.con_restart), ("Load this file", self.con_load), ("Clear", self.con_clear)):
            b = tk.Label(row, text=txt, bg=C["chrome"], fg=C["dim"], font=self.ui_font, padx=8, cursor="hand2")
            b.pack(side="right")
            b.bind("<Button-1>", lambda e, fn=fn: fn())
            b.bind("<Enter>", lambda e, b=b: b.config(fg=C["text"]))
            b.bind("<Leave>", lambda e, b=b: b.config(fg=C["dim"]))
        self.con_entry = tk.Entry(row, bg=C["bg"], fg=C["outfg"], insertbackground=C["caret_col"], relief="flat",
                                  font=self.font)
        self.con_entry.pack(side="left", fill="x", expand=True, ipady=4)
        self.con_entry.bind("<Return>", self.con_send)
        self.con_entry.bind("<Up>", lambda e: self.con_history(-1))
        self.con_entry.bind("<Down>", lambda e: self.con_history(1))
        self.con_entry.bind("<Control-l>", lambda e: (self.con_clear(), "break")[1])
        sc = ttk.Scrollbar(cf, orient="vertical", style="Dark.Vertical.TScrollbar")
        sc.pack(side="right", fill="y")
        t = tk.Text(cf, wrap="char", state="disabled", font=self.font, bg=C["term"], fg=C["outfg"], bd=0,
                    highlightthickness=0, padx=12, pady=8, selectbackground=C["sel"], cursor="arrow",
                    yscrollcommand=sc.set)
        sc.config(command=t.yview)
        t.pack(side="left", fill="both", expand=True)
        t.tag_configure("err", foreground=C["o_err"])
        t.tag_configure("in", foreground=C["cyan"])
        t.tag_configure("meta", foreground=C["o_meta"])
        self.con = t

    def con_write(self, tag, s):
        t = self.con
        t.config(state="normal")
        t.insert("end", s, tag)
        t.see("end")
        t.config(state="disabled")

    def con_start(self):
        p = self.con_proc
        if p is not None and p.poll() is None:
            return
        if self._det.is_alive():
            self._det.join()
        py = self.run_python() or self.py
        if not py:
            self.con_write("err", "Python was not found.\n")
            return
        if self.tmpdir is None:
            self.tmpdir = tempfile.mkdtemp(prefix="pyide_")
        runner = os.path.join(self.tmpdir, "pyide_console.py")
        with open(runner, "w", encoding="utf-8", newline="\n") as f:
            f.write(REPL_SRC)
        cwd = self.project or (os.path.dirname(self.path) if self.path else os.path.expanduser("~"))
        self.crid += 1
        rid = self.crid
        try:
            p = subprocess.Popen([py, "-u", runner], cwd=cwd, env=self.child_env(),
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except OSError as ex:
            self.con_write("err", f"Could not start Python: {ex}\n")
            return
        self.con_proc = p
        a = threading.Thread(target=pump, args=(p.stdout, "con_out", self.q, rid), daemon=True)
        b = threading.Thread(target=pump, args=(p.stderr, "con_err", self.q, rid), daemon=True)
        a.start()
        b.start()

        def waiter():
            a.join()
            b.join()
            self.q.put((rid, "con_done", p.wait()))
        threading.Thread(target=waiter, daemon=True).start()

    def con_stop(self):
        p = self.con_proc
        self.crid += 1
        if p is not None and p.poll() is None:
            try:
                p.kill()
            except OSError:
                pass
        self.con_proc = None

    def con_restart(self):
        self.con_stop()
        self.con_clear()
        self.con_start()

    def con_clear(self):
        self.con.config(state="normal")
        self.con.delete("1.0", "end")
        self.con.config(state="disabled")

    def con_event(self, rid, kind, payload):
        if rid != self.crid:
            return
        if kind == "con_out":
            self.con_write("", payload)
        elif kind == "con_err":
            self.con_write("err", payload)
        elif kind == "con_done":
            self.con_write("meta", "\n[console closed. Press Restart to start a new one]\n")
            self.con_proc = None

    def con_send_line(self, line):
        p = self.con_proc
        if p is None or p.poll() is not None:
            self.con_start()
            p = self.con_proc
            if p is None:
                return
        self.con_write("in", line + "\n")
        try:
            p.stdin.write((line + "\n").encode("utf-8"))
            p.stdin.flush()
        except (OSError, ValueError):
            pass

    def con_send(self, e=None):
        line = self.con_entry.get()
        self.con_entry.delete(0, "end")
        if line.strip() and (not self.con_hist or self.con_hist[-1] != line):
            self.con_hist.append(line)
        self.con_hi = len(self.con_hist)
        self.con_send_line(line)
        return "break"

    def con_history(self, step):
        if not self.con_hist:
            return "break"
        self.con_hi = max(0, min(len(self.con_hist), self.con_hi + step))
        self.con_entry.delete(0, "end")
        if self.con_hi < len(self.con_hist):
            self.con_entry.insert(0, self.con_hist[self.con_hi])
        return "break"

    def con_load(self):
        if not self.path:
            messagebox.showinfo(APP, "Save the file first, then it can be loaded into the console.")
            return
        if self.dirty and not self.save():
            return
        self.show_pane("con")
        self.con_send_line(f"globals().update(__import__('runpy').run_path({self.path!r}))")

    # ---- packages and virtual environments
    def side_event(self, kind, payload):
        if kind == "pkg_done":
            token, ok, text = payload
            cb = self._pkg_cbs.pop(token, None)
            if cb:
                cb(ok, text)

    def run_tool(self, args, cb, cwd=None):
        """Run `python -m ...` in the background and call cb(ok, text) on the main thread when it ends."""
        py = self.run_python() or self.py
        if not py:
            cb(False, "Python was not found.")
            return
        self._pkg_n += 1
        token = self._pkg_n
        self._pkg_cbs[token] = cb

        def work():
            try:
                r = subprocess.run([py] + args, cwd=cwd, env=self.child_env(), capture_output=True, timeout=600,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                text = (r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace"))
                self.q.put((0, "pkg_done", (token, r.returncode == 0, text)))
            except (OSError, subprocess.SubprocessError) as ex:
                self.q.put((0, "pkg_done", (token, False, str(ex))))
        threading.Thread(target=work, daemon=True).start()

    def create_venv(self):
        if not self.project:
            messagebox.showinfo(APP, "Open a project folder first (Project > Open folder).")
            return
        if venv_python(self.project):
            messagebox.showinfo(APP, "This project already has a virtual environment (.venv).")
            return
        if self.py and self.py_version.endswith("(bundled)"):
            messagebox.showinfo(APP, "The Python that comes with PyIDE cannot make virtual environments. "
                                     "Install Python from python.org and restart PyIDE.")
            return
        self.st_problem.config(text="Creating the virtual environment\u2026")

        def done(ok, text):
            if ok:
                self.st_problem.config(text="Virtual environment created. PyIDE now runs this project with it")
                self.refresh_tree()
                self.expanded.discard(os.path.join(self.project, ".venv"))
            else:
                messagebox.showerror(APP, "Could not create the environment:\n\n" + text[-800:])
        self.run_tool(["-m", "venv", os.path.join(self.project, ".venv")], done)

    def open_packages(self):
        if self._pkg_win is not None:
            try:
                self._pkg_win.lift()
                return
            except tk.TclError:
                self._pkg_win = None
        r = self.root
        win = tk.Toplevel(r)
        self._pkg_win = win
        win.title("Packages")
        win.configure(bg=C["bg"])
        win.transient(r)
        w, h = 560, 540
        win.geometry(f"{w}x{h}+{r.winfo_rootx() + 80}+{r.winfo_rooty() + 50}")
        fam = self.ui_font.actual("family")
        py = self.run_python() or self.py or "not found"
        env = "this project's virtual environment" if (self.project and venv_python(self.project) == py) \
            else "the main Python"
        tk.Label(win, text="Packages", bg=C["bg"], fg=C["text"], font=(fam, 15, "bold"), anchor="w").pack(
            fill="x", padx=20, pady=(16, 0))
        tk.Label(win, text=f"Showing {env}", bg=C["bg"], fg=C["dim"], font=self.ui_font, anchor="w").pack(
            fill="x", padx=20, pady=(0, 8))
        status = tk.Label(win, text="Loading\u2026", bg=C["bg"], fg=C["dim"], font=self.ui_font, anchor="w")
        status.pack(side="bottom", fill="x", padx=20, pady=(0, 12))
        foot = tk.Frame(win, bg=C["bg"])
        foot.pack(side="bottom", fill="x", padx=20, pady=8)
        row = tk.Frame(win, bg=C["bg"])
        row.pack(side="bottom", fill="x", padx=20)
        sc = ttk.Scrollbar(win, orient="vertical", style="Dark.Vertical.TScrollbar")
        sc.pack(side="right", fill="y", padx=(0, 6), pady=(0, 8))
        lb = tk.Listbox(win, bg=C["panel"], fg=C["text"], selectbackground=C["sel"], selectforeground=C["sel_fg"],
                        activestyle="none", bd=0, highlightthickness=0, font=self.font, exportselection=False,
                        yscrollcommand=sc.set)
        sc.config(command=lb.yview)
        lb.pack(fill="both", expand=True, padx=(20, 0), pady=(0, 8))
        ent = tk.Entry(row, bg=C["panel"], fg=C["text"], insertbackground=C["caret_col"], relief="flat",
                       font=(fam, 11), highlightthickness=1, highlightbackground=C["line"], highlightcolor=C["accent"])
        ent.pack(side="left", fill="x", expand=True, ipady=5)
        names = []

        def btn(parent, text, fn, main=False):
            b = tk.Button(parent, text=text, command=fn, bd=0, relief="flat", padx=14, pady=6, cursor="hand2",
                          bg=C["run"] if main else C["btn"], fg="#fff" if main else C["text"],
                          activebackground=C["run_hi"] if main else C["btn_act"],
                          activeforeground="#fff" if main else C["text"], font=(fam, 10, "bold" if main else "normal"))
            return b

        def load():
            status.config(text="Loading\u2026")

            def got(ok, text):
                lb.delete(0, "end")
                names.clear()
                if not ok:
                    status.config(text="pip is not available for this Python." if "No module named pip" in text
                                  else "Could not read the package list.")
                    return
                for n, v in parse_pip_list(text[text.find("["):]):
                    names.append(n)
                    lb.insert("end", f"  {n}   {v}")
                status.config(text=f"{len(names)} packages installed")
            self.run_tool(["-m", "pip", "list", "--format=json", "--disable-pip-version-check"], got)

        def install(e=None):
            pkg = ent.get().strip()
            if not pkg:
                return
            status.config(text=f"Installing {pkg}\u2026")

            def done(ok, text):
                status.config(text=f"Installed {pkg}." if ok else "Install failed: " + text.strip().splitlines()[-1][:120]
                              if text.strip() else "Install failed.")
                if ok:
                    ent.delete(0, "end")
                    load()
            self.run_tool(["-m", "pip", "install", pkg, "--disable-pip-version-check"], done)

        def uninstall():
            s = lb.curselection()
            if not s:
                return
            pkg = names[s[0]]
            if not messagebox.askyesno(APP, f"Uninstall {pkg}?", parent=win):
                return
            status.config(text=f"Removing {pkg}\u2026")

            def done(ok, text):
                status.config(text=f"Removed {pkg}." if ok else "Could not remove it.")
                load()
            self.run_tool(["-m", "pip", "uninstall", "-y", pkg], done)

        def freeze():
            if not self.project:
                messagebox.showinfo(APP, "Open a project folder first. The file is saved inside it.", parent=win)
                return

            def done(ok, text):
                if not ok:
                    status.config(text="Could not list the packages.")
                    return
                p = os.path.join(self.project, "requirements.txt")
                try:
                    with open(p, "w", encoding="utf-8", newline="\n") as f:
                        f.write(text)
                    status.config(text="Saved requirements.txt in the project folder.")
                    self.refresh_tree()
                except OSError as ex:
                    status.config(text=f"Could not save: {ex}")
            self.run_tool(["-m", "pip", "freeze", "--disable-pip-version-check"], done)

        def close(e=None):
            self._pkg_win = None
            try:
                win.destroy()
            except tk.TclError:
                pass
        btn(row, "Install", install, True).pack(side="left", padx=(8, 0))
        btn(foot, "Uninstall selected", uninstall).pack(side="left")
        btn(foot, "Save requirements.txt", freeze).pack(side="left", padx=8)
        btn(foot, "Refresh", load).pack(side="right")
        ent.bind("<Return>", install)
        win.bind("<Escape>", close)
        win.protocol("WM_DELETE_WINDOW", close)
        ent.focus_set()
        load()

    # ---- smarter code help
    def update_lint_label(self):
        n = len(self.text.tag_ranges("unused")) // 2
        self.st_lint.config(text=f"{n} unused" if n else "")

    def mark_unused(self):
        t = self.text
        t.tag_remove("unused", "1.0", "end")
        if self.settings.get("lint", True) and (not self.path or self.path.lower().endswith((".py", ".pyw"))):
            for d in lint_source(self._diag_src or self.get_src()):
                t.tag_add("unused", f"{d['line']}.{d['col']}", f"{d['line']}.{d['end_col']}")
        self.update_lint_label()

    def show_lint(self):
        t = self.text
        rng = t.tag_ranges("unused")
        items = []
        for i in range(0, len(rng), 2):
            word = t.get(rng[i], rng[i + 1])
            line = int(str(rng[i]).split(".")[0])
            items.append((f"'{word}' is not used", f"line {line}", lambda line=line: self.goto_line(line)))
        if items:
            self.open_palette(items)

    def remove_imports(self):
        old = self.get_src()
        new = remove_unused_imports(old)
        if new == old:
            self.st_problem.config(text="No unused imports")
            return
        self.replace_buffer(old, new)
        self.st_problem.config(text="Removed the unused imports")

    def toggle_format_on_save(self):
        self.settings["format_on_save"] = bool(self.fos_var.get())
        save_settings(self.settings)

    def format_code(self, quiet=False):
        old = self.get_src()
        new, status = format_source(old + "\n")
        new = new.rstrip("\n")
        if status == "syntax":
            self.st_problem.config(text="Fix the error first, then format")
        elif status == "unsafe":
            self.st_problem.config(text="Could not format this safely, so nothing was changed")
        elif new == old:
            self.st_problem.config(text="Already tidy")
        else:
            self.replace_buffer(old, new)
            self.st_problem.config(text="Formatted (Ctrl+Z undoes it)")


    def word_at_cursor(self):
        t = self.text
        w = t.get("insert wordstart", "insert wordend").strip()
        return w if re.fullmatch(r"[A-Za-z_]\w*", w) else ""

    def rename_symbol(self):
        old = self.word_at_cursor()
        if not old:
            self.st_problem.config(text="Put the cursor on a name first")
            return
        new = simpledialog.askstring(APP, f"Rename '{old}' everywhere to:", parent=self.root, initialvalue=old)
        if not new or new == old:
            return
        new = new.strip()
        if not valid_name(new):
            messagebox.showerror(APP, f"'{new}' is not a valid name.")
            return
        plan = []                                    # (kind, doc or path, new source, count)
        seen = set()
        for d in self.docs:
            src = d.text.get("1.0", "end-1c")
            out, n = rename_in_source(src, old, new)
            if n:
                plan.append(("doc", d, out, n))
            if d.path:
                seen.add(os.path.normcase(os.path.abspath(d.path)))
        if self.project:
            for rel in project_files(self.project):
                p = os.path.join(self.project, rel)
                if not rel.endswith(".py") or os.path.normcase(p) in seen:
                    continue
                try:
                    with open(p, encoding="utf-8") as f:
                        src = f.read()
                except (OSError, UnicodeDecodeError):
                    continue
                out, n = rename_in_source(src.replace("\r\n", "\n"), old, new)
                if n:
                    plan.append(("file", p, out, n))
        total = sum(x[3] for x in plan)
        if not total:
            self.st_problem.config(text=f"'{old}' was not found")
            return
        names = []
        for kind, target, _o, n in plan[:8]:
            names.append(f"  {self.doc_name(target) if kind == 'doc' else os.path.relpath(target, self.project)}: {n}")
        if not messagebox.askyesno(APP, f"Rename {total} place{'s' if total != 1 else ''} from '{old}' to '{new}'?\n\n"
                                        + "\n".join(names) + ("\n  \u2026" if len(plan) > 8 else "")
                                        + "\n\nIt renames every name that matches, including attributes with the "
                                          "same name (like obj." + old + "). Files that are not open are saved straight away."):
            return
        here = self.doc
        for kind, target, out, _n in plan:
            if kind == "doc":
                self.switch_to(target)
                self.replace_buffer(self.get_src(), out)
            else:
                try:
                    with open(target, "w", encoding="utf-8", newline="\n") as f:
                        f.write(out)
                except OSError as ex:
                    messagebox.showerror(APP, f"Could not save {target}:\n{ex}")
        if here in self.docs:
            self.switch_to(here)
        self.st_problem.config(text=f"Renamed {total} place{'s' if total != 1 else ''}")

    def explain_code(self):
        t = self.text
        la = lb = None
        scope = "the whole file"
        try:
            la = int(t.index("sel.first").split(".")[0])
            lb = int(t.index("sel.last").split(".")[0])
            scope = f"lines {la}-{lb}" if la != lb else f"line {la}"
        except tk.TclError:
            pass
        src = self.get_src()
        rows = explain_source(src, la, lb)
        if not rows:
            self.st_problem.config(text="Nothing to explain yet. Fix the error first or select some code")
            return
        r = self.root
        win = tk.Toplevel(r)
        win.title("Explain this code")
        win.configure(bg=C["bg"])
        win.transient(r)
        w, h = 760, 560
        win.geometry(f"{w}x{h}+{r.winfo_rootx() + 70}+{r.winfo_rooty() + 40}")
        fam = self.ui_font.actual("family")
        tk.Label(win, text="Explain this code", bg=C["bg"], fg=C["text"], font=(fam, 15, "bold"), anchor="w").pack(
            fill="x", padx=22, pady=(16, 0))
        tk.Label(win, text=f"A plain-language walk through {scope}. Click a line to jump to it.", bg=C["bg"],
                 fg=C["dim"], font=self.ui_font, anchor="w").pack(fill="x", padx=22, pady=(0, 8))
        foot = tk.Frame(win, bg=C["bg"])
        foot.pack(side="bottom", fill="x", padx=22, pady=10)
        sc = ttk.Scrollbar(win, orient="vertical", style="Dark.Vertical.TScrollbar")
        sc.pack(side="right", fill="y", padx=(0, 6), pady=(0, 6))
        box = tk.Text(win, wrap="word", font=(fam, 11), bg=C["panel"], fg=C["text"], bd=0, highlightthickness=0,
                      padx=16, pady=12, spacing1=3, spacing3=3, cursor="arrow", selectbackground=C["sel"],
                      yscrollcommand=sc.set)
        sc.config(command=box.yview)
        box.pack(fill="both", expand=True, padx=(22, 0), pady=(0, 6))
        box.tag_configure("ln", foreground=C["gutter"], font=(fam, 10, "bold"))
        box.tag_configure("hint", foreground=C["dim"])
        lines = []
        for i, (ln, depth, text) in enumerate(rows):
            tag = f"x{i}"
            box.insert("end", f"{ln:>4}  ", ("ln", tag))
            box.insert("end", "\u2003" * depth + text + "\n", tag)
            box.tag_bind(tag, "<Button-1>", lambda e, ln=ln: (self.goto_line(ln), self.text.focus_set()))
            lines.append(f"Line {ln}: " + "  " * depth + text)
        if len(rows) >= 400:
            box.insert("end", "\nShowing the first 400 steps. Select less code to see the rest.\n", "hint")
        box.config(state="disabled")

        def copy():
            self.root.clipboard_clear()
            self.root.clipboard_append("\n".join(lines))
        tk.Button(foot, text="Copy", command=copy, bd=0, relief="flat", padx=14, pady=6, bg=C["btn"], fg=C["text"],
                  activebackground=C["btn_act"], activeforeground=C["text"], cursor="hand2",
                  font=(fam, 10)).pack(side="left")
        tk.Button(foot, text="Close", command=win.destroy, bd=0, relief="flat", padx=14, pady=6, bg=C["btn"],
                  fg=C["text"], activebackground=C["btn_act"], activeforeground=C["text"], cursor="hand2",
                  font=(fam, 10)).pack(side="right")
        win.bind("<Escape>", lambda e: win.destroy())

    # ================================================================ 1.6.1: Learn Python
    def open_learn(self, tab="practice"):
        r = self.root
        old = getattr(self, "_learn_win", None)
        if old is not None:
            try:
                old.destroy()
            except tk.TclError:
                pass
        fam = self.ui_font.actual("family")
        win = tk.Toplevel(r)
        self._learn_win = win
        win.title("Learn Python")
        win.configure(bg=C["bg"])
        win.transient(r)
        win.geometry(f"1000x700+{r.winfo_rootx() + 40}+{r.winfo_rooty() + 20}")
        win.bind("<Escape>", lambda e: win.destroy())
        done = set(self.settings.get("learn_done", []))
        st = {"tab": None, "i": 0, "busy": False, "q": queue.Queue()}

        def mark_done(key):
            if key not in done:
                done.add(key)
                self.settings["learn_done"] = sorted(done)
                save_settings(self.settings)

        def button(parent, text, cmd, main=False):
            return tk.Button(parent, text=text, command=cmd, bd=0, relief="flat", padx=14, pady=6, cursor="hand2",
                             bg=C["run"] if main else C["btn"], fg="#fff" if main else C["text"],
                             activebackground=C["btn_act"], activeforeground=C["text"], font=(fam, 10, "bold" if main else "normal"))

        def ro(parent, height, bg=None, font=None):
            t = tk.Text(parent, wrap="word", height=height, bd=0, highlightthickness=0, padx=12, pady=8,
                        bg=bg or C["panel"], fg=C["text"], font=font or (fam, 10), spacing1=2, spacing3=2,
                        selectbackground=C["sel"], cursor="arrow")
            t.tag_configure("h", font=(fam, 10, "bold"), foreground=C["accent"])
            t.tag_configure("ok", foreground=C["run"])
            t.tag_configure("bad", foreground=C["err"])
            t.tag_configure("dim", foreground=C["dim"])
            t.tag_configure("code", font=self.font)
            t.config(state="disabled")
            return t

        def put(t, parts):
            t.config(state="normal")
            t.delete("1.0", "end")
            for text, tag in parts:
                t.insert("end", text, tag)
            t.config(state="disabled")

        def codebox(parent, height, text, editable=True):
            f = tk.Frame(parent, bg=C["line"])
            t = tk.Text(f, wrap="none", height=height, bd=0, highlightthickness=0, padx=12, pady=8, undo=True,
                        bg=C["bg"], fg=C["text"], insertbackground=C["caret_col"], font=self.font,
                        selectbackground=C["sel"], tabs=(self.font.measure("    "),))
            t.pack(fill="both", expand=True, padx=1, pady=1)
            t.insert("1.0", text)
            if not editable:
                t.config(state="disabled")
            return f, t

        def work(fn, cb):
            if st["busy"]:
                return
            st["busy"] = True

            def run():
                try:
                    st["q"].put((cb, fn()))
                except Exception as e:
                    st["q"].put((cb, e))
            threading.Thread(target=run, daemon=True).start()

            def poll():
                try:
                    cb2, val = st["q"].get_nowait()
                except queue.Empty:
                    if win.winfo_exists():
                        win.after(80, poll)
                    return
                st["busy"] = False
                if win.winfo_exists():
                    cb2(val)
            win.after(80, poll)

        head = tk.Frame(win, bg=C["chrome"])
        head.pack(fill="x")
        tk.Label(head, text="Learn Python", bg=C["chrome"], fg=C["text"], font=(fam, 13, "bold"), padx=16,
                 pady=10).pack(side="left")
        body = tk.Frame(win, bg=C["bg"])
        tabs = {}

        def clear():
            for w in body.winfo_children():
                w.destroy()

        def two_pane(labels, select, start=0):
            left = tk.Frame(body, bg=C["chrome"], width=290)
            left.pack(side="left", fill="y")
            left.pack_propagate(False)
            lb = tk.Listbox(left, bg=C["chrome"], fg=C["text"], selectbackground=C["sel"], selectforeground=C["sel_fg"],
                            activestyle="none", bd=0, highlightthickness=0, font=(fam, 10), exportselection=False)
            lb.pack(fill="both", expand=True, padx=(8, 4), pady=8)
            for t in labels:
                lb.insert("end", t)
            right = tk.Frame(body, bg=C["bg"])
            right.pack(side="left", fill="both", expand=True, padx=18, pady=12)

            def on(e=None):
                sel = lb.curselection()
                if sel:
                    st["i"] = sel[0]
                    for w in right.winfo_children():
                        w.destroy()
                    select(sel[0], right)
            lb.bind("<<ListboxSelect>>", on)
            lb.selection_set(start)
            on()
            return lb

        def label_for(item, key, extra=""):
            return ("  \u2713  " if key in done else "      ") + item + extra

        # ---------------- practice
        def tab_practice():
            def labels():
                return [label_for(f"{e['title']}", e["id"], f"   ({e['level']})") for e in EXERCISES]

            def select(i, right):
                ex = EXERCISES[i]
                tk.Label(right, text=ex["title"], bg=C["bg"], fg=C["text"], font=(fam, 15, "bold"), anchor="w").pack(fill="x")
                tk.Label(right, text=f"{ex['level']} exercise", bg=C["bg"], fg=C["dim"], font=(fam, 9), anchor="w").pack(fill="x")
                pr = ro(right, 4)
                put(pr, [(ex["prompt"] + "\n", ""), ("Press Run tests to check your code. ", "dim"),
                         ("Tests: " + ", ".join(t[0] for t in ex["tests"]), "dim")])
                pr.pack(fill="x", pady=(8, 8))
                cf, code = codebox(right, 11, ex["starter"])
                cf.pack(fill="both", expand=True)
                res = ro(right, 9)
                bar = tk.Frame(right, bg=C["bg"])
                bar.pack(fill="x", pady=8)
                res.pack(fill="x")

                def show(parts):
                    put(res, parts)

                def finish(r):
                    if r["status"] == "nopython":
                        show([("No Python was found to run your code.", "bad")])
                        return
                    if r["status"] == "timeout":
                        show([("Your code took too long (more than 8 seconds). Is there a loop that never ends?", "bad")])
                        return
                    if r["error"]:
                        line = f" (line {r['line']})" if r.get("line") else ""
                        show([("Your code has an error" + line + "\n", "bad"), (last_error_line(r["error"]), "code")])
                        return
                    parts, ok = [], 0
                    for expr, good, got, want in r["results"]:
                        if good:
                            ok += 1
                            parts.append((f"\u2713  {expr}  gives  {got}\n", "ok"))
                        else:
                            parts.append((f"\u2717  {expr}  gave  {got},  expected  {want}\n", "bad"))
                    if ok == len(r["results"]) and ok:
                        mark_done(ex["id"])
                        parts.append(("\nAll tests passed. Well done! Press Show solution to compare with ours.", "h"))
                        sel = lbx.curselection()
                        lbx.delete(0, "end")
                        for t in labels():
                            lbx.insert("end", t)
                        if sel:
                            lbx.selection_set(sel[0])
                    else:
                        parts.append((f"\n{ok} of {len(r['results'])} tests passed. Read the line marked \u2717 and try again.", "h"))
                    show(parts)

                def run():
                    show([("Running the tests...", "dim")])
                    src = code.get("1.0", "end-1c")
                    work(lambda: run_learn_code(src, ex["tests"]), finish)

                def solution():
                    code.delete("1.0", "end")
                    code.insert("1.0", ex["solution"])
                    show([("Our solution\n", "h"), (ex["why"], "")])

                def reset():
                    code.delete("1.0", "end")
                    code.insert("1.0", ex["starter"])
                    show([])

                def to_editor():
                    self.new_doc(code.get("1.0", "end-1c"))
                button(bar, "Run tests", run, True).pack(side="left")
                button(bar, "Show solution", solution).pack(side="left", padx=8)
                button(bar, "Start again", reset).pack(side="left")
                button(bar, "Open in editor", to_editor).pack(side="right")
            lbx = two_pane(labels(), select, st["i"] if st["tab"] == "practice" else 0)

        # ---------------- predict the output
        def tab_predict():
            def labels():
                return [label_for(p["title"], p["id"]) for p in PREDICTS]

            def select(i, right):
                p = PREDICTS[i]
                tk.Label(right, text="Predict the output", bg=C["bg"], fg=C["text"], font=(fam, 15, "bold"), anchor="w").pack(fill="x")
                tk.Label(right, text=p["title"], bg=C["bg"], fg=C["dim"], font=(fam, 10), anchor="w").pack(fill="x")
                tk.Label(right, text="What will this program print? Type it exactly, then press Check.", bg=C["bg"],
                         fg=C["text"], font=(fam, 10), anchor="w").pack(fill="x", pady=(10, 4))
                cf, code = codebox(right, min(12, p["code"].count("\n") + 2), p["code"], editable=False)
                cf.pack(fill="x")
                tk.Label(right, text="Your answer (one line per printed line):", bg=C["bg"], fg=C["dim"], font=(fam, 9),
                         anchor="w").pack(fill="x", pady=(12, 4))
                af, ans = codebox(right, 4, "")
                af.pack(fill="x")
                res = ro(right, 7)
                bar = tk.Frame(right, bg=C["bg"])
                bar.pack(fill="x", pady=8)
                res.pack(fill="x")

                def check():
                    if same_output(ans.get("1.0", "end-1c"), p["out"]):
                        mark_done(p["id"])
                        put(res, [("Correct!\n", "ok"), (p["why"], "")])
                        sel = lbx.curselection()
                        lbx.delete(0, "end")
                        for t in labels():
                            lbx.insert("end", t)
                        if sel:
                            lbx.selection_set(sel[0])
                    else:
                        put(res, [("Not quite. ", "bad"), ("Read the code again, line by line. Press Run it to see the real output.", "dim")])

                def reveal():
                    put(res, [("The program prints:\n", "h"), (p["out"] + "\n\n", "code"), (p["why"], "")])

                def run_it():
                    def fin(r):
                        txt = r["stdout"] or "(nothing was printed)"
                        if r["error"]:
                            txt += "\n" + last_error_line(r["error"])
                        put(res, [("Real output\n", "h"), (txt, "code")])
                    work(lambda: run_learn_code(p["code"]), fin)
                button(bar, "Check", check, True).pack(side="left")
                button(bar, "Show answer", reveal).pack(side="left", padx=8)
                button(bar, "Run it", run_it).pack(side="left")
            lbx = two_pane(labels(), select, st["i"] if st["tab"] == "predict" else 0)

        # ---------------- error lessons
        def tab_errors():
            def labels():
                return [label_for(e["name"], e["id"]) for e in ERROR_LESSONS]

            def select(i, right):
                e = ERROR_LESSONS[i]
                tk.Label(right, text=e["name"], bg=C["bg"], fg=C["text"], font=(fam, 15, "bold"), anchor="w",
                         wraplength=620, justify="left").pack(fill="x")
                info = ro(right, 8)
                put(info, [("Python says\n", "h"), (e["says"] + "\n", "code"), ("What it means\n", "h"), (e["means"] + "\n", ""),
                           ("How to fix it\n", "h"), (e["fix"], "")])
                info.pack(fill="x", pady=(8, 8))
                tk.Label(right, text="Your turn: this code has the error. Run it, then fix it and run it again.", bg=C["bg"],
                         fg=C["dim"], font=(fam, 9), anchor="w").pack(fill="x", pady=(0, 4))
                cf, code = codebox(right, 9, e["code"])
                cf.pack(fill="both", expand=True)
                res = ro(right, 5)
                bar = tk.Frame(right, bg=C["bg"])
                bar.pack(fill="x", pady=8)
                res.pack(fill="x")

                def fin(r):
                    if r["status"] != "ok":
                        put(res, [("Could not run the code (" + r["status"] + ").", "bad")])
                        return
                    if r["error"]:
                        line = f"   (line {r['line']})" if r.get("line") else ""
                        put(res, [("Error" + line + "\n", "bad"), (last_error_line(r["error"]), "code")])
                    else:
                        out = r["stdout"].strip() or "(no output)"
                        mark_done(e["id"])
                        put(res, [("No error now. Fixed!\n", "ok"), (out, "code")])
                        sel = lbx.curselection()
                        lbx.delete(0, "end")
                        for t in labels():
                            lbx.insert("end", t)
                        if sel:
                            lbx.selection_set(sel[0])

                def run():
                    put(res, [("Running...", "dim")])
                    src = code.get("1.0", "end-1c")
                    work(lambda: run_learn_code(src), fin)

                def fix():
                    code.delete("1.0", "end")
                    code.insert("1.0", e["fixed"])
                    put(res, [("This is one way to fix it. Press Run to see it work.", "dim")])

                def reset():
                    code.delete("1.0", "end")
                    code.insert("1.0", e["code"])
                    put(res, [])

                def to_editor():
                    self.new_doc(code.get("1.0", "end-1c"))
                button(bar, "Run", run, True).pack(side="left")
                button(bar, "Show the fix", fix).pack(side="left", padx=8)
                button(bar, "Start again", reset).pack(side="left")
                button(bar, "Open in editor", to_editor).pack(side="right")
            lbx = two_pane(labels(), select, st["i"] if st["tab"] == "errors" else 0)

        # ---------------- variable visualizer
        def tab_vars():
            right = tk.Frame(body, bg=C["bg"])
            right.pack(fill="both", expand=True, padx=18, pady=12)
            tk.Label(right, text="Variable visualizer", bg=C["bg"], fg=C["text"], font=(fam, 15, "bold"), anchor="w").pack(fill="x")
            tk.Label(right, text="Runs your code in the editor and shows every variable it created: name, type and value. "
                     "input() is not available here.", bg=C["bg"], fg=C["dim"], font=(fam, 9), anchor="w", justify="left",
                     wraplength=900).pack(fill="x", pady=(0, 8))
            cf, code = codebox(right, 9, self.get_src())
            cf.pack(fill="x")
            bar = tk.Frame(right, bg=C["bg"])
            bar.pack(fill="x", pady=8)
            tf = tk.Frame(right, bg=C["panel"])
            tf.pack(fill="both", expand=True)
            tbl = tk.Text(tf, wrap="none", bd=0, highlightthickness=0, padx=14, pady=10, bg=C["panel"], fg=C["text"],
                          font=self.font, cursor="arrow", spacing1=2, spacing3=2, selectbackground=C["sel"])
            tbl.pack(fill="both", expand=True)
            tbl.tag_configure("head", foreground=C["dim"], font=(self.font.actual("family"), self.font.cget("size"), "bold"))
            tbl.tag_configure("name", foreground=C["accent"])
            tbl.tag_configure("type", foreground=C["amber"])
            tbl.tag_configure("bad", foreground=C["err"])
            tbl.tag_configure("dim", foreground=C["dim"])
            tbl.config(state="disabled")

            def show(r):
                tbl.config(state="normal")
                tbl.delete("1.0", "end")
                if r["status"] != "ok":
                    tbl.insert("end", "Could not run the code (" + r["status"] + ").", "bad")
                else:
                    if r["error"]:
                        line = f" on line {r['line']}" if r.get("line") else ""
                        tbl.insert("end", f"The program stopped{line}: {last_error_line(r['error'])}\n"
                                   "Variables created before the error:\n\n", "bad")
                    if not r["vars"]:
                        tbl.insert("end", "No variables yet.", "dim")
                    else:
                        tbl.insert("end", f"{'NAME':<18}{'TYPE':<12}{'SIZE':<7}VALUE\n", "head")
                        for name, typ, val, size in r["vars"]:
                            tbl.insert("end", f"{name[:17]:<18}", "name")
                            tbl.insert("end", f"{typ[:11]:<12}", "type")
                            tbl.insert("end", f"{('' if size is None else str(size)):<7}")
                            tbl.insert("end", val + "\n")
                    if r["stdout"].strip():
                        tbl.insert("end", "\nPrinted output\n", "head")
                        tbl.insert("end", r["stdout"].rstrip() + "\n", "dim")
                tbl.config(state="disabled")

            def run():
                tbl.config(state="normal")
                tbl.delete("1.0", "end")
                tbl.insert("end", "Running...", "dim")
                tbl.config(state="disabled")
                src = code.get("1.0", "end-1c")
                work(lambda: run_learn_code(src, want_vars=True), show)

            def reload_editor():
                code.delete("1.0", "end")
                code.insert("1.0", self.get_src())
            button(bar, "Show variables", run, True).pack(side="left")
            button(bar, "Use the code from my editor", reload_editor).pack(side="left", padx=8)

        builders = {"practice": tab_practice, "predict": tab_predict, "errors": tab_errors, "vars": tab_vars}

        def show_tab(name):
            clear()
            for k, b in tabs.items():
                b.config(bg=C["accent"] if k == name else C["chrome"], fg="#fff" if k == name else C["dim"])
            builders[name]()
            st["tab"] = name

        for key, text in (("practice", "Practice exercises"), ("predict", "Predict the output"),
                          ("errors", "Error lessons"), ("vars", "Variable visualizer")):
            b = tk.Button(head, text=text, command=lambda k=key: (st.update(i=0), show_tab(k)), bd=0, relief="flat",
                          padx=14, pady=6, cursor="hand2", bg=C["chrome"], fg=C["dim"], activebackground=C["btn_act"],
                          activeforeground=C["text"], font=(fam, 10, "bold"))
            b.pack(side="left", padx=(6, 0), pady=6)
            tabs[key] = b
        total = len(EXERCISES) + len(PREDICTS) + len(ERROR_LESSONS)
        keys = {e["id"] for e in EXERCISES} | {p["id"] for p in PREDICTS} | {e["id"] for e in ERROR_LESSONS}
        tk.Label(head, text=f"{len(done & keys)} of {total} done", bg=C["chrome"], fg=C["dim"], font=(fam, 9),
                 padx=16).pack(side="right")
        tk.Frame(win, height=1, bg=C["line"]).pack(fill="x")
        body.pack(fill="both", expand=True)
        show_tab(tab if tab in builders else "practice")

    # ================================================================ 1.6.2: Code Quality Center, focus and zen mode
    def bg_call(self, fn, cb):
        """Run fn() in a thread and call cb(result) on the main thread when it is done."""
        q = queue.Queue()

        def run():
            try:
                q.put(fn())
            except Exception as e:
                q.put(e)
        threading.Thread(target=run, daemon=True).start()

        def poll():
            try:
                val = q.get_nowait()
            except queue.Empty:
                self.root.after(80, poll)
                return
            cb(val)
        self.root.after(80, poll)

    def open_quality(self):
        r = self.root
        old = getattr(self, "_q_win", None)
        if old is not None:
            try:
                old.destroy()
            except tk.TclError:
                pass
        fam = self.ui_font.actual("family")
        win = tk.Toplevel(r)
        self._q_win = win
        win.title("Code Quality Center")
        win.configure(bg=C["bg"])
        win.transient(r)
        win.geometry(f"980x680+{r.winfo_rootx() + 40}+{r.winfo_rooty() + 20}")
        win.bind("<Escape>", lambda e: win.destroy())
        st = {"items": [], "ext": [], "cat": None, "scope": tk.StringVar(value="file"), "lines": 1, "busy": False}

        def button(parent, text, cmd, main=False):
            return tk.Button(parent, text=text, command=cmd, bd=0, relief="flat", padx=12, pady=5, cursor="hand2",
                             bg=C["run"] if main else C["btn"], fg="#fff" if main else C["text"],
                             activebackground=C["btn_act"], activeforeground=C["text"], font=(fam, 10, "bold" if main else "normal"))
        top = tk.Frame(win, bg=C["chrome"])
        top.pack(fill="x")
        tk.Label(top, text="Code Quality Center", bg=C["chrome"], fg=C["text"], font=(fam, 13, "bold"), padx=16, pady=10).pack(side="left")
        score = tk.Label(top, text="", bg=C["chrome"], fg=C["text"], font=(fam, 18, "bold"), padx=16)
        score.pack(side="right")
        tk.Label(top, text="score", bg=C["chrome"], fg=C["dim"], font=(fam, 9)).pack(side="right")
        bar = tk.Frame(win, bg=C["bg"])
        bar.pack(fill="x", padx=16, pady=(10, 4))
        button(bar, "Check again", lambda: check(), True).pack(side="left")
        tk.Radiobutton(bar, text="This file", variable=st["scope"], value="file", command=lambda: check(), bg=C["bg"], fg=C["text"],
                       selectcolor=C["panel"], activebackground=C["bg"], activeforeground=C["text"], font=(fam, 10)).pack(side="left", padx=(14, 0))
        tk.Radiobutton(bar, text="Whole folder", variable=st["scope"], value="project", command=lambda: check(), bg=C["bg"],
                       fg=C["text"], selectcolor=C["panel"], activebackground=C["bg"], activeforeground=C["text"],
                       font=(fam, 10), state="normal" if self.project else "disabled").pack(side="left", padx=(6, 14))
        button(bar, "Add Ruff", lambda: ext("ruff")).pack(side="left", padx=(0, 6))
        button(bar, "Add Pylint", lambda: ext("pylint")).pack(side="left")
        button(bar, "Copy report", lambda: copy()).pack(side="right")
        chips = tk.Frame(win, bg=C["bg"])
        chips.pack(fill="x", padx=16, pady=(4, 6))
        info = tk.Label(win, text="", bg=C["bg"], fg=C["dim"], font=(fam, 9), anchor="w")
        info.pack(fill="x", padx=18)
        sc = ttk.Scrollbar(win, orient="vertical", style="Dark.Vertical.TScrollbar")
        sc.pack(side="right", fill="y", padx=(0, 6), pady=(0, 8))
        box = tk.Text(win, wrap="word", bd=0, highlightthickness=0, padx=14, pady=10, bg=C["panel"], fg=C["text"],
                      font=(fam, 10), spacing1=2, spacing3=2, cursor="arrow", selectbackground=C["sel"], yscrollcommand=sc.set)
        sc.config(command=box.yview)
        box.pack(fill="both", expand=True, padx=(16, 0), pady=(4, 8))
        box.tag_configure("bug", foreground=C["err"])
        box.tag_configure("warn", foreground=C["amber"])
        box.tag_configure("info", foreground=C["dim"])
        box.tag_configure("ln", foreground=C["accent"], font=(self.font.actual("family"), 10, "bold"))
        box.tag_configure("file", foreground=C["accent"], font=(fam, 10, "bold"), spacing1=10)
        box.tag_configure("code", foreground=C["dim"], font=(fam, 9))
        box.config(state="disabled")

        def everything():
            return st["items"] + st["ext"]

        def render():
            for w in chips.winfo_children():
                w.destroy()
            items = everything()
            counts = {}
            for d in items:
                counts[d["cat"]] = counts.get(d["cat"], 0) + 1
            cats = [c for c in QUALITY_CATS + ["Ruff", "Pylint"] if counts.get(c)]
            for c in [None] + cats:
                n = len(items) if c is None else counts[c]
                on = st["cat"] == c
                b = tk.Button(chips, text=f"{'All' if c is None else c}  {n}", bd=0, relief="flat", padx=10, pady=3, cursor="hand2",
                              bg=C["accent"] if on else C["btn"], fg="#fff" if on else C["text"], activebackground=C["btn_act"],
                              activeforeground=C["text"], font=(fam, 9),
                              command=lambda c=c: (st.update(cat=c), render()))
                b.pack(side="left", padx=(0, 6))
            sc_ = quality_score(items, st["lines"])
            score.config(text=str(sc_), fg=C["run"] if sc_ >= 80 else C["amber"] if sc_ >= 50 else C["err"])
            box.config(state="normal")
            box.delete("1.0", "end")
            shown = [d for d in items if st["cat"] in (None, d["cat"])]
            if not shown:
                box.insert("end", "Nothing to report here. Nice work!" if items == [] else "Nothing in this group.", "info")
            last = object()
            for k, d in enumerate(shown):
                f = d.get("file")
                if f != last:
                    last = f
                    if f:
                        box.insert("end", f + "\n", "file")
                tag = f"r{k}"
                dot = {"bug": "\u25CF ", "warn": "\u25CF ", "info": "\u25CB "}[d["sev"]]
                box.insert("end", f"{d['line']:>5}  ", ("ln", tag))
                box.insert("end", dot, (d["sev"], tag))
                box.insert("end", d["msg"], tag)
                box.insert("end", f"   {d['cat']}\n", ("code", tag))
                box.tag_bind(tag, "<Button-1>", lambda e, d=d: go(d))
                box.tag_bind(tag, "<Enter>", lambda e: box.config(cursor="hand2"))
                box.tag_bind(tag, "<Leave>", lambda e: box.config(cursor="arrow"))
            box.config(state="disabled")
            bugs = sum(d["sev"] == "bug" for d in items)
            info.config(text=f"{len(items)} findings: {bugs} likely bugs. Click a line to jump to it. "
                             "Ruff and Pylint are optional extra checkers.")

        def go(d):
            if d.get("file") and self.project:
                self.open_path(os.path.join(self.project, d["file"]))
            self.goto_line(d["line"])
            self.text.focus_set()

        def collect():
            if st["scope"].get() == "project" and self.project:
                out, total = [], 0
                for rel in project_files(self.project, 2000):
                    if not rel.lower().endswith((".py", ".pyw")):
                        continue
                    try:
                        with open(os.path.join(self.project, rel), encoding="utf-8") as fh:
                            s = fh.read()
                    except (OSError, UnicodeDecodeError):
                        continue
                    total += s.count("\n") + 1
                    for d in quality_report(s):
                        d["file"] = rel
                        out.append(d)
                    if len(out) > 3000:
                        break
                return out, total
            s = self.get_src()
            return quality_report(s), s.count("\n") + 1

        def check():
            info.config(text="Checking...")
            st["ext"] = []

            def fin(res):
                if isinstance(res, Exception):
                    info.config(text="Could not check: " + str(res))
                    return
                st["items"], st["lines"] = res
                render()
            self.bg_call(collect, fin)

        def ext(tool):
            py = self.run_python() or self.py
            if not py:
                info.config(text="Python was not found.")
                return
            src = self.get_src()
            info.config(text=f"Running {tool}...")

            def job():
                tmp = tempfile.mkdtemp(prefix="pyide_q_")
                try:
                    p = os.path.join(tmp, "code_to_check.py")
                    with open(p, "w", encoding="utf-8") as fh:
                        fh.write(src)
                    args = {"ruff": ["-m", "ruff", "check", "--output-format=json", "--no-cache", p],
                            "pylint": ["-m", "pylint", "--output-format=json", "--score=n", p]}[tool]
                    pr = subprocess.run([py] + args, capture_output=True, timeout=120, cwd=tmp, env=self.child_env(),
                                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                    return pr.stdout.decode("utf-8", "replace"), pr.stderr.decode("utf-8", "replace")
                finally:
                    shutil.rmtree(tmp, ignore_errors=True)

            def fin(res):
                if isinstance(res, Exception):
                    info.config(text=f"{tool} could not run: {res}")
                    return
                out, err = res
                if "No module named" in err:
                    if messagebox.askyesno(APP, f"{tool.capitalize()} is not installed. Install it now? (It uses pip.)", parent=win):
                        info.config(text=f"Installing {tool}...")
                        self.run_tool(["-m", "pip", "install", tool],
                                      lambda ok, text: (info.config(text=f"{tool} installed. Press its button again." if ok
                                                        else f"Could not install {tool}."),))
                    else:
                        info.config(text=f"{tool} is not installed.")
                    return
                items = (parse_ruff if tool == "ruff" else parse_pylint)(out)
                if items is None:
                    info.config(text=f"{tool} gave an answer PyIDE could not read.")
                    return
                st["ext"] = [d for d in st["ext"] if d["cat"].lower() != tool] + items
                render()
            self.bg_call(job, fin)

        def copy():
            rows = [f"Code quality report. Score {quality_score(everything(), st['lines'])}/100"]
            for d in everything():
                rows.append(f"{(d.get('file') + ':') if d.get('file') else ''}{d['line']}: [{d['cat']}] {d['msg']}")
            self.root.clipboard_clear()
            self.root.clipboard_append("\n".join(rows))
            info.config(text="Report copied")
        check()

    def set_focus_mode(self, mode):
        """mode: None (normal), "focus" (hide side panels) or "zen" (also full screen)."""
        cur = getattr(self, "_focus", None)
        if mode == cur:
            mode = None
        if cur is None and mode is not None:
            self._focus_saved = (self.sidebar_on, getattr(self, "right_pane", None) in self.pw.panes() if getattr(self, "right_pane", None) else False)
        if cur is not None and mode is None:
            side, right = self._focus_saved
            if right:
                self.pw.add(self.right_pane, stretch="always", minsize=260)
            self.set_sidebar(side)
            if cur == "zen":
                try:
                    self.root.attributes("-fullscreen", False)
                except tk.TclError:
                    pass
        elif mode is not None:
            if getattr(self, "right_pane", None) and str(self.right_pane) in [str(p) for p in self.pw.panes()]:
                self.pw.forget(self.right_pane)
            self.set_sidebar(False)
            try:
                self.root.attributes("-fullscreen", mode == "zen")
            except tk.TclError:
                pass
        self._focus = mode
        self.st_problem.config(text={"focus": "Focus mode on. Press Ctrl+Alt+F again to leave",
                                     "zen": "Zen mode on. Press Ctrl+Alt+Z again to leave"}.get(mode, "Back to the normal layout"))

    def save_output(self):
        s = self.out.get("1.0", "end-1c")
        if not s.strip():
            self.st_problem.config(text="There is no output to save yet")
            return
        p = filedialog.asksaveasfilename(parent=self.root, title="Save the output", defaultextension=".txt",
                                         initialfile="output.txt", filetypes=[("Text file", "*.txt"), ("All files", "*.*")])
        if not p:
            return
        try:
            with open(p, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(s if s.endswith("\n") else s + "\n")
            self.st_problem.config(text="Output saved to " + os.path.basename(p))
        except OSError as e:
            messagebox.showerror(APP, f"Could not save the file:\n{e}")

    # ================================================================ 1.6.3: editor improvements
    # ---- multi-cursor
    def mc_pos(self, idx):
        a, b = self.text.index(idx).split(".")
        return int(a), int(b)

    def mc_clear(self, e=None):
        d = self.doc
        if not d.mc:
            return
        t = d.text
        for a, b in d.mc:
            for m in (a, b):
                try:
                    t.mark_unset(m)
                except tk.TclError:
                    pass
        d.mc = []
        t.tag_remove("mc_cur", "1.0", "end")
        t.tag_remove("mc_sel", "1.0", "end")

    def mc_add(self, a, b=None):
        t = self.text
        a = t.index(a)
        b = t.index(b or a)
        if t.compare(a, ">", b):
            a, b = b, a
        have = {(t.index(x), t.index(y)) for x, y in self.mc}
        if (a, b) in have or (a == b == t.index("insert") and not t.tag_ranges("sel")):
            return False
        n = next(_MC_N)
        ma, mb = f"mca{n}", f"mcb{n}"
        t.mark_set(ma, a)
        t.mark_set(mb, b)
        self.doc.mc.append((ma, mb))
        self.mc_draw()
        return True

    def mc_draw(self):
        t = self.text
        t.tag_remove("mc_cur", "1.0", "end")
        t.tag_remove("mc_sel", "1.0", "end")
        for ma, mb in self.mc:
            a, b = t.index(ma), t.index(mb)
            if a == b:
                t.tag_add("mc_cur", a, f"{a}+1c")
            else:
                t.tag_add("mc_sel", a, b)
        t.tag_raise("mc_sel")
        t.tag_raise("mc_cur")
        t.tag_raise("sel")

    def mc_all(self):
        """Every cursor or selection, primary one included, in document order and not overlapping.
        -> [(start, end, extra index or -1)]"""
        t = self.text
        segs = []
        if t.tag_ranges("sel"):
            segs.append((t.index("sel.first"), t.index("sel.last"), -1))
        else:
            segs.append((t.index("insert"), t.index("insert"), -1))
        for k, (ma, mb) in enumerate(self.mc):
            a, b = t.index(ma), t.index(mb)
            if t.compare(a, ">", b):
                a, b = b, a
            segs.append((a, b, k))
        segs.sort(key=lambda s: self.mc_pos(s[0]))
        out = []
        for s in segs:
            if out and (t.compare(s[0], "<", out[-1][1]) or (s[0] == out[-1][0] and s[1] == out[-1][1])):
                if s[2] == -1:
                    out[-1] = s
                continue
            out.append(s)
        return out

    def mc_apply(self, text=None, back=False, fwd=False):
        """Type, or delete, at every cursor at once. `text` may be a function of the cursor position."""
        t = self.text
        segs = self.mc_all()
        names = []
        for k, (a, b, _x) in enumerate(segs):
            nm = f"mcf{k}"
            t.mark_set(nm, a)
            names.append(nm)
        t.edit_separator()
        for k in range(len(segs) - 1, -1, -1):
            a, b, _x = segs[k]
            if a != b:
                t.delete(a, b)
            elif back:
                pre = t.get(f"{a} linestart", a)
                if len(pre) > 1 and set(pre) == {" "}:
                    t.delete(f"{a}-{len(pre) % 4 or 4}c", a)
                elif t.compare(a, ">", "1.0"):
                    t.delete(f"{a}-1c", a)
            elif fwd and t.compare(a, "<", "end-1c"):
                t.delete(a, f"{a}+1c")
            ins = text(a) if callable(text) else text
            if ins:
                t.insert(a, ins)
        final = [t.index(nm) for nm in names]
        for nm in names:
            t.mark_unset(nm)
        keep, seen = [], set()
        for (a, b, x), pos in zip(segs, final):
            if x == -1:
                t.tag_remove("sel", "1.0", "end")
                t.mark_set("insert", pos)
                seen.add(pos)
            elif pos not in seen:
                seen.add(pos)
                keep.append((x, pos))
        used = {x for x, _p in keep}
        for k, (ma, mb) in enumerate(self.doc.mc):
            if k in used:
                pos = dict(keep)[k]
                t.mark_set(ma, pos)
                t.mark_set(mb, pos)
        for k in range(len(self.doc.mc) - 1, -1, -1):
            if k not in used:
                for m in self.doc.mc[k]:
                    t.mark_unset(m)
                del self.doc.mc[k]
        t.edit_separator()
        t.see("insert")
        self.mc_draw()
        self.update_cursor()
        if not self.mc:
            self.mc_clear()

    def mc_newline(self, a):
        t = self.text
        line = t.get(f"{a} linestart", a)
        indent = re.match(r"[ \t]*", line).group(0)
        if re.sub(r"#.*$", "", line).rstrip().endswith(":"):
            indent += "    "
        return "\n" + indent

    def mc_tab(self, a):
        return " " * (4 - int(a.split(".")[1]) % 4)

    def mc_key(self, e):
        """Handle one key press while there are several cursors. True when it was used up."""
        ks, ch = e.keysym, e.char
        if ks in ("Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R", "Caps_Lock", "Meta_L", "Meta_R",
                  "Super_L", "Super_R", "ISO_Level3_Shift", "Num_Lock"):
            return False
        if ks in ("Left", "Right", "Up", "Down", "Home", "End", "Prior", "Next", "Escape"):
            self.mc_clear()
            return False
        if e.state & 0x4 and not e.state & 0x20000 and not e.state & 0x8:
            if ks.lower() != "v":
                self.mc_clear()
            return False
        if ks == "Delete":
            self.mc_apply(fwd=True)
            return True
        if ch and len(ch) == 1 and ch >= " " and ch != "\x7f":
            self.mc_apply(text=ch)
            return True
        return False

    def on_delete(self, e):
        if self.mc:
            self.mc_apply(fwd=True)
            return "break"
        return None

    def mc_paste(self, e=None):
        if not self.mc:
            return None
        try:
            s = self.root.clipboard_get()
        except tk.TclError:
            return "break"
        parts = s.split("\n")
        n = len(self.mc_all())
        if len(parts) == n:
            it = iter(parts)
            self.mc_apply(text=lambda a: next(it))
        else:
            self.mc_apply(text=s)
        return "break"

    def mc_click(self, e):
        t = self.text
        idx = t.index(f"@{e.x},{e.y}")
        for k, (ma, mb) in enumerate(self.mc):
            if t.index(ma) == idx == t.index(mb):
                for m in (ma, mb):
                    t.mark_unset(m)
                del self.doc.mc[k]
                self.mc_draw()
                return "break"
        self.mc_add(idx)
        t.focus_set()
        return "break"

    def mc_add_line(self, step):
        """Ctrl+Alt+Down / Up: another cursor on the next / previous line, same column."""
        t = self.text
        segs = self.mc_all()
        edge = segs[-1][1] if step > 0 else segs[0][0]
        ln, col = self.mc_pos(edge)
        ln += step
        last = int(t.index("end-1c").split(".")[0])
        if not 1 <= ln <= last:
            return "break"
        if self.mc_add(f"{ln}.{min(col, len(t.get(f'{ln}.0', f'{ln}.end')))}"):
            self.update_cursor()
        return "break"

    def mc_next_occurrence(self):
        """Ctrl+D: select the word under the cursor, then add the next match each time."""
        t = self.text
        if not t.tag_ranges("sel"):
            a, b = t.index("insert wordstart"), t.index("insert wordend")
            if a != b:
                t.tag_add("sel", a, b)
                t.mark_set("insert", b)
            return "break"
        needle = t.get("sel.first", "sel.last")
        if not needle or "\n" in needle:
            return "break"
        segs = self.mc_all()
        start = segs[-1][1]
        for base, stop in ((start, "end"), ("1.0", start)):
            hit = t.search(needle, base, stopindex=stop, exact=True, nocase=False)
            if hit:
                end = f"{hit}+{len(needle)}c"
                if not any(s[0] == t.index(hit) for s in segs) and self.mc_add(hit, end):
                    t.see(hit)
                    break
        return "break"

    # ---- folding
    def prune_folds(self):
        t = self.text
        stays = {v[0] for v in self.doc.fmap.values()}
        rng = t.tag_ranges("fold")
        for i in range(0, len(rng) - 1, 2):
            if int(str(rng[i]).split(".")[0]) not in stays:
                t.tag_remove("fold", "1.0", "end")
                break

    def is_folded(self, line):
        v = self.doc.fmap.get(line)
        return bool(v) and "fold" in self.text.tag_names(f"{v[0]}.end")

    def toggle_fold(self, line):
        v = self.doc.fmap.get(line)
        if not v:
            return False
        t = self.text
        if self.is_folded(line):
            t.tag_remove("fold", f"{v[0]}.end", f"{v[1]}.end")
        else:
            t.tag_add("fold", f"{v[0]}.end", f"{v[1]}.end")
            cur = int(t.index("insert").split(".")[0])
            if v[0] < cur <= v[1]:
                t.mark_set("insert", f"{line}.end")
        self.redraw_lnums()
        return True

    def fold_here(self, fold=True):
        """Ctrl+Alt+[ / ]: fold or unfold the block around the cursor."""
        cur = int(self.text.index("insert").split(".")[0])
        best = None
        for s, (stay, end) in self.doc.fmap.items():
            if s <= cur <= end and (best is None or s > best):
                if self.is_folded(s) != fold:
                    best = s
        if best is not None:
            self.toggle_fold(best)
        return "break"

    def fold_all(self, fold=True):
        t = self.text
        if fold:
            for s, (stay, end) in sorted(self.doc.fmap.items()):
                t.tag_add("fold", f"{stay}.end", f"{end}.end")
            cur = int(t.index("insert").split(".")[0])
            if "fold" in t.tag_names("insert"):
                t.mark_set("insert", f"{cur}.0")
                self.unfold_line(cur, keep=True)
        else:
            t.tag_remove("fold", "1.0", "end")
        self.redraw_lnums()

    def unfold_line(self, line, keep=False):
        t = self.text
        if "fold" not in t.tag_names(f"{line}.0") and "fold" not in t.tag_names(f"{line}.end"):
            return
        for s, (stay, end) in sorted(self.doc.fmap.items()):
            if stay < line <= end and self.is_folded(s):
                t.tag_remove("fold", f"{stay}.end", f"{end}.end")
        if "fold" in t.tag_names(f"{line}.0"):
            t.tag_remove("fold", "1.0", "end")

    # ---- breadcrumbs
    def crumb_update(self):
        bar = getattr(self, "crumb", None)
        if bar is None:
            return
        line = int(self.text.index("insert").split(".")[0])
        chain = breadcrumb_path(self.doc.syms, line)
        name = os.path.basename(self.path) if self.path else "Untitled"
        sig = (name, tuple(chain))
        if sig == getattr(self, "_crumb_sig", None):
            return
        self._crumb_sig = sig
        for w in bar.winfo_children():
            w.destroy()

        def part(text, fg, line=None, bold=False):
            lb = tk.Label(bar, text=text, bg=C["bg"], fg=fg, font=self.ui_font, padx=2, pady=3,
                          cursor="hand2" if line else "")
            lb.pack(side="left")
            if line:
                lb.bind("<Button-1>", lambda e, ln=line: (self.goto_line(ln), self.text.focus_set()))
                lb.bind("<Enter>", lambda e, w=lb: w.config(fg=C["text"]))
                lb.bind("<Leave>", lambda e, w=lb, c=fg: w.config(fg=c))
        tk.Frame(bar, width=6, bg=C["bg"]).pack(side="left")
        part(name, C["dim"])
        for kind, nm, start in chain:
            part("\u203A", C["dim"])
            part(("class " if kind == "class" else "") + nm + ("" if kind == "class" else "()"),
                 C["accent"] if kind == "class" else C["text"], start)

    # ---- indentation navigation
    def on_home(self, e):
        if self.settings.get("wrap"):
            return None
        t = self.text
        ln, col = self.mc_pos("insert")
        new = smart_home_col(t.get(f"{ln}.0", f"{ln}.end"), col)
        if e.state & 0x1:
            if not t.tag_ranges("sel"):
                t.mark_set("sel_anchor", "insert")
            t.tag_remove("sel", "1.0", "end")
            a, b = sorted([t.index("sel_anchor"), f"{ln}.{new}"], key=self.mc_pos)
            t.tag_add("sel", a, b)
        else:
            t.tag_remove("sel", "1.0", "end")
        t.mark_set("insert", f"{ln}.{new}")
        t.see("insert")
        self.update_cursor()
        return "break"

    def goto_block_start(self):
        lines = self.get_src().split("\n")
        ln = block_start(lines, int(self.text.index("insert").split(".")[0]))
        self.goto_line(ln, len(lines[ln - 1]) - len(lines[ln - 1].lstrip()) + 1)
        return "break"

    def goto_block_end(self):
        lines = self.get_src().split("\n")
        ln = block_end(lines, int(self.text.index("insert").split(".")[0]))
        self.goto_line(ln, len(lines[ln - 1]) + 1)
        return "break"

    def select_block(self):
        t = self.text
        lines = self.get_src().split("\n")
        cur = int(t.index("insert").split(".")[0])
        top = cur if block_end(lines, cur) > cur else block_start(lines, cur)
        end = block_end(lines, top)
        t.tag_remove("sel", "1.0", "end")
        t.tag_add("sel", f"{top}.0", f"{end}.end")
        t.mark_set("insert", f"{end}.end")
        return "break"

    # ---- encoding
    def enc_label(self):
        e = getattr(self, "st_enc", None)
        if e is not None:
            e.config(text=encoding_label(self.doc.enc))

    def enc_menu(self, e=None):
        m = tk.Menu(self.root, tearoff=0)
        sub1, sub2 = tk.Menu(m, tearoff=0), tk.Menu(m, tearoff=0)
        for label, name in ENCODINGS:
            sub1.add_command(label=label + ("   \u2713" if name == self.doc.enc else ""), command=lambda n=name: self.reopen_with(n))
            sub2.add_command(label=label + ("   \u2713" if name == self.doc.enc else ""), command=lambda n=name: self.save_with(n))
        m.add_cascade(label="Reopen with encoding", menu=sub1, state="normal" if self.path else "disabled")
        m.add_cascade(label="Save with encoding", menu=sub2)
        x, y = (e.x_root, e.y_root) if e is not None else (self.root.winfo_rootx() + 200, self.root.winfo_rooty() + 200)
        try:
            m.tk_popup(x, y - 90)
        finally:
            m.grab_release()

    def reopen_with(self, enc):
        if not self.path:
            return
        if self.dirty and not messagebox.askyesno(APP, "Reopening will drop your unsaved changes in this file. Continue?"):
            return
        try:
            with open(self.path, "rb") as fh:
                raw = fh.read()
            s = raw.decode(enc, "replace")
        except (OSError, LookupError) as ex:
            messagebox.showerror(APP, f"Could not reopen the file:\n{ex}")
            return
        if s.startswith("\ufeff"):
            s = s[1:]
        d, p = self.doc, self.path
        self.set_text(s.replace("\r\n", "\n"), p)
        d.enc = enc
        self.enc_label()

    def save_with(self, enc):
        self.doc.enc = enc
        self.enc_label()
        self.save()

    # ---- markdown preview
    def open_md_preview(self):
        r = self.root
        old = getattr(self, "_md_win", None)
        if old is not None:
            try:
                old.destroy()
            except tk.TclError:
                pass
        fam = self.ui_font.actual("family")
        win = tk.Toplevel(r)
        self._md_win = win
        win.title("Markdown preview")
        win.configure(bg=C["bg"])
        win.geometry(f"720x720+{r.winfo_rootx() + r.winfo_width() - 740}+{r.winfo_rooty() + 30}")
        win.bind("<Escape>", lambda e: win.destroy())
        sc = ttk.Scrollbar(win, orient="vertical", style="Dark.Vertical.TScrollbar")
        sc.pack(side="right", fill="y")
        box = tk.Text(win, wrap="word", bd=0, highlightthickness=0, padx=28, pady=20, bg=C["bg"], fg=C["text"],
                      font=(fam, 11), spacing1=3, spacing3=3, cursor="arrow", yscrollcommand=sc.set, selectbackground=C["sel"])
        sc.config(command=box.yview)
        box.pack(fill="both", expand=True)
        mono = self.font.actual("family")
        for k, size in ((1, 24), (2, 19), (3, 15), (4, 13), (5, 12), (6, 11)):
            box.tag_configure(f"h{k}", font=(fam, size, "bold"), foreground=C["accent"] if k < 3 else C["text"],
                              spacing1=14 if k < 3 else 8, spacing3=6)
        box.tag_configure("bold", font=(fam, 11, "bold"))
        box.tag_configure("italic", font=(fam, 11, "italic"))
        box.tag_configure("code", font=(mono, 10), background=C["panel"], foreground=C["amber"])
        box.tag_configure("codeblock", font=(mono, 10), background=C["panel"], lmargin1=14, lmargin2=14)
        box.tag_configure("quote", foreground=C["dim"], lmargin1=10, lmargin2=10)
        box.tag_configure("rule", foreground=C["line"])
        box.tag_configure("table", font=(mono, 10))
        box.tag_configure("link", foreground=C["accent"], underline=True)
        state = {"src": None, "n": 0}

        def render():
            if not win.winfo_exists():
                return
            src = self.get_src()
            if src != state["src"]:
                state["src"] = src
                top = box.yview()[0]
                box.config(state="normal")
                box.delete("1.0", "end")
                for tg in [x for x in box.tag_names() if x.startswith("lk")]:
                    box.tag_delete(tg)
                for text, tags in render_markdown(src):
                    names = []
                    for tg in tags:
                        if tg.startswith("url:"):
                            state["n"] += 1
                            nm = f"lk{state['n']}"
                            url = tg[4:]
                            box.tag_configure(nm)
                            box.tag_bind(nm, "<Button-1>", lambda e, u=url: u.startswith(("http://", "https://")) and webbrowser.open(u))
                            box.tag_bind(nm, "<Enter>", lambda e: box.config(cursor="hand2"))
                            box.tag_bind(nm, "<Leave>", lambda e: box.config(cursor="arrow"))
                            names.append(nm)
                        else:
                            names.append(tg)
                    box.insert("end", text, tuple(names))
                box.config(state="disabled")
                box.yview_moveto(top)
            win.after(700, render)
        render()

    # ---- snippets
    def snip_end(self):
        s = self._snip
        if s:
            for i in range(s["n"]):
                for sfx in ("a", "b"):
                    try:
                        s["text"].mark_unset(f"snp{i}{sfx}")
                    except tk.TclError:
                        pass
        self._snip = None

    def snip_next(self):
        s = self._snip
        s["i"] += 1
        if s["i"] >= s["n"]:
            self.snip_end()
            return False
        t = s["text"]
        a, b = t.index(f"snp{s['i']}a"), t.index(f"snp{s['i']}b")
        t.tag_remove("sel", "1.0", "end")
        if a != b:
            t.tag_add("sel", a, b)
        t.mark_set("insert", b)
        t.see("insert")
        return True

    def insert_snippet_text(self, body, delete_chars=0):
        t = self.text
        self.snip_end()
        start = t.index(f"insert-{delete_chars}c") if delete_chars else t.index("insert")
        indent = re.match(r"[ \t]*", t.get(f"{start} linestart", f"{start} lineend")).group(0)
        indent = indent[:int(start.split(".")[1])] if len(indent) > int(start.split(".")[1]) else indent
        text, stops = parse_snippet(body, indent)
        if delete_chars:
            t.delete(start, "insert")
        t.insert(start, text)
        for i, (a, b) in enumerate(stops):
            t.mark_set(f"snp{i}a", f"{start}+{a}c")
            t.mark_gravity(f"snp{i}a", "left")
            t.mark_set(f"snp{i}b", f"{start}+{b}c")
            t.mark_gravity(f"snp{i}b", "right")
        self._snip = {"n": len(stops), "i": -1, "text": t}
        self.snip_next()

    def snip_tab(self):
        if self._snip:
            return self.snip_next()
        t = self.text
        if t.tag_ranges("sel"):
            return False
        word = t.get("insert wordstart", "insert")
        if word and word in self.snips and re.fullmatch(r"\w+", word):
            before = t.get("insert linestart", f"insert-{len(word)}c")
            if before.strip() == "" or before[-1:] in " \t(=[{,:":
                self.insert_snippet_text(self.snips[word], len(word))
                return True
        return False

    def insert_snippet_menu(self):
        items = [(f"{k}   {self.snip_desc.get(k, '')}", "snippet", lambda k=k: self.insert_snippet_text(self.snips[k]))
                 for k in sorted(self.snips)]
        self.open_palette(items)

    # ---- settings window
    def open_settings(self):
        if self._settings_win is not None:
            try:
                self._settings_win.lift()
                return
            except tk.TclError:
                self._settings_win = None
        r = self.root
        win = tk.Toplevel(r)
        self._settings_win = win
        win.title("Settings")
        win.configure(bg=C["bg"])
        win.transient(r)
        w, h = 480, 560
        win.geometry(f"{w}x{h}+{r.winfo_rootx() + max(0, (r.winfo_width() - w) // 2)}"
                     f"+{r.winfo_rooty() + max(0, (r.winfo_height() - h) // 2)}")
        fam = self.ui_font.actual("family")
        tk.Label(win, text="Settings", bg=C["bg"], fg=C["text"], font=(fam, 15, "bold"), anchor="w").pack(
            fill="x", padx=24, pady=(18, 10))
        tk.Label(win, text="Font", bg=C["bg"], fg=C["dim"], font=self.ui_font, anchor="w").pack(fill="x", padx=24)
        keys = ("mono", "code", "consol", "courier", "menlo", "hack", "fira", "iosevka", "typewriter")
        fams = sorted({f for f in tkfont.families() if not f.startswith("@") and any(k in f.lower() for k in keys)}
                      | {self.font.cget("family")}, key=str.lower)
        sc = ttk.Scrollbar(win, orient="vertical", style="Dark.Vertical.TScrollbar")
        lb = tk.Listbox(win, height=6, bg=C["panel"], fg=C["text"], selectbackground=C["sel"],
                        selectforeground=C["sel_fg"], activestyle="none", bd=0, highlightthickness=0,
                        font=self.ui_font, exportselection=False, yscrollcommand=sc.set)
        sc.config(command=lb.yview)
        box = tk.Frame(win, bg=C["bg"])
        box.pack(fill="x", padx=24, pady=(2, 10))
        sc.pack(in_=box, side="right", fill="y")
        lb.pack(in_=box, side="left", fill="x", expand=True)
        for f in fams:
            lb.insert("end", f)
        cur = self.font.cget("family")
        if cur in fams:
            lb.selection_set(fams.index(cur))
            lb.see(fams.index(cur))

        def pick(e=None):
            s = lb.curselection()
            if s:
                self.font.configure(family=fams[s[0]])
                self.settings["font_family"] = fams[s[0]]
                save_settings(self.settings)
                self.apply_font()
                self.redraw_lnums()
        lb.bind("<<ListboxSelect>>", pick)
        tk.Label(win, text="Font size", bg=C["bg"], fg=C["dim"], font=self.ui_font, anchor="w").pack(fill="x", padx=24)
        size = tk.Scale(win, from_=8, to=32, orient="horizontal", bg=C["bg"], fg=C["text"], troughcolor=C["panel"],
                        highlightthickness=0, bd=0, activebackground=C["accent"], font=self.ui_font)
        size.set(int(self.font.cget("size")))
        size.pack(fill="x", padx=24, pady=(0, 10))

        def resized(v):
            n = int(float(v))
            if n != int(self.font.cget("size")):
                self.font.configure(size=n)
                self.sigfont.configure(size=n)
                self.settings["font_size"] = n
                save_settings(self.settings)
                self.apply_font()
                self.redraw_lnums()
        size.config(command=resized)
        checks = (("Word wrap", "wrap", False, self.apply_wrap),
                  ("Close brackets and quotes automatically", "autoclose", True, None),
                  ("Dim unused imports and variables", "lint", True, self.relint),
                  ("Save files automatically every 20 seconds", "autosave_files", False, None))
        for label, key, default, after in checks:
            v = tk.BooleanVar(value=bool(self.settings.get(key, default)))

            def changed(key=key, v=v, after=after):
                self.settings[key] = bool(v.get())
                save_settings(self.settings)
                if key == "wrap":
                    self.wrap_var.set(bool(v.get()))
                if after:
                    after()
            tk.Checkbutton(win, text=label, variable=v, command=changed, bg=C["bg"], fg=C["text"],
                           selectcolor=C["panel"], activebackground=C["bg"], activeforeground=C["text"], bd=0,
                           highlightthickness=0, anchor="w", font=self.ui_font).pack(fill="x", padx=24, pady=2)
        row = tk.Frame(win, bg=C["bg"])
        row.pack(fill="x", padx=24, pady=(16, 0))
        for txt, fn in (("Choose theme\u2026", self.choose_theme), ("Your snippets file", self.open_snippets_file)):
            tk.Button(row, text=txt, command=fn, bd=0, relief="flat", padx=14, pady=6, bg=C["btn"], fg=C["text"],
                      activebackground=C["btn_act"], activeforeground=C["text"], cursor="hand2",
                      font=(fam, 10)).pack(side="left", padx=(0, 8))

        def close(e=None):
            self._settings_win = None
            try:
                win.destroy()
            except tk.TclError:
                pass
        tk.Button(win, text="Done", command=close, bd=0, relief="flat", padx=18, pady=7, bg=C["run"], fg="#fff",
                  activebackground=C["run_hi"], activeforeground="#fff", cursor="hand2",
                  font=(fam, 10, "bold")).pack(side="bottom", anchor="e", padx=24, pady=16)
        win.bind("<Escape>", close)
        win.protocol("WM_DELETE_WINDOW", close)

    def apply_wrap(self):
        on = bool(self.settings.get("wrap"))
        for d in self.docs:
            d.text.config(wrap="word" if on else "none")
        self.redraw_lnums()

    def relint(self):
        self.mark_unused()

    def open_snippets_file(self):
        p = os.path.join(os.path.dirname(settings_path()), "snippets.json")
        if not os.path.exists(p):
            try:
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "w", encoding="utf-8") as f:
                    f.write('{\n  "hello": {"body": "print(\\"Hello, ${1:world}!\\")", "desc": "my first snippet"}\n}\n')
            except OSError as ex:
                messagebox.showerror(APP, f"Could not create the file:\n{ex}")
                return
        self.open_path(p, remember=False)
        self.st_problem.config(text="Save the file, then restart PyIDE to load new snippets")

    def autosave_files(self):
        if not self.settings.get("autosave_files"):
            return
        for d in self.docs:
            if d.dirty and d.path:
                try:
                    with open(d.path, "w", encoding="utf-8", newline="\n") as f:
                        f.write(d.text.get("1.0", "end-1c") + "\n")
                    d.dirty = False
                except OSError:
                    continue
        self.update_title()
        self.refresh_tabs()

    # ================================================================ 1.5 extras: panes, outline, tests, git, split, minimap, history
    def tool_btn(self, parent, text, fn, side="left"):
        b = tk.Label(parent, text=text, bg=C["chrome"], fg=C["dim"], font=self.ui_font, padx=8, cursor="hand2")
        b.pack(side=side)
        b.bind("<Button-1>", lambda e: fn())
        b.bind("<Enter>", lambda e: b.config(fg=C["text"]))
        b.bind("<Leave>", lambda e: b.config(fg=C["dim"]))
        return b

    def tool_list(self, parent, height=0):
        sc = ttk.Scrollbar(parent, orient="vertical", style="Dark.Vertical.TScrollbar")
        lb = tk.Listbox(parent, bg=C["term"], fg=C["outfg"], selectbackground=C["sel"], selectforeground=C["sel_fg"],
                        activestyle="none", bd=0, highlightthickness=0, font=self.ui_font, exportselection=False,
                        yscrollcommand=sc.set, height=height or 10)
        sc.config(command=lb.yview)
        return lb, sc

    def tool_text(self, parent, height=10):
        sc = ttk.Scrollbar(parent, orient="vertical", style="Dark.Vertical.TScrollbar")
        t = tk.Text(parent, height=height, wrap="none", state="disabled", font=self.font, bg=C["term"], fg=C["outfg"],
                    bd=0, highlightthickness=0, padx=10, pady=6, cursor="arrow", yscrollcommand=sc.set,
                    selectbackground=C["sel"])
        sc.config(command=t.yview)
        t.tag_configure("good", foreground=C["o_good"])
        t.tag_configure("bad", foreground=C["o_bad"])
        t.tag_configure("meta", foreground=C["o_meta"])
        t.tag_configure("link", underline=True, foreground=C["o_link"])
        t.tag_configure("add", foreground=C["o_good"])
        t.tag_configure("del", foreground=C["o_bad"])
        t.tag_configure("hunk", foreground=C["cyan"])
        return t, sc

    def put_text(self, t, s, tag=None):
        t.config(state="normal")
        t.insert("end", s, tag) if tag else t.insert("end", s)
        t.config(state="disabled")

    def clear_text(self, t):
        t.config(state="normal")
        t.delete("1.0", "end")
        t.config(state="disabled")

    def build_tool_panes(self, right):
        self.tools = {}
        for name, builder in (("outline", self.build_outline), ("tests", self.build_tests), ("git", self.build_git)):
            f = tk.Frame(right, bg=C["term"])
            builder(f)
            self.tools[name] = f

    def show_pane(self, which):
        if which not in ("out", "con", "outline", "tests", "git"):
            return
        if which == self.pane:
            if which == "con":
                self.con_entry.focus_set()
            return
        old = self.pane
        if old == "out":
            self.inp.pack_forget()
            self.ovs.pack_forget()
            self.out.pack_forget()
        elif old == "con":
            self.con_frame.pack_forget()
        elif old in self.tools:
            self.tools[old].pack_forget()
        self.pane = which
        if which == "out":
            self.inp.pack(side="bottom", fill="x")
            self.ovs.pack(side="right", fill="y")
            self.out.pack(side="left", fill="both", expand=True)
        elif which == "con":
            self.con_frame.pack(side="top", fill="both", expand=True)
            self.con_start()
            self.con_entry.focus_set()
        else:
            self.tools[which].pack(side="top", fill="both", expand=True)
            if which == "outline":
                self.outline_refresh(True)
            elif which == "git":
                self.git_refresh()
        for k, lab in self.tabs.items():
            lab.config(fg=C["text"] if k == which else C["dim"])

    # ---- outline and TODO list
    def build_outline(self, f):
        row = tk.Frame(f, bg=C["chrome"], padx=6, pady=3)
        row.pack(fill="x")
        self.ol_mode = "outline"
        self.ol_b1 = self.tool_btn(row, "Outline", lambda: self.outline_mode("outline"))
        self.ol_b2 = self.tool_btn(row, "TODO list", lambda: self.outline_mode("todo"))
        self.ol_lbl = tk.Label(row, text="", bg=C["chrome"], fg=C["dim"], font=self.ui_font, padx=8)
        self.ol_lbl.pack(side="right")
        self.tool_btn(row, "\u27F3", lambda: self.outline_refresh(True), side="right")
        lb, sc = self.tool_list(f)
        sc.pack(side="right", fill="y")
        lb.pack(side="left", fill="both", expand=True)
        lb.bind("<ButtonRelease-1>", self.on_outline_click)
        self.ol_lb = lb
        self.ol_rows = []
        self.outline_mode("outline", refresh=False)

    def outline_mode(self, mode, refresh=True):
        self.ol_mode = mode
        self.ol_b1.config(fg=C["text"] if mode == "outline" else C["dim"])
        self.ol_b2.config(fg=C["text"] if mode == "todo" else C["dim"])
        if refresh:
            self.outline_refresh(True)

    def outline_refresh(self, force=False):
        if self.pane != "outline":
            return
        if self.ol_mode == "todo" and not force:
            return
        lb = self.ol_lb
        lb.delete(0, "end")
        self.ol_rows = []
        if self.ol_mode == "outline":
            icons = {"class": "\u25C6", "def": "\u0192", "method": "\u2022", "const": "#"}
            for depth, kind, name, line in outline_source(self.get_src()):
                lb.insert("end", "    " * depth + f"{icons.get(kind, '')} {name}")
                self.ol_rows.append((None, line))
            self.ol_lbl.config(text=f"{len(self.ol_rows)} in this file")
        else:
            if self.project:
                items = [(os.path.join(self.project, rel), rel, ln, tag, text)
                         for rel, ln, tag, text in todo_project(self.project)]
            else:
                items = [(None, self.doc_name(self.doc), ln, tag, text) for ln, tag, text in todo_scan(self.get_src())]
            for path, rel, ln, tag, text in items:
                lb.insert("end", f"{tag:<6} {text or '(no text)'}    {rel}:{ln}")
                self.ol_rows.append((path, ln))
            self.ol_lbl.config(text=f"{len(items)} found" if items else "nothing to do")

    def on_outline_click(self, e):
        i = self.ol_lb.nearest(e.y)
        if not (0 <= i < len(self.ol_rows)):
            return
        path, line = self.ol_rows[i]
        if path and os.path.normcase(os.path.abspath(path)) != os.path.normcase(self.path or ""):
            self.open_path(path)
        self.goto_line(line)

    # ---- tests
    def build_tests(self, f):
        row = tk.Frame(f, bg=C["chrome"], padx=6, pady=3)
        row.pack(fill="x")
        self.tool_btn(row, "\u25B6 Run all", lambda: self.run_tests(False))
        self.tool_btn(row, "Run this file", lambda: self.run_tests(True))
        self.tool_btn(row, "Stop", self.tests_stop)
        self.tst_lbl = tk.Label(row, text="", bg=C["chrome"], fg=C["dim"], font=self.ui_font, padx=8)
        self.tst_lbl.pack(side="right")
        top = tk.Frame(f, bg=C["term"])
        top.pack(side="top", fill="x")
        lb, sc = self.tool_list(top, 8)
        sc.pack(side="right", fill="y")
        lb.pack(side="left", fill="both", expand=True)
        lb.bind("<ButtonRelease-1>", self.on_test_click)
        self.tst_lb = lb
        self.tst_rows = []
        t, tsc = self.tool_text(f, 10)
        tsc.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        t.tag_bind("link", "<Button-1>", self.on_test_link)
        t.tag_bind("link", "<Enter>", lambda e: t.config(cursor="hand2"))
        t.tag_bind("link", "<Leave>", lambda e: t.config(cursor="arrow"))
        self.tst_txt = t

    def tests_root(self):
        if self.project:
            return self.project
        if self.path:
            return os.path.dirname(self.path)
        return None

    def run_tests(self, file_only=False):
        root = self.tests_root()
        if not root:
            messagebox.showinfo(APP, "Open a folder (Ctrl+Shift+O) or save your file first, so PyIDE knows where the tests are.")
            return
        if self.tst_busy:
            return
        target = None
        if file_only:
            if not self.path:
                messagebox.showinfo(APP, "Save this file first.")
                return
            if self.dirty and not self.save():
                return
            target = self.path
            try:
                target = os.path.relpath(self.path, root)
            except ValueError:
                pass
        elif self.dirty and self.path and not self.save():
            return
        if self._det.is_alive():
            self._det.join()
        py = self.run_python()
        if not py:
            messagebox.showerror(APP, "Python was not found. Install Python from python.org (Windows, Mac) or with your package manager (Linux) and try again.")
            return
        self.show_pane("tests")
        self.tst_busy = True
        self.tst_cwd = root
        self.tst_lb.delete(0, "end")
        self.tst_rows = []
        self.clear_text(self.tst_txt)
        self.tst_lbl.config(text="Running\u2026", fg=C["amber"])
        env = self.child_env()
        threading.Thread(target=self.tests_job, args=(py, root, wants_pytest(root), target, env), daemon=True).start()

    def tests_job(self, py, root, use_pytest, target, env):
        def go(pt):
            try:
                p = subprocess.Popen(build_test_cmd(py, pt, target), cwd=root, env=env, stdin=subprocess.DEVNULL,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=_NOWIN)
            except OSError as ex:
                return None, f"Could not start Python: {ex}\n"
            self.tst_proc = p
            try:
                out, _e = p.communicate(timeout=300)
            except subprocess.TimeoutExpired:
                p.kill()
                out, _e = p.communicate()
                out += b"\n[Stopped after 5 minutes]\n"
            return p.returncode, out.decode("utf-8", "replace")
        code, out = go(use_pytest)
        note = ""
        if use_pytest and "No module named pytest" in out:
            note = "(pytest is not installed for this Python, so the built-in unittest was used)\n"
            code, out = go(False)
        self.tst_proc = None
        self.q.put((0, "x_tests", (code, note + out)))

    def tests_stop(self):
        p = self.tst_proc
        if p is not None and p.poll() is None:
            try:
                p.kill()
            except OSError:
                pass

    def tests_done(self, code, out):
        self.tst_busy = False
        res = parse_test_output(out)
        lb = self.tst_lb
        lb.delete(0, "end")
        self.tst_rows = res
        marks = {"pass": ("\u2713", "o_good"), "fail": ("\u2717", "o_bad"), "error": ("!", "o_bad"), "skip": ("\u2013", "o_meta")}
        for i, (name, st) in enumerate(res):
            sym, key = marks[st]
            lb.insert("end", f"  {sym}  {name}")
            lb.itemconfig(i, fg=C[key])
        c = test_counts(res)
        if code is None:
            self.tst_lbl.config(text="could not start", fg=C["o_bad"])
        elif not res:
            self.tst_lbl.config(text="no tests found" if code == 0 or code == 5 else "see output", fg=C["o_bad"] if code not in (0, 5) else C["dim"])
        elif c["fail"] or c["error"]:
            self.tst_lbl.config(text=f"{c['pass']} passed, {c['fail'] + c['error']} failed", fg=C["o_bad"])
        else:
            self.tst_lbl.config(text=f"all {c['pass']} passed" + (f", {c['skip']} skipped" if c["skip"] else ""), fg=C["o_good"])
        t = self.tst_txt
        self.clear_text(t)
        t.config(state="normal")
        for line in out.splitlines():
            link = re.search(r'File "(.+?)", line (\d+)', line) or re.match(r"^(\S+\.py):(\d+):", line)
            tag = "link" if link else ("bad" if re.match(r"^(FAIL|ERROR|FAILED)\b", line) else
                                       "good" if re.match(r"^OK\b", line) else None)
            t.insert("end", line + "\n", tag) if tag else t.insert("end", line + "\n")
        t.config(state="disabled")
        t.see("1.0")

    def on_test_click(self, e):
        i = self.tst_lb.nearest(e.y)
        if not (0 <= i < len(self.tst_rows)):
            return
        name = self.tst_rows[i][0]
        short = name.split("::")[-1] if "::" in name else name.split(" ")[0]
        t = self.tst_txt
        for pat in (f"FAIL: {short}", f"ERROR: {short}", f" {short} _", short):
            idx = t.search(pat, "1.0")
            if idx:
                t.see(idx)
                break

    def on_test_link(self, e):
        t = self.tst_txt
        idx = t.index(f"@{e.x},{e.y}")
        line = t.get(f"{idx} linestart", f"{idx} lineend")
        m = re.search(r'File "(.+?)", line (\d+)', line) or re.match(r"^(\S+\.py):(\d+):", line)
        if not m:
            return
        p = m.group(1)
        if not os.path.isabs(p):
            p = os.path.join(self.tst_cwd or "", p)
        if os.path.isfile(p):
            self.open_path(p)
            self.goto_line(int(m.group(2)))

    # ---- git
    def git_dir(self):
        if self.project:
            return self.project
        return os.path.dirname(self.path) if self.path else None

    def git_repo_for(self, path):
        d = path if os.path.isdir(path) else os.path.dirname(path)
        if d not in self._git_repos:
            self._git_repos[d] = git_find(d)
        return self._git_repos[d]

    def build_git(self, f):
        row = tk.Frame(f, bg=C["chrome"], padx=6, pady=3)
        row.pack(fill="x")
        self.git_lbl = tk.Label(row, text="", bg=C["chrome"], fg=C["text"], font=self.ui_font, padx=6, anchor="w")
        self.git_lbl.pack(side="left")
        self.tool_btn(row, "Push", self.git_push, side="right")
        self.tool_btn(row, "Pull", self.git_pull, side="right")
        self.tool_btn(row, "\u27F3", self.git_refresh, side="right")
        self.git_init_btn = tk.Label(row, text="Create repository", bg=C["chrome"], fg=C["accent"], font=self.ui_font,
                                     padx=8, cursor="hand2")
        self.git_init_btn.bind("<Button-1>", lambda e: self.git_init())
        top = tk.Frame(f, bg=C["term"])
        top.pack(side="top", fill="x")
        lb, sc = self.tool_list(top, 7)
        sc.pack(side="right", fill="y")
        lb.pack(side="left", fill="both", expand=True)
        lb.bind("<ButtonRelease-1>", self.on_git_click)
        lb.bind("<Double-Button-1>", self.on_git_double)
        self.git_lb = lb
        self.git_rows = []
        r2 = tk.Frame(f, bg=C["chrome"], padx=6, pady=3)
        r2.pack(side="top", fill="x")
        self.tool_btn(r2, "Stage / unstage", self.git_toggle_selected)
        self.tool_btn(r2, "Open file", self.git_open_selected)
        self.tool_btn(r2, "Stage all", lambda: self.git_op([["add", "-A"]], "stage"))
        r3 = tk.Frame(f, bg=C["chrome"], padx=8, pady=5)
        r3.pack(side="bottom", fill="x")
        self.git_entry = tk.Entry(r3, bg=C["bg"], fg=C["outfg"], insertbackground=C["caret_col"], relief="flat",
                                  highlightthickness=1, highlightbackground=C["btn_act"], highlightcolor=C["accent"],
                                  font=self.font)
        self.git_entry.pack(side="left", fill="x", expand=True, ipady=3)
        self.git_entry.bind("<Return>", lambda e: self.git_commit())
        cb = tk.Button(r3, text="Commit", command=self.git_commit, bd=0, relief="flat", padx=12, pady=3,
                       bg=C["run"], fg="#fff", activebackground=C["run_hi"], activeforeground="#fff", cursor="hand2",
                       font=self.ui_font)
        cb.pack(side="left", padx=(8, 0))
        t, tsc = self.tool_text(f, 8)
        tsc.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        self.git_txt = t

    def git_say(self, text, tag="meta"):
        self.clear_text(self.git_txt)
        self.put_text(self.git_txt, text.rstrip("\n") + "\n", tag)

    def git_refresh(self):
        self._git_repos = {}
        self.git_base = {}
        self.git_init_btn.pack_forget()
        base = self.git_dir()
        if not git_available():
            self.git_lbl.config(text="Git is not installed")
            self.git_say("Install Git from git-scm.com, then restart PyIDE.")
            return
        if not base:
            self.git_lbl.config(text="No folder open")
            self.git_say("Open a folder (Ctrl+Shift+O) to use Git.")
            return
        repo = git_find(base)
        self.git_repo = repo
        if not repo:
            self.git_lbl.config(text="Not a git repository")
            self.git_lb.delete(0, "end")
            self.git_rows = []
            self.git_init_btn.pack(side="left")
            self.git_say("This folder is not tracked by Git yet.\nPress \"Create repository\" to start.")
            return
        self.git_lbl.config(text="\u2026")

        def job():
            code, out = run_git(repo, ["status", "--porcelain", "-b"])
            self.q.put((0, "x_gitstatus", (repo, code, out)))
        threading.Thread(target=job, daemon=True).start()

    def git_status_done(self, repo, code, out):
        if repo != self.git_repo:
            return
        if code != 0:
            self.git_lbl.config(text="Git problem")
            self.git_say(out, "bad")
            return
        branch, rows = parse_git_status(out)
        self.git_lbl.config(text="\u2387 " + branch if branch else "git")
        self.git_rows = rows
        lb = self.git_lb
        lb.delete(0, "end")
        for x, y, path in rows:
            staged = x not in " ?"
            lb.insert("end", f" {'\u25CF' if staged else '\u25CB'}  {git_word(x, y):<9} {path}")
        if not rows:
            self.git_say("Nothing to commit. Your files match the last commit.", "good")
        self.git_marks_update()
        self.redraw_lnums()

    def git_selected(self):
        sel = self.git_lb.curselection()
        if sel and sel[0] < len(self.git_rows):
            return self.git_rows[sel[0]]
        return None

    def on_git_click(self, e):
        i = self.git_lb.nearest(e.y)
        if not (0 <= i < len(self.git_rows)):
            return
        x, y, path = self.git_rows[i]
        repo = self.git_repo

        def job():
            if x == "?" and y == "?":
                try:
                    with open(os.path.join(repo, path), encoding="utf-8", errors="replace") as fh:
                        out = "".join("+" + ln for ln in fh.readlines()[:400])
                except OSError as ex:
                    out = str(ex)
                code = 0
            else:
                code, out = run_git(repo, ["diff", "HEAD", "--", path])
                if code != 0:
                    code, out = run_git(repo, ["diff", "--", path])
            self.q.put((0, "x_gitdiff", (path, out or "(no text changes)")))
        threading.Thread(target=job, daemon=True).start()

    def on_git_double(self, e):
        self.git_toggle_selected()

    def git_diff_done(self, path, out):
        t = self.git_txt
        self.clear_text(t)
        t.config(state="normal")
        for line in out.splitlines():
            tag = ("add" if line.startswith("+") and not line.startswith("+++") else
                   "del" if line.startswith("-") and not line.startswith("---") else
                   "hunk" if line.startswith("@@") else
                   "meta" if line.startswith(("diff ", "index ", "+++", "---")) else None)
            t.insert("end", line + "\n", tag) if tag else t.insert("end", line + "\n")
        t.config(state="disabled")
        t.see("1.0")

    def git_toggle_selected(self):
        r = self.git_selected()
        if not r:
            return
        x, y, path = r
        if x not in " ?":
            self.git_op([["reset", "-q", "HEAD", "--", path]], "unstage")
        else:
            self.git_op([["add", "--", path]], "stage")

    def git_open_selected(self):
        r = self.git_selected()
        if r and self.git_repo:
            p = os.path.join(self.git_repo, r[2])
            if os.path.isfile(p):
                self.open_path(p)

    def git_op(self, cmds, label, timeout=30):
        repo = self.git_repo
        if not repo:
            return

        def job():
            out_all, code = "", 0
            for args in cmds:
                code, out = run_git(repo, args, timeout)
                out_all += out
                if code != 0:
                    break
            self.q.put((0, "x_gitop", (label, code, out_all)))
        threading.Thread(target=job, daemon=True).start()

    def git_op_done(self, label, code, out):
        if label == "commit" and code == 0:
            self.git_entry.delete(0, "end")
        if code != 0 or label in ("commit", "pull", "push", "init"):
            self.git_say(out or ("Done." if code == 0 else "Git reported a problem."), "bad" if code else "good")
        if label == "init":
            self._git_repos = {}
        self.git_refresh()
        if code != 0 or label in ("commit", "pull", "push", "init"):
            self.root.after(400, lambda: self.git_say(out or "Done.", "bad" if code else "good"))

    def git_commit(self):
        if not self.git_repo:
            return
        msg = self.git_entry.get().strip()
        if not msg:
            self.root.bell()
            self.git_say("Write a short message about what you changed, then press Commit.")
            return
        if not self.git_rows:
            self.git_say("There is nothing to commit.")
            return
        for d in self.docs:
            if d.dirty and d.path and self.git_repo and os.path.abspath(d.path).startswith(os.path.abspath(self.git_repo)):
                if not messagebox.askyesno(APP, "Some files have unsaved changes that will not be in this commit.\nCommit anyway?"):
                    return
                break
        cmds = []
        if not any(x not in " ?" for x, _y, _p in self.git_rows):
            if not messagebox.askyesno(APP, "Nothing is staged yet.\nStage all changes and commit them?"):
                return
            cmds.append(["add", "-A"])
        cmds.append(["commit", "-m", msg])
        self.git_op(cmds, "commit")

    def git_pull(self):
        if self.git_repo and messagebox.askokcancel(APP, "Download new changes from the remote repository?\n(only a safe fast-forward is done)"):
            self.git_say("Pulling\u2026")
            self.git_op([["pull", "--ff-only"]], "pull", 120)

    def git_push(self):
        if self.git_repo and messagebox.askokcancel(APP, "Upload your commits to the remote repository?"):
            self.git_say("Pushing\u2026")
            self.git_op([["push"]], "push", 120)

    def git_init(self):
        base = self.git_dir()
        if base and messagebox.askokcancel(APP, f"Start tracking this folder with Git?\n\n{base}"):
            self.git_repo = base
            self.git_op([["init", "-q"]], "init")

    # ---- git marks in the gutter
    def git_marks_update(self):
        self.git_marks = None
        path = self.path
        if not path or not os.path.isfile(path) or not git_available():
            return
        repo = self.git_repo_for(path)
        if not repo:
            return
        key = os.path.normcase(os.path.abspath(path))
        if key not in self.git_base:
            self.git_base[key] = None
            rel = os.path.relpath(path, repo).replace(os.sep, "/")

            def job():
                code, out = run_git(repo, ["show", f"HEAD:{rel}"])
                self.q.put((0, "x_gitbase", (key, out if code == 0 else None)))
            threading.Thread(target=job, daemon=True).start()
            return
        base = self.git_base[key]
        if base is not None:
            self.git_marks = diff_line_marks(base, self.get_src())

    def x_event(self, kind, payload):
        if kind == "x_tests":
            self.tests_done(*payload)
        elif kind == "x_gitstatus":
            self.git_status_done(*payload)
        elif kind == "x_gitdiff":
            self.git_diff_done(*payload)
        elif kind == "x_gitop":
            self.git_op_done(*payload)
        elif kind == "x_gitbase":
            self.git_base[payload[0]] = payload[1]
            self.git_marks_update()
            self.redraw_lnums()

    # ---- split view
    def build_split(self):
        f = tk.Frame(self.body, bg=C["bg"])
        head = tk.Frame(f, bg=C["chrome"])
        head.pack(side="top", fill="x")
        self.split_lbl = tk.Label(head, text="", bg=C["chrome"], fg=C["text"], font=self.ui_font, padx=10, pady=5, anchor="w")
        self.split_lbl.pack(side="left")
        self.tool_btn(head, "\u2715", self.split_close, side="right")
        self.tool_btn(head, "Swap", self.split_swap, side="right")
        tk.Frame(f, width=1, bg=C["line"]).pack(side="left", fill="y")
        self.split_vs = ttk.Scrollbar(f, orient="vertical", style="Dark.Vertical.TScrollbar")
        self.split_vs.pack(side="right", fill="y")
        self.split_body = tk.Frame(f, bg=C["bg"])
        self.split_body.pack(side="left", fill="both", expand=True)
        self.split_frame = f

    def split_choose(self):
        if self.split_doc is not None:
            self.split_close()
            return
        others = [d for d in self.docs if d is not self.doc]
        if not others:
            messagebox.showinfo(APP, "Open a second file first (Ctrl+O), then split the view to see both.")
            return
        if len(others) == 1:
            self.split_open(others[0])
            return
        self.open_palette([(self.doc_name(d), d.path or "", lambda d=d: self.split_open(d)) for d in others])

    def split_open(self, d):
        if d is self.doc or d not in self.docs or d.text is None:
            return
        self.split_close()
        t = d.text
        self.split_old_ysc = t.cget("yscrollcommand")
        t.pack_forget()
        self.split_vs.config(command=t.yview)
        t.config(yscrollcommand=self.split_vs.set, state="disabled")
        t.pack(in_=self.split_body, side="left", fill="both", expand=True)
        self.split_frame.config(width=max(260, self.body.winfo_width() // 2))
        self.split_frame.pack_propagate(False)
        self.split_frame.pack(side="right", fill="y", after=self.mm if self.mm_on else self.vs)
        self.split_lbl.config(text=self.doc_name(d) + "   (read only)")
        self.split_doc = d
        self.split_vs.set(*t.yview())

    def split_close(self):
        d = self.split_doc
        if d is None:
            return
        self.split_doc = None
        self.split_frame.pack_forget()
        try:
            t = d.text
            t.pack_forget()
            t.config(state="normal", yscrollcommand=self.split_old_ysc)
        except tk.TclError:
            pass

    def split_swap(self):
        d, cur = self.split_doc, self.doc
        if d is None:
            return
        self.split_close()
        self.switch_to(d)
        self.split_open(cur)

    def split_check(self):
        d = self.split_doc
        if d is not None and (d not in self.docs or d is self.doc):
            self.split_close()

    # ---- minimap
    def build_minimap(self):
        c = tk.Canvas(self.body, width=76, bg=C["bg"], highlightthickness=0, bd=0, cursor="hand2")
        self.mm = c
        c.bind("<Button-1>", self.mm_click)
        c.bind("<B1-Motion>", self.mm_click)
        c.bind("<Configure>", lambda e: self.mm_schedule())
        self.mm_on = bool(self.settings.get("minimap", True))
        if self.mm_on:
            c.pack(side="right", fill="y")

    def mm_toggle(self):
        self.mm_on = not self.mm_on
        self.settings["minimap"] = self.mm_on
        save_settings(self.settings)
        if self.mm_on:
            self.mm.pack(side="right", fill="y", after=self.vs)
            self.mm_schedule()
        else:
            self.mm.pack_forget()

    def mm_schedule(self):
        if self._mm_job is None and self.mm_on:
            self._mm_job = self.root.after(200, self.mm_draw)

    def mm_draw(self):
        self._mm_job = None
        c = getattr(self, "mm", None)
        if c is None or not getattr(self, "mm_on", False):
            return
        c.delete("all")
        H, W = c.winfo_height(), c.winfo_width()
        if H < 20 or W < 20:
            return
        lines = self.get_src().split("\n")
        n = len(lines)
        self._mm_n = n
        sc = max(0.4, min(3.0, (H - 4) / max(n, 1)))
        self._mm_scale = sc
        step = max(1, int(1 / sc))
        errs = {d["line"] for d in self.all_diags()}
        width = max(1, int(sc * 0.85))
        for i in range(0, n, step):
            ln = lines[i]
            s = ln.strip()
            if not s:
                continue
            x0 = 4 + min(len(ln) - len(ln.lstrip()), 24)
            x1 = min(W - 4, x0 + min(len(s), 60))
            y = 2 + i * sc
            col = C["red2"] if (i + 1) in errs else C["dim"]
            c.create_line(x0, y, x1, y, fill=col, width=width)
        self.mm_view()

    def mm_view(self):
        c = getattr(self, "mm", None)
        if c is None or not getattr(self, "mm_on", False):
            return
        c.delete("view")
        total = self._mm_n * self._mm_scale
        try:
            a, b = self.text.yview()
        except tk.TclError:
            return
        y0 = 2 + a * total
        y1 = max(2 + b * total, y0 + 8)
        c.create_rectangle(1, y0, max(c.winfo_width() - 2, 10), y1, outline=C["accent"], tags="view")

    def mm_click(self, e):
        total = max(self._mm_n * self._mm_scale, 1)
        a, b = self.text.yview()
        self.text.yview_moveto(max(0.0, min(1.0, (e.y - 2) / total - (b - a) / 2)))

    # ---- run history
    def record_run(self, code, secs):
        self.history.append({"name": self.script_name, "path": self.run_doc.path if self.run_doc in self.docs else None,
                             "code": code, "secs": secs, "at": time.strftime("%H:%M:%S")})
        del self.history[:-50]

    def open_history(self):
        if not self.history:
            messagebox.showinfo(APP, "Nothing has been run yet.")
            return
        items = []
        for r in reversed(self.history):
            state = "ok" if r["code"] == 0 else f"exit {r['code']}"
            items.append((f"{r['at']}   {r['name']}   {state}   {r['secs']:.2f}s", "run again", lambda r=r: self.rerun(r)))
        self.open_palette(items)

    def rerun(self, r):
        if r["path"] and os.path.isfile(r["path"]):
            self.open_path(r["path"])
        self.run()

    # ---- go to symbol / definition
    def open_symbols(self):
        items = [("    " * (ind // 4) + f"{kind} {name}", f"line {line}", lambda ln=line: self.goto_line(ln))
                 for kind, name, line, ind in symbols(self.get_src())]
        if not items:
            self.st_problem.config(text="No functions or classes in this file")
            return
        self.open_palette(items)

    def goto_definition(self):
        t = self.text
        word = t.get("insert wordstart", "insert wordend").strip()
        if not re.fullmatch(r"[A-Za-z_]\w*", word):
            word = t.get("insert-1c wordstart", "insert-1c wordend").strip()
        if not re.fullmatch(r"[A-Za-z_]\w*", word):
            self.root.bell()
            return
        for d in [self.doc] + [x for x in self.docs if x is not self.doc]:
            src = d.text.get("1.0", "end-1c")
            hit = next(((ln, 1 + ind) for kind, name, ln, ind in symbols(src) if name == word), None)
            if not hit:
                m = re.search(r"(?m)^%s\s*=(?!=)" % re.escape(word), src)
                hit = (src.count("\n", 0, m.start()) + 1, 1) if m else None
            if hit:
                if d is not self.doc:
                    self.switch_to(d)
                self.goto_line(*hit)
                return
        self.st_problem.config(text=f"No definition of '{word}' found in the open files")

    def on_ctrl_click(self, e):
        self.text.mark_set("insert", f"@{e.x},{e.y}")
        self.goto_definition()
        return "break"

    # ---- command-line arguments
    def set_args(self):
        ans = simpledialog.askstring(APP, "Command-line arguments for this file (example: data.txt --fast):",
                                     initialvalue=self.doc.args, parent=self.root)
        if ans is not None:
            self.doc.args = ans.strip()

    def run_args(self):
        a = self.doc.args.strip()
        if not a:
            return []
        try:
            parts = shlex.split(a, posix=(os.name != "nt"))
        except ValueError:
            messagebox.showerror(APP, "The command-line arguments have a quote that is never closed.")
            return None
        return [x[1:-1] if len(x) >= 2 and x[0] == x[-1] and x[0] in "\"'" else x for x in parts]

    # ---- install a missing package
    def py_managed(self, py):
        """True when this Python is marked 'externally managed' (Debian, Ubuntu, Homebrew ...)."""
        try:
            r = subprocess.run([py, "-c", "import sysconfig,os;print(os.path.exists(os.path.join("
                                          "sysconfig.get_path('stdlib'),'EXTERNALLY-MANAGED')))"],
                               capture_output=True, text=True, timeout=10, env=self.child_env())
            return r.stdout.strip() == "True" and not (self.project and venv_python(self.project) == py)
        except (OSError, subprocess.SubprocessError):
            return False

    def pip_install(self, pkg):
        if self.proc is not None and self.proc.poll() is None:
            self.root.bell()
            return
        if self._det.is_alive():
            self._det.join()
        if not self.py:
            messagebox.showerror(APP, "Python was not found. Install Python from python.org (Windows, Mac) or with your package manager (Linux) and try again.")
            return
        if self.py_version.endswith("(bundled)"):
            messagebox.showinfo(APP, "PyIDE is using its built-in Python, which cannot install packages.\n\n"
                                     "Install Python from python.org (tick \"Add python.exe to PATH\"), "
                                     "then restart PyIDE.")
            return
        if not messagebox.askokcancel(APP, f"Install \"{pkg}\" from PyPI with pip?\n\n"
                                           "Only continue if you trust this package name."):
            return
        if sys.platform != "win32" and self.py_managed(self.run_python()):
            messagebox.showinfo(APP, "Your operating system manages this Python, so pip may not install into it.\n\n"
                                     "Use Project > Create virtual environment (open a folder first). "
                                     "PyIDE then installs packages into that environment.")
            return
        self.exit_step()
        self.clear_out()
        self.rid += 1
        rid = self.rid
        self.out_write("cmd", f"$ python -m pip install {pkg}\n")
        try:
            p = subprocess.Popen([self.run_python(), "-m", "pip", "install", pkg], env=self.child_env(),
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        except OSError as ex:
            self.out_write("err", f"Could not start pip: {ex}\n")
            return
        self.proc = p
        self.t0 = time.time()
        a = threading.Thread(target=pump, args=(p.stdout, "out", self.q, rid), daemon=True)
        a.start()

        def waiter():
            a.join()
            self.q.put((rid, "pipdone", (p.wait(), pkg)))
        threading.Thread(target=waiter, daemon=True).start()
        self.refresh_buttons()

    def pip_done(self, code, pkg):
        self.proc = None
        self.refresh_buttons()
        if code == 0:
            self.out_write("meta good", f"\nInstalled {pkg}. Running your program again...\n")
            self.root.after(400, self.run)
        else:
            self.out_write("meta bad", f"\npip failed (exit code {code}). Check the package name and your internet connection.\n")

    def refresh_buttons(self):
        running = self.proc is not None and self.proc.poll() is None
        self.run_btn.config(state="disabled" if running else "normal")
        self.stop_btn.config(state="normal" if running else "disabled")
        self.step_btn.config(state="disabled" if (running or self._tracing) else "normal")
        if self.dbg_btn is not None:
            self.dbg_btn.config(state="disabled" if (running and not self.dbg_paused) or self._tracing else "normal")

    def run(self, debug=False):
        if self.dbg_paused:
            return self.dbg_cmd("continue")
        if self.proc is not None and self.proc.poll() is None:
            return
        if self._tracing:
            return
        if self.pane != "out":
            self.show_pane("out")
        self.exit_step()
        args = self.run_args()
        if args is None:
            return
        if self._det.is_alive():
            self._det.join()
        if not self.py:
            messagebox.showerror(APP, "Python was not found. Install Python from python.org (Windows, Mac) or with your package manager (Linux) and try again.")
            return
        if self.path:
            if self.dirty and not self.save():
                return
            folder, name = os.path.split(self.path)
        else:
            if self.tmpdir is None:
                self.tmpdir = tempfile.mkdtemp(prefix="pyide_")
            folder, name = self.tmpdir, "main.py"
            with open(os.path.join(folder, name), "w", encoding="utf-8", newline="\n") as f:
                f.write(self.get_src() + "\n")
        self.script_name = name
        self.script_dir = folder
        self.run_doc = self.doc
        self.run_src = self.get_src()
        self.clear_out()
        self.run_diag = None
        self.err_buf = ""
        self.rid += 1
        rid = self.rid
        env = self.child_env()
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        py = self.run_python()
        extra = ' ' + self.doc.args.strip() if self.doc.args.strip() else ''
        try:
            if debug:
                self.out_write("cmd", f"$ debug {name}{extra}\n")
                runner, port = self.dbg_prepare(rid)
                cmd = [py, "-u", runner, port, name] + args
                self.dbg_on = True
                self.show_debug_panel()
            else:
                self.out_write("cmd", f"$ python {name}{extra}\n")
                cmd = [py, "-u", name] + args
            self.proc = subprocess.Popen(cmd, cwd=folder, env=env, creationflags=flags,
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except OSError as ex:
            self.out_write("err", f"Could not start Python: {ex}\n")
            self.proc = None
            self.dbg_end()
            return
        self.t0 = time.time()
        p = self.proc
        a = threading.Thread(target=pump, args=(p.stdout, "out", self.q, rid), daemon=True)
        b = threading.Thread(target=pump, args=(p.stderr, "err", self.q, rid), daemon=True)
        a.start()
        b.start()

        def waiter():
            a.join()
            b.join()
            code = p.wait()
            self.q.put((rid, "done", code))
        threading.Thread(target=waiter, daemon=True).start()
        self.refresh_buttons()
        self.entry.focus_set()
        self.mark_error()
        self.update_problem()
        self.redraw_lnums()

    def stop(self):
        p = self.proc
        if p is not None and p.poll() is None:
            self.stopped = self.rid
            try:
                p.kill()
            except OSError:
                pass

    def send_input(self, e=None):
        p = self.proc
        if p is None or p.poll() is not None:
            self.root.bell()
            return
        s = self.entry.get()
        self.entry.delete(0, "end")
        self.out_write("in", s + "\n")
        try:
            p.stdin.write((s + "\n").encode("utf-8"))
            p.stdin.flush()
        except (OSError, ValueError):
            pass

    def close_stdin(self, e=None):
        p = self.proc
        if p is not None and p.poll() is None:
            try:
                p.stdin.close()
            except OSError:
                pass
        return "break"

    def poll(self):
        n = 0
        try:
            while n < 300:
                rid, kind, payload = self.q.get_nowait()
                n += 1
                if kind.startswith("con_"):
                    self.con_event(rid, kind, payload)
                    continue
                if kind.startswith("pkg_"):
                    self.side_event(kind, payload)
                    continue
                if kind.startswith("x_"):
                    self.x_event(kind, payload)
                    continue
                if rid != self.rid:
                    continue
                if kind == "dbg":
                    self.dbg_event(payload)
                elif kind == "trace":
                    self.got_trace(payload)
                elif kind == "pipdone":
                    self.pip_done(*payload)
                elif kind == "done":
                    self.finish(payload)
                else:
                    if kind == "err":
                        payload = self.clean_err(payload)
                        if not self.err_buf and payload.startswith('  File "'):
                            # A syntax error is printed without a header by Python itself.
                            head = "Traceback (most recent call last):\n"
                            self.err_buf = head
                            self.out_write("err", head)
                        self.err_buf += payload
                    self.out_write(kind, payload)
        except queue.Empty:
            pass
        if self._upd is not None:
            r, self._upd = self._upd, None
            self.on_update_info(r)
        if self._dl is not None:
            self.dl_tick()
        if self._ver is not None and not self._ver_shown:
            self._ver_shown = True
            self.st_ver.config(text=f"Python {self._ver}" if self._ver != "-" else "Python not found")
        self._tw += 1
        if self._tw >= 33:
            self._tw = 0
            self.watch_theme()
        self._ar += 1
        if self._ar >= 660:
            self._ar = 0
            self.autosave()
            self.autosave_files()
        self.root.after(30, self.poll)

    def clean_err(self, s):
        """Python prints the script's absolute path; show just its name, like main.py."""
        full = os.path.abspath(os.path.join(self.script_dir, self.script_name))
        for p in {full, os.path.realpath(full)}:
            s = s.replace(f'File "{p}"', f'File "{self.script_name}"')
        return s

    def finish(self, code):
        self.dbg_end()
        secs = time.time() - self.t0
        self.record_run(code, secs)
        o = self.out
        if o.get("end-2c", "end-1c") not in ("\n", ""):
            self.out_write("out", "\n")
        if getattr(self, "stopped", None) == self.rid:
            self.out_write("meta bad", "\n[Process stopped]\n")
        else:
            self.out_write("meta " + ("bad" if code else "good"),
                           f"\n[Process finished with exit code {code} in {secs:.2f}s]\n")
        if code and getattr(self, "stopped", None) != self.rid:
            rd = self.parse_traceback()
            if self.run_doc in self.docs:
                self.run_doc.run_diag = rd
        self.proc = None
        self.refresh_buttons()
        self.mark_error()
        self.update_problem()
        self.redraw_lnums()
        self.text.focus_set()

    def parse_traceback(self):
        err = self.err_buf
        hits = re.findall(r'File "([^"]+)", line (\d+)', err)
        mine = [h for h in hits if os.path.basename(h[0]) == self.script_name]
        lines = [l for l in err.splitlines() if l.strip()]
        last = lines[-1] if lines else ""
        m = re.match(r"([A-Za-z_][\w.]*)(?::\s*(.*))?$", last)
        name, msg = (m.group(1), m.group(2) or "") if m else ("Error", last)
        if not mine:
            return None
        return dict(name=name, msg=msg, line=int(mine[-1][1]), col=None)

    # ---- output pane
    def clear_out(self):
        self.out.config(state="normal")
        self.out.delete("1.0", "end")
        self.out.config(state="disabled")
        self.out_len = 0

    def out_write(self, kind, text):
        if not text or self.out_len > 400000:
            return
        self.out_len += len(text)
        o = self.out
        o.config(state="normal")
        tags = tuple(kind.split())
        if kind == "err":
            link_re = re.compile(r'(\s*File ".*", line )(\d+)(.*)', re.S)
            for piece in re.findall(r"[^\n]*\n|[^\n]+", text):
                body = piece.rstrip("\n")
                if re.fullmatch(r"\s*[\^~]+\s*", body):
                    o.insert("end", piece, "caret")
                    continue
                m = re.match(r"([A-Za-z_][\w.]*(?:Error|Exception|Warning|Exit))(:|$)", body)
                if m:
                    o.insert("end", m.group(1), ("err", "name"))
                    o.insert("end", piece[len(m.group(1)):], "err")
                    continue
                m = link_re.match(piece)
                if m and os.path.basename(re.search(r'File "(.*)"', m.group(1)).group(1)) == self.script_name:
                    o.insert("end", m.group(1), "err")
                    o.insert("end", m.group(2), ("err", "link"))
                    o.insert("end", m.group(3), "err")
                    continue
                o.insert("end", piece, "err")
        else:
            o.insert("end", text, tags)
        o.see("end")
        o.config(state="disabled")

    def on_link(self, e):
        o = self.out
        idx = o.index(f"@{e.x},{e.y}")
        rng = o.tag_prevrange("link", f"{idx}+1c")
        if rng:
            try:
                self.goto_line(int(o.get(*rng)))
            except ValueError:
                pass

    def quit(self):
        if not self.maybe_save_all():
            return
        self.save_session()
        clear_recovery()
        self.stop()
        self.con_stop()
        self.tests_stop()
        if self.tmpdir:
            shutil.rmtree(self.tmpdir, ignore_errors=True)
        if self._relaunch:
            try:
                subprocess.Popen(self._relaunch, start_new_session=True, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                pass
        self.root.destroy()


PAIRS = {"(": ")", "[": "]", "{": "}", '"': '"', "'": "'"}
CLOSERS = ")]}\"'"


def main():
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    root = tk.Tk()

    def report(exc, val, tb):
        import traceback
        text = "".join(traceback.format_exception(exc, val, tb))
        log_error(text)
        try:
            if GITHUB_REPO:
                if messagebox.askyesno(APP + " - unexpected error", text[-1200:] +
                                       "\n\nOpen a pre-filled problem report on GitHub?"):
                    webbrowser.open(issue_url(GITHUB_REPO, "Problem: unexpected error", report_body("bug", text)))
            else:
                messagebox.showerror(APP + " - unexpected error", text[-1800:])
        except Exception:
            pass

    root.report_callback_exception = report
    try:
        IDE(root, sys.argv[1:])
    except Exception:
        report(*sys.exc_info())
        return
    root.mainloop()


if __name__ == "__main__":
    main()
