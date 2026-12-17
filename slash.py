#!/usr/bin/env python3
"""
SaMIGEN - Modified Version
- Saves accounts to ACCOUNTS.txt (uid:password)
- Account name format: SLASH<random>
- Beautiful animated terminal design
"""

import os
import sys
import json
import time
from datetime import datetime
import random
import hashlib
import hmac
import threading
from concurrent.futures import ThreadPoolExecutor

import requests
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

TOR_PROXY = "socks5h://127.0.0.1:9050"
_tor_proc = None


def _tor_port_open(host="127.0.0.1", port=9050, timeout=1.0) -> bool:
    import socket
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _stop_tor():
    global _tor_proc
    if _tor_proc is not None and _tor_proc.poll() is None:
        try:
            _tor_proc.terminate()
            _tor_proc.wait(timeout=3)
        except Exception:
            try:
                _tor_proc.kill()
            except Exception:
                pass
        _tor_proc = None


def ensure_tor(timeout: int = 45):
    """Auto-start Tor in the background if 127.0.0.1:9050 is not already active."""
    global _tor_proc
    import subprocess
    import atexit

    if _tor_port_open():
        log_ok(f"Tor active on {CREAM}127.0.0.1:9050{RST}")
        return

    tor_bin = shutil.which("tor")
    if not tor_bin:
        log_err(f"Tor not found! Run: {YELLOW}pkg install tor{RST}")
        raise RuntimeError("Tor binary not installed")

    log_info("Starting Tor in background...")
    _tor_proc = subprocess.Popen(
        [tor_bin],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    atexit.register(_stop_tor)

    ready_ev = threading.Event()
    boot_pct = [0]

    def _drain_tor_output():
        try:
            for line in _tor_proc.stdout:
                m = _re.search(r"Bootstrapped (\d+)%", line)
                if m:
                    boot_pct[0] = int(m.group(1))
                if "Bootstrapped 100%" in line:
                    ready_ev.set()
        except Exception:
            pass

    threading.Thread(target=_drain_tor_output, daemon=True).start()

    deadline = time.time() + timeout
    last_pct = -1
    while time.time() < deadline:
        if _tor_proc.poll() is not None:
            sys.stdout.write("\r\033[2K")
            log_err("Tor exited unexpectedly")
            raise RuntimeError("Tor failed to start")
        if boot_pct[0] != last_pct:
            last_pct = boot_pct[0]
            with print_lock:
                sys.stdout.write(f"\r\033[2K  {GOLD}│{RST} {CYAN}▶{RST} Connecting Tor... {CREAM}{BOLD}{last_pct}%{RST}")
                sys.stdout.flush()
        if ready_ev.is_set() and _tor_port_open():
            with print_lock:
                sys.stdout.write("\r\033[2K")
            log_ok(f"Tor connected & ready on {CREAM}127.0.0.1:9050{RST}")
            return
        time.sleep(0.2)

    if _tor_port_open():
        log_ok(f"Tor active on {CREAM}127.0.0.1:9050{RST}")
        return
    log_err("Tor startup timed out")
    raise RuntimeError("Tor startup timed out")


# ══════════════════════════════════════════════════════════════════════════════
#  CONSTANTS
# ══════════════════════════════════════════════════════════════════════════════
AES_KEY = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
AES_IV  = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])

CLIENT_SECRET = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
APP_ID = 100067

OAUTH_REGISTER_URL    = "https://100067.connect.garena.com/api/v2/oauth/guest:register"
OAUTH_TOKEN_URL       = "https://100067.connect.garena.com/oauth/guest/token/grant"
MAJOR_REGISTER_URL    = "https://loginbp.ppmainecoonghj.com/MajorRegister"
NEWBIE_URL            = "https://loginbp.ppmainecoonghj.com/ChooseNewbieChoice"
MAJOR_LOGIN_URL       = "https://loginbp.ppmainecoonghj.com/MajorLogin"
GENERATE_NICKNAME_URL = "https://loginbp.ppmainecoonghj.com/GenerateNickname"
UPDATE_BIO_URLS = [
    "https://clientbp.ppmainecoonghj.com/UpdateSocialBasicInfo",
    "https://client.ind.freefiremobile.com/UpdateSocialBasicInfo",
]
DEFAULT_BIO = "[b][c][FF2E63]╭─ |\n★ɪɴꜱᴛᴀ★┆[FFD319]sushansly"

GETLOGIN_HOST_IND   = "client.ind.freefiremobile.com"
GETLOGIN_HOST_OTHER = "clientbp.ggpolarbear.com"

ACCOUNTS_TXT_FILE = "ACCOUNTS.txt"

# Fixed value from working version — DO NOT randomize
X_GA_SV = "1789636317"


# ══════════════════════════════════════════════════════════════════════════════
#  BEAUTIFUL ANIMATED TERMINAL UI
# ══════════════════════════════════════════════════════════════════════════════
import shutil
import re as _re

RST = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
CYAN = "\033[38;2;34;211;238m"
GREEN = "\033[38;2;74;222;128m"
YELLOW = "\033[38;2;250;204;21m"
RED = "\033[38;2;248;113;113m"
MAGENTA = "\033[38;2;245;158;11m"
BLUE = "\033[38;2;96;165;250m"
WHITE = "\033[38;2;248;250;252m"
BG_BLACK = "\033[40m"

GOLD = "\033[38;2;192;132;252m"
CREAM = "\033[38;2;248;250;252m"
AMBER = "\033[38;2;168;85;247m"
INSTA_PINK = "\033[38;2;244;114;182m"
MUTED = "\033[38;2;148;163;184m"

print_lock = threading.Lock()
file_lock = threading.RLock()
stop_flag = threading.Event()
_anim_thread = None
_anim_stop = threading.Event()
_anim_pause = threading.Event()
_ANSI_STRIP = _re.compile(r"\033\[[0-9;]*m")
_live_hud_lines = 0


def _clear_live_hud():
    global _live_hud_lines
    if _live_hud_lines > 0:
        sys.stdout.write(f"\033[{_live_hud_lines}A\r\033[J\033[?25h")
        _live_hud_lines = 0


_BRAILLE_BITS = (
    (0x01, 0x08),
    (0x02, 0x10),
    (0x04, 0x20),
    (0x40, 0x80),
)


def _render_wave_rows(phase: float, cols: int = 48, rows: int = 3) -> list:
    """Render a smooth ~90-FPS dual sine-wave + particle field in Unicode Braille."""
    from math import sin, cos
    px_w = cols * 2
    px_h = rows * 4
    ph1 = phase * 6.2831853
    ph2 = ph1 * 1.3
    grid = [[0] * cols for _ in range(rows)]
    for x in range(px_w):
        nx = x / px_w
        y1 = int((0.5 + 0.40 * sin(nx * 10.0531 - ph1)) * (px_h - 1))
        y2 = int((0.5 + 0.34 * cos(nx * 14.4513 + ph2)) * (px_h - 1))
        for y in (y1, y2):
            if 0 <= y < px_h:
                grid[y // 4][x // 2] |= _BRAILLE_BITS[y % 4][x % 2]
        # Subtle sparkle particle
        if (x + int(phase * 96)) % 19 == 0:
            yp = int((0.5 + 0.42 * sin(nx * 9.0 + phase * 12.566)) * (px_h - 1))
            if 0 <= yp < px_h:
                grid[yp // 4][x // 2] |= _BRAILLE_BITS[yp % 4][x % 2]
    out_rows = []
    for r in range(rows):
        line = []
        for c in range(cols):
            ch = chr(0x2800 + grid[r][c])
            col_code = _grad_rgb((c / max(1, cols - 1)) + phase + r * 0.08)
            line.append(f"{col_code}{ch}")
        out_rows.append("".join(line) + RST)
    return out_rows


def _term_cols() -> int:
    try:
        return os.get_terminal_size().columns
    except OSError:
        return shutil.get_terminal_size((80, 24)).columns


def _center_pad(text: str) -> str:
    vis = len(_ANSI_STRIP.sub("", text))
    return " " * max(0, (_term_cols() - vis) // 2)


def _box_row(border_col: str, left: str, inner: str, right: str, width: int = 54) -> str:
    vis_inner = len(_ANSI_STRIP.sub("", inner))
    pad = max(0, width - vis_inner - 2)
    return f"  {border_col}{left}{RST}{inner}{' ' * pad}{border_col}{right}{RST}"


def _grad_rgb(t: float):
    """Symmetric Electric Violet -> Neon Cyan -> Luxury Gold gradient."""
    t = t % 1.0
    d = abs(t - 0.5) * 2.0
    c_violet = (168, 85, 247)
    c_cyan = (34, 211, 238)
    c_gold = (250, 204, 21)
    if d < 0.50:
        k = d / 0.50
        r = int(c_violet[0] + (c_cyan[0] - c_violet[0]) * k)
        g = int(c_violet[1] + (c_cyan[1] - c_violet[1]) * k)
        b = int(c_violet[2] + (c_cyan[2] - c_violet[2]) * k)
    else:
        k = (d - 0.50) / 0.50
        r = int(c_cyan[0] + (c_gold[0] - c_cyan[0]) * k)
        g = int(c_cyan[1] + (c_gold[1] - c_cyan[1]) * k)
        b = int(c_cyan[2] + (c_gold[2] - c_cyan[2]) * k)
    return f"\033[38;2;{r};{g};{b}m"


def _render_spectrum_row(phase: float, cols: int = 48) -> str:
    """Render a smooth animated audio-spectrum equalizer row."""
    from math import sin, cos
    bars = "▁▂▃▄▅▆▇█"
    out = []
    ph = phase * 6.2831853
    for c in range(cols):
        nx = c / max(1, cols - 1)
        amp = 0.5 + 0.35 * sin(nx * 14.0 - ph * 2.0) + 0.15 * cos(nx * 27.0 + ph * 3.0)
        idx = max(0, min(7, int(amp * 7.99)))
        col_code = _grad_rgb(nx + phase)
        out.append(f"{col_code}{bars[idx]}")
    return "".join(out) + RST


def _grad_line(text: str, bold: bool = True, phase: float = 0.0) -> str:
    """Apply moving horizontal gold gradient to a string."""
    n = max(1, len(text) - 1)
    prefix = BOLD if bold else ""
    out = []
    for i, ch in enumerate(text):
        if ch == " ":
            out.append(" ")
        else:
            out.append(f"{_grad_rgb((i / n) + phase)}{prefix}{ch}")
    return "".join(out) + RST


def clear_screen():
    sys.stdout.write("\033[r\033[2J\033[3J\033[H")
    sys.stdout.flush()


def typewriter(text, color=GOLD, delay=0.01, newline=True):
    """Typewriter animation"""
    with print_lock:
        for ch in text:
            sys.stdout.write(f"{color}{ch}{RST}")
            sys.stdout.flush()
            time.sleep(delay)
        if newline:
            sys.stdout.write("\n")
            sys.stdout.flush()


def smooth_print(text, color=GOLD):
    """Instant print with color"""
    with print_lock:
        print(f"{color}{text}{RST}", flush=True)


def spinner(text, duration=0.8, color=GOLD):
    """Clean non-colliding wait for multi-threaded workers"""
    time.sleep(min(duration, 0.25))


def animate_bar(text, color=GOLD, width=28, duration=0.65):
    """Buttery-smooth gradient progress bar animation"""
    label = text.strip()
    for i in range(width + 1):
        bar = "".join(f"{_grad_rgb(j / max(1, width - 1))}█" for j in range(i))
        empty = f"{DIM}{'─' * (width - i)}{RST}"
        pct = int(i / width * 100)
        with print_lock:
            sys.stdout.write(f"\r  {GOLD}▸ {label}{RST} [{bar}{RST}{empty}] {CREAM}{BOLD}{pct}%{RST}")
            sys.stdout.flush()
        time.sleep(duration / width)
    with print_lock:
        sys.stdout.write("\n")
        sys.stdout.flush()


def _banner_loop(art):
    """30 FPS liquid gold-gradient wave on the centered SLASH banner (rows 6-11)."""
    import atexit
    atexit.register(lambda: sys.stdout.write("\033[r\033[?25h"))
    phase = 0.0
    while not _anim_stop.is_set() and not stop_flag.is_set():
        if _anim_pause.is_set():
            time.sleep(0.05)
            continue
        phase = (phase + 0.012) % 1.0
        buf = ["\033[s\033[?25l"]
        for idx, line in enumerate(art):
            pad = _center_pad(line)
            buf.append(f"\033[{6 + idx};1H{pad}{_grad_line(line, bold=True, phase=phase + idx * 0.02)}")
        buf.append("\033[u\033[?25h")
        with print_lock:
            sys.stdout.write("".join(buf))
            sys.stdout.flush()
        time.sleep(0.011)


def banner():
    """Show centered gold-gradient banner with arrival animation + continuous wave"""
    global _anim_thread
    _anim_stop.set()
    if _anim_thread and _anim_thread.is_alive():
        _anim_thread.join(timeout=0.3)
    _anim_stop.clear()

    clear_screen()
    art = [
        "███████╗██╗      █████╗ ███████╗██╗  ██╗",
        "██╔════╝██║     ██╔══██╗██╔════╝██║  ██║",
        "███████╗██║     ███████║███████╗███████║",
        "╚════██║██║     ██╔══██║╚════██║██╔══██║",
        "███████║███████╗██║  ██║███████║██║  ██║",
        "╚══════╝╚══════╝╚═╝  ╚═╝╚══════╝╚═╝  ╚═╝",
    ]
    top_1 = f"{INSTA_PINK}◎{RST}  {WHITE}{BOLD}DM ON INSTA{RST}  {INSTA_PINK}◎{RST}"
    top_2 = f"{GOLD}♛{RST}  {YELLOW}{BOLD}@ s u s h a n s l y{RST}  {GOLD}♛{RST}"
    div_top = "─" * 30
    sub_txt = f"{GOLD}◈{RST}  {CREAM}{BOLD}BY SLASH !! EDITION{RST}  {GOLD}◈{RST}"
    div_bot = "─" * 16 + " ♛ " + "─" * 16

    with print_lock:
        # Row 1: blank margin
        sys.stdout.write("\033[1;1H\n")
        # Row 2-4: Insta header arrival
        print(_center_pad(top_1) + top_1, flush=True)
        time.sleep(0.025)
        print(_center_pad(top_2) + top_2, flush=True)
        time.sleep(0.025)
        print(_center_pad(div_top) + _grad_line(div_top, bold=False), flush=True)
        # Row 5: blank
        print(flush=True)
        # Row 6-11: SLASH arrival sweep
        for line in art:
            print(_center_pad(line) + _grad_line(line, bold=True, phase=0.0), flush=True)
            time.sleep(0.025)
        # Row 12: blank
        print(flush=True)
        # Row 13-14: Edition + divider
        print(_center_pad(sub_txt) + sub_txt, flush=True)
        time.sleep(0.025)
        print(_center_pad(div_bot) + _grad_line(div_bot, bold=False), flush=True)
        # Row 15: blank, then lock scroll region at row 16+
        print(flush=True)
        sys.stdout.write("\033[16;1H")
        sys.stdout.flush()

    _anim_thread = threading.Thread(target=_banner_loop, args=(art,), daemon=True)
    _anim_thread.start()


def log_step(icon, color, text):
    with print_lock:
        print(f"  {GOLD}│{RST} {color}{icon}{RST} {text}", flush=True)


def log_ok(text):
    with print_lock:
        print(f"  {GOLD}│{RST} {GREEN}✓{RST} {text}", flush=True)


def log_err(text):
    with print_lock:
        print(f"  {GOLD}│{RST} {RED}✗{RST} {text}", flush=True)


def log_info(text):
    with print_lock:
        print(f"  {GOLD}│{RST} {CYAN}▶{RST} {text}", flush=True)


def log_warn(text):
    with print_lock:
        print(f"  {GOLD}│{RST} {YELLOW}⚠{RST} {text}", flush=True)


# ══════════════════════════════════════════════════════════════════════════════
#  USER-AGENT POOL
# ══════════════════════════════════════════════════════════════════════════════
MSDK_USER_AGENTS = [
    "GarenaMSDK/4.0.42(KB2003 ;Android 13;en;HK;app 2.130.1 2019118332;)",
    "GarenaMSDK/4.0.42(SM-G998B ;Android 14;en;IN;app 2.131.0 2019118527;)",
    "GarenaMSDK/4.0.42(CPH2095 ;Android 12;en;ID;app 2.129.1 2019118142;)",
    "GarenaMSDK/4.0.42(Redmi 2404ARN45A ;Android 13;en;IN;app 2.132.0 2019118721;)",
    "GarenaMSDK/4.0.42(Pixel 6 ;Android 14;en;US;app 2.131.1 2019118602;)",
    "GarenaMSDK/4.0.42(OnePlus 9 Pro ;Android 13;en;IN;app 2.132.2 2019118783;)",
    "GarenaMSDK/4.0.42(Xiaomi 13 Pro ;Android 14;en;ID;app 2.130.2 2019118441;)",
    "GarenaMSDK/4.0.42(realme RMX2189 ;Android 10;en;IN;app 2.130.0 2019118321;)",
]

UNITY_USER_AGENTS = [
    "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
    "UnityPlayer/2021.3.27f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
    "UnityPlayer/2022.3.47f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
    "UnityPlayer/2020.3.45f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
]


def pick_msdk_ua():    return random.choice(MSDK_USER_AGENTS)
def pick_unity_ua():   return random.choice(UNITY_USER_AGENTS)


# ══════════════════════════════════════════════════════════════════════════════
#  INPUT
# ══════════════════════════════════════════════════════════════════════════════
def prompt_int(prompt: str, default: int, min_v: int = 1, max_v: int = 10**9) -> int:
    while True:
        try:
            raw = input(f"  {GOLD}│{RST} {CREAM}{BOLD}{prompt}{RST} {MUTED}[default {default}]{RST} {GOLD}›{RST} {YELLOW}").strip()
            sys.stdout.write(RST)
            sys.stdout.flush()
        except (EOFError, KeyboardInterrupt):
            sys.stdout.write(RST)
            print(); return default
        if not raw: return default
        if not raw.isdigit():
            print(f"  {GOLD}│{RST} {RED}✗ Enter a number ({min_v}–{max_v}){RST}")
            continue
        n = int(raw)
        if not (min_v <= n <= max_v):
            print(f"  {GOLD}│{RST} {RED}✗ Enter a number ({min_v}–{max_v}){RST}")
            continue
        return n


def prompt_str(prompt: str, default: str) -> str:
    try:
        raw = input(f"  {GOLD}│{RST} {CREAM}{BOLD}{prompt}{RST} {MUTED}[default {default}]{RST} {GOLD}›{RST} {YELLOW}").strip()
        sys.stdout.write(RST)
        sys.stdout.flush()
    except (EOFError, KeyboardInterrupt):
        sys.stdout.write(RST)
        print(); return default
    if not raw:
        return default
    if raw.lower() in ("none", "skip", "off", "0"):
        return ""
    return raw


# ══════════════════════════════════════════════════════════════════════════════
#  PROTOBUF
# ══════════════════════════════════════════════════════════════════════════════
def write_varint(v: int) -> bytes:
    r = []
    while v > 127:
        r.append((v & 0x7F) | 0x80); v >>= 7
    r.append(v); return bytes(r)

def write_varint_field(fn, v): return write_varint((fn << 3) | 0) + write_varint(v)

def write_string_field(fn, v):
    b = v.encode("utf-8")
    return write_varint((fn << 3) | 2) + write_varint(len(b)) + b

def write_bytes_field(fn, v):
    return write_varint((fn << 3) | 2) + write_varint(len(v)) + v

def assemble_proto(fields) -> bytes:
    data = bytearray()
    for k, v in fields.items():
        if isinstance(v, int):
            data.extend(write_varint_field(k, v))
        elif isinstance(v, str):
            data.extend(write_string_field(k, v))
        elif isinstance(v, (bytes, bytearray)):
            data.extend(write_bytes_field(k, bytes(v)))
    return bytes(data)

def aes_encrypt(plain: bytes) -> bytes:
    return AES.new(AES_KEY, AES.MODE_CBC, AES_IV).encrypt(pad(plain, AES.block_size))

def aes_decrypt(ct: bytes) -> bytes:
    return unpad(AES.new(AES_KEY, AES.MODE_CBC, AES_IV).decrypt(ct), AES.block_size)

def read_varint(data, offset):
    r, s = 0, 0
    while True:
        if offset >= len(data): raise IndexError("eof")
        b = data[offset]; r |= (b & 0x7F) << s; offset += 1
        if not (b & 0x80): break
        s += 7
    return r, offset

def parse_proto(data) -> dict:
    result, offset = {}, 0
    while offset < len(data):
        try:
            tag, offset = read_varint(data, offset)
        except Exception:
            break
        fn, wt = tag >> 3, tag & 0x7
        try:
            if wt == 0:
                v, offset = read_varint(data, offset)
                result[fn] = v
            elif wt == 2:
                ln, offset = read_varint(data, offset)
                v = data[offset:offset + ln]; offset += ln
                try: result[fn] = v.decode("utf-8")
                except: result[fn] = v.hex()
            elif wt == 1:
                result[fn] = data[offset:offset + 8].hex(); offset += 8
            elif wt == 5:
                result[fn] = data[offset:offset + 4].hex(); offset += 4
            else:
                break
        except Exception:
            break
    return result


# ══════════════════════════════════════════════════════════════════════════════
#  XOR
# ══════════════════════════════════════════════════════════════════════════════
XOR_KEY = [0x30,0x30,0x30,0x32,0x30,0x31,0x37,0x30,0x30,0x30,0x30,0x30,0x32,0x30,0x31,0x37,
           0x30,0x30,0x30,0x30,0x30,0x32,0x30,0x31,0x37,0x30,0x30,0x30,0x30,0x30,0x32,0x30]

def xor_open_id(open_id: str) -> bytes:
    b = open_id.encode("utf-8")
    return bytes(x ^ XOR_KEY[i % len(XOR_KEY)] for i, x in enumerate(b))


FIELD_22_HEX = (
    "474752450101010062020000a78910bd098e3ff2e4345d59a31db114ea088f37e32e65"
    "212ff96621793d9eb78720d0bf2ac95176569765247ada5eb01376b3b9931794a4946"
    "d76ef8890779f3f2129317e6e1cb2fdcf7b06247cea343b8d4f167eff85a2e1dfe99"
    "b4583a7e1a155dbe7f7f85cff3b223eb77222ec1228f3ee1ef6ce7f8ca24b00a554"
    "e497328812f8df74c82d519ae3e3ceab436eb145e8a517089a7cef6a4efb22214b2"
    "a4b19989b74807584afe5e52825e7ac60e19a596a9bf02d961de6a0ed2515ec6023"
    "fdb7684d9464b97b21c527ce61b6bee4ef30d20a1fa33a996952d44d44e44f2f86c"
    "768aaf2a7808ad60f91048dca0207961ba7c2555c48341b30190debc775edb2cee24"
    "4cf51fca3760ce4388be2db45e80b813b5beb9c784007b7762d7a1e428affc8a3a4"
    "cd76cbaef648a274297fde33233dccd3f272cb77f39a1affe0365a24954111f768f72"
    "0e77535af024bea2b2726c3bac992374755c3deacf09235e6865d456e651680d115a"
    "751a797225eaacdf9a513cf104526e1a32e5296e111a33ae581a63850837921df848"
    "9adfd41ea895b7cf3f5b2e45d538a6e4f032f590ccbb7daf5fa9c50adadee0799661"
    "4c3f957bda349e6c484fdf55970d1943ad7955a76671298b6d98b636b69ebde6bc94"
    "dbd93ac3393a6ae230130445b2d744189167854a5617be2393e7d8fbb5719a1b4754"
    "1ba466167e3e05a6c244f1301ee2035acf94dffc8adbde747d5cd85e35ead3acc372"
    "a59c4220e54bf63f9d80485f3de2518495c1d0f78c911d2da595911fd2a1989cf17"
    "cf3ded5f6c92dea64d675c555c11df92d6c517ca5d0d61a8962f43f76ec7e87596c"
    "8325ebf9ab0f8e6d2eca33c511ceac6980906ebd68c478665591dcecf788ec6ef34c"
    "fbe3fcc279c6147c5bf91cd43cdc9704236"
)


# ══════════════════════════════════════════════════════════════════════════════
#  API CALLS
# ══════════════════════════════════════════════════════════════════════════════
def generate_signature(payload: dict) -> str:
    body = json.dumps(payload, separators=(",", ":"))
    return hmac.new(CLIENT_SECRET.encode("utf-8"), body.encode("utf-8"), hashlib.sha256).hexdigest()


def register_guest(session, password, ua):
    payload = {"app_id": APP_ID, "client_type": 2, "password": password, "source": 2}
    signature = generate_signature(payload)
    body = json.dumps(payload, separators=(",", ":"))

    headers = {
        "User-Agent": ua,
        "Accept": "application/json",
        "Content-Type": "application/json; charset=utf-8",
        "Connection": "Keep-Alive",
        "Accept-Encoding": "gzip",
        "Authorization": f"Signature {signature}",
    }

    resp = session.post(OAUTH_REGISTER_URL, data=body, headers=headers, timeout=25)
    if resp.status_code != 200:
        raise Exception(f"Register HTTP {resp.status_code}")

    data = resp.json()
    if data.get("code") != 0:
        raise Exception(f"Register failed: {data}")

    return str(data["data"]["uid"])


def get_token_legacy(session, uid, password, ua):
    payload = {
        "uid": uid, "password": password,
        "response_type": "token", "client_type": "2",
        "client_secret": CLIENT_SECRET, "client_id": "100067",
    }
    headers = {
        "User-Agent": ua,
        "Accept": "application/json",
        "Accept-Encoding": "gzip",
        "Connection": "Keep-Alive",
    }

    resp = session.post(OAUTH_TOKEN_URL, data=payload, headers=headers, timeout=25)
    if resp.status_code != 200:
        raise Exception(f"Token HTTP {resp.status_code}")

    data = resp.json()
    at, oid = data.get("access_token"), data.get("open_id")
    if not at or not oid:
        raise Exception(f"Token grant failed")
    return at, oid


_SUPERSCRIPT_DIGITS = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def generate_nickname(prefix: str = "SLASH"):
    """Generate nickname: <prefix> + 4 superscript digits (default SLASH)"""
    clean = (prefix or "SLASH").strip() or "SLASH"
    num_str = f"{random.randint(0, 9999):04d}".translate(_SUPERSCRIPT_DIGITS)
    return f"{clean}{num_str}"


def send_major_register(session, name, access_token, open_id, ua):
    field14_bytes = xor_open_id(open_id)
    fields = {
        1: name, 2: access_token, 3: open_id,
        5: 102000007, 6: 4, 7: 1, 13: 1,
        14: field14_bytes,
        15: "en", 16: 2, 20: "2.133.8", 21: 1,
        22: bytes.fromhex(FIELD_22_HEX),
    }

    plain = assemble_proto(fields)
    encrypted = aes_encrypt(plain)

    headers = {
        "Host": MAJOR_REGISTER_URL.split("/")[2],
        "User-Agent": ua,
        "Accept": "*/*",
        "Accept-Encoding": "deflate, gzip",
        "X-GA-SV": X_GA_SV,
        "Authorization": "Bearer",
        "X-GA": "v1 1",
        "ReleaseVersion": "OB55",
        "Content-Type": "application/x-www-form-urlencoded",
        "X-Unity-Version": "2018.4.12f1",
        "Content-Length": str(len(encrypted)),
    }

    resp = session.post(MAJOR_REGISTER_URL, data=encrypted, headers=headers,
                        timeout=25, verify=False)
    if resp.status_code != 200:
        raise Exception(f"MajorRegister HTTP {resp.status_code}")

    return parse_proto(resp.content)


def send_newbie_choice(session, account_id, choice=3, ua=None):
    plain = assemble_proto({1: int(account_id), 2: 1, 3: int(choice)})
    encrypted = aes_encrypt(plain)

    headers = {
        "Host": "loginbp.ppmainecoonghj.com",
        "User-Agent": ua or "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
        "Accept": "*/*",
        "Accept-Encoding": "deflate, gzip",
        "X-GA-SV": X_GA_SV,
        "Authorization": "Bearer",
        "X-GA": "v1 1",
        "ReleaseVersion": "OB55",
        "Content-Type": "application/x-www-form-urlencoded",
        "X-Unity-Version": "2018.4.12f1",
        "Content-Length": str(len(encrypted)),
    }

    resp = session.post(NEWBIE_URL, headers=headers, data=encrypted,
                        timeout=25, verify=False)
    if resp.status_code != 200:
        raise Exception(f"ChooseNewbieChoice HTTP {resp.status_code}")
    return resp


# ══════════════════════════════════════════════════════════════════════════════
#  MAJORLOGIN
# ══════════════════════════════════════════════════════════════════════════════
IP_ADDRESSES = [
    "151.158.158.220", "151.158.158.221", "151.158.158.222", "151.158.158.223",
    "151.158.158.224", "151.158.158.225", "151.158.158.226", "151.158.158.227",
    "151.158.158.228", "151.158.158.229", "151.158.158.230", "151.158.158.231",
    "151.158.158.232", "151.158.158.233", "151.158.158.234", "151.158.158.235",
    "151.158.158.236", "151.158.158.237", "151.158.158.238", "151.158.158.239",
]

random_ip = random.choice(IP_ADDRESSES)


def build_major_login_payload(access_token, open_id, platform_type=4):
    return {
        3: time.strftime("%Y-%m-%d %H:%M:%S"),
        4: "free fire",
        5: 1,
        7: "2.133.9",
        8: "Android OS 10 / API-29 (QP1A.190711.020/1617006012)",
        9: "Handheld",
        10: "Vi India",
        11: "WIFI",
        12: 1600,
        13: 720,
        14: "320",
        15: "ARM64 FP ASIMD AES | 2301 | 8",
        16: 2799,
        17: "PowerVR Rogue GE8320",
        18: "OpenGL ES 3.2 build 1.11@5425693",
        19: "Google|9f7d6b8b-b10c-454a-852d-06332cd498eb",
        20: random_ip,
        21: "en",
        22: open_id,
        23: str(platform_type),
        24: "Handheld",
        25: "realme RMX2189",
        26: "TW",
        29: access_token,
        30: 1,
        41: "Vi India",
        42: "WIFI",
        57: "1ac4b80ecf0478a44203bf8fac6120f5",
        60: 19799, 61: 2536, 62: 5056, 64: 2768,
        65: 19999, 66: 2536, 67: 19799,
        73: 1,
        74: "/data/app/com.dts.freefiremax-ShI7E0dK8p1IiZ785pvuVQ==/lib/arm64",
        76: 2,
        77: "38f4751a330688ab124c2c804cec90a5|/data/app/com.dts.freefiremax-ShI7E0dK8p1IiZ785pvuVQ==/base.apk",
        78: 2, 79: 2, 81: "64", 83: "2019118527",
        86: "OpenGLES3", 87: 3071, 88: 4,
        92: 67920, 93: "android_max",
        94: "KqsHT+UrR1HKqb6+1db+Ofei+NtZr2+hbiBo3yKDL8w+8E3S5qF2IgEEe1fFQFyHRzl4iyHjHp+QsfeLbjJ6+DidTiKxm0ak2uYYa6QR4nAUdlZR",
        95: 111107,
        96: '{"cur_rate":null,"support_etc2":true}',
        97: 1, 98: 1, 99: "4", 100: "4", 102: "",
        104: 83812, 105: 1,
        106: "https://dl-bs.ggpolarbear.com/live/ABHotUpdates/|https://core-bs.ggpolarbear.com/live/ABHotUpdates/|a4332cb1c1a84e51dd77441e4856ed5a",
        107: "1.9393e7b8e53e8aeb",
    }


def send_major_login(session, access_token, open_id, platform_type=4, ua=None):
    body = build_major_login_payload(access_token, open_id, platform_type)
    plain = assemble_proto(body)
    encrypted = aes_encrypt(plain)

    headers = {
        "Host": "loginbp.ppmainecoonghj.com",
        "User-Agent": ua or "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
        "Accept": "*/*",
        "Accept-Encoding": "deflate, gzip",
        "X-GA-SV": X_GA_SV,
        "Authorization": "Bearer",
        "X-GA": "v1 1",
        "ReleaseVersion": "OB55",
        "Content-Type": "application/x-www-form-urlencoded",
        "X-Unity-Version": "2018.4.12f1",
        "Content-Length": str(len(encrypted)),
    }

    resp = session.post(MAJOR_LOGIN_URL, data=encrypted, headers=headers,
                        timeout=25, verify=False)
    if resp.status_code != 200:
        raise Exception(f"MajorLogin HTTP {resp.status_code}")

    PROTOBUF_OFFSET = 64
    if len(resp.content) <= PROTOBUF_OFFSET:
        raise Exception("MajorLogin response too short")

    return parse_proto(resp.content[PROTOBUF_OFFSET:])


def send_update_bio(session, jwt: str, bio_text: str, ua=None):
    """Set in-game social bio via UpdateSocialBasicInfo (OB55)."""
    if not bio_text:
        return False, "skipped"
    plain = write_varint_field(2, 17) + write_string_field(8, bio_text) + b"\x5a\x00\x62\x00"
    encrypted = aes_encrypt(plain)

    last_err = "failed"
    for url in UPDATE_BIO_URLS:
        host = url.split("/")[2]
        headers = {
            "Host": host,
            "User-Agent": ua or "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "Accept": "*/*",
            "Accept-Encoding": "deflate, gzip",
            "X-GA-SV": X_GA_SV,
            "Authorization": f"Bearer {jwt}",
            "X-GA": "v1 1",
            "ReleaseVersion": "OB55",
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Unity-Version": "2018.4.12f1",
            "Content-Length": str(len(encrypted)),
        }
        for method in ("POST",):
            try:
                req_fn = session.post if method == "POST" else session.get
                resp = req_fn(url, data=encrypted, headers=headers, timeout=5, verify=False)
                if resp.status_code == 200:
                    return True, "OK"
                last_err = f"HTTP {resp.status_code}"
                if resp.status_code != 405:
                    break
            except Exception as ex:
                last_err = str(ex)[:20]
    return False, last_err


# ══════════════════════════════════════════════════════════════════════════════
#  SAVE ACCOUNTS TO ACCOUNTS.txt
# ══════════════════════════════════════════════════════════════════════════════
batch_accounts = []


def clear_account_files():
    """Remove old accounts from ACCOUNTS.txt at the start of a new batch."""
    with file_lock:
        batch_accounts.clear()
        with open(ACCOUNTS_TXT_FILE, "w", encoding="utf-8") as f:
            f.write("")
            f.flush()


def save_account_txt(uid, password, created_at=None):
    """Save account to ACCOUNTS.txt in uid:password format with last update timestamp at bottom."""
    ts = created_at or datetime.now().strftime("%d-%m-%Y %I:%M:%S %p")
    with file_lock:
        batch_accounts.append(f"{uid}:{password}")
        content = "\n".join(batch_accounts) + f"\nLast Updated: {ts}\n"
        with open(ACCOUNTS_TXT_FILE, "w", encoding="utf-8") as f:
            f.write(content)
            f.flush()
    return True


# ══════════════════════════════════════════════════════════════════════════════
#  WORKER
# ══════════════════════════════════════════════════════════════════════════════
def create_one_account(worker_id: int, total: int, counters: dict, bio_text: str = DEFAULT_BIO, name_prefix: str = "SLASH", use_tor: bool = True):
    if worker_id > 1 and use_tor:
        time.sleep(min(2.0, (worker_id - 1) * 0.04))
    attempt = 0
    while not stop_flag.is_set():
        attempt += 1
        session = None
        t0 = time.time()
        try:
            session = requests.Session()
            session.verify = False
            if use_tor:
                pool_slot = (worker_id + attempt) % 10
                tor_auth = f"c{pool_slot}_{int(time.time() // 60)}"
                tor_proxy = f"socks5h://{tor_auth}:x@127.0.0.1:9050"
                session.proxies = {"http": tor_proxy, "https": tor_proxy}
            msdk_ua  = pick_msdk_ua()
            unity_ua = pick_unity_ua()

            # Password
            random_suffix = hashlib.sha256(os.urandom(16)).hexdigest()[:12].upper()
            password = f"SLASH_{random_suffix}"

            # STEP 1-2: Guest register & token
            uid = register_guest(session, password, msdk_ua)
            access_token, open_id = get_token_legacy(session, uid, password, msdk_ua)

            # STEP 3: MajorRegister with nickname retry
            nickname = "Unknown"
            account_id = None
            for reg_attempt in range(1, 3):
                nickname = generate_nickname(name_prefix)
                try:
                    reg_resp = send_major_register(session, nickname,
                                                   access_token, open_id, unity_ua)
                    account_id = reg_resp.get(3)
                    if account_id:
                        break
                except Exception:
                    if reg_attempt < 2:
                        time.sleep(0.03)

            if not account_id:
                raise RuntimeError("MajorRegister failed")

            # STEP 4-5: Newbie & MajorLogin
            send_newbie_choice(session, account_id, choice=3, ua=unity_ua)
            login_resp = send_major_login(session, access_token, open_id,
                                          platform_type=4, ua=unity_ua)
            jwt = login_resp.get(8)
            if isinstance(jwt, bytes):
                jwt = jwt.decode("utf-8", errors="ignore")
            if not jwt:
                raise RuntimeError("JWT missing")

            # STEP 6: Auto-set in-game Bio (non-fatal)
            bio_ok, bio_msg = False, "off"
            if bio_text:
                try:
                    bio_ok, bio_msg = send_update_bio(session, jwt, bio_text, ua=unity_ua)
                except Exception as ex:
                    bio_ok, bio_msg = False, str(ex)[:20]

            # Guard exact total count & save TXT
            with file_lock:
                if counters["success"] >= total:
                    stop_flag.set()
                    break
                created_at = datetime.now().strftime("%d-%m-%Y %I:%M:%S %p")
                save_account_txt(uid, password, created_at)

            # Assign display number & print atomically so cards are ALWAYS #1, #2, #3... in order
            with print_lock:
                if counters.get("printed", 0) >= total:
                    stop_flag.set()
                    break
                counters["success"] += 1
                counters["printed"] = counters.get("printed", 0) + 1
                done = counters["printed"]

                dt = time.time() - t0
                elapsed_all = max(0.1, time.time() - counters.get("start_time", t0))
                speed = done / elapsed_all
                eta = max(0.0, (total - done) / max(0.01, speed))

                pct = min(100, int((done / max(1, total)) * 100))
                bar_w = 22
                filled = int((pct / 100) * bar_w)
                prog_bar = "".join(f"{_grad_rgb(j / max(1, bar_w - 1))}█" for j in range(filled)) + f"{DIM}{'─' * (bar_w - filled)}{RST}"
                _clear_live_hud()
                print("  " + _grad_line("╭" + "─" * 52 + "╮", bold=False))
                print(_box_row(GOLD, "│", f"  {GOLD}♛{RST} {GREEN}{BOLD}ACCOUNT #{done}/{total}{RST}  {MUTED}• Worker #{worker_id} • {dt:.1f}s{RST}", "│", 54))
                print("  " + _grad_line("├" + "─" * 52 + "┤", bold=False))
                print(_box_row(GOLD, "│", f"  {GOLD}★{RST} {MUTED}Nickname ›{RST} {GREEN}{BOLD}{nickname}{RST}", "│", 54))
                print(_box_row(GOLD, "│", f"  {GOLD}◈{RST} {MUTED}UID      ›{RST} {CREAM}{BOLD}{uid}{RST}", "│", 54))
                print(_box_row(GOLD, "│", f"  {GOLD}▸{RST} {MUTED}Password ›{RST} {YELLOW}{BOLD}{password}{RST}", "│", 54))
                print(_box_row(GOLD, "│", f"  {GOLD}✦{RST} {MUTED}Token    ›{RST} {CYAN}{jwt[:24]}...{RST}", "│", 54))
                if bio_text:
                    bio_disp = "sushansly" if bio_text == DEFAULT_BIO else (bio_text if len(bio_text) <= 22 else bio_text[:19] + "...")
                    bio_status = f"{GREEN}{bio_disp} ✓{RST}" if bio_ok else f"{YELLOW}{bio_disp} ({bio_msg}){RST}"
                    print(_box_row(GOLD, "│", f"  {INSTA_PINK}◎{RST} {MUTED}Bio      ›{RST} {bio_status}", "│", 54))
                print(_box_row(GOLD, "│", f"  {GOLD}◷{RST} {MUTED}Time     ›{RST} {CREAM}{created_at}{RST}", "│", 54))
                print("  " + _grad_line("├" + "─" * 52 + "┤", bold=False))
                print(_box_row(GOLD, "│", f"  {GREEN}✓ VERIFIED & SAVED{RST}  {MUTED}• {speed:.1f} acc/s{RST}", "│", 54))
                print("  " + _grad_line("╰" + "─" * 52 + "╯", bold=False))
                eta_str = "Done!" if done >= total else f"ETA {eta:.1f}s"
                print(f"  {GOLD}Batch{RST} [{prog_bar}] {CREAM}{BOLD}{pct}%{RST} {MUTED}({done}/{total} • {eta_str}){RST}")
                print()

            if done >= total:
                stop_flag.set()
                break

        except Exception:
            if stop_flag.is_set():
                break
            with file_lock:
                counters["failed"] += 1
            if stop_flag.is_set():
                break
            time.sleep(0.1)
        finally:
            if session is not None:
                try:
                    session.close()
                except Exception:
                    pass


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════════════
def main():
    global stop_flag
    stop_flag.clear()

    banner()

    # Pause background wave during interactive input() so cursor never jumps
    _anim_pause.set()
    with print_lock:
        print("  " + _grad_line("╭" + "─" * 52 + "╮", bold=False))
        print(_box_row(GOLD, "│", f"  {GOLD}♛{RST} {CREAM}{BOLD}SESSION SETUP{RST}  {MUTED}• Configure Batch{RST}", "│", 54))
        print("  " + _grad_line("├" + "─" * 52 + "┤", bold=False))
        print(_box_row(GOLD, "│", f"  {GOLD}✦{RST} {MUTED}Output ›{RST} {CREAM}{ACCOUNTS_TXT_FILE}{RST}", "│", 54))
        print(_box_row(GOLD, "│", f"  {GOLD}★{RST} {MUTED}Format ›{RST} {YELLOW}uid:password{RST} {MUTED}• TXT Mode{RST}", "│", 54))
        print(_box_row(GOLD, "│", f"  {INSTA_PINK}◎{RST} {MUTED}Bio    ›{RST} {CREAM}sushansly{RST} {GREEN}(Auto-Lock){RST}", "│", 54))
        print("  " + _grad_line("├" + "─" * 52 + "┤", bold=False))
        print(_box_row(GOLD, "│", f"  {GREEN}1{RST} {MUTED}›{RST} {CREAM}{BOLD}Fast Direct{RST} {MUTED}(Max Speed){RST}", "│", 54))
        print(_box_row(GOLD, "│", f"  {CYAN}2{RST} {MUTED}›{RST} {CREAM}{BOLD}Tor Mode{RST} {MUTED}(More accounts, e.g. 100+){RST}", "│", 54))
        print("  " + _grad_line("├" + "─" * 52 + "┤", bold=False))
    mode = prompt_int("◈ Mode (1=Fast, 2=Tor)", default=1, min_v=1, max_v=2)
    use_tor = (mode == 2)
    name_prefix = prompt_str("✦ Name Prefix (letters)", default="SLASH") or "SLASH"
    total   = prompt_int("◈ Accounts Count", default=12, min_v=1)
    threads = prompt_int("★ Worker Threads", default=12, min_v=1, max_v=50)
    bio_txt = DEFAULT_BIO
    with print_lock:
        print("  " + _grad_line("╰" + "─" * 52 + "╯", bold=False))
    print()
    mode_lbl = f"{CYAN}Tor{RST}" if use_tor else f"{GREEN}Fast Direct{RST}"
    with print_lock:
        print(f"  {GOLD}▸{RST} {MUTED}Ready:{RST} {GREEN}{BOLD}{total} accounts{RST} {MUTED}on{RST} {YELLOW}{BOLD}{threads} threads{RST} {MUTED}•{RST} {mode_lbl}")

    input(f"  {GOLD}♛{RST} {CREAM}{BOLD}Press ENTER to launch...{RST} ")
    _anim_stop.set()
    print()

    animate_bar("INITIALIZING", width=24, duration=0.3)
    print()

    if use_tor:
        ensure_tor()
        print()

    clear_account_files()
    start_time = time.time()
    counters = {"success": 0, "failed": 0, "start_time": start_time}

    _spins = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")
    _dots = ("   ", ".  ", ".. ", "...")
    _tick = 0
    executor = ThreadPoolExecutor(max_workers=threads)
    try:
        futures = [
            executor.submit(create_one_account, i, total, counters, bio_txt, name_prefix, use_tor)
            for i in range(1, threads + 1)
        ]
        global _live_hud_lines
        while counters["success"] < total and not stop_flag.is_set():
            sp = _spins[(_tick // 4) % len(_spins)]
            dt_str = _dots[(_tick // 12) % len(_dots)]
            blink = f"{GREEN}●{RST}" if (_tick // 20) % 2 == 0 else f"{DIM}{GOLD}○{RST}"
            el = max(0.1, time.time() - start_time)
            phase = (_tick * 0.012) % 1.0
            box_w = max(54, min(84, _term_cols() - 4))
            inner_w = box_w - 2
            wave_cols = inner_w - 4
            wave_rows = _render_wave_rows(phase, cols=wave_cols, rows=3)
            spec_row = _render_spectrum_row(phase, cols=wave_cols)
            with print_lock:
                done_now = counters["success"]
                err_cnt = counters["failed"]
                spd = done_now / el
                pct = min(100, int((done_now / max(1, total)) * 100))
                bar_w = max(24, inner_w - 22)
                filled = int((pct / 100) * bar_w)
                pulse_pos = (_tick // 2) % bar_w
                bar_chars = []
                for j in range(bar_w):
                    if j < filled:
                        bar_chars.append(f"{_grad_rgb((j / max(1, bar_w - 1)) + phase)}▰")
                    elif j == pulse_pos:
                        bar_chars.append(f"{CREAM}{BOLD}◆{RST}")
                    elif abs(j - pulse_pos) == 1:
                        bar_chars.append(f"{GOLD}─{RST}")
                    else:
                        bar_chars.append(f"{DIM}·{RST}")
                bar_str = "".join(bar_chars) + RST

                hud = [
                    "  " + _grad_line("╭" + "─" * inner_w + "╮", bold=False, phase=phase),
                    _box_row(GOLD, "│", f"  {wave_rows[0]}", "│", box_w),
                    _box_row(GOLD, "│", f"  {wave_rows[1]}", "│", box_w),
                    _box_row(GOLD, "│", f"  {wave_rows[2]}", "│", box_w),
                    _box_row(GOLD, "│", f"  {spec_row}", "│", box_w),
                    "  " + _grad_line("├" + "─" * inner_w + "┤", bold=False, phase=(phase + 0.25) % 1.0),
                    _box_row(GOLD, "│", f"  {blink} {GOLD}{sp}{RST} {CREAM}{BOLD}CREATING{dt_str}{RST}  {GREEN}{done_now}/{total}{RST} {MUTED}• {el:.0f}s • {spd:.1f}/s{RST}", "│", box_w),
                    _box_row(GOLD, "│", f"  [{bar_str}] {CREAM}{BOLD}{pct:>3}%{RST}  {YELLOW}{threads}T{RST}", "│", box_w),
                    "  " + _grad_line("╰" + "─" * inner_w + "╯", bold=False, phase=(phase + 0.5) % 1.0),
                ]
                prefix = f"\033[{_live_hud_lines}A\r" if _live_hud_lines > 0 else ""
                frame = "\033[?25l" + prefix + "".join(line + "\033[K\n" for line in hud)
                sys.stdout.write(frame)
                sys.stdout.flush()
                _live_hud_lines = len(hud)
            _tick += 1
            time.sleep(0.011)
        stop_flag.set()
        with print_lock:
            _clear_live_hud()
            sys.stdout.flush()
    except KeyboardInterrupt:
        stop_flag.set()
        with print_lock:
            _clear_live_hud()
            print(f"\n  {YELLOW}⏹  Stopped by user.{RST}")
        executor.shutdown(wait=False, cancel_futures=True)
        return False
    else:
        executor.shutdown(wait=True)

    elapsed = max(0.1, time.time() - start_time)
    rate = counters["success"] / elapsed
    succ_pct = min(100, int((counters["success"] / max(1, total)) * 100))

    # Final Dashboard Card
    print()
    with print_lock:
        print("  " + _grad_line("╭" + "─" * 52 + "╮", bold=False))
        print(_box_row(GOLD, "│", f"  {GOLD}◈{RST} {CREAM}{BOLD}GENERATION COMPLETE{RST}", "│", 54))
        print("  " + _grad_line("├" + "─" * 52 + "┤", bold=False))
        print(_box_row(GOLD, "│", f"  {GOLD}◈{RST} {MUTED}Created  ›{RST} {GREEN}{BOLD}{counters['success']} / {total}{RST} {MUTED}({succ_pct}%){RST}", "│", 54))
        print(_box_row(GOLD, "│", f"  {GOLD}▸{RST} {MUTED}Speed    ›{RST} {YELLOW}{BOLD}{rate:.1f} acc/s{RST} {MUTED}• {elapsed:.1f}s total{RST}", "│", 54))
        print(_box_row(GOLD, "│", f"  {GOLD}✦{RST} {MUTED}File     ›{RST} {CREAM}{ACCOUNTS_TXT_FILE}{RST}", "│", 54))
        if counters["success"] == 0:
            st_txt = f"{RED}{BOLD}NO ACCOUNTS CREATED{RST}"
            st_ic = f"{RED}✗{RST}"
        elif counters["success"] < total:
            st_txt = f"{YELLOW}{BOLD}PARTIAL BATCH SAVED{RST}"
            st_ic = f"{YELLOW}⚠{RST}"
        else:
            st_txt = f"{GREEN}{BOLD}ALL ACCOUNTS VERIFIED & SAVED{RST}"
            st_ic = f"{GREEN}✓{RST}"
        print(_box_row(GOLD, "│", f"  {st_ic} {MUTED}Status   ›{RST} {st_txt}", "│", 54))
        print("  " + _grad_line("╰" + "─" * 52 + "╯", bold=False))
        print()

    typewriter(f"  ♛ DONE! Check {ACCOUNTS_TXT_FILE} ♛", GOLD, 0.025)
    print()
    return True


CURRENT_VERSION = "1.1"
VERSION_CHECK_URL = "https://gist.githubusercontent.com/snkgamingpl-droid/13246ad515a3d78cd1713af474798d70/raw/Version.txt"
TELEGRAM_BOT_URL = "https://t.me/Slash_account_genrator_bot"


def _open_telegram_bot():
    import subprocess, webbrowser
    if shutil.which("termux-open-url"):
        subprocess.Popen(["termux-open-url", TELEGRAM_BOT_URL], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif shutil.which("am"):
        subprocess.Popen(["am", "start", "-a", "android.intent.action.VIEW", "-d", TELEGRAM_BOT_URL], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        webbrowser.open(TELEGRAM_BOT_URL)


def check_for_updates():
    """Check remote Version.txt; block outdated versions and redirect to Telegram bot."""
    try:
        r = requests.get(VERSION_CHECK_URL, timeout=6)
        if r.status_code != 200:
            return
        remote_ver = r.text.strip().splitlines()[0].strip()
        if not remote_ver or len(remote_ver) > 20 or "<" in remote_ver:
            return
        if remote_ver != CURRENT_VERSION:
            print(f"\n  {RED}✗ Outdated version (v{CURRENT_VERSION})!{RST} {CREAM}New v{remote_ver} is out.{RST}")
            print(f"  {CYAN}▶ Redirecting to Telegram Bot:{RST} {YELLOW}{TELEGRAM_BOT_URL}{RST}\n")
            _open_telegram_bot()
            time.sleep(1)
            sys.exit(0)
    except SystemExit:
        raise
    except Exception:
        pass


if __name__ == "__main__":
    # check_for_updates()  # Disabled for local testing
    try:
        while True:
            cont = main()
            if cont is False:
                _stop_tor()
                os._exit(0)
            again = input(f"  {GOLD}♛{RST} {CREAM}{BOLD}Generate more accounts?{RST} {MUTED}[y/N]{RST} {GOLD}›{RST} ").strip().lower()
            if again not in ("y", "yes"):
                print(f"\n  {GOLD}♛{RST} {CREAM}Session closed. Goodbye!{RST}\n")
                _stop_tor()
                os._exit(0)
    except KeyboardInterrupt:
        stop_flag.set()
        _stop_tor()
        print(f"\n  {YELLOW}⏹  Interrupted by user.{RST}")
        os._exit(0)
    except Exception as e:
        stop_flag.set()
        _stop_tor()
        print(f"\n  {RED}✗ FATAL: {e}{RST}")
        os._exit(1)