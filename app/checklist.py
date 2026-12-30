# -*- coding: utf-8 -*-
"""문서 체크리스트 - 바탕화면에 떠 있는 스티커 메모형 체크리스트
   - 설정(⚙): 체크리스트 '원본'을 만들어 둠 (예: 장비계획서, spcm)
   - 메모 창: [＋ 체크리스트 추가]로 원본을 골라 복사본을 계속 추가
             (같은 원본을 여러 번 추가 가능: 1톤 장비계획서, 2톤 장비계획서 …)
             복사본 이름을 바꾸거나 체크해도 원본은 그대로
"""
import base64
import io
import hashlib
import json
import os
import queue
import random
import re
import ssl
import stat
import string
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import shutil
import subprocess
import sys
import struct
import threading
import time
import traceback
import zlib
from collections import OrderedDict
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

APP_TITLE = "문서 체크리스트"
FONT = "맑은 고딕"

# ---------------------------------------------------------------- 테마 (라이트 / 다크)
THEMES = {
    "light": dict(
        # 설정 창
        BG="#f3f4f6", PANEL="#ffffff", ACCENT="#2f6fed", ACCENT_DARK="#1f56c4",
        TEXT="#1f2328", MUTED="#6b7280", LINE="#e5e7eb", DANGER="#d93025",
        OK_GREEN="#1e8e3e", DONE_FG="#a0a6ae",
        # 메모 창 (노란 스티커 메모)
        NOTE_BG="#fffbe6", NOTE_HEAD="#ffe58a", NOTE_HEAD_DARK="#f5d565",
        NOTE_BORDER="#d9bf4f", NOTE_CARD="#efd98a", NOTE_TEXT="#3a3320",
        NOTE_MUTED="#8a7d55", NOTE_GROUP="#9a6b00",
        # 기타
        INPUT_BG="#ffffff", HINT="#9ca3af", CHIP_BG="#fff3c4", HOVER_BG="#fff1b8",
        CHECK_BG="#ffffff", TOAST_BG="#3a3320", TOAST_FG="#ffffff",
        DONE_BORDER="#9fd3a8", BTN_BG="#eef0f3", BTN_ACTIVE="#e1e4e8",
        DANGER_BG="#fdecea", DANGER_ACTIVE="#f9d6d2", TAB_OFF="#e5e7eb",
        SEL_BG="#dbe6ff", ON_ACCENT="#ffffff",
        PRI_FULL=("#e53935", "#f57c00", "#2e9d48"),
        PRI_LIGHT=("#f4c7c5", "#f9d8b4", "#c4e4cb"),
    ),
    "dark": dict(
        BG="#1b1d21", PANEL="#24272c", ACCENT="#5b9bff", ACCENT_DARK="#4a86e8",
        TEXT="#e7e9ec", MUTED="#9aa1aa", LINE="#363a41", DANGER="#ff6b6b",
        OK_GREEN="#5cc97a", DONE_FG="#6f757d",
        NOTE_BG="#202226", NOTE_HEAD="#2c2f35", NOTE_HEAD_DARK="#3b3f46",
        NOTE_BORDER="#3b3f46", NOTE_CARD="#373b42", NOTE_TEXT="#e7e9ec",
        NOTE_MUTED="#9aa1aa", NOTE_GROUP="#f2c14e",
        INPUT_BG="#2a2d33", HINT="#6f757d", CHIP_BG="#2c2f35", HOVER_BG="#2c3036",
        CHECK_BG="#2a2d33", TOAST_BG="#f2c14e", TOAST_FG="#1b1d21",
        DONE_BORDER="#2f6b40", BTN_BG="#33373e", BTN_ACTIVE="#3d424a",
        DANGER_BG="#4a2626", DANGER_ACTIVE="#5a2e2e", TAB_OFF="#2c2f35",
        SEL_BG="#2f4a7a", ON_ACCENT="#ffffff",
        PRI_FULL=("#ef5350", "#ffa726", "#4caf50"),
        PRI_LIGHT=("#5a3433", "#5a4127", "#2f4a36"),
    ),
}


def set_theme_colors(name):
    """테마 색을 전역 색 이름(NOTE_BG 등)에 넣음 — 그 다음 화면을 새로 만들면 적용됨"""
    t = THEMES.get(name, THEMES["light"])
    g = globals()
    for k, v in t.items():
        if not k.startswith("PRI_"):
            g[k] = v
    names = (("red", "긴급"), ("orange", "중요"), ("green", "보통"))
    g["PRIORITY"] = {k: (label, t["PRI_FULL"][n], t["PRI_LIGHT"][n])
                     for n, (k, label) in enumerate(names)}


# 색 이름 (시작할 때 set_theme_colors()가 고른 테마 색으로 바꿈)
BG = "#f3f4f6"
PANEL = "#ffffff"
ACCENT = "#2f6fed"
ACCENT_DARK = "#1f56c4"
TEXT = "#1f2328"
MUTED = "#6b7280"
LINE = "#e5e7eb"
DANGER = "#d93025"
OK_GREEN = "#1e8e3e"
DONE_FG = "#a0a6ae"
NOTE_BG = "#fffbe6"
NOTE_HEAD = "#ffe58a"
NOTE_HEAD_DARK = "#f5d565"
NOTE_BORDER = "#d9bf4f"
NOTE_CARD = "#efd98a"
NOTE_TEXT = "#3a3320"
NOTE_MUTED = "#8a7d55"
NOTE_GROUP = "#9a6b00"
INPUT_BG = "#ffffff"
HINT = "#9ca3af"
CHIP_BG = "#fff3c4"
HOVER_BG = "#fff1b8"
CHECK_BG = "#ffffff"
TOAST_BG = "#3a3320"
TOAST_FG = "#ffffff"
DONE_BORDER = "#9fd3a8"
BTN_BG = "#eef0f3"
BTN_ACTIVE = "#e1e4e8"
DANGER_BG = "#fdecea"
DANGER_ACTIVE = "#f9d6d2"
TAB_OFF = "#e5e7eb"
SEL_BG = "#dbe6ff"
ON_ACCENT = "#ffffff"

DEFAULT_GROUPS = ["필요 서류", "할 일"]
# 중요도: (이름, 진한 색, 연한 색)
PRIORITY = {}
ADD_TEXT = "＋ 체크리스트 추가"
UNDO_LIMIT = 100                                   # 되돌리기 최대 횟수
UNDO_PARTS = ("categories", "tasks", "history")    # 되돌리기 대상
IS_WIN = sys.platform == "win32"
set_theme_colors("light")


def base_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


DATA_FILE = os.path.join(base_dir(), "checklist_data.json")
# 기록·백업 파일은 프로그램 옆이 지저분해지지 않게 숨김 폴더 하나에 모음
REC_DIR = os.path.join(base_dir(), "_기록")
LOG_FILE = os.path.join(REC_DIR, "error_log.txt")      # 오류 기록 (문제 찾기용)
CRASH_FILE = os.path.join(REC_DIR, "crash_log.txt")    # 갑자기 꺼질 때 기록


def tidy_files():
    """예전 버전이 프로그램 옆에 만든 기록·백업 파일을 _기록 폴더로 옮김"""
    try:
        os.makedirs(REC_DIR, exist_ok=True)
        if IS_WIN:
            import ctypes
            ctypes.windll.kernel32.SetFileAttributesW(REC_DIR, 0x2)   # 숨김
        for n in os.listdir(base_dir()):
            if (n in ("error_log.txt", "crash_log.txt", "폰요청_기록.txt", ".show_request")
                    or (n.startswith("checklist_data_백업_") and n.endswith(".json"))):
                src, dst = os.path.join(base_dir(), n), os.path.join(REC_DIR, n)
                try:
                    if n == ".show_request" or (os.path.exists(dst) and n.endswith(".txt")):
                        os.remove(src)
                    else:
                        os.replace(src, dst)
                except OSError:
                    pass
    except OSError:
        pass


tidy_files()


def log_error(text):
    try:
        if os.path.exists(LOG_FILE) and os.path.getsize(LOG_FILE) > 300_000:
            os.replace(LOG_FILE, LOG_FILE + ".old")
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] v{VERSION}\n{text}\n")
    except Exception:
        pass


def resource(name):
    """exe 안에 같이 묶인 파일(아이콘 등) 경로"""
    return os.path.join(getattr(sys, "_MEIPASS", base_dir()), name)


# ================================================================ PC 문서 검색
EXT_TYPES = {
    ".docx": "word", ".doc": "word",
    ".xlsx": "excel", ".xls": "excel", ".xlsm": "excel",
    ".pptx": "ppt", ".ppt": "ppt",
    ".pdf": "pdf",
    ".jpg": "image", ".jpeg": "image", ".png": "image",
    ".hwp": "hwp", ".hwpx": "hwp",
}
# (종류, 버튼 이름, 아이콘)
TYPE_INFO = [("all", "전체", ""), ("word", "워드", "📄"), ("excel", "엑셀", "📊"),
             ("ppt", "PPT", "📙"), ("pdf", "PDF", "📕"), ("image", "이미지", "🖼"),
             ("hwp", "한글", "📝"), ("folder", "폴더", "📁")]
TYPE_ICON = {k: ic for k, _, ic in TYPE_INFO}
# 찾지 않을 폴더 (시스템/프로그램 폴더)
SKIP_DIRS = {"appdata", "$recycle.bin", "system volume information", "windows",
             "program files", "program files (x86)", "programdata", "recovery",
             "perflogs", "msocache", "$windows.~bt", "$windows.~ws", "$sysreset",
             "node_modules", "__pycache__", "intel", "amd", "nvidia"}
MOUNT_POINT = 0xA0000003  # 폴더 바로가기(정션) — 무한 반복 방지용


def norm(s):
    """띄어쓰기 없애고 소문자로"""
    return "".join(s.lower().split())


def default_search_dirs():
    """기본 검색 폴더: 내 사용자 폴더 + C 말고 다른 하드디스크(D:, E: …)"""
    dirs = [os.path.expanduser("~")]
    if IS_WIN:
        try:
            import ctypes
            sysdrive = os.environ.get("SystemDrive", "C:").upper()
            mask = ctypes.windll.kernel32.GetLogicalDrives()
            for n in range(26):
                if not mask & (1 << n):
                    continue
                root = f"{chr(65 + n)}:\\"
                if root[:2].upper() == sysdrive:
                    continue
                if ctypes.windll.kernel32.GetDriveTypeW(root) == 3:  # 고정 디스크
                    dirs.append(root)
        except Exception:
            pass
    return dirs


NET_REFRESH_SEC = 60 * 60   # 공유폴더(네트워크)는 1시간마다만 새로 찾음 (네트워크 부담 줄이기)


def is_network_path(d):
    """\\서버\폴더 또는 네트워크 드라이브(Z: 등)인지"""
    if not d:
        return False
    if d.startswith(("\\\\", "//")):
        return True
    if IS_WIN and len(d) >= 2 and d[1] == ":":
        try:
            import ctypes
            return ctypes.windll.kernel32.GetDriveTypeW(d[:2] + "\\") == 4   # DRIVE_REMOTE
        except Exception:
            return False
    return False


def network_drives():
    """연결된 네트워크 드라이브 [(Z:\\, \\\\서버\\공유), …]"""
    out = []
    if not IS_WIN:
        return out
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.windll.kernel32
        mask = k32.GetLogicalDrives()
        get = ctypes.windll.mpr.WNetGetConnectionW
        get.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
        for n in range(26):
            if not mask & (1 << n):
                continue
            root = f"{chr(65 + n)}:\\"
            if k32.GetDriveTypeW(root) != 4:
                continue
            buf = ctypes.create_unicode_buffer(512)
            size = wintypes.DWORD(512)
            unc = buf.value if get(root[:2], buf, ctypes.byref(size)) == 0 else ""
            out.append((root, unc))
    except Exception:
        pass
    return out


class FileIndexer:
    """검색 폴더 안의 문서 파일 목록을 뒤에서(스레드) 만들어 두고, 이름으로 바로 찾음"""

    def __init__(self):
        self.files = None     # 완성된 목록
        self.partial = []     # 만드는 중인 목록
        self.running = False
        self.updated = None
        self.gen = 0
        self.net_cache = {}   # 공유폴더별 {폴더: (찾은 시각, [파일들])}

    def start(self, dirs, keep_old=True, force_net=False):
        self.gen += 1
        if not keep_old:
            self.files = None
        self.partial = []
        self.running = True
        threading.Thread(target=self._run, args=(list(dirs), self.gen, force_net),
                         daemon=True).start()

    def _run(self, dirs, gen, force_net=False):
        found = self.partial
        seen_dirs, seen_files = set(), set()
        for root in [d for d in dirs if d]:
            if gen != self.gen:
                return
            if is_network_path(root):
                key = os.path.normcase(root)
                c = self.net_cache.get(key)
                if c and not force_net and time.time() - c[0] < NET_REFRESH_SEC:
                    found.extend(c[1])               # 1시간 안에 찾은 결과 그대로 사용
                    continue
                part = []
                ok = self._walk(root, gen, part, seen_dirs, seen_files)
                if gen != self.gen:
                    return
                if ok:
                    self.net_cache[key] = (time.time(), part)
                    found.extend(part)
                elif c:
                    found.extend(c[1])               # 지금 연결 안 됨 → 지난 결과라도 보여 줌
            else:
                self._walk(root, gen, found, seen_dirs, seen_files)
        if gen == self.gen:
            self.files = found
            self.updated = time.time()
            self.running = False

    def _walk(self, top, gen, found, seen_dirs, seen_files):
        """top 아래를 모두 찾아 found에 넣음. top 자체를 못 열면 False"""
        try:
            os.scandir(top).close()
        except OSError:
            return False
        stack = [top]
        while stack:
            if gen != self.gen:
                return  # 새로 시작됨
            d = stack.pop()
            key = os.path.normcase(os.path.abspath(d))
            if key in seen_dirs:
                continue
            seen_dirs.add(key)
            try:
                it = os.scandir(d)
            except OSError:
                continue
            with it:
                for e in it:
                    try:
                        name = e.name
                        if e.is_dir(follow_symlinks=False):
                            low = name.lower()
                            if (low in SKIP_DIRS or name.startswith((".", "$"))
                                    or e.is_symlink()):
                                continue
                            st = e.stat(follow_symlinks=False)
                            if getattr(st, "st_reparse_tag", 0) == MOUNT_POINT:
                                continue
                            stack.append(e.path)
                            found.append((norm(name), name, e.path, "folder", st.st_mtime,
                                          norm(os.path.dirname(e.path))))   # 폴더도 검색되게
                            continue
                        t = EXT_TYPES.get(os.path.splitext(name)[1].lower())
                        if not t or name.startswith("~$"):  # ~$ = 열려 있는 임시 파일
                            continue
                        fk = os.path.normcase(e.path)
                        if fk in seen_files:
                            continue
                        seen_files.add(fk)
                        st = e.stat(follow_symlinks=False)
                        found.append((norm(name), name, e.path, t, st.st_mtime,
                                      norm(os.path.dirname(e.path))))
                    except OSError:
                        continue
        return True

    def count(self):
        files = self.files if self.files is not None else self.partial
        return sum(1 for f in list(files) if f[3] != "folder")

    def search(self, query, ftype="all"):
        """이름에 들어 있으면 먼저, 폴더 이름에 들어 있으면 그 다음 · 같은 순위는 최근 파일 먼저"""
        terms = [norm(t) for t in query.split() if norm(t)]
        files = self.files if self.files is not None else self.partial
        hits, counts = [], {}
        for f in list(files):
            if all(x in f[0] for x in terms):
                score = 0
            elif all(x in f[0] + f[5] for x in terms):
                score = 1
            else:
                continue
            counts[f[3]] = counts.get(f[3], 0) + 1
            if ftype == "all" or f[3] == ftype:
                hits.append((score, -f[4], f))
        hits.sort(key=lambda h: (h[0], h[2][3] != "folder", h[1]))   # 같은 순위면 폴더 먼저
        return [h[2] for h in hits], counts


def png_bytes(w, h, rgba):
    """RGBA 바이트 → PNG 파일 내용 (Tk가 바로 읽을 수 있게)"""
    raw = b"".join(b"\x00" + rgba[y * w * 4:(y + 1) * w * 4] for y in range(h))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
    return (b"\x89PNG\r\n\x1a\n" +
            chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def hex_rgb(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def checkbox_png(n, checked, fill, border, mark):
    """체크칸 그림 (n×n). 체크됨 = 초록 칸 + 흰 체크 / 안 됨 = 테두리만"""
    ss = 4                      # 4배로 그려서 부드럽게 줄임
    N = n * ss
    r = max(1.5, n * 0.2) * ss  # 모서리 둥글기
    bw = max(1.2, n / 11) * ss  # 테두리 두께
    fill, border, mark = hex_rgb(fill), hex_rgb(border), hex_rgb(mark)
    pts = [(0.25 * N, 0.52 * N), (0.43 * N, 0.70 * N), (0.76 * N, 0.31 * N)]
    th = 0.075 * N              # 체크 표시 두께(반)

    def inside(x, y, inset):
        x0, x1 = inset, N - inset
        if x < x0 or x > x1 or y < x0 or y > x1:
            return False
        rr = max(0.0, r - inset)
        cx = min(max(x, x0 + rr), x1 - rr)
        cy = min(max(y, x0 + rr), x1 - rr)
        return (x - cx) ** 2 + (y - cy) ** 2 <= rr * rr

    def near_check(x, y):
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            dx, dy = bx - ax, by - ay
            t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
            if (x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2 <= th * th:
                return True
        return False

    out = bytearray()
    for py in range(n):
        for px in range(n):
            rs = gs = bs = a = 0
            for sy in range(ss):
                for sx in range(ss):
                    x, y = px * ss + sx + 0.5, py * ss + sy + 0.5
                    if not inside(x, y, 0.5):
                        continue
                    if checked:
                        c = mark if near_check(x, y) else fill
                    else:
                        c = fill if inside(x, y, bw) else border
                    rs += c[0]; gs += c[1]; bs += c[2]; a += 1
            if a:
                out += bytes((rs // a, gs // a, bs // a, 255 * a // (ss * ss)))
            else:
                out += b"\x00\x00\x00\x00"
    return png_bytes(n, n, bytes(out))


def bgra_to_rgba(px, mask=None):
    """Windows 그림(BGRA) → RGBA. 투명도 정보가 없으면 마스크로 채움"""
    rgba = bytearray(len(px))
    rgba[0::4], rgba[1::4], rgba[2::4] = px[2::4], px[1::4], px[0::4]
    alpha = px[3::4]
    if any(alpha):
        rgba[3::4] = alpha
    elif mask:
        rgba[3::4] = bytes(0 if mask[i] else 255 for i in range(0, len(mask), 4))
    else:
        rgba[3::4] = b"\xff" * (len(px) // 4)
    return bytes(rgba)


_WIN_API = None


def _win_api():
    """아이콘을 꺼내는 데 필요한 Windows 기능 준비 (처음 한 번만)"""
    global _WIN_API
    if _WIN_API is not None:
        return _WIN_API
    import ctypes
    from ctypes import wintypes as W

    class SHFILEINFOW(ctypes.Structure):
        _fields_ = [("hIcon", W.HICON), ("iIcon", ctypes.c_int),
                    ("dwAttributes", W.DWORD), ("szDisplayName", W.WCHAR * 260),
                    ("szTypeName", W.WCHAR * 80)]

    class ICONINFO(ctypes.Structure):
        _fields_ = [("fIcon", W.BOOL), ("xHotspot", W.DWORD), ("yHotspot", W.DWORD),
                    ("hbmMask", W.HBITMAP), ("hbmColor", W.HBITMAP)]

    class BITMAP(ctypes.Structure):
        _fields_ = [("bmType", ctypes.c_long), ("bmWidth", ctypes.c_long),
                    ("bmHeight", ctypes.c_long), ("bmWidthBytes", ctypes.c_long),
                    ("bmPlanes", W.WORD), ("bmBitsPixel", W.WORD), ("bmBits", ctypes.c_void_p)]

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", W.DWORD), ("biWidth", ctypes.c_long),
                    ("biHeight", ctypes.c_long), ("biPlanes", W.WORD),
                    ("biBitCount", W.WORD), ("biCompression", W.DWORD),
                    ("biSizeImage", W.DWORD), ("biXPelsPerMeter", ctypes.c_long),
                    ("biYPelsPerMeter", ctypes.c_long), ("biClrUsed", W.DWORD),
                    ("biClrImportant", W.DWORD)]

    class BITMAPINFO(ctypes.Structure):
        _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", W.DWORD * 3)]

    shell32 = ctypes.WinDLL("shell32")
    user32 = ctypes.WinDLL("user32")
    gdi32 = ctypes.WinDLL("gdi32")
    shell32.SHGetFileInfoW.argtypes = [W.LPCWSTR, W.DWORD, ctypes.c_void_p, W.UINT, W.UINT]
    shell32.SHGetFileInfoW.restype = ctypes.c_size_t
    user32.GetIconInfo.argtypes = [W.HICON, ctypes.c_void_p]
    user32.GetIconInfo.restype = W.BOOL
    user32.DestroyIcon.argtypes = [W.HICON]
    user32.GetDC.argtypes = [W.HWND]
    user32.GetDC.restype = W.HDC
    user32.ReleaseDC.argtypes = [W.HWND, W.HDC]
    gdi32.GetObjectW.argtypes = [W.HANDLE, ctypes.c_int, ctypes.c_void_p]
    gdi32.GetDIBits.argtypes = [W.HDC, W.HBITMAP, W.UINT, W.UINT, ctypes.c_void_p,
                                ctypes.c_void_p, W.UINT]
    gdi32.DeleteObject.argtypes = [W.HGDIOBJ]
    shell32.SHGetImageList.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]
    shell32.SHGetImageList.restype = ctypes.c_long
    _WIN_API = dict(ct=ctypes, shell32=shell32, user32=user32, gdi32=gdi32,
                    SHFILEINFOW=SHFILEINFOW, ICONINFO=ICONINFO, BITMAP=BITMAP,
                    BITMAPINFO=BITMAPINFO, BITMAPINFOHEADER=BITMAPINFOHEADER)
    return _WIN_API


def alpha_bbox(w, h, rgba):
    """그림에서 투명하지 않은 부분의 범위 (x0, y0, x1, y1)"""
    alpha = rgba[3::4]
    xs, ys = [], []
    for y in range(h):
        row = alpha[y * w:(y + 1) * w]
        if any(row):
            ys.append(y)
            xs.append(next(i for i, a in enumerate(row) if a))
            xs.append(w - 1 - next(i for i, a in enumerate(reversed(row)) if a))
    if not ys:
        return None
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def shell_icon_png(ext):
    """그 파일 형식을 여는 프로그램의 아이콘(작은 크기) → PNG (실패하면 None)"""
    if not IS_WIN:
        return None
    try:
        A = _win_api()
        ct = A["ct"]
        info = A["SHFILEINFOW"]()
        # 0x100 아이콘 | 0x1 작은 크기 | 0x10 확장자로만 판단 (파일이 없어도 됨)
        if not A["shell32"].SHGetFileInfoW("file" + ext, 0x80, ct.byref(info),
                                           ct.sizeof(info), 0x111) or not info.hIcon:
            return None
        res = hicon_to_rgba(A, info.hIcon)
        return png_bytes(*res) if res else None
    except Exception:
        return None


def shell_big_icon_png(ext):
    """큰 아이콘(256 → 안 되면 48) → PNG. Windows 시스템 아이콘 목록에서 꺼냄"""
    if not IS_WIN:
        return None
    try:
        import uuid
        A = _win_api()
        ct = A["ct"]
        from ctypes import wintypes as W
        info = A["SHFILEINFOW"]()
        # 0x4000 시스템 아이콘 번호 | 0x10 확장자로만 판단
        if not A["shell32"].SHGetFileInfoW("file" + ext, 0x80, ct.byref(info),
                                           ct.sizeof(info), 0x4010):
            return None
        idx = info.iIcon
        iid = (ct.c_ubyte * 16).from_buffer_copy(
            uuid.UUID("46EB5926-582E-4017-9FDF-E8998DAA0950").bytes_le)  # IImageList
        for shil in (4, 2):  # 4 = 아주 큰(256), 2 = 큰(48)
            ppv = ct.c_void_p()
            if A["shell32"].SHGetImageList(shil, ct.byref(iid), ct.byref(ppv)) != 0 \
                    or not ppv.value:
                continue
            vtbl = ct.cast(ppv, ct.POINTER(ct.POINTER(ct.c_void_p))).contents
            get_icon = ct.WINFUNCTYPE(ct.c_long, ct.c_void_p, ct.c_int, ct.c_uint,
                                      ct.POINTER(W.HICON))(vtbl[10])
            release = ct.WINFUNCTYPE(ct.c_ulong, ct.c_void_p)(vtbl[2])
            hicon = W.HICON()
            try:
                hr = get_icon(ppv, idx, 1, ct.byref(hicon))  # 1 = 투명 배경
            finally:
                release(ppv)
            if hr != 0 or not hicon:
                continue
            res = hicon_to_rgba(A, hicon)
            if not res:
                continue
            w, h, rgba = res
            if shil == 4:
                bb = alpha_bbox(w, h, rgba)
                # 256 칸에 작은 아이콘만 구석에 있는 경우 → 48짜리 사용
                if not bb or (bb[2] - bb[0] <= 64 and bb[3] - bb[1] <= 64):
                    continue
                x0, y0, x1, y1 = bb  # 빈 테두리 잘라내기
                rgba = b"".join(rgba[(y * w + x0) * 4:(y * w + x1) * 4] for y in range(y0, y1))
                w, h = x1 - x0, y1 - y0
            return png_bytes(w, h, rgba)
    except Exception:
        return None
    return None


def hicon_to_rgba(A, hicon):
    """Windows 아이콘(HICON) → (가로, 세로, RGBA). 아이콘은 여기서 정리(삭제)함"""
    ct = A["ct"]
    try:
        ii = A["ICONINFO"]()
        if not A["user32"].GetIconInfo(hicon, ct.byref(ii)):
            return None
        try:
            if not ii.hbmColor:
                return None
            bm = A["BITMAP"]()
            A["gdi32"].GetObjectW(ii.hbmColor, ct.sizeof(bm), ct.byref(bm))
            w, h = bm.bmWidth, bm.bmHeight

            def bits(hbm):
                bi = A["BITMAPINFO"]()
                hd = bi.bmiHeader
                hd.biSize = ct.sizeof(A["BITMAPINFOHEADER"])
                hd.biWidth, hd.biHeight, hd.biPlanes, hd.biBitCount = w, -h, 1, 32
                buf = ct.create_string_buffer(w * h * 4)
                dc = A["user32"].GetDC(None)
                try:
                    n = A["gdi32"].GetDIBits(dc, hbm, 0, h, buf, ct.byref(bi), 0)
                finally:
                    A["user32"].ReleaseDC(None, dc)
                return buf.raw if n else None

            px = bits(ii.hbmColor)
            if not px:
                return None
            mask = bits(ii.hbmMask) if ii.hbmMask and not any(px[3::4]) else None
            return w, h, bgra_to_rgba(px, mask)
        finally:
            if ii.hbmColor:
                A["gdi32"].DeleteObject(ii.hbmColor)
            if ii.hbmMask:
                A["gdi32"].DeleteObject(ii.hbmMask)
    except Exception:
        return None
    finally:
        A["user32"].DestroyIcon(hicon)


def open_path(path):
    if IS_WIN:
        os.startfile(path)
    else:
        subprocess.Popen(["xdg-open", path])


def open_folder(path):
    """파일이 있는 폴더를 열고 그 파일을 선택해 둠"""
    if IS_WIN:
        subprocess.Popen(f'explorer /select,"{os.path.normpath(path)}"')
    else:
        subprocess.Popen(["xdg-open", os.path.dirname(path)])



# ================================================================ 폰 · 웹 연동 (Firebase)
# 웹(kyoungsoolist.web.app)과 같은 저장소를 씀:
#   workspaces/{현장 코드 해시}/templates/{id}  : 체크리스트 원본 {name, order, items[{text, group}]}
#   workspaces/{현장 코드 해시}/tasks/{id}      : 추가한 카드 {name, template, status, priority,
#                                                  created, finished, items[{text, group, done}]}
#   workspaces/{현장 코드 해시}/meta/state      : {rev} — 무언가 바뀔 때마다 바뀌는 번호
# PC는 몇 초마다 rev 하나만 확인하고, 바뀌었을 때만 전체를 받아옴 (무료 사용량 절약)
FB_API_KEY = "AIzaSyD2i1TmOXx8K8b_DOtjuT6rU0Fyux3gg-k"
FB_PROJECT = "kyoungsoolist"
WEB_URL = "https://qheoakfqh.github.io/doc-checklist"
FS_BASE = os.environ.get("DC_FS_BASE") or (
    f"https://firestore.googleapis.com/v1/projects/{FB_PROJECT}/databases/(default)/documents")
AUTH_BASE = os.environ.get("DC_AUTH_BASE") or "https://identitytoolkit.googleapis.com"
TOKEN_BASE = os.environ.get("DC_TOKEN_BASE") or "https://securetoken.googleapis.com"
POLL_SEC = 4          # 몇 초마다 바뀐 게 있는지 확인
NO_META_POLL_SEC = 15  # (웹이 예전 버전이라 표시가 없을 때) 전체 확인 간격
FAST_POLL_SEC = 1.5    # 폰에서 PC 문서를 쓰는 중일 땐 더 자주 확인
FAST_SEC = 120         # 폰 요청 뒤 이 시간 동안 빠르게 확인
CMD_EXPIRE_SEC = 180   # 이보다 오래된 폰 요청은 무시 (PC를 나중에 켰을 때 엉뚱하게 인쇄 방지)
BLOB_CHUNK = 700_000         # 저장소 문서 하나에 넣는 글자 수 (1MB 제한 아래)
FILE_MAX = 10 * 1024 * 1024  # 폰 ↔ PC 파일 주고받기 최대 크기
CMD_KEEP_SEC = 1800    # 처리 끝난 요청은 30분 뒤 지움


class NetError(Exception):
    """인터넷 연결 문제"""


class HttpError(Exception):
    def __init__(self, status, msg):
        super().__init__(f"{status} {msg}")
        self.status = status


def http_json(method, url, body=None, token=None, form=None, timeout=15):
    headers = {"Accept": "application/json"}
    data = None
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    elif body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout,
                                    context=ssl.create_default_context()) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read() or b"{}").get("error", {})
            msg = msg.get("message", "") if isinstance(msg, dict) else str(msg)
        except Exception:
            msg = e.reason
        raise HttpError(e.code, msg)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise NetError(str(e))


KO_CHO = "r R s e E f a q Q t T d w W c z x v g".split(" ")
KO_JUNG = "k o i O j p u P h hk ho hl y n nj np nl b m ml l".split(" ")
KO_JONG = [""] + "r R rt s sw sg e f fr fa fq ft fx fv fg a q qt t T d w c z x v g".split(" ")
KO_COMPAT = dict(zip("ㄱㄲㄳㄴㄵㄶㄷㄸㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅃㅄㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ",
                     "r R rt s sw sg e E f fr fa fq ft fx fv fg a q Q qt t T d w W c z x v g "
                     "k o i O j p u P h hk ho hl y n nj np nl b m ml l".split(" ")))


def norm_code(code):
    """현장 코드: 한/영 상태와 상관없이 같은 코드로 (예: '장경수' = 'wkdrudtn')"""
    out = []
    for ch in "".join(str(code).split()):
        c = ord(ch)
        if 0xAC00 <= c <= 0xD7A3:
            i = c - 0xAC00
            out.append(KO_CHO[i // 588] + KO_JUNG[i % 588 // 28] + KO_JONG[i % 28])
        else:
            out.append(KO_COMPAT.get(ch, ch))
    return "".join(out).lower()


def ws_id(code):
    """현장 코드 → 저장 공간 이름 (웹과 똑같이 계산)"""
    norm = norm_code(code)
    return hashlib.sha256(("dc:" + norm).encode("utf-8")).hexdigest()


def new_doc_id():
    return "".join(random.choice(string.ascii_letters + string.digits) for _ in range(20))


def fs_enc(v):
    if v is None:
        return {"nullValue": None}
    if isinstance(v, bool):
        return {"booleanValue": v}
    if isinstance(v, int):
        return {"integerValue": str(v)}
    if isinstance(v, float):
        return {"doubleValue": v}
    if isinstance(v, str):
        return {"stringValue": v}
    if isinstance(v, (list, tuple)):
        return {"arrayValue": {"values": [fs_enc(x) for x in v]}}
    if isinstance(v, dict):
        return {"mapValue": {"fields": {k: fs_enc(x) for k, x in v.items()}}}
    return {"stringValue": str(v)}


def fs_dec(x):
    if not x:
        return None
    k, v = next(iter(x.items()))
    if k == "integerValue":
        return int(v)
    if k == "doubleValue":
        f = float(v)
        return int(f) if f.is_integer() and abs(f) > 1e9 else f
    if k == "arrayValue":
        return [fs_dec(i) for i in v.get("values", [])]
    if k == "mapValue":
        return {kk: fs_dec(vv) for kk, vv in v.get("fields", {}).items()}
    if k == "nullValue":
        return None
    return v


def norm_tpl(d):
    return {"name": str(d.get("name", "")), "order": int(d.get("order") or 0),
            "items": [{"text": str(i.get("text", "")), "group": grp(i)}
                      for i in (d.get("items") or [])]}


def norm_task(d, status):
    fin = d.get("finished")
    return {"name": str(d.get("name", "")), "template": str(d.get("template") or ""),
            "status": status, "priority": d.get("priority") or None,
            "created": int(d.get("created") or 0),
            "finished": int(fin) if (status == "done" and fin is not None) else None,
            "items": [{"text": str(i.get("text", "")), "group": grp(i), "done": bool(i.get("done"))}
                      for i in (d.get("items") or [])]}


def norm_remote(col, d):
    if col == "templates":
        return norm_tpl(d)
    return norm_task(d, "done" if d.get("status") == "done" else "active")


def dumps(d):
    return json.dumps(d, ensure_ascii=False, sort_keys=True)


def local_docs(store):
    """PC에 있는 내용 → 저장소 문서 모양 (없는 번호는 여기서 붙여 줌)"""
    docs = {}
    prev = None
    now_ms = int(time.time() * 1000)
    for c in store.cats:
        c.setdefault("_id", new_doc_id())
        o = c.get("order")
        if not isinstance(o, int) or (prev is not None and o <= prev):
            o = prev + 1 if prev is not None else now_ms
        c["order"] = prev = o
        docs[("templates", c["_id"])] = norm_tpl(c)
    for k, t in enumerate(store.tasks):
        t.setdefault("_id", new_doc_id())
        if not t.get("created"):
            t["created"] = now_ms + k
        docs[("tasks", t["_id"])] = norm_task(t, "active")
    for k, t in enumerate(store.history):
        t.setdefault("_id", new_doc_id())
        if not t.get("created"):
            t["created"] = now_ms + k
        d = dict(t)
        fin = t.get("finished")
        d["finished"] = int(round(fin * 1000)) if fin else None
        docs[("tasks", t["_id"])] = norm_task(d, "done")
    return docs


def apply_remote_to_store(store, remote):
    """받아온 내용으로 PC 목록을 바꿈 (같은 카드는 같은 그릇을 다시 써서 접힘 상태 등 유지)"""
    old = {x.get("_id"): x for x in store.cats + store.tasks + store.history if x.get("_id")}

    def obj(i, new):
        o = old.get(i)
        keep = {k: o[k] for k in ("collapsed",) if o is not None and k in o}
        if o is None:
            o = {}
        o.clear()
        o.update(new)
        o.update(keep)
        o["_id"] = i
        return o

    tpls = sorted(((i, d) for (c, i), d in remote.items() if c == "templates"),
                  key=lambda x: x[1]["order"])
    act = sorted(((i, d) for (c, i), d in remote.items()
                  if c == "tasks" and d["status"] != "done"), key=lambda x: x[1]["created"])
    done = sorted(((i, d) for (c, i), d in remote.items()
                   if c == "tasks" and d["status"] == "done"),
                  key=lambda x: -(x[1]["finished"] or 0))
    store.data["categories"] = [obj(i, {"name": d["name"], "order": d["order"],
                                        "items": [dict(x) for x in d["items"]]}) for i, d in tpls]
    task = lambda d: {"name": d["name"], "template": d["template"], "priority": d["priority"],
                      "created": d["created"], "items": [dict(x) for x in d["items"]]}
    store.data["tasks"] = [obj(i, task(d)) for i, d in act]
    store.data["history"] = [obj(i, dict(task(d), finished=(d["finished"] / 1000
                                                            if d["finished"] else None)))
                             for i, d in done]


class FbAuth:
    """익명 로그인 (현장 코드가 실제 '열쇠' 역할)"""

    def __init__(self, refresh=None):
        self.refresh = refresh
        self.id_token = None
        self.exp = 0

    def token(self):
        if self.id_token and time.time() < self.exp - 120:
            return self.id_token
        if self.refresh:
            try:
                r = http_json("POST", f"{TOKEN_BASE}/v1/token?key={FB_API_KEY}",
                              form={"grant_type": "refresh_token", "refresh_token": self.refresh})
                self.id_token, self.refresh = r["id_token"], r["refresh_token"]
                self.exp = time.time() + int(r.get("expires_in", 3600))
                return self.id_token
            except HttpError:
                self.refresh = None
        r = http_json("POST", f"{AUTH_BASE}/v1/accounts:signUp?key={FB_API_KEY}",
                      body={"returnSecureToken": True})
        self.id_token, self.refresh = r["idToken"], r["refreshToken"]
        self.exp = time.time() + int(r.get("expiresIn", 3600))
        return self.id_token


class FsClient:
    """저장소(Firestore) 읽기·쓰기 — 백그라운드 스레드에서만 사용"""

    def __init__(self, ws, auth):
        self.ws, self.auth = ws, auth

    def url(self, *parts):
        return FS_BASE + "/workspaces/" + self.ws + "".join("/" + p for p in parts)

    def call(self, method, url, body=None):
        try:
            return http_json(method, url, body, token=self.auth.token())
        except HttpError as e:
            if e.status == 401:  # 로그인 만료 → 다시
                self.auth.id_token = None
                return http_json(method, url, body, token=self.auth.token())
            raise

    def pull_all(self):
        out = {}
        for col in ("templates", "tasks"):
            tok = ""
            while True:
                r = self.call("GET", self.url(col) + "?pageSize=300" +
                              (f"&pageToken={urllib.parse.quote(tok)}" if tok else ""))
                for doc in r.get("documents", []):
                    i = doc["name"].rsplit("/", 1)[1]
                    d = {k: fs_dec(v) for k, v in doc.get("fields", {}).items()}
                    out[(col, i)] = norm_remote(col, d)
                tok = r.get("nextPageToken")
                if not tok:
                    break
        return out

    def get_meta(self):
        """(바뀜 번호, 폰 요청 번호) — 문서가 없으면 (None, None)"""
        try:
            r = self.call("GET", self.url("meta", "state"))
        except HttpError as e:
            if e.status == 404:
                return None, None
            raise
        f = r.get("fields", {})
        return fs_dec(f.get("rev")), fs_dec(f.get("cmd"))

    def list_cmds(self):
        r = self.call("GET", self.url("cmds") + "?pageSize=100")
        out = []
        for doc in r.get("documents", []):
            i = doc["name"].rsplit("/", 1)[1]
            out.append((i, {k: fs_dec(v) for k, v in doc.get("fields", {}).items()}))
        return out

    def get_doc(self, col, i):
        r = self.call("GET", self.url(col, i))
        return {k: fs_dec(v) for k, v in r.get("fields", {}).items()}

    def patch_fields(self, col, i, fields):
        """지정한 칸만 고침 (나머지 칸은 그대로)"""
        mask = "&".join("updateMask.fieldPaths=" + urllib.parse.quote(k) for k in fields)
        self.call("PATCH", self.url(col, i) + "?" + mask,
                  {"fields": {k: fs_enc(v) for k, v in fields.items()}})

    def put(self, col, i, doc):
        self.call("PATCH", self.url(col, i), {"fields": {k: fs_enc(v) for k, v in doc.items()}})

    def delete(self, col, i):
        try:
            self.call("DELETE", self.url(col, i))
        except HttpError as e:
            if e.status != 404:
                raise

    def bump(self):
        rev = int(time.time() * 1000)
        self.patch_fields("meta", "state", {"rev": rev})   # 폰 요청 번호(cmd)는 건드리지 않음
        return rev


class CloudSync:
    """PC ↔ 웹·폰 실시간 연동. 화면 쪽(메인)과 통신 쪽(스레드)을 큐로만 주고받음"""

    def __init__(self, app):
        self.app = app
        self.cmd, self.out = queue.Queue(), queue.Queue()
        self.thread = None
        self.cfg = None              # {"code", "ws", "refresh"}
        self.base = {}               # 마지막으로 맞춘 상태 {(col, id): json}
        self.pending_put, self.pending_del = {}, set()
        self.pushing = False
        self.state, self.last_ok, self.err = "off", None, ""

    # ---------- 메인(화면) 쪽
    def load(self, settings):
        """프로그램 시작 시: 저장된 연결 정보로 다시 연결"""
        cfg = settings.get("cloud")
        if not cfg or not cfg.get("ws"):
            return
        self.cfg = cfg
        docs = local_docs(self.app.store)
        self.base = {k: dumps(d) for k, d in docs.items()}
        pend = settings.get("cloud_pending") or {}
        for c, i, _ in pend.get("put", []):        # 지난번에 못 올린 것 → 다시 올리게
            self.base.pop((c, i), None)
        for c, i in pend.get("del", []):
            self.base[(c, i)] = "__deleted__"
        self.local_changed()
        self.start()

    def start(self):
        self.state = "connecting"
        self.thread = threading.Thread(target=self._run, args=(dict(self.cfg),), daemon=True)
        self.thread.start()
        if self.pending_put or self.pending_del:
            self.send_push()

    def stop(self):
        if self.thread:
            self.cmd.put(("stop",))
        self.thread = None
        self.cfg = None
        self.base, self.pending_put, self.pending_del = {}, {}, set()
        self.pushing = False
        self.state = "off"

    def local_changed(self):
        """저장할 때마다 불림: 바뀐 카드·원본만 골라 올릴 목록에 넣음"""
        if not self.cfg:
            return
        st = self.app.store.settings
        docs = local_docs(self.app.store)
        for k, d in docs.items():
            if self.base.get(k) != dumps(d):
                self.pending_put[k] = d
            else:
                self.pending_put.pop(k, None)
        self.pending_del = {k for k in self.base if k not in docs}
        st["cloud_pending"] = {"put": [[c, i, d] for (c, i), d in self.pending_put.items()],
                               "del": [[c, i] for (c, i) in self.pending_del]}
        if (self.pending_put or self.pending_del) and not self.pushing and self.thread:
            try:
                self.app.root.after_idle(self.send_push)
            except Exception:
                pass

    def send_push(self):
        if self.pushing or not self.thread or not (self.pending_put or self.pending_del):
            return
        ops = [("put", c, i, d) for (c, i), d in self.pending_put.items()] + \
              [("del", c, i, None) for (c, i) in self.pending_del]
        self.pushing = True
        self.state = "saving"
        self.app.update_cloud_ui()
        self.cmd.put(("push", ops))

    def poll(self):
        """(메인) 통신 쪽 결과 처리"""
        changed_ui = False
        while True:
            try:
                msg = self.out.get_nowait()
            except queue.Empty:
                break
            kind = msg[0]
            changed_ui = True
            if kind == "connect":
                self.app.on_cloud_connect(*msg[1:])
            elif not self.cfg:
                continue
            elif kind == "pushed":
                ops, docs = msg[1], msg[2]
                for op, c, i, d in ops:
                    k = (c, i)
                    if op == "put":
                        j = dumps(d)
                        self.base[k] = j
                        if k in self.pending_put and dumps(self.pending_put[k]) == j:
                            del self.pending_put[k]
                    else:
                        self.base.pop(k, None)
                        self.pending_del.discard(k)
                self.pushing = False
                self.ok()
                self.app.store.save()          # 남은 목록 기록 (+ 그 사이 바뀐 것 있으면 또 올림)
                self.maybe_apply(docs)
                if self.pending_put or self.pending_del:
                    self.send_push()
            elif kind == "pulled":
                self.ok()
                self.maybe_apply(msg[1])
            elif kind == "alive":
                self.ok()
            elif kind == "cmds":
                self.ok()
                self.app.remote.handle_list(msg[1])
            elif kind == "refresh":
                self.cfg["refresh"] = msg[1]
            elif kind == "offline":
                self.state, self.err = "offline", msg[1]
                if msg[2]:                      # 올리다 실패 → 잠시 뒤 다시
                    self.pushing = False
                    self.app.root.after(8000, self.send_push)
            elif kind == "error":
                self.state, self.err = "error", msg[1]
                if msg[2]:
                    self.pushing = False
                    self.app.root.after(15000, self.send_push)
        if changed_ui:
            self.app.update_cloud_ui()

    def ok(self):
        self.state = "saving" if self.pushing else "ok"
        self.last_ok = time.time()
        self.err = ""

    def maybe_apply(self, docs):
        """받아온 내용이 다르면 PC에 반영 (PC에서 올릴 게 남아 있으면 그게 먼저)"""
        if docs is None or self.pending_put or self.pending_del or self.pushing:
            return
        rj = {k: dumps(d) for k, d in docs.items()}
        if rj == self.base:
            return
        self.base = rj
        self.app.apply_remote(docs)

    def connect_async(self, code):
        def job():
            try:
                auth = FbAuth()
                ws = ws_id(code)
                fs = FsClient(ws, auth)
                docs = fs.pull_all()
                self.out.put(("connect", True, {"code": code, "ws": ws, "refresh": auth.refresh}, docs))
            except HttpError as e:
                self.out.put(("connect", False, f"서버 응답 오류 ({e})", None))
            except NetError as e:
                self.out.put(("connect", False, f"인터넷에 연결할 수 없어요 ({e})", None))
            except Exception as e:
                self.out.put(("connect", False, f"{type(e).__name__}: {e}", None))
        threading.Thread(target=job, daemon=True).start()

    # ---------- 통신 쪽 (스레드)
    def _run(self, cfg):
        auth = FbAuth(cfg.get("refresh"))
        fs = FsClient(cfg["ws"], auth)
        last_rev, next_check, no_meta_next = "?", 0.0, 0.0
        last_cmd, fast_until = "?", 0.0
        while True:
            try:
                item = self.cmd.get(timeout=0.5)
            except queue.Empty:
                item = None
            if item and item[0] == "stop":
                return
            ops = item[1] if item and item[0] == "push" else None
            try:
                if item and item[0] == "cmdres":     # 폰 요청 처리 결과 올리기
                    fs.patch_fields("cmds", item[1], item[2])
                    fast_until = time.time() + FAST_SEC
                    continue
                if item and item[0] == "cmddel":     # 오래된 요청 정리
                    fs.delete("cmds", item[1])
                    continue
                if item and item[0] == "fetch":      # 폰이 올린 계획서(나눠 올린 조각) 받기
                    _, blob, parts, cb = item
                    try:
                        data = "".join(str(fs.get_doc("blobs", f"{blob}-{k}").get("d") or "")
                                       for k in range(parts))
                    except Exception as e:
                        cb(None, f"{type(e).__name__}: {e}")
                    else:
                        cb(data, None)
                        for k in range(parts):
                            try:
                                fs.delete("blobs", f"{blob}-{k}")
                            except Exception:
                                pass
                    continue
                if item and item[0] == "upblob":     # 글자(JSON)를 조각내서 올리기
                    _, text, blob, cb = item
                    try:
                        chunks = [text[k:k + BLOB_CHUNK] for k in range(0, len(text), BLOB_CHUNK)] or [""]
                        for k, ch in enumerate(chunks):
                            fs.patch_fields("blobs", f"{blob}-{k}", {"d": ch, "at": int(time.time() * 1000)})
                    except Exception as e:
                        cb(None, f"{type(e).__name__}: {e}")
                    else:
                        cb(len(chunks), None)
                    continue
                if item and item[0] == "upload":     # PC 파일을 폰이 받을 수 있게 조각내서 올리기
                    _, path, blob, cb = item
                    try:
                        with open(path, "rb") as f:
                            b64 = base64.b64encode(f.read()).decode("ascii")
                        chunks = [b64[k:k + BLOB_CHUNK] for k in range(0, len(b64), BLOB_CHUNK)] or [""]
                        for k, ch in enumerate(chunks):
                            fs.patch_fields("blobs", f"{blob}-{k}", {"d": ch, "at": int(time.time() * 1000)})
                    except Exception as e:
                        cb(None, f"{type(e).__name__}: {e}")
                    else:
                        cb(len(chunks), None)
                    continue
                if ops is not None:
                    for op, c, i, d in ops:
                        fs.put(c, i, d) if op == "put" else fs.delete(c, i)
                    last_rev = fs.bump()
                    docs = fs.pull_all()
                    self.out.put(("pushed", ops, docs))
                    next_check = time.time() + POLL_SEC
                elif time.time() >= next_check:
                    rev, cmd = fs.get_meta()
                    if cmd != last_cmd and (cmd is not None or last_cmd == "?"):
                        self.out.put(("cmds", fs.list_cmds()))
                        fast_until = time.time() + FAST_SEC
                        if cmd is not None:
                            last_cmd = cmd
                        else:
                            last_cmd = None
                    if rev is None:                 # 웹이 아직 표시를 안 남기는 버전
                        if time.time() >= no_meta_next:
                            self.out.put(("pulled", fs.pull_all()))
                            no_meta_next = time.time() + NO_META_POLL_SEC
                        else:
                            self.out.put(("alive",))
                    elif rev != last_rev:
                        docs = fs.pull_all()
                        last_rev = rev
                        self.out.put(("pulled", docs))
                    else:
                        self.out.put(("alive",))
                    next_check = time.time() + (FAST_POLL_SEC if time.time() < fast_until else POLL_SEC)
            except NetError as e:
                self.out.put(("offline", str(e), ops is not None))
                next_check = time.time() + 8
            except Exception as e:
                self.out.put(("error", f"{type(e).__name__}: {e}", ops is not None))
                next_check = time.time() + 15
            if auth.refresh and auth.refresh != cfg.get("refresh"):
                cfg["refresh"] = auth.refresh
                self.out.put(("refresh", auth.refresh))


# ================================================================ 폰 → PC 문서 (검색 · 인쇄 · 열기)
REMOTE_LOG = os.path.join(REC_DIR, "폰요청_기록.txt")
ARCHIVE_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "DocChecklist", "폰수정본")
ARCHIVE_DAYS = 30


def archive_path(name, ext):
    """폰에서 고친 파일은 공유폴더가 아니라 이 PC 안 보관함에 (다른 사람이 헷갈리지 않게)"""
    os.makedirs(ARCHIVE_DIR, exist_ok=True)
    stem = os.path.splitext(name)[0]
    base = os.path.join(ARCHIVE_DIR, f"{stem}_폰수정_{time.strftime('%y%m%d_%H%M%S')}")
    out, k = base + ext, 1
    while os.path.exists(out):
        k += 1
        out = f"{base}_{k}{ext}"
    return out


def archive_list():
    """보관함 정리(30일 지난 것 지우기) 후 목록 [(이름, 경로, 고친 시각)] 최근 것부터"""
    out, limit = [], time.time() - ARCHIVE_DAYS * 86400
    try:
        names = os.listdir(ARCHIVE_DIR)
    except OSError:
        return out
    for n in names:
        fp = os.path.join(ARCHIVE_DIR, n)
        try:
            m = os.path.getmtime(fp)
            if not os.path.isfile(fp):
                continue
            if m < limit:
                os.remove(fp)
                continue
        except OSError:
            continue
        out.append((n, fp, m))
    return sorted(out, key=lambda x: -x[2])


def in_archive(path):
    try:
        return os.path.normcase(os.path.dirname(os.path.abspath(path))) == os.path.normcase(os.path.abspath(ARCHIVE_DIR))
    except (TypeError, ValueError):
        return False
SKIP_PRINTERS = ("fax", "팩스", "pdf", "xps", "onenote")   # PC에서 저장 창이 뜨는 가상 프린터 등
PRINT_LOCK = threading.Lock()
IMAGE_EXT = {".jpg", ".jpeg", ".png"}


def list_printers():
    """(프린터 이름들, 기본 프린터)"""
    if not IS_WIN:
        return [], ""
    import ctypes
    from ctypes import wintypes
    names, default = [], ""
    try:
        ws = ctypes.WinDLL("winspool.drv")
        ws.EnumPrintersW.argtypes = [wintypes.DWORD, wintypes.LPWSTR, wintypes.DWORD, ctypes.c_void_p,
                                     wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
                                     ctypes.POINTER(wintypes.DWORD)]
        ws.GetDefaultPrinterW.argtypes = [wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]

        class PI4(ctypes.Structure):
            _fields_ = [("pPrinterName", wintypes.LPWSTR), ("pServerName", wintypes.LPWSTR),
                        ("Attributes", wintypes.DWORD)]
        flags = 2 | 4   # 이 PC + 네트워크로 연결한 프린터
        need, cnt = wintypes.DWORD(0), wintypes.DWORD(0)
        ws.EnumPrintersW(flags, None, 4, None, 0, ctypes.byref(need), ctypes.byref(cnt))
        if need.value:
            buf = ctypes.create_string_buffer(need.value)
            if ws.EnumPrintersW(flags, None, 4, buf, need.value, ctypes.byref(need), ctypes.byref(cnt)):
                arr = ctypes.cast(buf, ctypes.POINTER(PI4))
                names = [arr[k].pPrinterName for k in range(cnt.value) if arr[k].pPrinterName]
        n = wintypes.DWORD(0)
        ws.GetDefaultPrinterW(None, ctypes.byref(n))
        if n.value:
            b = ctypes.create_unicode_buffer(n.value + 1)
            if ws.GetDefaultPrinterW(b, ctypes.byref(n)):
                default = b.value
    except Exception:
        log_error(traceback.format_exc())
    names = [x for x in names if x == default or not any(k in x.lower() for k in SKIP_PRINTERS)]
    if default and default not in names:
        names.insert(0, default)
    return names, default


def set_default_printer(name):
    import ctypes
    from ctypes import wintypes
    ws = ctypes.WinDLL("winspool.drv")
    ws.SetDefaultPrinterW.argtypes = [wintypes.LPCWSTR]
    return bool(ws.SetDefaultPrinterW(name))


def _set_duplex(printer, mode):
    """이 PC 사용자 인쇄 기본 설정의 양면 값 바꾸기 (1=단면) → 바꾸기 전 값, 못 바꾸면 None
    관리자 권한 없이 되는 '내 인쇄 기본 설정'(PRINTER_INFO_9)만 바꿈"""
    import ctypes
    import struct
    from ctypes import wintypes
    ws = ctypes.WinDLL("winspool.drv")
    ws.OpenPrinterW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(wintypes.HANDLE), ctypes.c_void_p]
    ws.DocumentPropertiesW.argtypes = [wintypes.HWND, wintypes.HANDLE, wintypes.LPCWSTR,
                                       ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD]
    ws.DocumentPropertiesW.restype = ctypes.c_long
    ws.SetPrinterW.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
    h = wintypes.HANDLE()
    if not ws.OpenPrinterW(printer, ctypes.byref(h), None):
        return None
    try:
        size = ws.DocumentPropertiesW(None, h, printer, None, None, 0)
        if size <= 0:
            return None
        buf = ctypes.create_string_buffer(size)
        if ws.DocumentPropertiesW(None, h, printer, buf, None, 2) < 0:        # DM_OUT_BUFFER
            return None
        old = struct.unpack_from("<h", buf, 94)[0]                           # dmDuplex
        fields = struct.unpack_from("<I", buf, 72)[0]
        if old == mode and fields & 0x1000:
            return old
        struct.pack_into("<h", buf, 94, mode)
        struct.pack_into("<I", buf, 72, fields | 0x1000)                     # DM_DUPLEX
        if ws.DocumentPropertiesW(None, h, printer, buf, buf, 2 | 8) < 0:   # 드라이버에 맞게 다듬기
            return None
        info9 = ctypes.c_void_p(ctypes.addressof(buf))                       # PRINTER_INFO_9 {pDevMode}
        if not ws.SetPrinterW(h, 9, ctypes.byref(info9), 0):
            return None
        return old if old in (1, 2, 3) else 1
    except Exception:
        log_error(traceback.format_exc())
        return None
    finally:
        ws.ClosePrinter(h)


_SIMPLEX = {"n": 0, "saved": {}, "lock": threading.Lock()}


class one_sided:
    """인쇄하는 동안만 무조건 단면 인쇄 · 끝나고 hold초 뒤 원래 설정으로 (여러 인쇄가 겹치면 마지막에)"""

    def __init__(self, printer, hold=5):
        self.printer, self.hold = printer, hold

    def __enter__(self):
        if not IS_WIN or not self.printer:
            return self
        with _SIMPLEX["lock"]:
            _SIMPLEX["n"] += 1
            if self.printer not in _SIMPLEX["saved"]:
                old = _set_duplex(self.printer, 1)
                if old is not None:
                    _SIMPLEX["saved"][self.printer] = old
        return self

    def __exit__(self, *a):
        if not IS_WIN or not self.printer:
            return False

        def end():
            with _SIMPLEX["lock"]:
                _SIMPLEX["n"] -= 1
                if _SIMPLEX["n"] <= 0:
                    _SIMPLEX["n"] = 0
                    for p_, old in _SIMPLEX["saved"].items():
                        if old != 1:
                            _set_duplex(p_, old)
                    _SIMPLEX["saved"].clear()
        threading.Timer(self.hold, end).start()   # 프로그램이 설정을 읽어 갈 시간을 줌
        return False


def has_verb(ext, verb):
    """이 파일 종류에 '인쇄' 같은 명령을 해 주는 프로그램이 깔려 있는지"""
    import ctypes
    from ctypes import wintypes
    try:
        f = ctypes.windll.shlwapi.AssocQueryStringW
        f.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR,
                      wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
        f.restype = ctypes.c_long
        n = wintypes.DWORD(0)
        return f(0, 1, ext, verb, None, ctypes.byref(n)) in (0, 1) and n.value > 1   # 1 = 실행 명령
    except Exception:
        return False


def shell_exec(verb, path, params=None):
    import ctypes
    from ctypes import wintypes
    f = ctypes.windll.shell32.ShellExecuteW
    f.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR,
                  wintypes.LPCWSTR, ctypes.c_int]
    f.restype = ctypes.c_void_p
    r = f(None, verb, path, params, os.path.dirname(path), 0)   # 0 = 창 숨김
    return int(r or 0)


def print_file(path, printer, copies, done):
    """PC 프린터로 인쇄. 명령을 다 보낸 뒤 done(성공, 안내문)을 부름"""
    if not IS_WIN:
        return done(False, "윈도우 PC에서만 인쇄할 수 있어요")
    ext = os.path.splitext(path)[1].lower()
    names, default = list_printers()
    target = printer or default
    if not target:
        return done(False, "PC에 기본 프린터가 정해져 있지 않아요")
    if printer and printer not in names:
        return done(False, f"'{printer}' 프린터를 PC에서 찾을 수 없어요")
    with PRINT_LOCK:
        if ext in IMAGE_EXT:                      # 사진: 그림판으로 조용히 인쇄
            one_sided(target, hold=30 + 4 * copies).__enter__().__exit__()
            for k in range(copies):
                try:
                    subprocess.Popen(["mspaint", "/pt", path, target],
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                except OSError as e:
                    return done(False, f"그림판으로 인쇄하지 못했어요 ({e})")
                time.sleep(4 if k < copies - 1 else 0)
            return done(True, f"🖨 인쇄 보냈어요 · {target} · {copies}부 · 단면")
        use_to = target != default and has_verb(ext, "printto")
        swap = target != default and not use_to   # 프린터 지정을 못 하는 프로그램 → 잠깐 기본 프린터를 바꿈
        if not use_to and not has_verb(ext, "print"):
            return done(False, "이 종류의 파일을 인쇄해 줄 프로그램이 PC에 없어요.\n[PC에서 열기]로 연 뒤 PC에서 인쇄해 주세요.")
        if swap and not set_default_printer(target):
            return done(False, f"'{target}' 프린터로 바꾸지 못했어요")
        try:
            dup = one_sided(target, hold=60).__enter__()
            for k in range(copies):
                r = (shell_exec("printto", path, f'"{target}"') if use_to
                     else shell_exec("print", path))
                if r <= 32:
                    return done(False, f"인쇄 명령을 보내지 못했어요 (오류 {r})")
                if k < copies - 1:
                    time.sleep(6)               # 프로그램이 앞 장을 보내는 동안 기다림
            done(True, f"🖨 인쇄 보냈어요 · {target} · {copies}부 · 단면")
            if swap:
                time.sleep(40)                  # 프로그램이 인쇄를 다 넘길 때까지 기다렸다가
        finally:
            dup.__exit__()
            if swap:
                set_default_printer(default)    # 기본 프린터 원래대로


def find_browser():
    """엣지(없으면 크롬) 위치"""
    for env in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        b = os.environ.get(env)
        if not b:
            continue
        for rel in (("Microsoft", "Edge", "Application", "msedge.exe"),
                    ("Google", "Chrome", "Application", "chrome.exe")):
            f = os.path.join(b, *rel)
            if os.path.isfile(f):
                return f
    return None


def _print_profile(target):
    """인쇄 전용 브라우저 설정: 고른 프린터 · 머리글/바닥글 없음 · 배경색 인쇄"""
    work = os.path.join(os.environ.get("TEMP") or base_dir(), "DocChecklist")
    prof = os.path.join(work, "print_profile")
    os.makedirs(os.path.join(prof, "Default"), exist_ok=True)
    app_state = {"version": 2, "recentDestinations": [
        {"id": target, "origin": "local", "account": "", "capabilities": "", "displayName": target,
         "extensionId": "", "extensionName": ""}],
        "selectedDestinationId": target, "isHeaderFooterEnabled": False,
        "isCssBackgroundEnabled": True, "isColorEnabled": True, "isLandscapeEnabled": False,
        "marginsType": 0, "scaling": "100", "scalingType": 0, "isDuplexEnabled": False}
    for fn, patch in ((os.path.join(prof, "Default", "Preferences"),
                       {"printing": {"print_preview_sticky_settings": {"appState": json.dumps(app_state)}},
                        "browser": {"has_seen_welcome_page": True}}),
                      (os.path.join(prof, "Local State"),
                       {"background_mode": {"enabled": False}})):
        try:
            with open(fn, "r", encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            d = {}
        for k, v in patch.items():
            if isinstance(v, dict) and isinstance(d.get(k), dict):
                d[k].update(v)
            else:
                d[k] = v
        with open(fn, "w", encoding="utf-8") as f:
            json.dump(d, f)
    return work, prof


def print_html(html, printer, copies, done):
    """폰에서 보낸 계획서(웹 문서)를 엣지로 조용히 인쇄"""
    if not IS_WIN:
        return done(False, "윈도우 PC에서만 인쇄할 수 있어요")
    names, default = list_printers()
    target = printer or default
    if not target:
        return done(False, "사무실 PC에 기본 프린터가 정해져 있지 않아요")
    if printer and printer not in names:
        return done(False, f"'{printer}' 프린터를 PC에서 찾을 수 없어요")
    br = find_browser()
    if not br:
        return done(False, "사무실 PC에서 엣지(Edge)나 크롬을 찾을 수 없어요")
    a, b = html.find("<!--SHEET-->"), html.find("<!--/SHEET-->")
    if a >= 0 and b > a and copies > 1:                 # 매수만큼 페이지 반복
        a += len("<!--SHEET-->")
        html = html[:a] + html[a:b] * copies + html[b:]
    auto = ('<script>addEventListener("load",function(){setTimeout(function(){window.print();'
            'setTimeout(function(){window.close()},1500)},1200)});</script>')
    i = html.rfind("</body>")
    html = html[:i] + auto + html[i:] if i >= 0 else html + auto
    with PRINT_LOCK:
        work, prof = _print_profile(target)
        for old in os.listdir(work):                    # 지난 인쇄 파일 정리
            if old.startswith("plan_") and old.endswith(".html"):
                try:
                    os.remove(os.path.join(work, old))
                except OSError:
                    pass
        fn = os.path.join(work, f"plan_{int(time.time())}.html")
        with open(fn, "w", encoding="utf-8") as f:
            f.write(html)
        swap = target != default
        if swap and not set_default_printer(target):
            return done(False, f"'{target}' 프린터로 바꾸지 못했어요")
        dup = one_sided(target, hold=20).__enter__()
        try:
            import pathlib
            p = subprocess.Popen([br, "--kiosk-printing", f"--user-data-dir={prof}", "--no-first-run",
                                  "--no-default-browser-check", "--disable-extensions", "--disable-sync",
                                  "--window-position=-2400,-2400", "--window-size=900,700",
                                  "--app=" + pathlib.Path(fn).as_uri()])
            try:
                p.wait(timeout=45)                      # 인쇄 후 창이 스스로 닫힘
            except subprocess.TimeoutExpired:
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"],
                               creationflags=NO_WINDOW, capture_output=True)
            done(True, f"🖨 사무실에서 인쇄했어요 · {target} · {copies}부 · 단면")
            if swap:
                time.sleep(15)
        finally:
            dup.__exit__()
            if swap:
                set_default_printer(default)


class RemoteJobs:
    """폰(웹)이 보낸 요청을 받아 PC에서 처리하고 결과를 돌려줌 (메인 스레드)"""

    def __init__(self, app):
        self.app = app
        self.handled = set()
        self._paths, self._paths_src = set(), None

    def allowed(self):
        return bool(self.app.store.settings.get("remote_allow", True))

    def reply(self, i, state, msg="", res=None):
        f = {"state": state, "msg": msg, "doneAt": int(time.time() * 1000)}
        if res is not None:
            f["res"] = res
        self.app.cloud.cmd.put(("cmdres", i, f))

    def fetch_imgs(self, d):
        """폰이 올린 바꿀 그림들 받기 → [{id, data}] (통신 스레드에 맡기고 기다림)"""
        out = []
        for x in [x for x in (d.get("imgs") or []) if isinstance(x, dict)][:IMG_MAX]:
            try:
                blob, parts = str(x.get("blob") or ""), int(x.get("parts") or 0)
            except (TypeError, ValueError):
                continue
            if not blob or not 1 <= parts <= 25:
                continue
            ev, box = threading.Event(), {}

            def got(data, err, box=box, ev=ev):
                box["d"], box["e"] = data, err
                ev.set()
            self.app.cloud.cmd.put(("fetch", blob, parts, got))
            if not ev.wait(120):
                raise RuntimeError("그림을 받는 데 너무 오래 걸려요")
            if box.get("e"):
                raise RuntimeError(f"그림을 받지 못했어요 ({box['e']})")
            out.append({"id": str(x.get("id")), "data": base64.b64decode(box["d"] or "")})
        return out

    def log(self, who, what, path):
        try:
            with open(REMOTE_LOG, "a", encoding="utf-8") as fp:
                fp.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{who or '-'}\t{what}\t{path}\n")
        except OSError:
            pass

    def handle_list(self, cmds):
        now = time.time() * 1000
        for i, d in sorted(cmds, key=lambda x: x[1].get("at") or 0):
            at = int(d.get("at") or 0)
            if d.get("state") != "new":
                if now - at > CMD_KEEP_SEC * 1000:
                    self.app.cloud.cmd.put(("cmddel", i))
                continue
            if i in self.handled:
                continue
            self.handled.add(i)
            if abs(now - at) > CMD_EXPIRE_SEC * 1000:
                self.reply(i, "error", "요청한 지 오래되어 취소했어요")
                continue
            try:
                self.run(i, d)
            except Exception as e:
                log_error(traceback.format_exc())
                self.reply(i, "error", f"PC에서 오류가 났어요 ({type(e).__name__}: {e})")

    def known_path(self, path):
        """검색 폴더 안에서 찾은 문서인지 확인 (아무 파일이나 열지 못하게)"""
        files = self.app.indexer.files if self.app.indexer.files is not None else self.app.indexer.partial
        if self._paths_src is not files or len(self._paths) != len(files):
            self._paths = {os.path.normcase(f[2]) for f in list(files)}
            self._paths_src = files
        if isinstance(path, str) and in_archive(path) and os.path.isfile(path):
            return True                           # 폰에서 고쳐서 보관함에 둔 파일
        if not isinstance(path, str):
            return False
        if os.path.normcase(path) in self._paths and os.path.isfile(path):
            return True
        # 폴더 안을 보다가 고른, 아직 목록에 안 들어간 새 문서
        return (os.path.splitext(path)[1].lower() in EXT_TYPES and self.under_roots(path)
                and os.path.isfile(path))

    def under_roots(self, path):
        """검색할 폴더 안쪽인지 (그 밖의 PC 파일은 폰에서 못 보게)"""
        try:
            p = os.path.normcase(os.path.abspath(path))
        except (TypeError, ValueError):
            return False
        for r in self.app.search_dirs():
            if not r:
                continue
            rr = os.path.normcase(os.path.abspath(r)).rstrip("\\/")
            if p == rr or p.startswith(rr + os.sep):
                return True
        return False

    def run(self, i, d):
        typ, who = d.get("type"), d.get("by") or ""
        app = self.app
        if typ == "hello":
            names, default = list_printers()
            ix = app.indexer
            return self.reply(i, "done", "", {
                "pc": os.environ.get("COMPUTERNAME", "PC"), "ver": VERSION,
                "printers": names, "def": default, "allow": self.allowed(),
                "files": ix.count(), "indexing": bool(ix.running)})
        if not self.allowed():
            return self.reply(i, "error", "PC 프로그램에서 '폰에서 PC 문서 사용'이 꺼져 있어요.\n(PC ⚙ 설정 → ☁ 폰 연동에서 켤 수 있어요)")
        if typ == "search":
            q = str(d.get("q") or "").strip()
            if not q:
                return self.reply(i, "error", "검색어를 넣어 주세요")
            t = d.get("t") or "all"
            hits, counts = app.indexer.search(q, t if t in EXT_TYPES.values() or t == "folder" else "all")
            res = [{"n": f[1], "p": f[2], "t": f[3], "m": int(f[4] * 1000),
                    "d": os.path.dirname(f[2])} for f in hits[:60]]
            return self.reply(i, "done", f"{len(hits)}개 찾음" + (" (60개까지만 보여요)" if len(hits) > 60 else ""),
                              {"items": res, "total": len(hits), "counts": counts,
                               "indexing": bool(app.indexer.running)})
        if typ == "listdir":                         # 폴더 안 보기 (하위 폴더 + 문서)
            path = str(d.get("path") or "")
            if not (self.under_roots(path) and os.path.isdir(path)):
                return self.reply(i, "error", "검색할 폴더 안에 있는 폴더만 열 수 있어요.")
            self.reply(i, "working", "폴더를 여는 중…")

            def list_job():
                items = []
                try:
                    with os.scandir(path) as it:
                        for e in it:
                            try:
                                name = e.name
                                if name.startswith(("~$", ".", "$")):
                                    continue
                                if e.is_dir(follow_symlinks=False):
                                    if name.lower() in SKIP_DIRS or e.is_symlink():
                                        continue
                                    t = "folder"
                                else:
                                    t = EXT_TYPES.get(os.path.splitext(name)[1].lower())
                                    if not t:
                                        continue
                                st = e.stat(follow_symlinks=False)
                                items.append({"n": name, "p": e.path, "t": t, "m": int(st.st_mtime * 1000), "d": path})
                            except OSError:
                                continue
                except OSError as e:
                    return self.reply(i, "error", f"폴더를 열지 못했어요 ({e.strerror or e})")
                items.sort(key=lambda x: (x["t"] != "folder", x["n"].lower()))
                nf = sum(1 for x in items if x["t"] == "folder")
                top = any(os.path.normcase(os.path.abspath(r)).rstrip("\\/") == os.path.normcase(os.path.abspath(path)).rstrip("\\/")
                          for r in app.search_dirs() if r)
                self.reply(i, "done", f"폴더 {nf}개 · 문서 {len(items) - nf}개" + (" (300개까지만 보여요)" if len(items) > 300 else ""),
                           {"items": items[:300], "path": path, "name": os.path.basename(path.rstrip("\\/")) or path,
                            "parent": "" if top else os.path.dirname(path.rstrip("\\/"))})
            threading.Thread(target=list_job, daemon=True).start()
            return
        if typ == "pdfput":                          # 폰에서 고친 PDF → 보관함에 저장 · 단면 인쇄
            name = os.path.basename(str(d.get("name") or "문서.pdf"))
            if not name.lower().endswith(".pdf"):
                name += ".pdf"
            want_print = d.get("print") is not False
            printer = d.get("printer") or None
            try:
                copies = max(1, min(int(d.get("copies") or 1), 50))
            except (TypeError, ValueError):
                copies = 1
            self.reply(i, "working", "PC로 PDF를 보내는 중…")

            def pdf_job():
                try:
                    got = self.fetch_imgs({"imgs": [{"id": "pdf", "blob": d.get("blob"), "parts": d.get("parts")}]})
                    data = got[0]["data"] if got else b""
                    if not data.startswith(b"%PDF") or len(data) > FILE_MAX:
                        return self.reply(i, "error", "PDF 파일이 아니거나 너무 커요.")
                    stem = re.sub(r"_폰수정_\d{6}_\d{6}(_\d+)?$", "", os.path.splitext(name)[0])
                    new_path = archive_path(stem + ".pdf", ".pdf")
                    with open(new_path, "wb") as f:
                        f.write(data)
                    new_name = os.path.basename(new_path)
                    self.log(who, "폰에서 PDF 고침" + (" · 인쇄" if want_print else ""), new_path)
                    msg = f"💾 PC 보관함에 저장했어요 ({ARCHIVE_DAYS}일 뒤 자동 삭제): {new_name}"
                    if not want_print:
                        return self.reply(i, "done", msg)
                    self.reply(i, "working", "PC에서 인쇄하는 중…")

                    def printed(ok, m):
                        self.reply(i, "done" if ok else "error", msg + "\n" + m)
                    print_file(new_path, printer, copies, printed)
                except Exception as e:
                    log_error(traceback.format_exc())
                    self.reply(i, "error", f"PDF 처리 중 오류 ({type(e).__name__}: {e})")
            threading.Thread(target=pdf_job, daemon=True).start()
            return
        if typ == "archive":                         # 폰 수정본 보관함 목록
            items = [{"n": n, "p": fp, "t": EXT_TYPES.get(os.path.splitext(n)[1].lower(), "other"),
                      "m": int(m * 1000), "d": "폰 수정본 보관함"} for n, fp, m in archive_list()[:100]]
            return self.reply(i, "done", f"📁 폰 수정본 {len(items)}개 · {ARCHIVE_DAYS}일이 지나면 저절로 지워져요",
                              {"items": items, "total": len(items)})
        path = d.get("path")
        if typ in ("print", "open", "fetchfile", "putfile", "xlread", "xlprint", "docread", "docprint", "preview") \
                and not self.known_path(path):
            return self.reply(i, "error", "그 파일을 찾을 수 없어요 (옮겨졌거나 검색 폴더 밖이에요)")
        name = os.path.basename(path or "")
        if typ == "docread":                         # 워드·한글 내용을 폰 뷰어로
            ext = os.path.splitext(path)[1].lower()
            if ext not in DOC_EXT:
                return self.reply(i, "error", "워드·한글·파워포인트 파일만 열 수 있어요.")
            prog = PROG_NAME[DOC_EXT[ext][0]]
            self.log(who, "폰 뷰어로 열기", path)
            self.reply(i, "working", f"PC {prog}에서 내용을 읽는 중… (20초쯤 걸려요)")
            blob = "w" + os.urandom(8).hex()

            def doc_read_job():
                try:
                    data = doc_read(path)
                    if not data["blocks"]:
                        return self.reply(i, "error", "읽을 글자가 없어요.")
                    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))

                    def sent(parts, err):
                        if err:
                            return self.reply(i, "error", f"내용을 보내지 못했어요 ({err})")
                        self.reply(i, "done", "", {"blob": blob, "parts": parts, "name": name})
                    app.cloud.cmd.put(("upblob", text, blob, sent))
                except Exception as e:
                    log_error(traceback.format_exc())
                    self.reply(i, "error", f"{prog}에서 읽지 못했어요.\n({e})")
            threading.Thread(target=doc_read_job, daemon=True).start()
            return
        if typ == "docprint":                        # 바꾼 글자만 워드·한글로 고쳐 저장 · 인쇄
            ext = os.path.splitext(path)[1].lower()
            if ext not in DOC_EXT:
                return self.reply(i, "error", "워드·한글·파워포인트 파일만 고칠 수 있어요.")
            prog = PROG_NAME[DOC_EXT[ext][0]]
            try:
                copies = max(1, min(20, int(d.get("copies") or 1)))
            except (TypeError, ValueError):
                copies = 1
            edits = [e for e in (d.get("edits") or []) if isinstance(e, dict)][:3000]
            printer, want_print = str(d.get("printer") or ""), bool(d.get("print", True))
            pages, _ = parse_pages(d.get("pages"))
            if d.get("pages") and not pages:
                return self.reply(i, "error", "페이지를 5-10 이나 1,3,5-7 처럼 써 주세요.")
            new_path = archive_path(re.sub(r"_폰수정_\d{6}_\d{6}$", "", os.path.splitext(name)[0]) + ext, ext)
            new_name = os.path.basename(new_path)
            self.log(who, f"폰 뷰어로 {len(edits)}곳 고침" + (f" + 인쇄 {copies}부" if want_print else ""), new_path)
            app.toast(f"📱 {who} 님이 폰에서 고친 {prog} 문서" + (" 인쇄" if want_print else " 저장") + f": {new_name}", 4000)
            self.reply(i, "working", f"PC {prog}에서 고치는 중… (20~30초쯤 걸려요)")

            def doc_print_job():
                names, default = list_printers()
                target = printer or default
                swap = bool(want_print and printer and printer != default and printer in names)
                try:
                    imgs = self.fetch_imgs(d)
                    with PRINT_LOCK:
                        if swap and not set_default_printer(printer):
                            return self.reply(i, "error", f"'{printer}' 프린터로 바꾸지 못했어요")
                        try:
                            with one_sided(target if want_print else None):
                                ok, err = doc_apply(path, new_path, edits, want_print, copies, pages, imgs=imgs)
                        finally:
                            if swap:
                                set_default_printer(default)
                    if not ok:
                        return self.reply(i, "error", f"{prog}에서 고치지 못했어요.\n({err})")
                    msg = f"💾 PC 보관함에 저장했어요 ({ARCHIVE_DAYS}일 뒤 자동 삭제): {new_name}"
                    if want_print:
                        msg += f"\n🖨 인쇄 보냈어요 · {target or '기본 프린터'} · {copies}부 · 단면" + (f" · {pages}쪽" if pages else "")
                    self.reply(i, "done", msg)
                except Exception as e:
                    log_error(traceback.format_exc())
                    self.reply(i, "error", f"{prog} 작업 중 오류 ({type(e).__name__}: {e})")
            threading.Thread(target=doc_print_job, daemon=True).start()
            return
        if typ == "preview":                         # 고친 내용을 원래 프로그램에 반영해 PDF로 → 폰에서 원본 그대로 보기
            ext = os.path.splitext(path)[1].lower()
            is_ppt, is_pdf = ext in (".pptx", ".ppt"), ext == ".pdf"
            if ext not in XL_FMT and ext not in DOC_EXT and not is_ppt and not is_pdf:
                return self.reply(i, "error", "엑셀·워드·한글·파워포인트·PDF 파일만 볼 수 있어요.")
            if is_pdf:                               # PDF는 그대로 보내기
                try:
                    size = os.path.getsize(path)
                except OSError as e:
                    return self.reply(i, "error", f"파일을 읽지 못했어요 ({e})")
                if size > FILE_MAX:
                    return self.reply(i, "error", f"파일이 너무 커요 ({size / 1048576:.1f}MB). 10MB까지만 볼 수 있어요.")
                self.log(who, "폰에서 보기", path)
                self.reply(i, "working", "PC에서 파일을 보내는 중…")
                blob = "v" + os.urandom(8).hex()

                def sent_pdf(parts, err):
                    if err:
                        return self.reply(i, "error", f"파일을 보내지 못했어요 ({err})")
                    self.reply(i, "done", "", {"blob": blob, "parts": parts, "size": size})
                app.cloud.cmd.put(("upload", path, blob, sent_pdf))
                return
            is_xl = ext in XL_FMT
            prog = "엑셀" if is_xl else PROG_NAME[DOC_EXT[ext][0]]
            raw = [e for e in (d.get("edits") or []) if isinstance(e, dict)][:3000]
            edits = [xl_edit_value(e) for e in raw] if is_xl else raw
            scope, sheet = ("all" if d.get("scope") == "all" else "sheet"), str(d.get("sheet") or "")
            self.reply(i, "working", f"PC {prog}에서 미리보기를 만드는 중… (20초쯤 걸려요)")
            blob = "v" + os.urandom(8).hex()

            def preview_job():
                work = os.path.join(os.environ.get("TEMP") or base_dir(), "DocChecklist")
                os.makedirs(work, exist_ok=True)
                pdf = os.path.join(work, f"preview_{int(time.time() * 1000)}.pdf")

                def drop():
                    try:
                        os.remove(pdf)
                    except OSError:
                        pass
                xtmp = None
                try:
                    imgs = self.fetch_imgs(d)
                    with PRINT_LOCK:                 # 엑셀·워드·한글·파워포인트를 한 번에 하나씩만
                        if is_xl:
                            src, xtmp = xl_img_src(path, imgs)
                            ok, err = xl_job({"src": src, "dst": "", "fmt": XL_FMT[ext], "edits": edits,
                                              "print": False, "scope": scope, "sheet": sheet, "pdf": pdf})
                        else:
                            ok, err = doc_apply(path, "", edits, False, 1, None, pdf=pdf, imgs=imgs)
                    if not ok or not os.path.exists(pdf):
                        drop()
                        return self.reply(i, "error", f"{prog}에서 미리보기를 만들지 못했어요.\n({err or 'PDF가 안 만들어졌어요'})")
                    size = os.path.getsize(pdf)
                    if size > FILE_MAX:
                        drop()
                        return self.reply(i, "error", f"미리보기가 너무 커요 ({size / 1048576:.1f}MB).")

                    def sent(parts, err2):
                        drop()
                        if err2:
                            return self.reply(i, "error", f"미리보기를 보내지 못했어요 ({err2})")
                        self.reply(i, "done", "", {"blob": blob, "parts": parts, "size": size})
                    app.cloud.cmd.put(("upload", pdf, blob, sent))
                except Exception as e:
                    drop()
                    log_error(traceback.format_exc())
                    self.reply(i, "error", f"미리보기 중 오류 ({type(e).__name__}: {e})")
                finally:
                    _rm(xtmp)
            threading.Thread(target=preview_job, daemon=True).start()
            return
        if typ == "xlread":                          # 엑셀 내용을 폰 뷰어로
            ext = os.path.splitext(path)[1].lower()
            if ext not in XL_FMT:
                return self.reply(i, "error", "엑셀 파일(xlsx, xls)만 폰에서 열 수 있어요.")
            self.log(who, "폰 뷰어로 열기", path)
            self.reply(i, "working", "PC에서 엑셀 내용을 읽는 중…")
            blob = "x" + os.urandom(8).hex()

            def read_job():
                tmp = None
                try:
                    src = path
                    if ext == ".xls":            # 옛날 형식 → 엑셀로 잠깐 xlsx로 바꿔서 읽기
                        work = os.path.join(os.environ.get("TEMP") or base_dir(), "DocChecklist")
                        os.makedirs(work, exist_ok=True)
                        tmp = os.path.join(work, f"xlread_{int(time.time() * 1000)}.xlsx")
                        ok, err = xl_job({"src": path, "dst": tmp, "fmt": 51, "edits": [], "print": False})
                        if not ok:
                            return self.reply(i, "error", f"엑셀로 열지 못했어요 ({err})")
                        src = tmp
                    data = xlsx_read(src, with_imgs=ext != ".xls")
                    if not data["sheets"]:
                        return self.reply(i, "error", "보여 줄 시트가 없어요.")
                    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))

                    def sent(parts, err):
                        if err:
                            return self.reply(i, "error", f"내용을 보내지 못했어요 ({err})")
                        self.reply(i, "done", "", {"blob": blob, "parts": parts, "name": name})
                    app.cloud.cmd.put(("upblob", text, blob, sent))
                except Exception as e:
                    log_error(traceback.format_exc())
                    self.reply(i, "error", f"엑셀 내용을 읽지 못했어요 ({type(e).__name__}: {e})")
                finally:
                    if tmp:
                        try:
                            os.remove(tmp)
                        except OSError:
                            pass
            threading.Thread(target=read_job, daemon=True).start()
            return
        if typ == "xlprint":                         # 바꾼 칸만 엑셀 프로그램으로 고쳐 저장 · 인쇄
            ext = os.path.splitext(path)[1].lower()
            if ext not in XL_FMT:
                return self.reply(i, "error", "엑셀 파일만 고칠 수 있어요.")
            try:
                copies = max(1, min(20, int(d.get("copies") or 1)))
            except (TypeError, ValueError):
                copies = 1
            edits = [xl_edit_value(e) for e in (d.get("edits") or []) if isinstance(e, dict)][:2000]
            printer, want_print = str(d.get("printer") or ""), bool(d.get("print", True))
            scope, sheet = ("all" if d.get("scope") == "all" else "sheet"), str(d.get("sheet") or "")
            pages, segs = parse_pages(d.get("pages"))
            if d.get("pages") and not pages:
                return self.reply(i, "error", "페이지를 5-10 이나 1,3,5-7 처럼 써 주세요.")
            new_path = archive_path(re.sub(r"_폰수정_\d{6}_\d{6}$", "", os.path.splitext(name)[0]) + ext, ext)
            new_name = os.path.basename(new_path)
            self.log(who, f"폰 뷰어로 {len(edits)}칸 고침" + (f" + 인쇄 {copies}부" if want_print else ""), new_path)
            app.toast(f"📱 {who} 님이 폰에서 고친 엑셀" + (" 인쇄" if want_print else " 저장") + f": {new_name}", 4000)
            self.reply(i, "working", "PC 엑셀에서 고치는 중… (20초쯤 걸려요)")

            def xl_print_job():
                names, default = list_printers()
                target = printer or default
                swap = bool(want_print and printer and printer != default and printer in names)
                xtmp = None
                try:
                    imgs = self.fetch_imgs(d)
                    with PRINT_LOCK:
                        if swap and not set_default_printer(printer):
                            return self.reply(i, "error", f"'{printer}' 프린터로 바꾸지 못했어요")
                        try:
                            src, xtmp = xl_img_src(path, imgs)
                            with one_sided(target if want_print else None):
                                ok, err = xl_job({"src": src, "dst": new_path, "fmt": XL_FMT[ext], "edits": edits,
                                                  "print": want_print, "copies": copies, "scope": scope, "sheet": sheet,
                                                  "segs": segs or []})
                        finally:
                            if swap:
                                set_default_printer(default)
                    if not ok:
                        return self.reply(i, "error", f"엑셀에서 고치지 못했어요.\n({err})")
                    msg = f"💾 PC 보관함에 저장했어요 ({ARCHIVE_DAYS}일 뒤 자동 삭제): {new_name}"
                    if want_print:
                        msg += f"\n🖨 인쇄 보냈어요 · {target or '기본 프린터'} · {copies}부 · 단면" + (f" · {pages}쪽" if pages else "")
                    self.reply(i, "done", msg)
                except Exception as e:
                    log_error(traceback.format_exc())
                    self.reply(i, "error", f"엑셀 작업 중 오류 ({type(e).__name__}: {e})")
                finally:
                    _rm(xtmp)
            threading.Thread(target=xl_print_job, daemon=True).start()
            return
        if typ == "fetchfile":                       # 폰으로 보내기
            try:
                size = os.path.getsize(path)
            except OSError as e:
                return self.reply(i, "error", f"파일을 읽지 못했어요 ({e})")
            if size > FILE_MAX:
                return self.reply(i, "error", f"파일이 너무 커요 ({size / 1048576:.1f}MB). 10MB까지만 폰으로 보낼 수 있어요.")
            self.log(who, "폰으로 보내기", path)
            app.toast(f"📱 {who} 님이 폰으로 받는 중: {name}", 4000)
            self.reply(i, "working", "PC에서 파일을 보내는 중…")
            blob = "f" + os.urandom(8).hex()

            def sent(parts, err):                   # (통신 스레드에서 불림)
                if err:
                    return self.reply(i, "error", f"파일을 보내지 못했어요 ({err})")
                self.reply(i, "done", "", {"blob": blob, "parts": parts, "name": name, "size": size})
            app.cloud.cmd.put(("upload", path, blob, sent))
            return
        if typ == "putfile":                         # 폰에서 고친 파일 받아 저장 (+ 인쇄)
            up_name = str(d.get("name") or "")
            ext = os.path.splitext(up_name)[1].lower()
            if ext not in EXT_TYPES:
                return self.reply(i, "error", f"이 종류의 파일({ext or '확장자 없음'})은 받을 수 없어요.")
            try:
                parts = int(d.get("parts") or 0)
                copies = max(1, min(20, int(d.get("copies") or 1)))
            except (TypeError, ValueError):
                parts, copies = 0, 1
            blob, printer, want_print = str(d.get("blob") or ""), str(d.get("printer") or ""), bool(d.get("print"))
            if not blob or not 1 <= parts <= 25:
                return self.reply(i, "error", "파일이 잘못 왔어요. 다시 보내 주세요.")
            new_path = archive_path(re.sub(r"_폰수정_\d{6}_\d{6}$", "", os.path.splitext(name)[0]) + ext, ext)
            new_name = os.path.basename(new_path)
            self.log(who, "폰에서 고친 파일 받음" + (f" + 인쇄 {copies}부" if want_print else ""), new_path)
            app.toast(f"📱 {who} 님이 고친 파일을 보냈어요: {new_name}", 4000)
            self.reply(i, "working", "PC가 파일을 받는 중…")
            sent = []

            def fin(ok, msg):
                if not sent:
                    sent.append(1)
                    self.reply(i, "done" if ok else "error", msg)

            def got(data, err):                     # (통신 스레드에서 불림)
                if err:
                    return fin(False, f"파일을 받지 못했어요 ({err})")
                try:
                    raw = base64.b64decode(data)
                    with open(new_path, "wb") as f:
                        f.write(raw)
                except Exception as e:
                    return fin(False, f"PC에 저장하지 못했어요 ({type(e).__name__}: {e})")
                saved = f"💾 PC 보관함에 저장했어요 ({ARCHIVE_DAYS}일 뒤 자동 삭제): {new_name}"
                if not want_print:
                    return fin(True, saved)

                def job():
                    try:
                        print_file(new_path, printer, copies, lambda ok, m: fin(ok, saved + "\n" + m))
                    except Exception as e:
                        log_error(traceback.format_exc())
                        fin(False, saved + f"\n인쇄 중 오류 ({type(e).__name__}: {e})")
                    fin(False, saved + "\n인쇄 결과를 알 수 없어요")
                threading.Thread(target=job, daemon=True).start()
            app.cloud.cmd.put(("fetch", blob, parts, got))
            return
        if typ == "open":
            self.log(who, "열기", path)
            try:
                os.startfile(path) if IS_WIN else None
            except OSError as e:
                return self.reply(i, "error", f"열지 못했어요 ({e})")
            app.toast(f"📱 {who} 님이 폰에서 열었어요: {name}", 4000)
            return self.reply(i, "done", "🖥 PC 화면에 열었어요")
        if typ == "print":
            try:
                copies = max(1, min(20, int(d.get("copies") or 1)))
            except (TypeError, ValueError):
                copies = 1
            printer = str(d.get("printer") or "")
            pages, segs = parse_pages(d.get("pages"))
            ext = os.path.splitext(path)[1].lower()
            if d.get("pages") and not pages:
                return self.reply(i, "error", "페이지를 5-10 이나 1,3,5-7 처럼 써 주세요.")
            if pages and ext not in DOC_EXT and ext not in XL_FMT:
                return self.reply(i, "error", "페이지 지정 인쇄는 워드·엑셀·한글 파일만 돼요.")
            self.log(who, f"인쇄 {copies}부 {printer or '(기본 프린터)'}" + (f" {pages}쪽" if pages else ""), path)
            app.toast(f"📱 {who} 님이 폰에서 인쇄: {name} ({copies}부" + (f", {pages}쪽" if pages else "") + ")", 4000)
            self.reply(i, "working", "PC에서 인쇄 준비 중…" + (" (쪽 지정은 20초쯤 걸려요)" if pages else ""))
            sent = []

            def done(ok, msg):
                if not sent:
                    sent.append(1)
                    self.reply(i, "done" if ok else "error", msg)

            def ranged_print():              # 쪽 지정: 원래 프로그램으로 열어서 그 쪽만 인쇄 (저장 안 함)
                names, default = list_printers()
                target = printer or default
                swap = bool(printer and printer != default and printer in names)
                with PRINT_LOCK:
                    if swap and not set_default_printer(printer):
                        return done(False, f"'{printer}' 프린터로 바꾸지 못했어요")
                    try:
                        with one_sided(target):
                            if ext in XL_FMT:
                                ok, err = xl_job({"src": path, "dst": "", "fmt": XL_FMT[ext], "edits": [], "print": True,
                                                  "copies": copies, "scope": "all", "sheet": "", "segs": segs})
                            else:
                                ok, err = doc_apply(path, None, [], True, copies, pages)
                    finally:
                        if swap:
                            set_default_printer(default)
                done(ok, f"🖨 인쇄 보냈어요 · {target or '기본 프린터'} · {copies}부 · 단면 · {pages}쪽" if ok
                     else f"인쇄하지 못했어요.\n({err})")

            def job():
                try:
                    if pages:
                        return ranged_print()
                    print_file(path, printer, copies, done)
                except Exception as e:
                    log_error(traceback.format_exc())
                    done(False, f"인쇄 중 오류 ({type(e).__name__}: {e})")
                done(False, "인쇄 결과를 알 수 없어요")
            threading.Thread(target=job, daemon=True).start()
            return
        if typ == "printhtml":
            try:
                copies = max(1, min(20, int(d.get("copies") or 1)))
                parts = int(d.get("parts") or 0)
            except (TypeError, ValueError):
                copies, parts = 1, 0
            blob, printer = str(d.get("blob") or ""), str(d.get("printer") or "")
            title = str(d.get("title") or "양중 작업계획서")
            if not blob or not 1 <= parts <= 10:
                return self.reply(i, "error", "계획서 내용이 잘못 왔어요. 다시 보내 주세요.")
            self.log(who, f"계획서 인쇄 {copies}부 {printer or '(기본 프린터)'}", title)
            app.toast(f"📱 {who} 님이 계획서 인쇄: {title} ({copies}부)", 4000)
            self.reply(i, "working", "사무실 PC에서 인쇄 준비 중…")
            sent = []

            def fin(ok, msg):
                if not sent:
                    sent.append(1)
                    self.reply(i, "done" if ok else "error", msg)

            def got(html, err):                     # (통신 스레드에서 불림)
                if err:
                    return fin(False, f"계획서를 받지 못했어요 ({err})")

                def job():
                    try:
                        print_html(html, printer, copies, fin)
                    except Exception as e:
                        log_error(traceback.format_exc())
                        fin(False, f"인쇄 중 오류 ({type(e).__name__}: {e})")
                    fin(False, "인쇄 결과를 알 수 없어요")
                threading.Thread(target=job, daemon=True).start()
            app.cloud.cmd.put(("fetch", blob, parts, got))
            return
        self.reply(i, "error", "이 PC 프로그램이 모르는 요청이에요. PC 프로그램을 업데이트해 주세요.")


# ================================================================ 작업표시줄 오른쪽(트레이) 아이콘
SHOW_REQUEST = os.path.join(REC_DIR, ".show_request")   # 두 번째로 실행하면 이 표시로 기존 창을 띄움


class Tray:
    """알약·카카오톡처럼 시계 옆 아이콘. 누르는 동작은 큐로 넘겨 화면 쪽에서 처리"""

    def __init__(self):
        self.icon = None
        self.q = queue.Queue()
        self.ok = False

    def start(self):
        try:
            import pystray
            from PIL import Image, ImageDraw
            try:
                img = Image.open(resource("checklist.ico")).convert("RGBA")
            except Exception:
                img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
                d = ImageDraw.Draw(img)
                d.rounded_rectangle((4, 4, 60, 60), 8, fill=(255, 213, 79, 255), outline=(150, 120, 20, 255), width=3)
                for y in (22, 34, 46):
                    d.line((16, y, 48, y), fill=(90, 70, 10, 255), width=4)
            put = lambda what: (lambda icon=None, item=None: self.q.put(what))
            menu = pystray.Menu(pystray.MenuItem("열기", put("show"), default=True),
                                pystray.MenuItem("종료", put("quit")))
            self.icon = pystray.Icon("DocChecklist", img, "문서 체크리스트", menu)
            self.icon.run_detached()
            self.ok = True
        except Exception:
            log_error(traceback.format_exc())
            self.ok = False
        return self.ok

    def notify(self, text):
        try:
            if self.icon is not None:
                self.icon.notify(text, "문서 체크리스트")
        except Exception:
            pass

    def stop(self):
        try:
            if self.icon is not None:
                self.icon.stop()
        except Exception:
            pass
        self.icon = None


# ================================================================ 엑셀: 폰 자체 뷰어용 읽기 · 엑셀 프로그램으로 고치고 인쇄
XL_MAX_ROWS, XL_MAX_COLS = 400, 40
XL_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
XL_RNS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
XL_DATE_IDS = set(range(14, 23)) | set(range(45, 48)) | {27, 30, 36, 50, 57}


def col_name(n):
    """1 → A, 27 → AA"""
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def split_ref(ref):
    """'B12' → (12, 2)"""
    i = 0
    while i < len(ref) and ref[i].isalpha():
        i += 1
    col = 0
    for ch in ref[:i].upper():
        col = col * 26 + ord(ch) - 64
    return int(ref[i:]), col


def _xl_num_text(v, fmt_code, is_date):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return str(v)
    if is_date:
        try:
            import datetime
            d = datetime.datetime(1899, 12, 30) + datetime.timedelta(days=x)
            return d.strftime("%Y-%m-%d %H:%M") if x % 1 else d.strftime("%Y-%m-%d")
        except (OverflowError, ValueError):
            return str(v)
    code = (fmt_code or "").lower()
    if "%" in code:
        dec = len(code.split(".")[1].split("%")[0]) if "." in code else 0
        return f"{x * 100:.{dec}f}%"
    if "#,##0" in code:
        dec = len(code.split(".")[1].split(";")[0].strip("_)\\\" ")) if "." in code.split(";")[0] else 0
        return f"{x:,.{min(dec, 6)}f}"
    if "0." in code and "#" not in code:
        dec = len(code.split(".")[1].split(";")[0])
        return f"{x:.{min(dec, 6)}f}"
    if x == int(x) and abs(x) < 1e15:
        return str(int(x))
    return f"{x:.10g}"


XL_REF_RE = None


def xl_shift_formula(fx, dr, dc):
    """공유 수식: 기준 칸의 수식을 dr행 dc열만큼 옮긴 칸의 수식으로 ($ 붙은 건 그대로)"""
    import re
    global XL_REF_RE
    if XL_REF_RE is None:
        XL_REF_RE = re.compile(r"(?<![A-Za-z_\d.$])(\$?)([A-Z]{1,3})(\$?)(\d+)(?![\d(A-Za-z_])")

    def one(m):
        c_abs, col, r_abs, row = m.groups()
        r, c = int(row), 0
        for ch in col:
            c = c * 26 + ord(ch) - 64
        if not r_abs:
            r += dr
        if not c_abs:
            c += dc
        if r < 1 or c < 1:
            return "#REF!"
        return f"{c_abs}{col_name(c)}{r_abs}{r}"
    parts = fx.split('"')                     # 따옴표 안 글자는 건드리지 않음
    for k in range(0, len(parts), 2):
        parts[k] = XL_REF_RE.sub(one, parts[k])
    return '"'.join(parts)


XL_INDEXED = [  # 엑셀 기본 색 번호표 (indexed)
    "000000", "FFFFFF", "FF0000", "00FF00", "0000FF", "FFFF00", "FF00FF", "00FFFF",
    "000000", "FFFFFF", "FF0000", "00FF00", "0000FF", "FFFF00", "FF00FF", "00FFFF",
    "800000", "008000", "000080", "808000", "800080", "008080", "C0C0C0", "808080",
    "9999FF", "993366", "FFFFCC", "CCFFFF", "660066", "FF8080", "0066CC", "CCCCFF",
    "000080", "FF00FF", "FFFF00", "00FFFF", "800080", "800000", "008080", "0000FF",
    "00CCFF", "CCFFFF", "CCFFCC", "FFFF99", "99CCFF", "FF99CC", "CC99FF", "FFCC99",
    "3366FF", "33CCCC", "99CC00", "FFCC00", "FF9900", "FF6600", "666699", "969696",
    "003366", "339966", "003300", "333300", "993300", "993366", "333399", "333333"]
XL_BORDER = {"thin": "1px solid", "hair": "1px dotted", "dotted": "1px dotted", "dashed": "1px dashed",
             "dashDot": "1px dashed", "dashDotDot": "1px dashed", "medium": "2px solid",
             "mediumDashed": "2px dashed", "mediumDashDot": "2px dashed", "mediumDashDotDot": "2px dashed",
             "slantDashDot": "2px dashed", "thick": "3px solid", "double": "3px double"}


def _xl_theme_colors(root):
    """theme1.xml → 엑셀 테마 색 번호 순서(밝은1, 어두운1, 밝은2, 어두운2, 강조1~6, 링크 2개)"""
    out = []
    if root is None:
        return out
    a = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    cs = root.find(f".//{a}clrScheme")
    if cs is None:
        return out
    names = ["dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6",
             "hlink", "folHlink"]
    vals = {}
    for n in names:
        e = cs.find(a + n)
        if e is None or not len(e):
            continue
        c = e[0]
        vals[n] = (c.get("lastClr") if c.tag.endswith("sysClr") else c.get("val")) or "000000"
    order = ["lt1", "dk1", "lt2", "dk2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6",
             "hlink", "folHlink"]
    return [vals.get(n, "000000") for n in order]


def _rgb_hls(r, g, b):
    mx, mn = max(r, g, b), min(r, g, b)
    l = (mx + mn) / 2
    if mx == mn:
        return 0.0, l, 0.0
    d = mx - mn
    s_ = d / (mx + mn) if l <= 0.5 else d / (2 - mx - mn)
    h = ((g - b) / d) % 6 if mx == r else (b - r) / d + 2 if mx == g else (r - g) / d + 4
    return h / 6, l, s_


def _hls_rgb(h, l, s_):
    if s_ == 0:
        return l, l, l
    m2 = l * (1 + s_) if l <= 0.5 else l + s_ - l * s_
    m1 = 2 * l - m2

    def v(hue):
        hue %= 1
        if hue < 1 / 6:
            return m1 + (m2 - m1) * hue * 6
        if hue < 0.5:
            return m2
        if hue < 2 / 3:
            return m1 + (m2 - m1) * (2 / 3 - hue) * 6
        return m1
    return v(h + 1 / 3), v(h), v(h - 1 / 3)


def _xl_color(el, theme):
    """<color rgb|theme|indexed tint> → '#rrggbb' (모르면 None)"""
    if el is None:
        return None
    rgb = None
    if el.get("rgb"):
        rgb = el.get("rgb")[-6:]
    elif el.get("theme") is not None:
        try:
            rgb = theme[int(el.get("theme"))]
        except (ValueError, IndexError):
            return None
    elif el.get("indexed") is not None:
        try:
            k = int(el.get("indexed"))
        except ValueError:
            return None
        if k == 64:
            return None                       # 자동(글자=검정, 배경=없음)
        rgb = XL_INDEXED[k] if 0 <= k < len(XL_INDEXED) else None
    if not rgb or len(rgb) != 6:
        return None
    try:
        r, g, b = (int(rgb[k:k + 2], 16) for k in (0, 2, 4))
    except ValueError:
        return None
    try:
        tint = float(el.get("tint") or 0)
    except ValueError:
        tint = 0
    if tint:
        h, l, s_ = _rgb_hls(r / 255, g / 255, b / 255)
        l = l * (1 + tint) if tint < 0 else l * (1 - tint) + tint
        r, g, b = (round(x * 255) for x in _hls_rgb(h, min(1, max(0, l)), s_))
    return "#%02x%02x%02x" % (r, g, b)


def _xl_styles(st, theme):
    """styles.xml → 칸 서식 번호별 보기용 서식 [{b,i,u,fs,fc,bg,ha,va,w,bl,br,bt,bb} 또는 None] · 기본 글자 크기"""
    if st is None:
        return [], 11.0

    def kids(tag):
        e = st.find(XL_NS + tag)
        return list(e) if e is not None else []
    fonts = []
    for f in kids("fonts"):
        d = {}
        if f.find(XL_NS + "b") is not None and f.find(XL_NS + "b").get("val") not in ("0", "false"):
            d["b"] = 1
        if f.find(XL_NS + "i") is not None and f.find(XL_NS + "i").get("val") not in ("0", "false"):
            d["i"] = 1
        if f.find(XL_NS + "u") is not None and f.find(XL_NS + "u").get("val") != "none":
            d["u"] = 1
        if f.find(XL_NS + "strike") is not None and f.find(XL_NS + "strike").get("val") not in ("0", "false"):
            d["s"] = 1
        try:
            d["fs"] = float(f.find(XL_NS + "sz").get("val"))
        except (AttributeError, TypeError, ValueError):
            pass
        c = _xl_color(f.find(XL_NS + "color"), theme)
        if c and c != "#000000":
            d["fc"] = c
        fonts.append(d)
    base_fs = (fonts[0].get("fs") if fonts else None) or 11.0
    fills = []
    for f in kids("fills"):
        pf = f.find(XL_NS + "patternFill")
        bg = None
        if pf is not None and pf.get("patternType") not in (None, "none"):
            if pf.get("patternType") == "solid":
                bg = _xl_color(pf.find(XL_NS + "fgColor"), theme) or _xl_color(pf.find(XL_NS + "bgColor"), theme)
            else:
                bg = _xl_color(pf.find(XL_NS + "fgColor"), theme)
        elif f.find(XL_NS + "gradientFill") is not None:
            stop = f.find(f"{XL_NS}gradientFill/{XL_NS}stop")
            bg = _xl_color(stop.find(XL_NS + "color"), theme) if stop is not None else None
        fills.append(bg)
    borders = []
    for b in kids("borders"):
        d = {}
        for side, key in (("left", "bl"), ("right", "br"), ("top", "bt"), ("bottom", "bb")):
            e = b.find(XL_NS + side)
            if e is not None and e.get("style") in XL_BORDER:
                d[key] = XL_BORDER[e.get("style")] + " " + (_xl_color(e.find(XL_NS + "color"), theme) or "#000000")
        borders.append(d)
    out = []
    for x in kids("cellXfs"):
        d = {}
        try:
            fo = fonts[int(x.get("fontId") or 0)]
            d.update({k: v for k, v in fo.items() if not (k == "fs" and v == base_fs)})
        except (IndexError, ValueError):
            pass
        try:
            bg = fills[int(x.get("fillId") or 0)]
            if bg and bg != "#ffffff":
                d["bg"] = bg
        except (IndexError, ValueError):
            pass
        try:
            d.update(borders[int(x.get("borderId") or 0)])
        except (IndexError, ValueError):
            pass
        al = x.find(XL_NS + "alignment")
        if al is not None:
            ha = {"center": "c", "centerContinuous": "c", "right": "r", "left": "l", "justify": "l",
                  "distributed": "c", "fill": "l"}.get(al.get("horizontal") or "")
            if ha:
                d["ha"] = ha
            va = {"top": "t", "center": "m", "justify": "m", "distributed": "m"}.get(al.get("vertical") or "")
            if va:
                d["va"] = va
            if al.get("wrapText") in ("1", "true"):
                d["w"] = 1
            if al.get("shrinkToFit") in ("1", "true"):
                d["sh"] = 1
        out.append(d or None)
    return out, base_fs


XL_SCHEME = {"lt1": 0, "bg1": 0, "dk1": 1, "tx1": 1, "lt2": 2, "bg2": 2, "dk2": 3, "tx2": 3,
             "accent1": 4, "accent2": 5, "accent3": 6, "accent4": 7, "accent5": 8, "accent6": 9,
             "hlink": 10, "folHlink": 11}


def _dml_color(el, theme):
    """도형 색 (<a:solidFill> 안쪽) → '#rrggbb'"""
    if el is None:
        return None
    c = next(iter(el), None)
    if c is None:
        return None
    n, rgb = _lname(c.tag), None
    if n == "srgbClr":
        rgb = c.get("val")
    elif n == "schemeClr":
        k = XL_SCHEME.get(c.get("val"))
        rgb = theme[k] if k is not None and k < len(theme) else None
    elif n == "sysClr":
        rgb = c.get("lastClr")
    elif n == "prstClr":
        rgb = {"black": "000000", "white": "FFFFFF", "red": "FF0000", "blue": "0000FF", "yellow": "FFFF00"}.get(c.get("val"))
    if not rgb or len(rgb) != 6:
        return None
    try:
        r, g, b = (int(rgb[k:k + 2], 16) / 255 for k in (0, 2, 4))
    except ValueError:
        return None
    mod = {_lname(m.tag): int(m.get("val") or 0) / 100000 for m in c}
    if "lumMod" in mod or "lumOff" in mod:
        h, l, s_ = _rgb_hls(r, g, b)
        l = min(1, max(0, l * mod.get("lumMod", 1) + mod.get("lumOff", 0)))
        r, g, b = _hls_rgb(h, l, s_)
    if "shade" in mod:
        r, g, b = (x * mod["shade"] for x in (r, g, b))
    if "tint" in mod:
        r, g, b = (x * mod["tint"] + (1 - mod["tint"]) for x in (r, g, b))
    return "#%02x%02x%02x" % tuple(round(min(1, max(0, x)) * 255) for x in (r, g, b))


def xl_drawings(files, theme, media):
    """시트마다 그림·글상자 위치 {시트이름: [{k:"img"|"sp", a:[c1,co1,r1,ro1,c2,co2,r2,ro2] (0부터·px), f:[x,y,w,h] 비율, ...}]}
    media: {그림 파일: 작은 사진} — 같은 그림은 한 번만 보냄"""
    import xml.etree.ElementTree as ET
    out, n_img = {}, 0
    for part, info in _img_parts(files, ".xlsx"):
        root = ET.fromstring(files[part])
        rels = _rels(files, part)
        blip_k, k = {}, -1
        for el in root.iter():
            if _lname(el.tag) == "blip" and any(a.endswith("}embed") for a in el.attrib):
                k += 1
                blip_k[el] = k
        items = out.setdefault(info["sheet"], [])
        emu = lambda v: round(int(v or 0) / 9525)

        def cell_pt(e):
            d = {_lname(c.tag): c.text for c in e}
            return int(d.get("col") or 0), emu(d.get("colOff")), int(d.get("row") or 0), emu(d.get("rowOff"))

        def xfrm(el):
            for c in el:
                if _lname(c.tag) in ("spPr", "grpSpPr"):
                    x = next((y for y in c if _lname(y.tag) == "xfrm"), None)
                    if x is not None:
                        return x
            return None

        def box(x):
            if x is None:
                return None
            d = {_lname(c.tag): c for c in x}
            if "off" not in d or "ext" not in d:
                return None
            o, e = d["off"], d["ext"]
            r = [int(o.get("x") or 0), int(o.get("y") or 0), int(e.get("cx") or 0), int(e.get("cy") or 0)]
            if "chOff" in d and "chExt" in d:
                r += [int(d["chOff"].get("x") or 0), int(d["chOff"].get("y") or 0),
                      int(d["chExt"].get("cx") or 0), int(d["chExt"].get("cy") or 0)]
            return r

        def walk(node, anc, frac, space):
            """space: 그룹 안쪽 좌표계 [x, y, cx, cy] — 그 안 도형 위치를 비율로 바꿔 frac에 맞춤"""
            for el in node:
                n = _lname(el.tag)
                if n not in ("pic", "sp", "grpSp", "graphicFrame", "cxnSp"):
                    continue
                f = frac
                b = box(xfrm(el)) if space else None
                if space and b and space[2] and space[3]:
                    f = [frac[0] + (b[0] - space[0]) / space[2] * frac[2], frac[1] + (b[1] - space[1]) / space[3] * frac[3],
                         b[2] / space[2] * frac[2], b[3] / space[3] * frac[3]]
                f = [round(x, 4) for x in f]
                if n == "grpSp":
                    gb = box(xfrm(el))
                    inner = gb[4:8] if gb and len(gb) == 8 else (gb[:4] if gb else None)
                    walk(el, anc, f, inner)
                    continue
                if len(items) >= 300:
                    return
                if n == "pic" or (n == "sp" and any(b_ in blip_k for b_ in el.iter())):
                    bl = next((b_ for b_ in el.iter() if b_ in blip_k), None)
                    if bl is not None:
                        rid = next((v for a, v in bl.attrib.items() if a.endswith("}embed")), None)
                        t = rels.get(rid)
                        mk = t[0] if t else ""
                        if mk and mk not in media and len(media) < 200 and mk in files:
                            media[mk] = _thumb(files[mk])[0]
                        items.append({"k": "img", "id": f"{part}#{blip_k[bl]}", "a": anc, "f": f, "m": mk})
                        continue
                if n == "graphicFrame":
                    items.append({"k": "sp", "a": anc, "f": f, "t": "📊 차트", "ln": "#9aa4b2", "al": "c", "va": "m"})
                    continue
                if n == "cxnSp":
                    ln = None
                    sp = next((c for c in el if _lname(c.tag) == "spPr"), None)
                    lne = next((c for c in sp if _lname(c.tag) == "ln"), None) if sp is not None else None
                    if lne is not None:
                        ln = _dml_color(next((c for c in lne if _lname(c.tag) == "solidFill"), None), theme)
                    items.append({"k": "ln", "a": anc, "f": f, "ln": ln or "#333333"})
                    continue
                d = {"k": "sp", "a": anc, "f": f}
                sp = next((c for c in el if _lname(c.tag) == "spPr"), None)
                if sp is not None:
                    for c in sp:
                        cn = _lname(c.tag)
                        if cn == "solidFill":
                            d["bg"] = _dml_color(c, theme)
                        elif cn == "ln":
                            if any(_lname(x.tag) == "noFill" for x in c):
                                d["ln"] = ""
                            else:
                                d["ln"] = _dml_color(next((x for x in c if _lname(x.tag) == "solidFill"), None), theme) or "#333333"
                                try:
                                    d["lw"] = max(1, round(int(c.get("w") or 9525) / 9525))
                                except ValueError:
                                    pass
                        elif cn == "prstGeom" and c.get("prst") in ("ellipse",):
                            d["ov"] = 1
                        elif cn == "prstGeom" and c.get("prst") in ("roundRect",):
                            d["rr"] = 1
                st = next((c for c in el if _lname(c.tag) == "style"), None)
                if st is not None:
                    for c in st:
                        if _lname(c.tag) == "lnRef" and "ln" not in d and c.get("idx") not in ("0", None):
                            d["ln"] = _dml_color(c, theme) or "#333333"
                        if _lname(c.tag) == "fillRef" and "bg" not in d and c.get("idx") not in ("0", None):
                            d["bg"] = _dml_color(c, theme)
                if d.get("ln") == "":
                    d.pop("ln")
                tx = next((c for c in el if _lname(c.tag) == "txBody"), None)
                if tx is not None:
                    lines, first = [], None
                    for ap in tx:
                        if _lname(ap.tag) != "p":
                            continue
                        ppr = next((c for c in ap if _lname(c.tag) == "pPr"), None)
                        if ppr is not None and "al" not in d and ppr.get("algn"):
                            d["al"] = {"ctr": "c", "r": "r", "just": "l", "dist": "c"}.get(ppr.get("algn"), "l")
                        buf = []
                        for c in ap:
                            cn = _lname(c.tag)
                            if cn in ("r", "fld"):
                                rpr = next((x for x in c if _lname(x.tag) == "rPr"), None)
                                if first is None and rpr is not None:
                                    first = rpr
                                t = next((x for x in c if _lname(x.tag) == "t"), None)
                                buf.append(t.text or "" if t is not None else "")
                            elif cn == "br":
                                buf.append("\n")
                        lines.append("".join(buf))
                    txt = "\n".join(lines).strip("\n")
                    if txt:
                        d["t"] = txt
                    if first is not None:
                        if first.get("sz"):
                            d["fs"] = int(first.get("sz")) / 100
                        if first.get("b") == "1":
                            d["b"] = 1
                        fc = _dml_color(next((x for x in first if _lname(x.tag) == "solidFill"), None), theme)
                        if fc:
                            d["fc"] = fc
                    bp = next((c for c in tx if _lname(c.tag) == "bodyPr"), None)
                    if bp is not None:
                        d["va"] = {"ctr": "m", "b": "b"}.get(bp.get("anchor") or "", "t")
                        if bp.get("vert") in ("vert", "eaVert", "wordArtVert"):
                            d["vt"] = 1
                if d.get("t") or d.get("bg") or d.get("ln"):
                    items.append(d)

        for anc_el in root:
            an = _lname(anc_el.tag)
            fr = next((c for c in anc_el if _lname(c.tag) == "from"), None)
            to = next((c for c in anc_el if _lname(c.tag) == "to"), None)
            ext = next((c for c in anc_el if _lname(c.tag) == "ext"), None)
            if an == "twoCellAnchor" and fr is not None and to is not None:
                anc = [*cell_pt(fr), *cell_pt(to)]
            elif an == "oneCellAnchor" and fr is not None and ext is not None:
                c1, co1, r1, ro1 = cell_pt(fr)
                anc = [c1, co1, r1, ro1, -1, emu(ext.get("cx")), -1, emu(ext.get("cy"))]   # -1: 크기로 지정
            else:
                continue
            walk(anc_el, anc, [0, 0, 1, 1], None)
    return {k: v for k, v in out.items() if v}


def xl_img_src(path, imgs):
    """엑셀 그림 바꾸기: 그림을 바꾼 사본 경로와 지울 임시 파일 (그림 없으면 원본 그대로)"""
    ext = os.path.splitext(path)[1].lower()
    if not imgs or ext not in IMG_EXT:
        return path, None
    tmp = os.path.join(work_dir(), f"img_{int(time.time() * 1000)}{ext}")
    img_apply(path, imgs, tmp)
    return tmp, tmp


def xlsx_read(path, with_imgs=False):
    """xlsx 파일 → 폰 뷰어에 보낼 내용 {sheets: [{name, rows, merges, colw, more}]}"""
    import zipfile
    import xml.etree.ElementTree as ET
    z = zipfile.ZipFile(path)
    names = set(z.namelist())

    def xml(n):
        return ET.fromstring(z.read(n)) if n in names else None
    shared = []
    sst = xml("xl/sharedStrings.xml")
    if sst is not None:
        for si in sst.findall(XL_NS + "si"):
            parts = [si.find(XL_NS + "t")] + [r.find(XL_NS + "t") for r in si.findall(XL_NS + "r")]
            shared.append("".join(t.text or "" for t in parts if t is not None))   # 읽는 법(rPh)은 빼고
    fmts, xfs = {}, []
    st = xml("xl/styles.xml")
    if st is not None:
        nf = st.find(XL_NS + "numFmts")
        for f in (nf if nf is not None else []):
            fmts[int(f.get("numFmtId"))] = f.get("formatCode") or ""
        cx = st.find(XL_NS + "cellXfs")
        for x in (cx if cx is not None else []):
            xfs.append(int(x.get("numFmtId") or 0))
    theme_file = next((n for n in sorted(names) if n.startswith("xl/theme/theme") and n.endswith(".xml")), None)
    try:
        theme = _xl_theme_colors(xml(theme_file) if theme_file else None)
    except Exception:
        theme = []
    try:
        xstyles, base_fs = _xl_styles(st, theme)
    except Exception:
        log_error(traceback.format_exc())
        xstyles, base_fs = [], 11.0
    used = {}                                  # 이 파일에서 실제 쓰인 서식만 보내기 {서식번호: 보낼 번호}
    style_list = []

    def style_of(sidx):
        d = xstyles[sidx] if 0 <= sidx < len(xstyles) else None
        if not d:
            return None
        if sidx not in used:
            used[sidx] = len(style_list)
            style_list.append(d)
        return used[sidx]

    def fmt_of(sidx):
        fid = xfs[sidx] if 0 <= sidx < len(xfs) else 0
        code = fmts.get(fid, {9: "0%", 10: "0.00%", 3: "#,##0", 4: "#,##0.00", 2: "0.00"}.get(fid, ""))
        low = code.lower().replace("[red]", "")
        is_date = fid in XL_DATE_IDS or (fid in fmts and any(k in low for k in ("yy", "mm-", "dd", "m/d", "d/m"))
                                         and "0.0" not in low)
        return code, is_date
    wb = xml("xl/workbook.xml")
    rels = xml("xl/_rels/workbook.xml.rels")
    rmap = {r.get("Id"): r.get("Target") for r in (rels if rels is not None else [])}
    sheets = []
    for sh in wb.find(XL_NS + "sheets"):
        if sh.get("state") in ("hidden", "veryHidden"):
            continue
        tgt = rmap.get(sh.get(XL_RNS + "id"), "")
        tgt = tgt.lstrip("/") if tgt.startswith("/") else "xl/" + tgt
        root = xml(tgt)
        if root is None:
            continue
        cells, max_r, max_c = {}, 0, 0
        shared_f = {}                          # 공유 수식 기준 {si: (수식, 행, 열)}
        sd = root.find(XL_NS + "sheetData")
        rowh = {}
        fp = root.find(XL_NS + "sheetFormatPr")
        try:
            def_h = float(fp.get("defaultRowHeight")) if fp is not None and fp.get("defaultRowHeight") else 15.0
        except ValueError:
            def_h = 15.0
        for row in (sd if sd is not None else []):
            try:
                rn = int(row.get("r") or 0)
                if rn and row.get("hidden") in ("1", "true"):
                    rowh[rn] = 0
                elif rn and row.get("ht"):
                    rowh[rn] = float(row.get("ht"))
            except ValueError:
                pass
            for c in row.findall(XL_NS + "c"):
                ref = c.get("r")
                if not ref:
                    continue
                r, col = split_ref(ref)
                t = c.get("t")
                v = c.find(XL_NS + "v")
                f = c.find(XL_NS + "f")
                text, kind = "", "s"
                if t == "s" and v is not None:
                    try:
                        text = shared[int(v.text)]
                    except (ValueError, IndexError, TypeError):
                        text = ""
                elif t == "inlineStr":
                    text = "".join(x.text or "" for x in c.iter(XL_NS + "t"))
                elif t in ("str", "e") and v is not None:
                    text = v.text or ""
                elif t == "b" and v is not None:
                    text = "TRUE" if v.text == "1" else "FALSE"
                raw, code, is_date = None, "", False
                if t in (None, "n", "d") and v is not None and v.text is not None:
                    code, is_date = fmt_of(int(c.get("s") or 0))
                    text, kind = _xl_num_text(v.text, code, is_date), ("d" if is_date else "n")
                    try:
                        raw = float(v.text)
                    except ValueError:
                        raw = None
                elif t is None and v is None and f is not None:
                    code, is_date = fmt_of(int(c.get("s") or 0))
                fx = None
                if f is not None:
                    if f.get("t") == "shared" and f.get("si") is not None:
                        si = f.get("si")
                        if f.text:
                            shared_f[si] = (f.text, r, col)
                            fx = f.text
                        elif si in shared_f:
                            base, br, bc = shared_f[si]
                            fx = xl_shift_formula(base, r - br, col - bc)
                    else:
                        fx = f.text
                if r > XL_MAX_ROWS or col > XL_MAX_COLS:
                    continue
                try:
                    sty = style_of(int(c.get("s") or 0))
                except ValueError:
                    sty = None
                if not text and f is None:
                    if sty is None:
                        continue
                    cells[(r, col)] = {"v": "", "k": "s", "e": 1, "st": sty}   # 빈칸이지만 테두리·색이 있음
                    max_r, max_c = max(max_r, r), max(max_c, col)
                    continue
                cell = {"v": text, "k": kind}
                if sty is not None:
                    cell["st"] = sty
                if raw is not None:
                    cell["x"] = raw
                if code and code.lower() != "general":
                    cell["nf"] = code
                if is_date:
                    cell["dt"] = 1
                if t == "b" and v is not None:
                    cell["b"] = 1
                if f is not None:
                    cell["f"] = 1
                    if fx:
                        cell["fx"] = fx
                cells[(r, col)] = cell
                max_r, max_c = max(max_r, r), max(max_c, col)
        merges = []
        mc = root.find(XL_NS + "mergeCells")
        for m in (mc if mc is not None else []):
            a, _, b = (m.get("ref") or "").partition(":")
            if not b:
                continue
            (r1, c1), (r2, c2) = split_ref(a), split_ref(b)
            if r1 > XL_MAX_ROWS or c1 > XL_MAX_COLS:
                continue
            r2, c2 = min(r2, XL_MAX_ROWS), min(c2, XL_MAX_COLS)
            merges.append([r1, c1, r2, c2])
            max_r, max_c = max(max_r, r2), max(max_c, c2)
        colw = {}
        cols = root.find(XL_NS + "cols")
        for cdef in (cols if cols is not None else []):
            try:
                w = float(cdef.get("width") or 0)
                hid = cdef.get("hidden") == "1"
                for k in range(int(cdef.get("min")), min(int(cdef.get("max")), XL_MAX_COLS) + 1):
                    colw[k] = 0 if hid else round(w * 7 + 5)
            except (TypeError, ValueError):
                pass
        rows = [[cells.get((r, c)) for c in range(1, max_c + 1)] for r in range(1, max_r + 1)]
        sheets.append({"name": sh.get("name"), "rows": rows, "merges": merges,
                       "colw": [colw.get(c, 64) for c in range(1, max_c + 1)],
                       "rowh": [round(rowh.get(r, def_h), 1) for r in range(1, max_r + 1)],
                       "grid": not any(sv.get("showGridLines") in ("0", "false")
                                       for sv in root.iter(XL_NS + "sheetView")),
                       "more": len(sd) > XL_MAX_ROWS if sd is not None else False})
    media = {}
    if with_imgs:                              # 그림·글상자: 엑셀처럼 그 자리에 겹쳐 보여 주기
        try:
            with zipfile.ZipFile(path) as zz:
                files = {n: zz.read(n) for n in zz.namelist()}
            draws = xl_drawings(files, theme, media)
            for sd_ in sheets:
                lst = draws.get(sd_["name"])
                if not lst:
                    continue
                sd_["draw"] = lst
                need_r = min(XL_MAX_ROWS, max([len(sd_["rows"])] + [max(d_["a"][2], d_["a"][6]) + 1 for d_ in lst]))
                need_c = min(XL_MAX_COLS, max([len(sd_["colw"])] + [max(d_["a"][0], d_["a"][4]) + 1 for d_ in lst]))
                for row in sd_["rows"]:                 # 그림이 표 밖까지 있으면 그 칸까지 넓히기
                    row.extend([None] * (need_c - len(row)))
                while len(sd_["rows"]) < need_r:
                    sd_["rows"].append([None] * need_c)
                sd_["colw"].extend([64] * (need_c - len(sd_["colw"])))
                sd_["rowh"].extend([15.0] * (need_r - len(sd_["rowh"])))
        except Exception:
            log_error(traceback.format_exc())
    return {"sheets": sheets, "styles": style_list, "fs": base_fs, "media": media}


def run_ps_encoded(script, timeout=180):
    """파워셸 스크립트 실행 (실행 정책에 막히지 않게 인코딩해서 넘김) → 출력 글자"""
    enc = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", enc],
                       creationflags=NO_WINDOW, capture_output=True, timeout=timeout)
    out = r.stdout or b""
    for enc_name in ("utf-8", "cp949"):
        try:
            return out.decode(enc_name).strip()
        except UnicodeDecodeError:
            continue
    return out.decode("utf-8", "replace").strip()


def xl_job(job):
    """엑셀 프로그램을 (보이지 않게) 열어 job을 처리. job: src, dst, fmt, edits, print, copies, scope, sheet"""
    work = os.path.join(os.environ.get("TEMP") or base_dir(), "DocChecklist")
    os.makedirs(work, exist_ok=True)
    jf = os.path.join(work, f"xljob_{os.getpid()}_{int(time.time() * 1000)}.json")
    with open(jf, "w", encoding="utf-8") as f:
        json.dump(job, f, ensure_ascii=False)
    script = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$j = Get-Content -LiteralPath """ + ps_str(jf) + r""" -Raw -Encoding UTF8 | ConvertFrom-Json
$xl = $null; $wb = $null
try {
  $xl = New-Object -ComObject Excel.Application
  $xl.Visible = $false; $xl.DisplayAlerts = $false; $xl.ScreenUpdating = $false
  $wb = $xl.Workbooks.Open($j.src, 0, $true)
  foreach ($e in $j.edits) {
    $c = $wb.Worksheets.Item([string]$e.s).Range([string]$e.r)
    if ($null -ne $e.num) { $c.Value2 = [double]$e.num }
    elseif ([string]$e.v -eq '') { [void]$c.ClearContents() }
    else { $c.Value2 = [string]$e.v }
  }
  if ($j.dst) { $wb.SaveAs([string]$j.dst, [int]$j.fmt) }
  if ($j.pdf) {
    $pt = $wb
    if ($j.scope -ne 'all' -and $j.sheet) { $pt = $wb.Worksheets.Item([string]$j.sheet) }
    $pt.ExportAsFixedFormat(0, [string]$j.pdf)
  }
  if ($j.print) {
    $target = $wb
    if ($j.scope -ne 'all' -and $j.sheet) { $target = $wb.Worksheets.Item([string]$j.sheet) }
    if ($j.segs) { foreach ($sg in $j.segs) { [void]$target.PrintOut([int]$sg[0], [int]$sg[1], [int]$j.copies) } }
    else { [void]$target.PrintOut([Type]::Missing, [Type]::Missing, [int]$j.copies) }
  }
  'OK'
} catch { 'ERR ' + $_.Exception.Message }
finally {
  if ($wb) { try { $wb.Close($false) } catch {} }
  if ($xl) { try { $xl.Quit() } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($xl) }
}
"""
    try:
        out = run_ps_encoded(script)
    finally:
        try:
            os.remove(jf)
        except OSError:
            pass
    last = out.splitlines()[-1] if out else ""
    if last.startswith("OK"):
        return True, ""
    return False, (last[4:] if last.startswith("ERR ") else (out[-300:] or "엑셀이 응답하지 않아요"))


XL_FMT = {".xlsx": 51, ".xlsm": 52, ".xls": 56}


def xl_edit_value(e):
    """폰에서 온 고친 칸 → 엑셀에 넣을 값 (숫자 칸은 숫자로, 글자는 글자 그대로)"""
    v = str(e.get("v") if e.get("v") is not None else "")
    kind = e.get("k") or "s"
    out = {"s": str(e.get("s") or ""), "r": str(e.get("r") or "")}
    t = v.strip().replace(",", "")
    is_num = False
    try:
        float(t)
        is_num = t != "" and t.lower() not in ("nan", "inf", "-inf", "infinity")
    except ValueError:
        pass
    if v.strip() == "":
        out["v"] = ""
    elif kind == "n" and is_num:
        out["num"] = float(t)
    elif kind == "d":
        out["v"] = v                      # 날짜 칸: 엑셀이 날짜로 알아보게 그대로
    elif kind == "s" and is_num and e.get("empty"):
        out["num"] = float(t)             # 빈칸에 숫자를 넣으면 숫자로
    else:
        out["v"] = "'" + v                # 글자로 고정 (1-2 같은 게 날짜로 바뀌지 않게)
    return out


# ================================================================ 워드 · 한글: 폰 자체 뷰어로 글자 고치기 → 원래 프로그램으로 저장·인쇄
DOC_EXT = {".docx": ("word", 16), ".doc": ("word", 0), ".hwp": ("hwp", "HWP"), ".hwpx": ("hwp", "HWPX"),
           ".pptx": ("ppt", 24), ".ppt": ("ppt", 1)}
PROG_NAME = {"word": "워드", "hwp": "한글", "ppt": "파워포인트"}


def work_dir():
    d = os.path.join(os.environ.get("TEMP") or base_dir(), "DocChecklist")
    os.makedirs(d, exist_ok=True)
    return d


def _rm(*paths):
    for x in paths:
        if x:
            try:
                os.remove(x)
            except OSError:
                pass
DOC_MAX_PARAS = 2000
HWP_MODULE_URL = ("https://github.com/hancom-io/devcenter-archive/raw/main/hwp-automation/"
                  "%EB%B3%B4%EC%95%88%EB%AA%A8%EB%93%88(Automation).zip")


def ps_job(body, job, timeout=240):
    """job을 JSON으로 넘겨 파워셸 스크립트 실행 → (성공, 오류 글자)"""
    work = os.path.join(os.environ.get("TEMP") or base_dir(), "DocChecklist")
    os.makedirs(work, exist_ok=True)
    jf = os.path.join(work, f"job_{os.getpid()}_{int(time.time() * 1000)}.json")
    with open(jf, "w", encoding="utf-8") as f:
        json.dump(job, f, ensure_ascii=False)
    script = ("$ErrorActionPreference = 'Stop'\n[Console]::OutputEncoding = [Text.Encoding]::UTF8\n"
              "$j = Get-Content -LiteralPath " + ps_str(jf) + " -Raw -Encoding UTF8 | ConvertFrom-Json\n" + body)
    try:
        out = run_ps_encoded(script, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, "시간이 너무 오래 걸려서 멈췄어요"
    finally:
        try:
            os.remove(jf)
        except OSError:
            pass
    last = out.splitlines()[-1] if out else ""
    if last.startswith("OK"):
        return True, ""
    return False, (last[4:] if last.startswith("ERR ") else (out[-300:] or "프로그램이 응답하지 않아요"))


WORD_PS = r"""
$wd = $null; $doc = $null
try {
  $wd = New-Object -ComObject Word.Application
  $wd.Visible = $false; $wd.DisplayAlerts = 0
  $doc = $wd.Documents.Open([string]$j.src, $false, $true, $false)
  if ($j.mode -eq 'read') {
    $tbls = @(); $ti = 0
    foreach ($t in $doc.Tables) { $ti++; $tbls += ,@($t.Range.Start, $t.Range.End, $ti) }
    $out = New-Object System.Collections.ArrayList; $i = 0
    foreach ($p in $doc.Paragraphs) {
      $i++; if ($i -gt [int]$j.max) { break }
      $r = $p.Range; $o = @{ i = $i; t = [string]$r.Text }
      $st = $r.Start
      foreach ($tb in $tbls) { if ($st -ge $tb[0] -and $st -lt $tb[1]) { try { $c = $r.Cells.Item(1); $o.tb = $tb[2]; $o.r = $c.RowIndex; $o.c = $c.ColumnIndex } catch {}; break } }
      try { $o.al = [int]$p.Alignment } catch {}
      try { $o.pg = [int]$r.Information(3) } catch {}
      try { if ($r.Font.Bold -eq -1) { $o.b = 1 } } catch {}
      [void]$out.Add($o)
    }
    ConvertTo-Json -InputObject @($out) -Compress -Depth 4 | Set-Content -LiteralPath ([string]$j.out) -Encoding UTF8
  } else {
    foreach ($e in ($j.edits | Sort-Object { [int]$_.i } -Descending)) {
      $r = $doc.Paragraphs.Item([int]$e.i).Range
      $n = 0
      while ($r.End -gt $r.Start -and $n -lt 3) {
        $last = [string]$r.Characters.Last.Text
        if ($last -match "^[\r\a]+$") { [void]$r.MoveEnd(1, -1); $n++ } else { break }
      }
      $r.Text = [string]$e.v
    }
    if ($j.dst) { $doc.SaveAs2([string]$j.dst, [int]$j.fmt) }
    if ($j.pdf) { $doc.ExportAsFixedFormat([string]$j.pdf, 17) }
    if ($j.print) {
      if ($j.pages) { $doc.PrintOut($false, $false, 4, '', '', '', 0, [int]$j.copies, [string]$j.pages) }
      else { $doc.PrintOut($false, $false, 0, '', '', '', 0, [int]$j.copies) }
    }
  }
  'OK'
} catch { 'ERR ' + $_.Exception.Message }
finally {
  if ($doc) { try { $doc.Close(0) } catch {} }
  if ($wd) { try { $wd.Quit(0) } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($wd) }
}
"""

HWP_PS = r"""
$hwp = $null
try {
  $hwp = New-Object -ComObject HWPFrame.HwpObject
  [void]$hwp.RegisterModule('FilePathCheckDLL', 'FilePathCheckerModule')
  try { $hwp.XHwpWindows.Item(0).Visible = $false } catch {}
  if (-not $hwp.Open([string]$j.src, '', 'forceopen:true;versionwarning:false;suspendpassword:true')) { throw '한글에서 파일을 열지 못했어요' }
  if ($j.mode -eq 'convert') { if (-not $hwp.SaveAs([string]$j.dst, [string]$j.fmt, '')) { throw '변환하지 못했어요' } }
  elseif ($j.mode -eq 'read') {
    [void]$hwp.InitScan(7, 0x77, 0, 0, -1, -1)
    $order = New-Object System.Collections.ArrayList; $map = @{}; $pgs = @{}; $n = 0
    while ($true) {
      $txt = ''
      $st = $hwp.GetText([ref]$txt)
      if ($st -le 1 -or $st -ge 100) { break }
      [void]$hwp.MovePos(201, 0, 0)
      $l = 0; $pa = 0; $po = 0
      [void]$hwp.GetPos([ref]$l, [ref]$pa, [ref]$po)
      $k = "$l,$pa"
      if (-not $map.ContainsKey($k)) {
        $map[$k] = ''; [void]$order.Add($k)
        try { $pgs[$k] = [int]$hwp.XHwpDocuments.Active_XHwpDocument.XHwpDocumentInfo.CurrentPage + 1 } catch {}
      }
      if ($st -eq 2 -or $st -eq 3) { $map[$k] += [string]$txt }
      $n++; if ($n -gt 50000 -or $order.Count -gt [int]$j.max) { break }
    }
    $hwp.ReleaseScan()
    $out = New-Object System.Collections.ArrayList
    foreach ($k in $order) { $a = $k.Split(','); $o = @{ l = [int]$a[0]; p = [int]$a[1]; t = $map[$k] }; if ($pgs.ContainsKey($k)) { $o.pg = $pgs[$k] }; [void]$out.Add($o) }
    ConvertTo-Json -InputObject @($out) -Compress -Depth 4 | Set-Content -LiteralPath ([string]$j.out) -Encoding UTF8
    if ($j.hwpx) { try { [void]$hwp.SaveAs([string]$j.hwpx, 'HWPX', '') } catch {} }
  } else {
    foreach ($e in $j.edits) {
      [void]$hwp.SetPos([int]$e.l, [int]$e.p, 0)
      [void]$hwp.Run('MoveSelParaEnd')
      if ([string]$e.v -eq '') { [void]$hwp.Run('Delete') }
      else {
        $ps = $hwp.HParameterSet.HInsertText
        [void]$hwp.HAction.GetDefault('InsertText', $ps.HSet)
        $ps.Text = [string]$e.v
        [void]$hwp.HAction.Execute('InsertText', $ps.HSet)
      }
      [void]$hwp.Run('Cancel')
    }
    if ($j.dst) { if (-not $hwp.SaveAs([string]$j.dst, [string]$j.fmt, '')) { throw '고친 파일을 저장하지 못했어요' } }
    if ($j.pdf) { if (-not $hwp.SaveAs([string]$j.pdf, 'PDF', '')) { throw 'PDF로 만들지 못했어요' } }
    if ($j.print) {
      $pp = $hwp.HParameterSet.HPrint
      [void]$hwp.HAction.GetDefault('Print', $pp.HSet)
      $pp.NumCopy = [int]$j.copies
      if ($j.pages) {
        try { $pp.Range = $hwp.PrintRange('Custom') } catch { $pp.Range = 4 }
        $pp.RangeCustom = [string]$j.pages
      }
      [void]$hwp.HAction.Execute('Print', $pp.HSet)
      Start-Sleep -Seconds 3
    }
  }
  'OK'
} catch { 'ERR ' + $_.Exception.Message }
finally {
  if ($hwp) { try { [void]$hwp.Clear(1) } catch {}; try { $hwp.Quit() } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($hwp) }
}
"""


PPT_PS = r"""
$pp = $null; $pr = $null
function FindShape($shapes, $id) {
  foreach ($x in $shapes) {
    if ($x.Id -eq $id) { return $x }
    if ($x.Type -eq 6) { $g = FindShape $x.GroupItems $id; if ($g) { return $g } }
  }
  return $null
}
try {
  $pp = New-Object -ComObject PowerPoint.Application
  $pr = $pp.Presentations.Open([string]$j.src, -1, 0, 0)
  if ($j.mode -eq 'convert') { $pr.SaveAs([string]$j.dst, [int]$j.fmt) }
  else {
    foreach ($e in $j.edits) {
      try {
        $sh = FindShape $pr.Slides.Item([int]$e.s).Shapes ([int]$e.sh)
        if (-not $sh) { continue }
        if ($e.r) { $tf = $sh.Table.Cell([int]$e.r, [int]$e.c).Shape.TextFrame } else { $tf = $sh.TextFrame }
        $pa = $tf.TextRange.Paragraphs([int]$e.p)
        $n = [int]$pa.Length
        if (([string]$pa.Text).EndsWith("`r")) { $n-- }
        if ($n -gt 0) { $pa.Characters(1, $n).Text = [string]$e.v } else { [void]$pa.InsertBefore([string]$e.v) }
      } catch {}
    }
    if ($j.dst) { $pr.SaveAs([string]$j.dst, [int]$j.fmt) }
    if ($j.pdf) { $pr.SaveCopyAs([string]$j.pdf, 32) }
    if ($j.print) {
      if ($j.segs) { foreach ($sg in $j.segs) { $pr.PrintOut([int]$sg[0], [int]$sg[1], '', [int]$j.copies) } }
      else { $pr.PrintOut(1, $pr.Slides.Count, '', [int]$j.copies) }
      Start-Sleep -Seconds 2
    }
  }
  'OK'
} catch { 'ERR ' + $_.Exception.Message }
finally {
  if ($pr) { try { $pr.Close() } catch {} }
  if ($pp) { try { if ($pp.Presentations.Count -eq 0) { $pp.Quit() } } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($pp) }
}
"""

# ================================================================ 그림: 폰에서 보기 · 바꾸기 (엑셀·워드·파워포인트·한글)
IMG_EXT = (".xlsx", ".xlsm", ".docx", ".pptx", ".hwp", ".hwpx")
IMG_MAX, IMG_THUMB = 80, 360
IMG_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"
NS_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
NS_P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
NS_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
NS_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"


def _lname(tag):
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _zjoin(base_dir, target):
    """zip 안 경로 합치기 (../ 처리)"""
    if target.startswith("/"):
        parts = []
        target = target[1:]
    else:
        parts = [x for x in base_dir.split("/") if x]
    for seg in target.split("/"):
        if seg == "..":
            if parts:
                parts.pop()
        elif seg and seg != ".":
            parts.append(seg)
    return "/".join(parts)


def _rels_name(part):
    d, _, n = part.rpartition("/")
    return f"{d}/_rels/{n}.rels" if d else f"_rels/{n}.rels"


def _rels(files, part):
    """part의 관계 → {Id: (zip 안 경로, Target 그대로, Type)}"""
    import xml.etree.ElementTree as ET
    raw = files.get(_rels_name(part))
    out = {}
    if not raw:
        return out
    base = part.rpartition("/")[0]
    for r in ET.fromstring(raw):
        if r.get("TargetMode") == "External":
            continue
        t = r.get("Target") or ""
        out[r.get("Id")] = (_zjoin(base, t), t, r.get("Type") or "")
    return out


IMG_BLIP_RE = None


def _blip_re():
    import re
    global IMG_BLIP_RE
    if IMG_BLIP_RE is None:
        IMG_BLIP_RE = re.compile(r'<(?:[\w.-]+:)?blip\b[^>]*?\b[\w.-]+:embed="([^"]*)"')
    return IMG_BLIP_RE


def _thumb(data):
    """그림 바이트 → (작은 JPEG data URL, 가로, 세로) / 못 열면 (None, 0, 0)"""
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(data))
        im.load()
        w, h = im.size
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.split()[-1])
            im = bg
        else:
            im = im.convert("RGB")
        im.thumbnail((IMG_THUMB, IMG_THUMB))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=70)
        return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode("ascii"), w, h
    except Exception:
        return None, 0, 0


def _img_parts(files, ext):
    """그림을 찾을 XML 파일들 (순서대로) → [(part, 위치 정보)]"""
    import xml.etree.ElementTree as ET
    if ext == ".docx":
        return [("word/document.xml", {})] if "word/document.xml" in files else []
    if ext == ".pptx":
        pres = files.get("ppt/presentation.xml")
        if not pres:
            return []
        rels = _rels(files, "ppt/presentation.xml")
        out = []
        lst = ET.fromstring(pres).find(NS_P + "sldIdLst")
        for k, sid in enumerate(lst if lst is not None else [], 1):
            t = rels.get(sid.get(NS_R + "id"))
            if t and t[0] in files:
                out.append((t[0], {"pg": k}))
        return out
    if ext in (".xlsx", ".xlsm"):
        wb = files.get("xl/workbook.xml")
        if not wb:
            return []
        rels = _rels(files, "xl/workbook.xml")
        out = []
        sheets = ET.fromstring(wb).find(XL_NS + "sheets")
        for sh in (sheets if sheets is not None else []):
            t = rels.get(sh.get(XL_RNS + "id"))
            if not t:
                continue
            for rid, (dp, _, typ) in _rels(files, t[0]).items():
                if typ.endswith("/drawing") and dp in files:
                    out.append((dp, {"sheet": sh.get("name")}))
        return out
    if ext == ".hwpx":
        import re
        secs = [n for n in files if re.match(r"Contents/section\d+\.xml$", n)]
        return [(n, {}) for n in sorted(secs, key=lambda n: int(re.findall(r"\d+", n)[0]))]
    return []


def ooxml_images(path, files=None):
    """xlsx·docx·pptx 안 그림 목록 [{id, part, k, th, w, h, ar, pg?, sheet?, r?, c?}]"""
    import zipfile
    import xml.etree.ElementTree as ET
    ext = os.path.splitext(path)[1].lower()
    if files is None:
        with zipfile.ZipFile(path) as z:
            files = {n: z.read(n) for n in z.namelist()}
    out = []
    for part, info in _img_parts(files, ext):
        root = ET.fromstring(files[part])
        parent = {c: p for p in root.iter() for c in p}
        rels = _rels(files, part)
        k = -1
        for el in root.iter():
            if _lname(el.tag) != "blip":
                continue
            rid = next((v for a, v in el.attrib.items() if a.endswith("}embed")), None)
            if rid is None:
                continue
            k += 1
            if len(out) >= IMG_MAX:
                break
            it = {"id": f"{part}#{k}", **info}
            cx = cy = 0
            a = parent.get(el)
            while a is not None:
                n = _lname(a.tag)
                if n in ("inline", "anchor"):
                    e = next((c for c in a if _lname(c.tag) == "extent"), None)
                    if e is not None:
                        cx, cy = int(e.get("cx") or 0), int(e.get("cy") or 0)
                        break
                if n in ("twoCellAnchor", "oneCellAnchor"):
                    e = next((c for c in a if _lname(c.tag) == "ext" and c.get("cx")), None)
                    if e is not None and not cx:
                        cx, cy = int(e.get("cx") or 0), int(e.get("cy") or 0)
                    f = next((c for c in a if _lname(c.tag) == "from"), None)
                    if f is not None:
                        for c in f:
                            if _lname(c.tag) == "col":
                                it["c"] = int(c.text or 0) + 1
                            elif _lname(c.tag) == "row":
                                it["r"] = int(c.text or 0) + 1
                sp = next((c for c in a if _lname(c.tag) == "spPr"), None)
                if sp is not None and not cx:
                    for x in sp.iter():
                        if _lname(x.tag) == "ext" and x.get("cx"):
                            cx, cy = int(x.get("cx") or 0), int(x.get("cy") or 0)
                            break
                if cx and ("r" in it or ext != ".xlsx" and ext != ".xlsm"):
                    break
                a = parent.get(a)
            t = rels.get(rid)
            data = files.get(t[0]) if t else None
            th, w, h = _thumb(data) if data else (None, 0, 0)
            it.update({"th": th, "w": w, "h": h})
            if cx and cy:
                it["ar"] = round(cx / cy, 4)
            elif w and h:
                it["ar"] = round(w / h, 4)
            out.append(it)
    return out


def hwpx_images(path):
    """hwpx 안 그림 목록 [{id, th, w, h, ar}]"""
    import re
    import zipfile
    import xml.etree.ElementTree as ET
    with zipfile.ZipFile(path) as z:
        files = {n: z.read(n) for n in z.namelist()}
    man = files.get("Contents/content.hpf", b"").decode("utf-8", "replace")
    items = {m.group(1): m.group(2) for m in re.finditer(r'<(?:\w+:)?item\b[^>]*?\bid="([^"]*)"[^>]*?\bhref="([^"]*)"', man)}
    items.update({m.group(2): m.group(1) for m in re.finditer(r'<(?:\w+:)?item\b[^>]*?\bhref="([^"]*)"[^>]*?\bid="([^"]*)"', man)})
    out = []
    for part, _ in _img_parts(files, ".hwpx"):
        root = ET.fromstring(files[part])
        parent = {c: p for p in root.iter() for c in p}
        k = -1
        for el in root.iter():
            if _lname(el.tag) != "img" or el.get("binaryItemIDRef") is None:
                continue
            k += 1
            if len(out) >= IMG_MAX:
                break
            ref = el.get("binaryItemIDRef")
            href = items.get(ref, "")
            data = files.get(_zjoin("", href)) or files.get(_zjoin("Contents", href)) if href else None
            th, w, h = _thumb(data) if data else (None, 0, 0)
            it = {"id": f"{part}#{k}", "th": th, "w": w, "h": h}
            a, cw, ch = parent.get(el), 0, 0
            while a is not None and not cw:
                for c in a:
                    if _lname(c.tag) in ("sz", "curSz") and c.get("width"):
                        cw, ch = int(c.get("width") or 0), int(c.get("height") or 0)
                        break
                a = parent.get(a)
            if cw and ch:
                it["ar"] = round(cw / ch, 4)
            elif w and h:
                it["ar"] = round(w / h, 4)
            out.append(it)
    return out


def _zip_write(dst, src_path, files, added):
    """원래 zip의 순서·압축 방식은 그대로 두고 내용만 바꿔 저장 (mimetype 같은 맨 앞 파일 보호)"""
    import zipfile
    with zipfile.ZipFile(src_path) as zin, zipfile.ZipFile(dst, "w") as zout:
        for info in zin.infolist():
            zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            zi.compress_type = info.compress_type
            zi.external_attr = info.external_attr
            zout.writestr(zi, files[info.filename])
        for n in added:
            zout.writestr(n, files[n], compress_type=zipfile.ZIP_DEFLATED)


def img_apply(src, imgs, dst):
    """그림 바꾸기: src(zip 문서) 안 그림을 imgs [{id, data}]로 바꿔 dst에 저장"""
    import re
    import zipfile
    ext = os.path.splitext(src)[1].lower()
    with zipfile.ZipFile(src) as z:
        files = {n: z.read(n) for n in z.namelist()}
    added, by_part, n_new = [], {}, 0
    for it in imgs:
        part, _, k = str(it["id"]).rpartition("#")
        if part in files and k.isdigit():
            by_part.setdefault(part, []).append((int(k), it["data"]))
    tag = os.urandom(3).hex()
    if ext == ".hwpx":
        man_n = "Contents/content.hpf"
        man = files[man_n].decode("utf-8")
        pm = re.search(r"<(\w+:)?item\b", man)
        pre = pm.group(1) or "" if pm else "opf:"
        rx = re.compile(r'<(?:\w+:)?img\b[^>]*?\bbinaryItemIDRef="([^"]*)"')
        for part, lst in by_part.items():
            xml = files[part].decode("utf-8")
            ms = list(rx.finditer(xml))
            edits = []
            for k, data in lst:
                if k >= len(ms):
                    continue
                m = ms[k]
                n_new += 1
                iid = f"dcimg{tag}{n_new}"
                name = f"BinData/{iid}.jpg"
                files[name] = data
                added.append(name)
                man = man.replace(f"</{pre}manifest>",
                                  f'<{pre}item id="{iid}" href="{name}" media-type="image/jpg" isEmbeded="1"/></{pre}manifest>', 1)
                edits.append((m.start(1), m.end(1), iid))
                try:
                    from PIL import Image
                    pw, ph = Image.open(io.BytesIO(data)).size
                except Exception:
                    pw = ph = 0
                ps = max((mm.start() for mm in re.finditer(r"<(?:\w+:)?pic\b", xml[:m.start()])), default=-1)
                pe = xml.find("pic>", m.end())
                if pw and ps >= 0 and pe > 0:
                    seg = xml[ps:pe]
                    for mm in re.finditer(r"<((?:\w+:)?)imgClip\b[^>]*/>", seg):
                        edits.append((ps + mm.start(), ps + mm.end(),
                                      f'<{mm.group(1)}imgClip left="0" right="{pw * 75}" top="0" bottom="{ph * 75}"/>'))
                    for mm in re.finditer(r"<((?:\w+:)?)imgDim\b[^>]*/>", seg):
                        edits.append((ps + mm.start(), ps + mm.end(),
                                      f'<{mm.group(1)}imgDim dimwidth="{pw * 75}" dimheight="{ph * 75}"/>'))
            for a, b, rep in sorted(edits, reverse=True):
                xml = xml[:a] + rep + xml[b:]
            files[part] = xml.encode("utf-8")
        files[man_n] = man.encode("utf-8")
    else:
        ct = files["[Content_Types].xml"].decode("utf-8")
        if not re.search(r'Extension="jpeg"', ct, re.I):
            ct = ct.replace("</Types>", '<Default Extension="jpeg" ContentType="image/jpeg"/></Types>', 1)
        files["[Content_Types].xml"] = ct.encode("utf-8")
        for part, lst in by_part.items():
            xml = files[part].decode("utf-8")
            relp = _rels_name(part)
            rels_xml = files.get(relp, b"").decode("utf-8")
            if not rels_xml:
                continue
            old = {m.group(1): m.group(2) for m in re.finditer(r'<Relationship\b[^>]*?\bId="([^"]*)"[^>]*?\bTarget="([^"]*)"', rels_xml)}
            old.update({m.group(2): m.group(1) for m in re.finditer(r'<Relationship\b[^>]*?\bTarget="([^"]*)"[^>]*?\bId="([^"]*)"', rels_xml)})
            ms = list(_blip_re().finditer(xml))
            edits = []
            base = part.rpartition("/")[0]
            for k, data in lst:
                if k >= len(ms):
                    continue
                m = ms[k]
                tgt = old.get(m.group(1), "")
                n_new += 1
                fname = f"dcimg{tag}{n_new}.jpeg"
                raw_t = (tgt.rpartition("/")[0] + "/" + fname) if "/" in tgt else ("media/" + fname)
                zp = _zjoin(base, raw_t)
                files[zp] = data
                added.append(zp)
                rid = f"rIdDc{tag}{n_new}"
                rels_xml = rels_xml.replace("</Relationships>",
                                            f'<Relationship Id="{rid}" Type="{IMG_REL}" Target="{raw_t}"/></Relationships>', 1)
                edits.append((m.start(1), m.end(1), rid))
                fe = re.search(r"</(?:[\w.-]+:)?blipFill>", xml[m.end():])
                if fe:
                    seg_a, seg_b = m.end(), m.end() + fe.start()
                    for mm in re.finditer(r"<(?:[\w.-]+:)?srcRect\b[^>]*/>", xml[seg_a:seg_b]):
                        edits.append((seg_a + mm.start(), seg_a + mm.end(), ""))
            for a, b, rep in sorted(edits, reverse=True):
                xml = xml[:a] + rep + xml[b:]
            files[part] = xml.encode("utf-8")
            files[relp] = rels_xml.encode("utf-8")
    _zip_write(dst, src, files, added)
    return n_new


def pptx_read(path):
    """pptx → 폰 뷰어용 {kind:"ppt", blocks} (슬라이드마다 글상자·표·그림 순서대로)"""
    import zipfile
    import xml.etree.ElementTree as ET
    with zipfile.ZipFile(path) as z:
        files = {n: z.read(n) for n in z.namelist()}
    imgs = {it["id"]: it for it in ooxml_images(path, files)}
    blocks, n_para = [], 0

    def para_text(ap):
        out, ro = [], False
        for c in ap:
            n = _lname(c.tag)
            if n == "r":
                t = c.find(NS_A + "t")
                out.append(t.text or "" if t is not None else "")
            elif n == "br":
                out.append("\n")
            elif n == "fld":
                t = c.find(NS_A + "t")
                out.append(t.text or "" if t is not None else "")
                ro = True
        return "".join(out), ro

    for si, (part, _) in enumerate(_img_parts(files, ".pptx"), 1):
        root = ET.fromstring(files[part])
        blip_k = {}
        k = -1
        for el in root.iter():
            if _lname(el.tag) == "blip" and any(a.endswith("}embed") for a in el.attrib):
                k += 1
                blip_k[el] = k
        tree = root.find(f"{NS_P}cSld/{NS_P}spTree")
        if tree is None:
            continue
        blocks.append({"type": "slide", "pg": si})

        def walk(node):
            nonlocal n_para
            for el in node:
                n = _lname(el.tag)
                if n == "grpSp":
                    walk(el)
                    continue
                cnv = next((x for x in el.iter() if _lname(x.tag) == "cNvPr"), None)
                shid = cnv.get("id") if cnv is not None else None
                for b in el.iter():
                    if b in blip_k and n in ("pic", "sp"):
                        iid = f"{part}#{blip_k[b]}"
                        if iid in imgs:
                            blocks.append({"type": "img", "pg": si, **imgs[iid]})
                        break
                if shid is None:
                    continue
                if n == "sp":
                    tx = el.find(NS_P + "txBody")
                    if tx is None:
                        continue
                    ph = el.find(f"{NS_P}nvSpPr/{NS_P}nvPr/{NS_P}ph")
                    title = ph is not None and ph.get("type") in ("title", "ctrTitle")
                    paras = []
                    for pk, ap in enumerate(tx.findall(NS_A + "p"), 1):
                        t, ro = para_text(ap)
                        pr = {"id": f"{si}:{shid}:{pk}", "t": t, "pg": si}
                        if ro:
                            pr["ro"] = 1
                        if title:
                            pr["b"] = 1
                        paras.append(pr)
                        n_para += 1
                    if any(x["t"] for x in paras):
                        blocks.append({"type": "box", "paras": paras})
                elif n == "graphicFrame":
                    tbl = next((x for x in el.iter() if _lname(x.tag) == "tbl"), None)
                    if tbl is None:
                        continue
                    rows = []
                    for ri, tr in enumerate(tbl.findall(NS_A + "tr"), 1):
                        row = []
                        for ci, tc in enumerate(tr.findall(NS_A + "tc"), 1):
                            cell = []
                            txb = tc.find(NS_A + "txBody")
                            for pk, ap in enumerate(txb.findall(NS_A + "p") if txb is not None else [], 1):
                                t, ro = para_text(ap)
                                pr = {"id": f"{si}:{shid}:{pk}:{ri}:{ci}", "t": t, "pg": si}
                                if ro:
                                    pr["ro"] = 1
                                cell.append(pr)
                                n_para += 1
                            row.append(cell)
                        rows.append(row)
                    blocks.append({"type": "table", "rows": rows})
        walk(tree)
        if n_para > DOC_MAX_PARAS:
            break
    return {"kind": "ppt", "blocks": blocks, "more": n_para > DOC_MAX_PARAS}



def ensure_hwp_module():
    """한글 자동 조작 때 뜨는 '접근 허용' 창을 없애는 한컴 공식 보안 모듈을 한 번 설치·등록"""
    import zipfile
    import winreg
    d = os.path.join(os.environ.get("LOCALAPPDATA") or base_dir(), "DocChecklist")
    os.makedirs(d, exist_ok=True)
    dll = os.path.join(d, "FilePathCheckerModule.dll")
    if not os.path.exists(dll):
        req = urllib.request.Request(HWP_MODULE_URL, headers={"User-Agent": "DocChecklist"})
        with urllib.request.urlopen(req, timeout=30, context=ssl.create_default_context()) as r:
            data = r.read()
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            name = next((n for n in z.namelist() if n.lower().endswith(".dll")
                         and "filepathchecker" in n.lower()), None)
            if not name:
                raise RuntimeError("보안 모듈 파일을 찾지 못했어요")
            with open(dll, "wb") as f:
                f.write(z.read(name))
    for key in (r"Software\HNC\HwpAutomation\Modules",):
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
            winreg.SetValueEx(k, "FilePathCheckerModule", 0, winreg.REG_SZ, dll)
    return dll


def _clean_para(t):
    t = (t or "").replace("\r\n", "\n")
    t = t.rstrip("\r\x07\n")
    ro = any(ch in t for ch in "\x01\x13\x14\x15\x08\x02\x03")
    t = t.replace("\x0b", "\n").replace("\r", "\n").replace("\x07", "")
    t = "".join(ch for ch in t if ch in "\n\t" or ord(ch) >= 32)
    return t, ro


def doc_read(path):
    """워드·한글·파워포인트 문서 → 폰 뷰어용 {kind, blocks}"""
    ext = os.path.splitext(path)[1].lower()
    kind = DOC_EXT[ext][0]
    work = work_dir()
    stamp = int(time.time() * 1000)
    if kind == "ppt":
        if ext == ".pptx":
            return pptx_read(path)
        tmp = os.path.join(work, f"pptread_{stamp}.pptx")      # 옛날 형식 → 잠깐 pptx로 바꿔서 읽기 (그림 바꾸기는 안 됨)
        try:
            ok, err = ps_job(PPT_PS, {"mode": "convert", "src": path, "dst": tmp, "fmt": 24})
            if not ok:
                raise RuntimeError(err)
            data = pptx_read(tmp)
        finally:
            _rm(tmp)
        data["blocks"] = [b for b in data["blocks"] if b.get("type") != "img"]
        return data
    out = os.path.join(work, f"docread_{stamp}.json")
    hwpx_tmp = os.path.join(work, f"docread_{stamp}.hwpx") if ext == ".hwp" else ""
    if kind == "hwp":
        ensure_hwp_module()
    ok, err = ps_job(WORD_PS if kind == "word" else HWP_PS,
                     {"mode": "read", "src": path, "out": out, "max": DOC_MAX_PARAS, "hwpx": hwpx_tmp})
    imgs = []
    try:
        if not ok:
            raise RuntimeError(err)
        with open(out, "r", encoding="utf-8-sig") as f:
            raw = json.load(f)
        try:                                 # 그림 (작은 사진으로)
            if ext == ".docx":
                imgs = ooxml_images(path)
            elif ext == ".hwpx":
                imgs = hwpx_images(path)
            elif ext == ".hwp" and os.path.exists(hwpx_tmp):
                imgs = hwpx_images(hwpx_tmp)
        except Exception:
            log_error(traceback.format_exc())
    finally:
        _rm(out, hwpx_tmp)
    if isinstance(raw, dict):
        raw = [raw]
    blocks, tables = [], {}
    for it in raw:
        t, ro = _clean_para(it.get("t"))
        para = {"id": str(it["i"]) if kind == "word" else f'{it["l"]},{it["p"]}', "t": t}
        if ro:
            para["ro"] = 1
        if it.get("b"):
            para["b"] = 1
        if it.get("al") in (1, 2):
            para["al"] = it["al"]
        if isinstance(it.get("pg"), int) and it["pg"] > 0:
            para["pg"] = it["pg"]
        if kind == "word" and it.get("tb"):
            tb = tables.get(it["tb"])
            if tb is None:
                tb = tables[it["tb"]] = {"type": "table", "cells": {}}
                blocks.append(tb)
            tb["cells"].setdefault(f'{it.get("r", 1)},{it.get("c", 1)}', []).append(para)
        elif kind == "hwp" and it.get("l"):
            if blocks and blocks[-1].get("type") == "box":
                blocks[-1]["paras"].append(para)
            else:
                blocks.append({"type": "box", "paras": [para]})
        else:
            blocks.append({"type": "p", **para})
    for b in blocks:                     # 표: 칸 → 행·열 배열
        if b.get("type") == "table":
            cells = b.pop("cells")
            nr = max(int(k.split(",")[0]) for k in cells)
            nc = max(int(k.split(",")[1]) for k in cells)
            b["rows"] = [[cells.get(f"{r},{c}", []) for c in range(1, nc + 1)] for r in range(1, nr + 1)]
    if imgs:
        blocks.insert(0, {"type": "imgs", "items": imgs})
    return {"kind": kind, "blocks": blocks, "more": len(raw) >= DOC_MAX_PARAS}


def parse_pages(text):
    """'5-10, 12' → ('5-10,12', [[5,10],[12,12]]) / 비었거나 잘못되면 (None, None)"""
    t = str(text or "").replace(" ", "").replace("~", "-")
    if not t:
        return None, None
    segs = []
    for part in t.split(","):
        a, _, b = part.partition("-")
        if not a.isdigit() or (b and not b.isdigit()):
            return None, None
        x, y = int(a), int(b or a)
        if x < 1 or y < x or y > 9999:
            return None, None
        segs.append([x, y])
    return ",".join(f"{x}-{y}" if x != y else str(x) for x, y in segs), segs


def doc_apply(path, dst, edits, want_print, copies, pages=None, pdf="", imgs=None):
    """폰에서 고친 글자(edits)·그림(imgs)을 원래 프로그램으로 반영 → dst 저장 / pdf / 인쇄"""
    ext = os.path.splitext(path)[1].lower()
    kind, fmt = DOC_EXT[ext]
    clean = []
    for e in edits:
        v = str(e.get("v") if e.get("v") is not None else "")
        sid = str(e.get("id"))
        if kind == "word":
            try:
                clean.append({"i": int(sid), "v": v.replace("\r\n", "\n").replace("\n", "\x0b")})
            except (TypeError, ValueError):
                continue
        elif kind == "ppt":
            try:
                a = [int(x) for x in sid.split(":")]
            except ValueError:
                continue
            if len(a) not in (3, 5):
                continue
            it = {"s": a[0], "sh": a[1], "p": a[2], "v": v.replace("\r\n", "\n").replace("\n", "\x0b")}
            if len(a) == 5:
                it.update({"r": a[3], "c": a[4]})
            clean.append(it)
        else:
            try:
                l, p = (int(x) for x in sid.split(","))
            except ValueError:
                continue
            clean.append({"l": l, "p": p, "v": v.replace("\r\n", " ").replace("\n", " ")})
    if kind == "hwp":
        ensure_hwp_module()
    src, temps = path, []
    try:
        if imgs and ext in IMG_EXT:          # 그림부터 바꾼 사본을 만들고 그걸 열어서 글자 고치기
            work, stamp = work_dir(), int(time.time() * 1000)
            if ext == ".hwp":
                conv = os.path.join(work, f"img_{stamp}_a.hwpx")
                temps.append(conv)
                ok, err = ps_job(HWP_PS, {"mode": "convert", "src": path, "dst": conv, "fmt": "HWPX"})
                if not ok:
                    return False, f"그림을 바꾸려고 변환하다 실패했어요 ({err})"
                base = conv
            else:
                base = path
            out = os.path.join(work, f"img_{stamp}_b{'.hwpx' if ext == '.hwp' else ext}")
            temps.append(out)
            img_apply(base, imgs, out)
            src = out
        if kind == "ppt":
            segs = parse_pages(pages)[1] if pages else None
            return ps_job(PPT_PS, {"mode": "apply", "src": src, "dst": dst or "", "fmt": fmt, "edits": clean,
                                   "print": want_print, "copies": copies, "segs": segs or [], "pdf": pdf or ""})
        return ps_job(WORD_PS if kind == "word" else HWP_PS,
                      {"mode": "apply", "src": src, "dst": dst, "fmt": fmt, "edits": clean,
                       "print": want_print, "copies": copies, "pages": pages or "", "pdf": pdf or ""})
    finally:
        _rm(*temps)


# ================================================================ 데이터
class Store:
    def __init__(self):
        self.data = {"categories": [], "settings": {}}
        self.before_save = None   # 저장 직전에 부를 함수 (폰 연동)
        self.load()
        self.data.setdefault("settings", {})
        self.data.setdefault("tasks", [])
        self.data.setdefault("history", [])

    def load(self):
        if not os.path.exists(DATA_FILE):
            return
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict) and isinstance(d.get("categories"), list):
                self.data = d
        except Exception:
            try:
                os.replace(DATA_FILE, DATA_FILE + ".broken")
            except Exception:
                pass
            messagebox.showwarning(
                APP_TITLE,
                "저장 파일을 읽을 수 없어 새로 시작합니다.\n"
                "기존 파일은 checklist_data.json.broken 으로 보관했습니다.",
            )

    def save(self):
        if self.before_save:
            try:
                self.before_save()
            except Exception:
                log_error(traceback.format_exc())
        tmp = DATA_FILE + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, DATA_FILE)
        except Exception as e:
            messagebox.showerror(APP_TITLE, f"저장에 실패했습니다.\n{e}")

    @property
    def cats(self):
        return self.data["categories"]

    @property
    def tasks(self):
        """메모 창에 추가된 체크리스트 (원본에서 복사한 것)"""
        return self.data["tasks"]

    @property
    def history(self):
        """완료 탭: 다 끝내고 옮긴 체크리스트 (최근 것이 앞)"""
        return self.data["history"]

    @property
    def settings(self):
        return self.data["settings"]


def progress(cat):
    items = cat.get("items", [])
    return sum(1 for it in items if it.get("done")), len(items)


def grp(it):
    return it.get("group") or DEFAULT_GROUPS[0]


def group_order(items):
    """화면에 보이는 순서(구분별로 묶음)대로 항목 번호 목록"""
    groups = list(dict.fromkeys(grp(it) for it in items))
    return [i for g in groups for i, it in enumerate(items) if grp(it) == g]


# ================================================================ 공용 위젯
def make_btn(parent, text, cmd, kind="normal", small=False):
    colors = {
        "normal": (BTN_BG, TEXT, BTN_ACTIVE),
        "primary": (ACCENT, ON_ACCENT, ACCENT_DARK),
        "danger": (DANGER_BG, DANGER, DANGER_ACTIVE),
        "note": (NOTE_HEAD, NOTE_TEXT, NOTE_HEAD_DARK),
    }
    bg, fg, abg = colors[kind]
    return tk.Button(
        parent, text=text, command=cmd, bg=bg, fg=fg,
        activebackground=abg, activeforeground=fg,
        relief="flat", bd=0, cursor="hand2", highlightthickness=0,
        font=(FONT, 9 if small else 10),
        padx=8 if small else 12, pady=3 if small else 5,
    )


class Tip:
    """마우스를 올리고 잠깐 있으면 작은 설명이 뜸 (text는 글자 또는 글자를 돌려주는 함수)"""
    DELAY = 450
    paused = False  # 창 이동/크기조절 중에는 멈춤

    def __init__(self, widget, text):
        self.w, self.text = widget, text
        self.job, self.tw = None, None
        widget.bind("<Enter>", self.schedule, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<ButtonPress>", self.hide, add="+")

    def schedule(self, _e=None):
        self.hide()
        try:
            self.job = self.w.after(self.DELAY, self.show)
        except tk.TclError:
            pass

    def show(self):
        self.job = None
        if Tip.paused:
            return
        try:
            text = self.text() if callable(self.text) else self.text
            if not text:
                return
            tw = tk.Toplevel(self.w)
            tw.overrideredirect(True)
            tw.attributes("-topmost", True)
            tk.Label(tw, text=text, bg=TOAST_BG, fg=TOAST_FG, font=(FONT, 9),
                     padx=8, pady=3, justify="left").pack()
            tw.update_idletasks()
            w, h = tw.winfo_reqwidth(), tw.winfo_reqheight()
            sw, sh = tw.winfo_screenwidth(), tw.winfo_screenheight()
            x = self.w.winfo_rootx() + self.w.winfo_width() // 2 - w // 2
            y = self.w.winfo_rooty() + self.w.winfo_height() + 4
            if y + h > sh:  # 화면 아래로 넘치면 위쪽에
                y = self.w.winfo_rooty() - h - 4
            x = max(0, min(x, sw - w))
            tw.geometry(f"+{x}+{y}")
            self.tw = tw
        except tk.TclError:
            pass

    def hide(self, _e=None):
        if self.job:
            try:
                self.w.after_cancel(self.job)
            except tk.TclError:
                pass
            self.job = None
        if self.tw is not None:
            try:
                self.tw.destroy()
            except tk.TclError:
                pass
            self.tw = None


class ScrollArea:
    """세로 스크롤 되는 영역"""

    def __init__(self, parent, bg, on_resize=None):
        self.frame = tk.Frame(parent, bg=bg)
        self.canvas = tk.Canvas(self.frame, bg=bg, highlightthickness=0, bd=0)
        self.sb = ttk.Scrollbar(self.frame, orient="vertical",
                                command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.sb.set)
        self.sb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.content = tk.Frame(self.canvas, bg=bg)
        self.win = self.canvas.create_window((0, 0), window=self.content, anchor="nw")
        self.on_resize = on_resize
        self.content.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self._resize)
        self.canvas.bind("<Enter>", lambda e: self.canvas.bind_all(
            "<MouseWheel>", self._wheel))
        self.canvas.bind("<Leave>", lambda e: self.canvas.unbind_all("<MouseWheel>"))

    def _resize(self, e):
        self.canvas.itemconfig(self.win, width=e.width)
        if self.on_resize:
            self.on_resize(e.width)

    def _wheel(self, e):
        try:
            if self.content.winfo_reqheight() > self.canvas.winfo_height():
                self.canvas.yview_scroll(int(-e.delta / 120), "units")
        except tk.TclError:
            pass

    def clear(self):
        for w in self.content.winfo_children():
            w.destroy()

    def finish(self, y=0.0):
        self.content.update_idletasks()
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.canvas.yview_moveto(y)


class NetDirDialog(tk.Toplevel):
    """공유폴더(네트워크) 추가 창: 연결된 네트워크 드라이브를 보여 주고 \\\\주소\\폴더 도 입력 가능"""

    def __init__(self, parent, on_add):
        super().__init__(parent)
        self.withdraw()
        self.title("공유폴더 추가")
        self.transient(parent)
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.configure(bg=PANEL, padx=22, pady=18)
        self.on_add = on_add
        tk.Label(self, text="🌐 공유폴더 추가", bg=PANEL, fg=TEXT, font=(FONT, 12, "bold"),
                 anchor="w").pack(fill="x")
        drives = network_drives()
        if drives:
            tk.Label(self, text="이 PC에 연결된 네트워크 드라이브 (눌러서 넣기)", bg=PANEL, fg=MUTED,
                     font=(FONT, 10), anchor="w").pack(fill="x", pady=(10, 4))
            for root, unc in drives:
                make_btn(self, f"{root}   {unc}", lambda r=root: self.fill(r), small=True).pack(
                    fill="x", pady=1)
        tk.Label(self, text="공유폴더 주소 (예:  \\\\192.168.0.10\\공무   또는   Z:\\현장서류)",
                 bg=PANEL, fg=MUTED, font=(FONT, 10), anchor="w").pack(fill="x", pady=(12, 4))
        row = tk.Frame(self, bg=PANEL)
        row.pack(fill="x")
        self.entry = tk.Entry(row, highlightthickness=0, font=(FONT, 12), width=36, relief="solid", bd=1,
                              bg=INPUT_BG, fg=TEXT, insertbackground=TEXT)
        self.entry.pack(side="left", fill="x", expand=True, ipady=4)
        make_btn(row, "찾아보기…", self.browse, small=True).pack(side="left", padx=(6, 0))
        tk.Label(self, text="· 탐색기에서 공유폴더를 열고, 위쪽 주소창의 주소를 복사해 붙여 넣어도 돼요.\n"
                            "· 비밀번호가 있는 공유폴더는 탐색기에서 한 번 접속(자격 증명 저장)해 두어야 해요.",
                 bg=PANEL, fg=MUTED, font=(FONT, 9), anchor="w", justify="left").pack(fill="x", pady=(8, 0))
        self.msg = tk.Label(self, text="", bg=PANEL, fg=DANGER, font=(FONT, 10), anchor="w")
        self.msg.pack(fill="x", pady=(6, 0))
        bf = tk.Frame(self, bg=PANEL)
        bf.pack(fill="x", pady=(8, 0))
        make_btn(bf, "취소", self.destroy).pack(side="right")
        self.ok_btn = make_btn(bf, "추가", self.ok, "primary")
        self.ok_btn.pack(side="right", padx=(0, 6))
        self.bind("<Return>", lambda e: self.ok())
        self.bind("<Escape>", lambda e: self.destroy())
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.deiconify()
        self.entry.focus_set()
        self.checking = False

    def fill(self, path):
        self.entry.delete(0, "end")
        self.entry.insert(0, path)
        self.msg.config(text="")

    def browse(self):
        d = filedialog.askdirectory(parent=self, title="공유폴더 고르기 (왼쪽 '네트워크'에서 찾기)")
        if d:
            self.fill(os.path.normpath(d))

    def ok(self):
        d = self.entry.get().strip().strip('"')
        if not d or self.checking:
            return
        if d.startswith("//"):
            d = d.replace("/", "\\")
        self.checking = True
        self.msg.config(text="⏳ 연결되는지 확인 중…", fg=MUTED)
        res = []
        threading.Thread(target=lambda: res.append(os.path.isdir(d)), daemon=True).start()
        start = time.time()

        def wait():
            if not self.winfo_exists():
                return
            if not res and time.time() - start < 12:
                return self.after(150, wait)
            self.checking = False
            if res and res[0]:
                self.on_add(d)
                self.destroy()
                return
            self.msg.config(text="", fg=DANGER)
            if messagebox.askyesno(APP_TITLE, f"지금은 이 폴더에 연결되지 않아요.\n\n{d}\n\n"
                                              "주소가 맞다면 그래도 추가할까요?\n(연결될 때부터 검색돼요)",
                                   parent=self):
                self.on_add(d)
                self.destroy()
        wait()


class InputDialog(tk.Toplevel):
    """이름 입력(+선택적으로 구분 선택) 창"""

    def __init__(self, parent, title, label, text="", group=None, groups=()):
        super().__init__(parent)
        self.withdraw()
        self.title(title)
        self.transient(parent)
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.configure(bg=PANEL, padx=22, pady=18)
        self.result = None
        self.use_group = group is not None

        tk.Label(self, text=label, bg=PANEL, fg=MUTED, font=(FONT, 10)).grid(
            row=0, column=0, sticky="w")
        self.entry = tk.Entry(self, highlightthickness=0, font=(FONT, 12), width=34, relief="solid", bd=1,
                              bg=INPUT_BG, fg=TEXT, insertbackground=TEXT)
        self.entry.insert(0, text)
        self.entry.grid(row=1, column=0, sticky="we", pady=(4, 12), ipady=4)

        r = 2
        if self.use_group:
            tk.Label(self, text="구분 (목록에서 고르거나 직접 입력)", bg=PANEL,
                     fg=MUTED, font=(FONT, 10)).grid(row=2, column=0, sticky="w")
            opts = list(dict.fromkeys(DEFAULT_GROUPS + list(groups)))
            self.combo = ttk.Combobox(self, values=opts, font=(FONT, 12), width=32)
            self.combo.set(group)
            self.combo.grid(row=3, column=0, sticky="we", pady=(4, 12))
            r = 4

        bf = tk.Frame(self, bg=PANEL)
        bf.grid(row=r, column=0, sticky="e")
        make_btn(bf, "취소", self.destroy).pack(side="right")
        make_btn(bf, "확인", self.ok, "primary").pack(side="right", padx=(0, 6))

        self.bind("<Return>", lambda e: self.ok())
        self.bind("<Escape>", lambda e: self.destroy())

        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.deiconify()
        self.entry.focus_set()
        self.entry.select_range(0, "end")
        self.grab_set()
        parent.wait_window(self)

    def ok(self):
        t = self.entry.get().strip()
        if not t:
            self.entry.focus_set()
            return
        if self.use_group:
            g = self.combo.get().strip() or DEFAULT_GROUPS[0]
            self.result = (t, g)
        else:
            self.result = t
        self.destroy()


# ================================================================ 메인 (메모 창)
class App:
    def __init__(self, root):
        self.root = root
        ico = resource("checklist.ico")
        if IS_WIN and os.path.exists(ico):
            try:
                root.iconbitmap(default=ico)
            except tk.TclError:
                pass
        self.store = Store()
        self.cloud = CloudSync(self)                  # 폰 · 웹 연동
        self.remote = RemoteJobs(self)                # 폰에서 PC 문서 검색 · 인쇄 · 열기
        self.store.before_save = self.cloud.local_changed
        st = self.store.settings
        self._cbs = []
        self._ncol = 1
        self._nblocks = 1
        self._relayout_job = None
        self._search_job = None
        self._wrap_job = None
        self._last_wl = None
        self._geo_job = None
        self._geo_pending = None
        self._native = False
        self.sizing = False          # Windows가 창을 옮기거나 크기를 바꾸는 중
        self._pending_render = None  # 그 사이 미뤄 둔 화면 그리기
        self._quiet = False
        self.maximized = False
        self.normal_geo = None
        self.settings_win = None
        self.last_group = DEFAULT_GROUPS[0]
        self.ftype = "all"
        self.view = "active"     # active = 진행중, done = 완료
        self.hist_open = set()   # 완료 탭에서 펼쳐 본 카드
        self.edit_cards = set()  # 편집 모드인 카드
        self._icon_cache = {}            # 확장자 → 프로그램 아이콘
        self._thumb_cache = OrderedDict()  # 이미지 미리보기 (최근 것 300개)
        self._thumb_queue = []
        self._thumb_job = None
        self._gallery_cols = None
        self._icon_big_png = {}          # 확장자 → 큰 아이콘 PNG
        v = self.store.settings.get("view", "medium")
        self.view_mode = v if v in ("large", "medium", "small") else "medium"
        self.indexer = FileIndexer()
        self._polling = False

        self.qvar = tk.StringVar(master=root)
        self.qvar.trace_add("write", self._on_query)
        root.bind_all("<Control-f>", self.focus_search)
        root.bind_all("<Control-F>", self.focus_search)

        # 되돌리기 (Ctrl+Z) / 다시 실행 (Ctrl+Y, Ctrl+Shift+Z)
        self.undo_stack, self.redo_stack = [], []
        self._last = self.snapshot()
        self._toast_job = None
        for seq in ("<Control-z>", "<Control-Z>"):
            root.bind_all(seq, self.undo)
        for seq in ("<Control-y>", "<Control-Y>", "<Control-Shift-z>", "<Control-Shift-Z>"):
            root.bind_all(seq, self.redo)

        root.title(APP_TITLE)
        root.option_add("*TCombobox*Listbox.font", (FONT, 11))
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        set_theme_colors(st.get("theme", "light"))
        self.style_ttk()
        root.protocol("WM_DELETE_WINDOW", lambda: self.on_close_btn())  # 작업표시줄 닫기 · Alt+F4

        root.withdraw()
        root.overrideredirect(True)
        root.minsize(220, 160)
        sw = root.winfo_screenwidth()
        geo = st.get("geo") or st.get("mini_geo")
        root.geometry(self.fit_geometry(geo, f"320x460+{sw - 360}+80"))
        # 기본은 '항상 위' 끔 → 다른 프로그램을 누르면 그 뒤로 밀려남 (📌로 켤 수 있음)
        if not st.get("pin_default_off"):
            st["topmost"] = False
            st["pin_default_off"] = True
        root.attributes("-topmost", st.get("topmost", False))
        root.configure(bg=NOTE_BORDER)
        self.build()
        self.show_in_taskbar()
        root.deiconify()
        root.lift()
        self.reindex()
        root.after(10 * 60 * 1000, self._periodic_reindex)
        # 파일 형식 아이콘은 뒤에서(별도 스레드) 미리 꺼내 둠 → 화면과 충돌 없음
        self._icon_png = None
        threading.Thread(target=self._prefetch_icons, daemon=True).start()
        root.after(300, self._icons_poll)
        # 폰 연동: 저장된 연결 정보가 있으면 다시 연결
        try:
            self.cloud.load(self.store.settings)
        except Exception:
            log_error(traceback.format_exc())
        apply_autostart(self.autostart_on())          # 자동 실행 등록을 지금 exe 위치로 맞춤
        if IS_WIN:
            root.after(8000, lambda: ask_cleanup(self, True))   # 옛날 체크리스트가 남아 있으면 정리할지 물어봄
        self.tray = Tray()
        self.hidden = False
        if IS_WIN:
            self.tray.start()
        root.after(500, self._tray_poll)
        if "--autostart" in sys.argv and self.tray.ok:   # 컴퓨터 켜질 때 자동 실행 → 숨긴 채로 시작
            root.after(300, self.hide_to_tray)
        self.update_cloud_ui()
        root.after(300, self._cloud_poll)

    # ------------------------------------------------ 창 위치/크기
    def fit_geometry(self, geo, default):
        """저장된 위치가 화면 밖이면 기본값 사용"""
        if not geo:
            return default
        try:
            parts = geo.split("+")
            x, y = int(parts[1]), int(parts[2])
            sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            if -50 <= x <= sw - 80 and 0 <= y <= sh - 80:
                return geo
            return parts[0]
        except Exception:
            return default

    def save_geometry(self):
        try:
            geo = self.normal_geo if self.maximized else self.root.geometry()
            if geo:
                self.store.settings["geo"] = geo
        except tk.TclError:
            pass

    def hwnd(self):
        import ctypes
        return ctypes.windll.user32.GetParent(self.root.winfo_id())

    def show_in_taskbar(self):
        """테두리 없는 메모 창도 작업표시줄에 아이콘이 나오게 함 (윈도우 전용)"""
        if not IS_WIN:
            return
        try:
            import ctypes
            self.root.update_idletasks()
            h = self.hwnd()
            GWL_EXSTYLE, WS_EX_TOOLWINDOW, WS_EX_APPWINDOW = -20, 0x80, 0x40000
            ex = ctypes.windll.user32.GetWindowLongW(h, GWL_EXSTYLE)
            ex = (ex & ~WS_EX_TOOLWINDOW) | WS_EX_APPWINDOW
            ctypes.windll.user32.SetWindowLongW(h, GWL_EXSTYLE, ex)
        except Exception:
            pass

    def minimize(self):
        """작업표시줄로 내리기 — 작업표시줄 아이콘을 누르면 다시 올라옴"""
        self.save_geometry()
        if IS_WIN:
            try:  # 최소화도 '예약' 방식으로 (WM_SYSCOMMAND / SC_MINIMIZE)
                import ctypes
                if ctypes.windll.user32.PostMessageW(self.hwnd(), 0x0112, 0xF020, 0):
                    return
            except Exception:
                pass
        self.root.overrideredirect(False)
        self.root.iconify()

        def restore(_e=None):
            self.root.unbind("<Map>")
            self.root.after(10, lambda: self.root.overrideredirect(True))
        self.root.bind("<Map>", restore)

    def work_area(self):
        """작업표시줄을 뺀 화면 영역"""
        if IS_WIN:
            try:
                import ctypes
                from ctypes import wintypes
                r = wintypes.RECT()
                ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)
                return r.left, r.top, r.right - r.left, r.bottom - r.top
            except Exception:
                pass
        return 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight()

    def toggle_max(self):
        if not self.maximized:
            self.normal_geo = self.root.geometry()
            x, y, w, h = self.work_area()
            self.root.geometry(f"{w}x{h}+{x}+{y}")
            self.maximized = True
        else:
            self.root.geometry(self.normal_geo or "320x460")
            self.maximized = False
        self.update_max_btn()
        self.save_geometry()
        self.store.save()

    def update_max_btn(self):
        self.max_btn.config(text="❐" if self.maximized else "□")

    def _leave_max(self):
        """최대화 상태에서 끌거나 크기를 바꾸면 일반 상태로"""
        if self.maximized:
            self.maximized = False
            self.update_max_btn()

    # 창 끌기 코드 (Windows 'HT' 값): 이동 = 2, 크기조절 = 10~17
    HT = {"move": 2, "w": 10, "e": 11, "n": 12, "nw": 13, "ne": 14,
          "s": 15, "sw": 16, "se": 17}

    def native_drag(self, kind):
        """일반 창처럼 Windows가 직접 이동/크기조절을 하게 맡김 → 렉 없음"""
        self._native = False
        if not IS_WIN:
            return False
        try:
            import ctypes
            u = ctypes.windll.user32
            h = self.hwnd()
        except Exception:
            return False
        # ※ SendMessage(바로 실행)로 하면 끄는 동안 파이썬이 겹쳐 불려서 프로그램이 꺼짐.
        #    PostMessage(예약)로 넘기면 Windows가 일반 창처럼 안전한 순서로 처리함.
        try:
            u.ReleaseCapture()
            if not u.PostMessageW(h, 0x00A1, self.HT[kind], 0):  # WM_NCLBUTTONDOWN
                return False
        except Exception:
            return False
        # 손 뗄 때까지는 화면 다시 그리기를 멈춤
        self._native = True
        self.sizing = True
        Tip.paused = True
        self._size_t0 = time.time()
        self.root.after(80, self._watch_sizemove)
        return True

    def _watch_sizemove(self):
        """마우스 왼쪽 버튼을 뗐는지 지켜보다가, 떼면 한 번만 정리"""
        try:
            import ctypes
            down = ctypes.windll.user32.GetAsyncKeyState(0x01) & 0x8000
        except Exception:
            down = 0
        if down and time.time() - self._size_t0 < 120:
            self.root.after(50, self._watch_sizemove)
            return
        self.sizing = False
        Tip.paused = False
        self._end_move()
        self.root.after(30, self._after_sizemove)

    def _after_sizemove(self):
        try:
            if self._pending_render is not None:
                keep = self._pending_render
                self._pending_render = None
                self.render(keep)
            self.on_area_resize(self.area.canvas.winfo_width())
        except tk.TclError:
            pass

    def _set_geo(self, geo):
        """마우스가 움직일 때마다 바로 바꾸지 않고, 짧게 모아서 한 번에 적용"""
        self._geo_pending = geo
        if not self._geo_job:
            self._geo_job = self.root.after(16, self._apply_geo)

    def _apply_geo(self):
        self._geo_job = None
        if self._geo_pending:
            self.root.geometry(self._geo_pending)
            self._geo_pending = None

    def _drag_start(self, e):
        self._leave_max()
        if self.native_drag("move"):
            return
        self._dx = e.x_root - self.root.winfo_x()
        self._dy = e.y_root - self.root.winfo_y()

    def _drag_move(self, e):
        if self._native:
            return
        self._set_geo(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def _resize_start(self, e):
        self._leave_max()
        if self.native_drag("se"):
            return
        self._rx, self._ry = e.x_root, e.y_root
        self._rw, self._rh = self.root.winfo_width(), self.root.winfo_height()

    def _resize_move(self, e):
        if self._native:
            return
        w = max(220, self._rw + e.x_root - self._rx)
        h = max(160, self._rh + e.y_root - self._ry)
        self._set_geo(f"{w}x{h}")

    def make_edges(self, head):
        """창 네 변·네 모서리에 얇은 '손잡이'를 깔아서 어디서든 끌어 크기 조절"""
        for w in getattr(self, "_edges", []):
            w.destroy()
        self._edges = []
        E = self.edge_px()
        C = E * 2                       # 모서리는 조금 넓게
        self.root.update_idletasks()
        H = head.winfo_reqheight() + 1  # 제목줄 높이 (그 부분은 제목줄 색)
        if IS_WIN:
            cur = {"n": "size_ns", "s": "size_ns", "w": "size_we", "e": "size_we",
                   "nw": "size_nw_se", "se": "size_nw_se",
                   "ne": "size_ne_sw", "sw": "size_ne_sw"}
        else:
            cur = {"n": "sb_v_double_arrow", "s": "sb_v_double_arrow",
                   "w": "sb_h_double_arrow", "e": "sb_h_double_arrow",
                   "nw": "top_left_corner", "ne": "top_right_corner",
                   "sw": "bottom_left_corner", "se": "bottom_right_corner"}
        specs = [  # (방향, 위치, 색)
            ("n", dict(x=C, y=0, relwidth=1, width=-2 * C, height=E), NOTE_HEAD),
            ("s", dict(x=C, rely=1, y=-E, relwidth=1, width=-2 * C, height=E), NOTE_BG),
            ("w", dict(x=0, y=C, width=E, height=H - C), NOTE_HEAD),
            ("e", dict(relx=1, x=-E, y=C, width=E, height=H - C), NOTE_HEAD),
            ("w", dict(x=0, y=H, width=E, relheight=1, height=-H - C), NOTE_BG),
            ("e", dict(relx=1, x=-E, y=H, width=E, relheight=1, height=-H - C), NOTE_BG),
            ("nw", dict(x=0, y=0, width=C, height=E), NOTE_HEAD),
            ("nw", dict(x=0, y=0, width=E, height=C), NOTE_HEAD),
            ("ne", dict(relx=1, x=-C, y=0, width=C, height=E), NOTE_HEAD),
            ("ne", dict(relx=1, x=-E, y=0, width=E, height=C), NOTE_HEAD),
            ("sw", dict(x=0, rely=1, y=-E, width=C, height=E), NOTE_BG),
            ("sw", dict(x=0, rely=1, y=-C, width=E, height=C), NOTE_BG),
            ("se", dict(relx=1, rely=1, x=-C, y=-E, width=C, height=E), NOTE_BG),
            ("se", dict(relx=1, rely=1, x=-E, y=-C, width=E, height=C), NOTE_BG),
        ]
        for edge, place, color in specs:
            f = tk.Frame(self.root, bg=color, cursor=cur[edge])
            f.place(**place)
            f.bind("<ButtonPress-1>", lambda e, d=edge: self._edge_start(e, d))
            f.bind("<B1-Motion>", self._edge_move)
            f.bind("<ButtonRelease-1>", self._end_move)
            self._edges.append(f)
        # 바깥 1px 테두리 선은 그대로 보이게 (손잡이는 그 안쪽에)
        for f in self._edges:
            info = f.place_info()
            f.place_configure(x=int(info.get("x", 0)) + (1 if float(info.get("relx", 0)) == 0 else -1),
                              y=int(info.get("y", 0)) + (1 if float(info.get("rely", 0)) == 0 else -1))

    def _edge_start(self, e, edge):
        self._leave_max()
        if self.native_drag(edge):
            return
        self._edge = edge
        self._sx, self._sy = e.x_root, e.y_root
        r = self.root
        self._g = (r.winfo_x(), r.winfo_y(), r.winfo_width(), r.winfo_height())

    def _edge_move(self, e):
        if self._native:
            return
        x, y, w, h = self._g
        dx, dy = e.x_root - self._sx, e.y_root - self._sy
        MW, MH = 220, 160
        edge = self._edge
        if "e" in edge:
            w = max(MW, w + dx)
        if "s" in edge:
            h = max(MH, h + dy)
        if "w" in edge:
            nw = max(MW, w - dx)
            x, w = x + (w - nw), nw
        if "n" in edge:
            nh = max(MH, h - dy)
            y, h = y + (h - nh), nh
        self._set_geo(f"{w}x{h}+{x}+{y}")

    def _end_move(self, _e=None):
        if self._geo_job:
            self.root.after_cancel(self._geo_job)
            self._apply_geo()
        self.save_geometry()
        self.store.save()

    # ------------------------------------------------ 라이트 / 다크 모드
    def style_ttk(self):
        """목록 상자·스크롤바 같은 ttk 부품 색 맞추기"""
        s = ttk.Style()
        s.configure("TCombobox", fieldbackground=INPUT_BG, background=BTN_BG,
                    foreground=TEXT, arrowcolor=TEXT, bordercolor=NOTE_BORDER,
                    lightcolor=INPUT_BG, darkcolor=INPUT_BG,
                    selectbackground=INPUT_BG, selectforeground=TEXT)
        s.map("TCombobox",
              fieldbackground=[("disabled", BG), ("readonly", INPUT_BG)],
              foreground=[("disabled", MUTED), ("readonly", TEXT)],
              background=[("active", BTN_ACTIVE), ("readonly", BTN_BG)],
              selectbackground=[("readonly", INPUT_BG)],
              selectforeground=[("readonly", TEXT)])
        s.configure("Vertical.TScrollbar", background=BTN_BG, troughcolor=NOTE_BG,
                    bordercolor=NOTE_BG, arrowcolor=MUTED,
                    lightcolor=BTN_BG, darkcolor=BTN_BG)
        s.map("Vertical.TScrollbar", background=[("active", BTN_ACTIVE)])
        r = self.root
        r.option_add("*TCombobox*Listbox.background", INPUT_BG)
        r.option_add("*TCombobox*Listbox.foreground", TEXT)
        r.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        r.option_add("*TCombobox*Listbox.selectForeground", ON_ACCENT)

    def toggle_theme(self):
        st = self.store.settings
        st["theme"] = "light" if st.get("theme", "light") == "dark" else "dark"
        self.store.save()
        set_theme_colors(st["theme"])
        self.style_ttk()
        # 설정 창이 열려 있으면 닫았다가 같은 탭으로 다시 열기
        sw = self.settings_win
        reopen = None
        if sw is not None and sw.winfo_exists():
            reopen = (sw.cur_tab, sw.sel)
            sw.close()
        if getattr(self, "_toast_lbl", None) is not None:
            self._toast_lbl.destroy()
            self._toast_lbl = None
        y = self.area.canvas.yview()[0]
        self.box.destroy()
        self.root.configure(bg=NOTE_BORDER)
        self.build()
        self.area.canvas.yview_moveto(y)
        if reopen:
            self.open_settings()
            self.settings_win.sel = reopen[1]
            self.settings_win.refresh()
            self.settings_win.show_tab(reopen[0])
        self.toast("🌙 다크 모드" if st["theme"] == "dark" else "☀ 라이트 모드")

    def toggle_topmost(self):
        st = self.store.settings
        st["topmost"] = not st.get("topmost", False)
        self.root.attributes("-topmost", st["topmost"])
        sw = self.settings_win
        if sw is not None and sw.winfo_exists():
            sw.attributes("-topmost", st["topmost"])
        self.toast("📌 항상 위에 표시: 켬" if st["topmost"] else
                   "📌 항상 위에 표시: 끔 (다른 창을 누르면 뒤로 감)")
        self.update_pin()
        self.store.save()

    def update_pin(self):
        on = self.store.settings.get("topmost", False)
        self.pin_btn.config(bg=NOTE_HEAD_DARK if on else NOTE_HEAD,
                            fg=NOTE_TEXT if on else NOTE_MUTED,
                            relief="sunken" if on else "flat")

    # ------------------------------------------------ 트레이로 숨기기
    def tray_close_on(self):
        return bool(self.store.settings.get("tray_close", True))

    def on_close_btn(self):
        """✕ / Alt+F4 : 트레이 아이콘이 있으면 숨기기, 없으면 종료 확인"""
        if self.tray.ok and self.tray_close_on():
            self.hide_to_tray()
        else:
            self.ask_quit()

    def hide_to_tray(self):
        self.save_geometry()
        self.store.save()
        self.hidden = True
        self.root.withdraw()
        if not self.store.settings.get("tray_hint"):
            self.store.settings["tray_hint"] = True
            self.store.save()
            self.tray.notify("여기에 숨어 있어요. 아이콘을 누르면 다시 열려요.\n"
                             "끄려면 아이콘을 오른쪽 클릭 → 종료")

    def show_from_tray(self):
        self.hidden = False
        try:
            self.root.deiconify()
            self.root.overrideredirect(True)
            self.show_in_taskbar()
            self.root.lift()
            self.root.attributes("-topmost", True)       # 다른 창들 위로 한 번 올림
            self.root.after(300, lambda: self.root.attributes(
                "-topmost", bool(self.store.settings.get("topmost", False))))
            self.root.focus_force()
        except tk.TclError:
            pass

    def _tray_poll(self):
        try:
            while True:
                what = self.tray.q.get_nowait()
                if what == "show":
                    self.show_from_tray()
                elif what == "quit":
                    self.quit()
                    return
        except queue.Empty:
            pass
        try:                                   # 프로그램을 한 번 더 실행했으면 → 숨어 있던 창을 띄움
            if os.path.exists(SHOW_REQUEST):
                os.remove(SHOW_REQUEST)
                self.show_from_tray()
        except OSError:
            pass
        self.root.after(400, self._tray_poll)

    def set_tray_close(self, on):
        self.store.settings["tray_close"] = bool(on)
        self.store.save()

    def ask_quit(self):
        """✕ / Alt+F4 → 예·아니요로 한 번 묻고 종료"""
        if messagebox.askyesno(APP_TITLE, "프로그램을 종료할까요?\n\n"
                                          "체크한 내용은 자동으로 저장되어 있어요.",
                               icon="question", parent=self.root):
            self.quit()

    def quit(self):
        if not self.hidden:
            self.save_geometry()
        self.store.save()
        try:
            self.tray.stop()
        except AttributeError:
            pass
        self.root.destroy()

    # ------------------------------------------------ 화면 구성
    def edge_px(self):
        """창 가장자리에서 크기 조절이 잡히는 두께(px)"""
        try:
            scale = self.root.winfo_fpixels("1i") / 96.0
        except tk.TclError:
            scale = 1.0
        return max(5, int(6 * scale))

    def build(self):
        E = self.edge_px()
        box = tk.Frame(self.root, bg=NOTE_BG)
        self.box = box
        box.pack(fill="both", expand=True, padx=1, pady=1)  # 1px 테두리

        # 제목줄 (끌어서 이동, 더블클릭으로 최대화)
        head = tk.Frame(box, bg=NOTE_HEAD)
        head.pack(fill="x")
        title = tk.Label(head, text=" 📋 체크리스트", bg=NOTE_HEAD, fg=NOTE_TEXT,
                         font=(FONT, 10, "bold"), cursor="fleur")
        title.pack(side="left", padx=(E, 0), pady=(E, 3))

        def hbtn(text, cmd):
            b = tk.Button(head, highlightthickness=0, text=text, command=cmd, bg=NOTE_HEAD, fg=NOTE_TEXT,
                          activebackground=NOTE_HEAD_DARK, relief="flat", bd=0,
                          cursor="hand2", font=(FONT, 10), padx=6, pady=1)
            b.pack(side="right", padx=1, pady=(E - 1, 1))
            return b

        close = hbtn("✕", lambda: self.on_close_btn())
        close.pack_configure(padx=(1, E))
        close.bind("<Enter>", lambda e: close.config(bg="#e81123", fg="#ffffff"))
        close.bind("<Leave>", lambda e: close.config(bg=NOTE_HEAD, fg=NOTE_TEXT))
        Tip(close, lambda: ("숨기기  (시계 옆 아이콘으로 · 끄려면 아이콘 오른쪽 클릭 → 종료)"
                            if getattr(self, "tray", None) and self.tray.ok and self.tray_close_on() else "종료"))
        self.max_btn = hbtn("□", self.toggle_max)
        Tip(self.max_btn, lambda: "원래 크기로" if self.maximized else "최대화  (제목줄 더블클릭)")
        Tip(hbtn("─", self.minimize), "최소화  (작업표시줄로 내리기)")
        Tip(hbtn("⚙", self.open_settings), "설정  (체크리스트 만들기 · 검색 폴더)")
        dark = self.store.settings.get("theme") == "dark"
        Tip(hbtn("☀" if dark else "🌙", self.toggle_theme),
            lambda: "라이트 모드로 바꾸기" if self.store.settings.get("theme") == "dark"
            else "다크 모드로 바꾸기")
        self.pin_btn = hbtn("📌", self.toggle_topmost)
        Tip(self.pin_btn, lambda: "항상 위에 표시: 켜짐  (누르면 끔)"
            if self.store.settings.get("topmost") else "항상 위에 표시: 꺼짐  (누르면 켬)")
        self.update_pin()
        Tip(hbtn("🏗", lambda: webbrowser.open(WEB_URL + "/plan.html")),
            "IFC 뷰어 · 양중 작업계획서  (인터넷 창으로 열기)")

        for w in (head, title):
            w.bind("<ButtonPress-1>", self._drag_start)
            w.bind("<B1-Motion>", self._drag_move)
            w.bind("<ButtonRelease-1>", self._end_move)
            w.bind("<Double-Button-1>", lambda e: self.toggle_max())

        # 체크리스트 추가 메뉴
        sel = tk.Frame(box, bg=NOTE_BG)
        sel.pack(fill="x", padx=8, pady=(6, 2))
        self.combo = ttk.Combobox(sel, state="readonly", font=(FONT, 10))
        self.combo.pack(side="left", fill="x", expand=True)
        self.combo.bind("<<ComboboxSelected>>", self.on_add)

        # 진행중 / 완료 탭
        tabs = tk.Frame(box, bg=NOTE_BG)
        tabs.pack(fill="x", padx=8, pady=(4, 0))
        self.tab_lbls = {}
        for key in ("active", "done"):
            lb = tk.Label(tabs, text="", font=(FONT, 10, "bold"), cursor="hand2",
                          pady=3)
            lb.pack(side="left", fill="x", expand=True, padx=(0, 2) if key == "active" else 0)
            lb.bind("<Button-1>", lambda e, k=key: self.set_view(k))
            self.tab_lbls[key] = lb

        self.build_search(box).pack(fill="x", padx=8, pady=(6, 2))

        # 전부 펼치기 / 전부 접기
        self.fold_bar = tk.Frame(box, bg=NOTE_BG)
        for text, collapse, tip in (("▾ 전부 펼치기", False, "모든 카드 펼치기"),
                                    ("▸ 전부 접기", True, "모든 카드 접기 (접으면 체크 개수가 보여요)")):
            b = tk.Label(self.fold_bar, text=text, bg=NOTE_BG, fg=NOTE_MUTED,
                         font=(FONT, 9), cursor="hand2", padx=4)
            b.pack(side="left", padx=(0, 4))
            b.bind("<Button-1>", lambda e, c=collapse: self.fold_all(c))
            b.bind("<Enter>", lambda e, w=b: w.config(fg=NOTE_TEXT))
            b.bind("<Leave>", lambda e, w=b: w.config(fg=NOTE_MUTED))
            Tip(b, tip)

        tk.Frame(box, bg=NOTE_BG, height=4).pack(fill="x")

        # 아래: 체크 초기화 + 크기조절 손잡이
        foot = tk.Frame(box, bg=NOTE_BG)
        foot.pack(side="bottom", fill="x", pady=(0, E - 1))
        self.foot_btn = tk.Button(foot, highlightthickness=0, text="", command=self.clear_done,
                                  bg=NOTE_BG, fg=NOTE_MUTED, activebackground=NOTE_HEAD,
                                  relief="flat", bd=0, cursor="hand2", font=(FONT, 8),
                                  padx=6)
        self.foot_btn.pack(side="left", padx=4, pady=2)
        self.cloud_lbl = tk.Label(foot, text="", bg=NOTE_BG, fg=NOTE_MUTED, font=(FONT, 8),
                                  cursor="hand2", padx=4)
        self.cloud_lbl.pack(side="left")
        self.cloud_lbl.bind("<Button-1>", lambda e: self.open_settings("cloud"))
        Tip(self.cloud_lbl, lambda: self.cloud_tip())
        grip = tk.Label(foot, text="◢", bg=NOTE_BG, fg=NOTE_BORDER, font=(FONT, 10),
                        cursor="size_nw_se" if IS_WIN else "bottom_right_corner")
        grip.pack(side="right", padx=(0, 2))
        for text, cmd, tip in (("↷", self.redo, "다시 실행 (Ctrl+Y)"),
                               ("↶", self.undo, "되돌리기 (Ctrl+Z)")):
            b = tk.Button(foot, highlightthickness=0, text=text, command=cmd, bg=NOTE_BG, fg=NOTE_MUTED,
                          activebackground=NOTE_HEAD, relief="flat", bd=0,
                          cursor="hand2", font=(FONT, 10), padx=5)
            b.pack(side="right")
            Tip(b, tip)
        grip.bind("<ButtonPress-1>", self._resize_start)
        grip.bind("<B1-Motion>", self._resize_move)
        grip.bind("<ButtonRelease-1>", self._end_move)

        self.area = ScrollArea(box, NOTE_BG, on_resize=self.on_area_resize)
        self.area.frame.pack(fill="both", expand=True, padx=(0, E - 1))
        self.make_edges(head)

        self.refresh_combo()
        self.render(keep_scroll=False)

    # ------------------------------------------------ 데이터 변경
    # ------------------------------------------------ 되돌리기
    def snapshot(self):
        return json.dumps({k: self.store.data.get(k, []) for k in UNDO_PARTS},
                          ensure_ascii=False)

    def record(self):
        """바뀐 내용이 있으면 바뀌기 전 상태를 되돌리기 목록에 쌓음"""
        cur = self.snapshot()
        if cur == self._last:
            return
        self.undo_stack.append(self._last)
        del self.undo_stack[:-UNDO_LIMIT]
        self.redo_stack.clear()
        self._last = cur

    def apply_state(self, state):
        d = json.loads(state)
        for k in UNDO_PARTS:
            self.store.data[k] = d.get(k, [])
        self._last = state
        self.store.save()
        self.refresh_combo()
        self.render()
        sw = self.settings_win
        if sw is not None and sw.winfo_exists():
            sw.refresh()

    def undo(self, _e=None):
        if not self.undo_stack:
            self.toast("되돌릴 작업이 없어요")
            return "break"
        self.redo_stack.append(self._last)
        self.apply_state(self.undo_stack.pop())
        self.toast("↶ 되돌렸어요   (다시 하려면 Ctrl+Y)")
        return "break"

    def redo(self, _e=None):
        if not self.redo_stack:
            self.toast("다시 실행할 작업이 없어요")
            return "break"
        self.undo_stack.append(self._last)
        self.apply_state(self.redo_stack.pop())
        self.toast("↷ 다시 실행했어요")
        return "break"

    def toast(self, text, ms=1600):
        """창 아래쪽에 잠깐 뜨는 안내"""
        try:
            if getattr(self, "_toast_lbl", None) is None or not self._toast_lbl.winfo_exists():
                self._toast_lbl = tk.Label(self.root, bg=TOAST_BG, fg=TOAST_FG,
                                           font=(FONT, 9), padx=10, pady=4)
            self._toast_lbl.config(text=text, bg=TOAST_BG, fg=TOAST_FG)
            self._toast_lbl.place(relx=0.5, rely=1.0, anchor="s", y=-34)
            self._toast_lbl.lift()
            if self._toast_job:
                self.root.after_cancel(self._toast_job)
            self._toast_job = self.root.after(ms, self._toast_lbl.place_forget)
        except tk.TclError:
            pass

    def data_changed(self, keep_scroll=True):
        """내용이 바뀌면 호출 — 되돌리기 기록 · 저장 후 화면 새로 그림"""
        self.record()
        self.store.save()
        self.refresh_combo()
        self.render(keep_scroll)

    def refresh_combo(self):
        names = [c["name"] for c in self.store.cats]
        self.combo["values"] = names
        self.combo.set(ADD_TEXT)

    def unique_name(self, name):
        used = {t["name"] for t in self.store.tasks}
        if name not in used:
            return name
        n = 2
        while f"{name} {n}" in used:
            n += 1
        return f"{name} {n}"

    def on_add(self, _e=None):
        """[＋ 체크리스트 추가]에서 원본을 고르면 복사본을 아래에 추가"""
        i = self.combo.current()
        self.combo.set(ADD_TEXT)
        self.combo.selection_clear()
        if not (0 <= i < len(self.store.cats)):
            return
        tpl = self.store.cats[i]
        dlg = InputDialog(self.root, "체크리스트 추가",
                          f"이름  (예: 1톤 {tpl['name']})  — 그대로 두려면 Enter",
                          self.unique_name(tpl["name"]))
        if dlg.result is None:
            return
        self.store.tasks.append({
            "name": dlg.result,
            "template": tpl["name"],
            "items": [{"text": it["text"], "group": grp(it), "done": False}
                      for it in tpl.get("items", [])],
        })
        self.clear_search()
        self.view = "active"
        self.data_changed()
        self.root.after(50, lambda: self.area.canvas.yview_moveto(1.0))

    # ---------- 카드 안의 항목 고치기 (이 카드만 바뀌고 설정의 원본은 그대로)
    def add_task_item(self, task):
        items = task.setdefault("items", [])
        groups = [grp(it) for it in items]
        default = (self.last_group if self.last_group in groups
                   else (groups[0] if groups else DEFAULT_GROUPS[0]))
        dlg = InputDialog(self.root, "항목 추가",
                          f"'{task['name']}'에 추가할 내용  (원본은 안 바뀜)",
                          group=default, groups=groups)
        if dlg.result is None:
            return
        text, group = dlg.result
        self.last_group = group
        items.append({"text": text, "group": group, "done": False})
        task["collapsed"] = False
        self.data_changed()

    def edit_task_item(self, task, i):
        it = task["items"][i]
        dlg = InputDialog(self.root, "항목 수정", "내용  (이 카드만 바뀌고 원본은 안 바뀜)",
                          it["text"], group=grp(it),
                          groups=[grp(x) for x in task["items"]])
        if dlg.result is None:
            return
        it["text"], it["group"] = dlg.result
        self.data_changed()

    def delete_task_item(self, task, i):
        del task["items"][i]
        self.data_changed()
        self.toast("항목을 지웠어요   (되돌리려면 Ctrl+Z)")

    def move_task_item(self, task, i, d):
        """같은 구분 안에서 위/아래로"""
        items = task["items"]
        g = grp(items[i])
        j = i + d
        while 0 <= j < len(items) and grp(items[j]) != g:
            j += d
        if 0 <= j < len(items):
            items[i], items[j] = items[j], items[i]
            self.data_changed()

    def item_menu(self, e, task, i):
        """항목을 마우스 오른쪽 버튼으로 누르면 뜨는 메뉴"""
        m = tk.Menu(self.root, tearoff=0, bg=PANEL, fg=TEXT, font=(FONT, 10),
                    activebackground=ACCENT, activeforeground=ON_ACCENT, bd=1)
        m.add_command(label="✎  수정", command=lambda: self.edit_task_item(task, i))
        m.add_command(label="▲  위로", command=lambda: self.move_task_item(task, i, -1))
        m.add_command(label="▼  아래로", command=lambda: self.move_task_item(task, i, 1))
        m.add_separator()
        m.add_command(label="＋  항목 추가", command=lambda: self.add_task_item(task))
        m.add_separator()
        m.add_command(label="🗑  삭제", command=lambda: self.delete_task_item(task, i))
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()
        return "break"

    def toggle_card_edit(self, task):
        k = id(task)
        if k in self.edit_cards:
            self.edit_cards.discard(k)
        else:
            self.edit_cards.add(k)
            task["collapsed"] = False
        self.render()

    def rename_task(self, task):
        dlg = InputDialog(self.root, "이름 변경",
                          f"이름  (원본: {task.get('template', '-')} — 원본은 안 바뀜)",
                          task["name"])
        if dlg.result is None:
            return
        task["name"] = dlg.result
        self.data_changed()

    def delete_task(self, task):
        """다 체크한 것 → 완료 탭으로 옮김 / 덜 한 것 → 물어보고 완전히 삭제"""
        d, t = progress(task)
        if t and d == t:
            self.archive([task])
            return
        if t and d < t:
            if not messagebox.askyesno(
                    APP_TITLE, f"'{task['name']}'에 체크 안 한 항목이 {t - d}개 있습니다.\n\n"
                               "완료 탭으로 가지 않고 완전히 삭제됩니다.\n그래도 지울까요?",
                    parent=self.root):
                return
        self.store.tasks.remove(task)
        self.data_changed()

    def archive(self, tasks):
        """진행중 → 완료 탭으로 옮기기 (완료 시각 기록)"""
        now = time.time()
        for task in tasks:
            self.store.tasks.remove(task)
            task.pop("collapsed", None)
            task["finished"] = now
            self.store.history.insert(0, task)
        self.data_changed()

    def restore_task(self, task):
        """완료 탭 → 다시 진행중으로"""
        self.store.history.remove(task)
        task.pop("finished", None)
        self.store.tasks.append(task)
        self.data_changed()

    def delete_history(self, task):
        if messagebox.askyesno(APP_TITLE, f"'{task['name']}' 기록을 완전히 삭제할까요?\n"
                                          "삭제하면 되돌릴 수 없습니다.", parent=self.root):
            self.store.history.remove(task)
            self.data_changed()

    def clear_history(self):
        n = len(self.store.history)
        if not n:
            return
        if messagebox.askyesno(APP_TITLE, f"완료 기록 {n}개를 모두 삭제할까요?\n"
                                          "삭제하면 되돌릴 수 없습니다.", parent=self.root):
            self.store.history.clear()
            self.hist_open.clear()
            self.data_changed(keep_scroll=False)

    def toggle_hist(self, task):
        k = id(task)
        self.hist_open.symmetric_difference_update({k})
        self.render()

    def set_view(self, key):
        if self.view == key and not self.searching():
            return
        self.view = key
        self.clear_search()
        self.render(keep_scroll=False)

    def fold_all(self, collapse):
        """모든 카드 접기(True) / 펼치기(False)"""
        if self.view == "done":
            self.hist_open = set() if collapse else {id(t) for t in self.store.history}
            self.render()
            return
        changed = False
        for t in self.store.tasks:
            if bool(t.get("collapsed")) != collapse:
                t["collapsed"] = collapse
                changed = True
        if changed:
            self.data_changed(keep_scroll=False)

    def update_fold_bar(self):
        """검색 중이거나 카드가 없으면 숨김"""
        items = self.store.history if self.view == "done" else self.store.tasks
        show = bool(items) and not self.searching()
        try:
            if show and not self.fold_bar.winfo_manager():
                self.fold_bar.pack(fill="x", padx=8, pady=(2, 0), before=self.area.frame)
            elif not show and self.fold_bar.winfo_manager():
                self.fold_bar.pack_forget()
        except (tk.TclError, AttributeError):
            pass

    def update_tabs(self):
        self.update_fold_bar()
        counts = {"active": len(self.store.tasks), "done": len(self.store.history)}
        names = {"active": "진행중", "done": "완료"}
        for k, lb in self.tab_lbls.items():
            on = self.view == k and not self.searching()
            lb.config(text=f"{names[k]}  {counts[k]}",
                      bg=NOTE_HEAD_DARK if on else CHIP_BG,
                      fg=NOTE_TEXT if on else NOTE_MUTED)
        if self.view == "done":
            self.foot_btn.config(text="🗑 기록 모두 비우기", command=self.clear_history)
        else:
            self.foot_btn.config(text="✔ 다 끝난 것 완료로", command=self.clear_done)

    def set_priority(self, task, key):
        """같은 색을 다시 누르면 해제"""
        if task.get("priority") == key:
            task.pop("priority", None)
        else:
            task["priority"] = key
        self.data_changed()

    def toggle_collapse(self, task):
        task["collapsed"] = not task.get("collapsed")
        self.data_changed()

    def clear_done(self):
        done = [t for t in self.store.tasks
                if progress(t)[1] and progress(t)[0] == progress(t)[1]]
        if not done:
            messagebox.showinfo(APP_TITLE, "다 체크한 체크리스트가 없습니다.",
                                parent=self.root)
            return
        self.archive(done)

    def toggle(self, task, i, var):
        task["items"][i]["done"] = bool(var.get())
        self.data_changed()

    def templates_changed(self):
        """설정 창에서 원본이 바뀌면 호출 (메모에 이미 추가된 것은 그대로)"""
        self.record()
        self.store.save()
        self.refresh_combo()
        if not self.store.tasks:
            self.render()

    # ------------------------------------------------ 컴퓨터 켜면 자동 실행
    def autostart_on(self):
        return bool(self.store.settings.get("autostart", True))

    def set_autostart(self, on):
        self.store.settings["autostart"] = bool(on)
        self.store.save()
        ok = apply_autostart(bool(on))
        if ok:
            self.toast("컴퓨터를 켜면 자동으로 실행돼요" if on else "자동 실행을 껐어요", 2200)
        else:
            self.toast("자동 실행 설정을 바꾸지 못했어요", 2200)

    def open_settings(self, tab=None):
        if self.settings_win is not None and self.settings_win.winfo_exists():
            self.settings_win.deiconify()
            self.settings_win.lift()
            self.settings_win.focus_force()
        else:
            self.settings_win = SettingsWindow(self)
        if tab:
            self.settings_win.show_tab(tab)

    # ------------------------------------------------ 폰 · 웹 연동
    CLOUD_TEXT = {"off": ("☁ 연동 꺼짐", "muted"), "connecting": ("☁ 연결 중…", "muted"),
                  "ok": ("☁ 연동됨", "ok"), "saving": ("☁ 저장 중…", "muted"),
                  "offline": ("☁ 오프라인", "bad"), "error": ("☁ 연동 오류", "bad")}

    def _cloud_poll(self):
        try:
            self.cloud.poll()
        except Exception:
            log_error(traceback.format_exc())
        self.root.after(300, self._cloud_poll)

    def cloud_desc(self):
        c = self.cloud
        when = time.strftime("%H:%M:%S", time.localtime(c.last_ok)) if c.last_ok else "-"
        return {"off": "연동이 꺼져 있어요. 누르면 설정에서 켤 수 있어요.",
                "connecting": "연결하는 중이에요…",
                "ok": f"폰 · 웹과 연동 중이에요 (마지막 확인 {when})",
                "saving": "바뀐 내용을 올리는 중이에요…",
                "offline": f"인터넷이 안 돼요. 바뀐 내용은 PC에 저장해 뒀다가 연결되면 올려요.\n(마지막 확인 {when})",
                "error": f"연동 중 문제가 생겼어요: {c.err}"}.get(c.state, "")

    def cloud_tip(self):
        return self.cloud_desc()

    def update_cloud_ui(self):
        text, kind = self.CLOUD_TEXT.get(self.cloud.state, ("", "muted"))
        color = {"ok": OK_GREEN, "bad": DANGER}.get(kind, NOTE_MUTED)
        try:
            self.cloud_lbl.config(text=text, fg=color)
        except (tk.TclError, AttributeError):
            pass
        sw = self.settings_win
        if sw is not None and sw.winfo_exists() and getattr(sw, "cur_tab", None) == "cloud":
            sw.refresh_cloud(full=False)

    def apply_remote(self, docs):
        """폰·웹에서 바뀐 내용을 PC에 반영"""
        apply_remote_to_store(self.store, docs)
        self._last = self.snapshot()          # 남의 변경은 되돌리기 대상에서 뺌
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.store.save()
        self.refresh_combo()
        self.render()
        sw = self.settings_win
        if sw is not None and sw.winfo_exists():
            sw.refresh()

    def _dlg_parent(self):
        sw = self.settings_win
        return sw if sw is not None and sw.winfo_exists() else self.root

    def cloud_connect(self, code):
        if len("".join(code.split())) < 6:
            messagebox.showinfo(APP_TITLE, "현장 코드는 6글자 이상이에요.\n폰·웹에서 쓰는 코드를 똑같이 넣어 주세요.",
                                parent=self._dlg_parent())
            return
        self.cloud.state = "connecting"
        self.update_cloud_ui()
        self.cloud.connect_async(code.strip())

    def on_cloud_connect(self, ok, info, docs):
        parent = self._dlg_parent()
        if not ok:
            self.cloud.state = "off"
            self.update_cloud_ui()
            messagebox.showerror(APP_TITLE, f"연결하지 못했어요.\n\n{info}", parent=parent)
            return
        cfg = info
        if docs:
            ncat = sum(1 for (c, _) in docs if c == "templates")
            nact = sum(1 for (c, _), d in docs.items() if c == "tasks" and d["status"] != "done")
            ndone = sum(1 for (c, _), d in docs.items() if c == "tasks" and d["status"] == "done")
            if not messagebox.askyesno(
                    APP_TITLE, "웹(폰)에 이미 체크리스트가 있어요.\n"
                               f"· 원본 {ncat}개 · 진행중 {nact}개 · 완료 {ndone}개\n\n"
                               "이 PC를 웹 내용으로 맞춰서 연동할까요?\n"
                               "(지금 PC 내용은 백업 파일로 따로 저장해 둬요)", parent=parent):
                self.cloud.state = "off"
                self.update_cloud_ui()
                return
            try:  # 지금 PC 내용 백업
                shutil.copy2(DATA_FILE, os.path.join(REC_DIR, time.strftime("checklist_data_백업_%Y%m%d_%H%M%S.json")))
            except OSError:
                pass
            self.cloud.cfg = cfg
            self.store.settings["cloud"] = cfg
            self.cloud.base = {k: dumps(d) for k, d in docs.items()}
            self.cloud.pending_put, self.cloud.pending_del = {}, set()
            self.apply_remote(docs)
        else:  # 웹이 비어 있으면 PC 내용을 올림
            self.cloud.cfg = cfg
            self.store.settings["cloud"] = cfg
            self.cloud.base = {}
            self.store.save()
        self.cloud.start()
        self.update_cloud_ui()
        sw = self.settings_win
        if sw is not None and sw.winfo_exists():
            sw.refresh_cloud()
        self.toast("☁ 폰 · 웹과 연동됐어요")

    def cloud_disconnect(self):
        if not messagebox.askyesno(APP_TITLE, "폰 · 웹 연동을 끊을까요?\n"
                                              "PC에 있는 내용은 그대로 남아요.", parent=self._dlg_parent()):
            return
        self.cloud.stop()
        self.store.settings.pop("cloud", None)
        self.store.settings.pop("cloud_pending", None)
        self.store.save()
        self.update_cloud_ui()
        sw = self.settings_win
        if sw is not None and sw.winfo_exists():
            sw.refresh_cloud()

    # ------------------------------------------------ 검색
    def searching(self):
        return bool(self.qvar.get().strip())

    def build_search(self, parent):
        """돋보기 + 입력칸 + 지우기(✕) 로 된 검색창"""
        bg = INPUT_BG
        f = tk.Frame(parent, bg=bg, highlightthickness=1,
                     highlightbackground=NOTE_BORDER, highlightcolor=ACCENT)
        tk.Label(f, text="🔍", bg=bg, fg=MUTED, font=(FONT, 9)).pack(
            side="left", padx=(6, 0))
        clr = tk.Label(f, text="✕", bg=bg, fg=MUTED, cursor="hand2",
                       font=(FONT, 9), padx=6)
        clr.pack(side="right")
        clr.bind("<Button-1>", lambda e: self.clear_search(render=True, focus=True))
        e = tk.Entry(f, highlightthickness=0, textvariable=self.qvar, relief="flat", bd=0, bg=bg,
                     fg=TEXT, insertbackground=TEXT, font=(FONT, 10))
        e.pack(side="left", fill="x", expand=True, padx=(4, 0), ipady=3)
        hint = tk.Label(e, text="PC 문서 검색  (Ctrl+F)", bg=bg, fg=HINT,
                        font=(FONT, 9), cursor="xterm")
        hint.bind("<Button-1>", lambda ev: self.focus_search())
        # 테두리 없는 메모 창에서도 글자 입력이 되도록 강제로 포커스
        e.bind("<Button-1>", lambda ev: self.root.focus_force() or e.focus_set())
        e.bind("<Escape>", lambda ev: self.clear_search(render=True))
        e.bind("<Return>", lambda ev: self._do_search())
        e.bind("<FocusIn>", lambda ev: self.maybe_reindex())
        self.search_entry, self.search_hint, self.search_clear = e, hint, clr
        self._update_search_ui()
        return f

    def _update_search_ui(self):
        try:
            if self.searching():
                self.search_hint.place_forget()
                self.search_clear.pack(side="right")
            else:
                self.search_hint.place(x=0, rely=0.5, anchor="w")
                self.search_clear.pack_forget()
        except (tk.TclError, AttributeError):
            pass

    def _on_query(self, *_):
        self._update_search_ui()
        if self._quiet:
            return
        if self._search_job:
            self.root.after_cancel(self._search_job)
        self._search_job = self.root.after(150, self._do_search)

    def _do_search(self):
        self._search_job = None
        try:
            self.render(keep_scroll=False)
        except tk.TclError:
            pass

    def clear_search(self, render=False, focus=False):
        if self._search_job:
            self.root.after_cancel(self._search_job)
            self._search_job = None
        if self.searching():
            self._quiet = True
            self.qvar.set("")
            self._quiet = False
            if render:
                self.render(keep_scroll=False)
        if focus:
            self.focus_search()

    def focus_search(self, _e=None):
        e = getattr(self, "search_entry", None)
        try:
            if e is None or not e.winfo_exists():
                return
            self.root.focus_force()
            e.focus_set()
            e.select_range(0, "end")
            e.icursor("end")
        except tk.TclError:
            pass
        return "break"

    # ------------------------------------------------ 여러 열 배치
    def col_min(self):
        """한 열의 최소 너비(px) — 창이 이 너비의 2배를 넘으면 2열, 3배면 3열"""
        try:
            scale = self.root.winfo_fpixels("1i") / 96.0
        except tk.TclError:
            scale = 1.0
        return int(230 * scale)

    def calc_ncol(self, w=None):
        try:
            w = w or self.area.canvas.winfo_width()
        except (tk.TclError, AttributeError):
            return 1
        if w <= 1:
            w = self.root.winfo_width()
        n = max(1, int(w // self.col_min()))
        return max(1, min(n, self._nblocks or 1))

    def layout_blocks(self, parent, blocks):
        """blocks: [(예상 줄 수, 그리는 함수(열 프레임))]
           순서대로 가장 짧은 열에 넣어 빈 곳 없이 채움"""
        self._nblocks = len(blocks)
        n = self.calc_ncol()
        self._ncol = n
        grid = tk.Frame(parent, bg=NOTE_BG)
        grid.pack(fill="x", anchor="n")
        cols, heights = [], [0] * n
        for j in range(n):
            f = tk.Frame(grid, bg=NOTE_BG)
            f.grid(row=0, column=j, sticky="new")
            grid.columnconfigure(j, weight=1, uniform="col")
            cols.append(f)
        for h, build in blocks:
            j = heights.index(min(heights))
            build(cols[j])
            heights[j] += h

    def on_area_resize(self, w):
        """크기가 바뀌는 동안은 기다렸다가, 멈추면 한 번만 다시 배치"""
        self._area_w = w
        if self._wrap_job:
            self.root.after_cancel(self._wrap_job)
        self._wrap_job = self.root.after(120, self._after_resize)

    def _after_resize(self):
        self._wrap_job = None
        if self.sizing:  # 아직 끄는 중이면 나중에
            self._wrap_job = self.root.after(150, self._after_resize)
            return
        w = getattr(self, "_area_w", None)
        try:
            if self.searching() and self.view_mode != "small":
                if self.gallery_cols(w) != self._gallery_cols:
                    self._relayout()
                return
            if self.calc_ncol(w) != self._ncol:
                self._relayout()
            else:
                self.update_wrap(w)
        except tk.TclError:
            pass

    def _relayout(self):
        self._relayout_job = None
        try:
            self.render()
        except tk.TclError:
            pass

    def update_wrap(self, width=None):
        try:
            w = width or self.area.canvas.winfo_width()
        except (tk.TclError, AttributeError):
            return
        if self.searching():
            wl = max(110, w - 80)
        else:
            wl = max(110, w / max(1, self._ncol) - 60)
        wl = int(wl)
        if width is not None and wl == self._last_wl:
            return  # 줄바꿈 폭이 그대로면 손대지 않음
        self._last_wl = wl
        for cb in self._cbs:
            try:
                cb.config(wraplength=max(80, int(wl) - getattr(cb, "_shrink", 0)))
            except tk.TclError:
                pass

    def card(self, col, done=False, color=None):
        f = tk.Frame(col, bg=NOTE_BG, highlightthickness=2 if color else 1,
                     highlightbackground=color or (DONE_BORDER if done else NOTE_CARD))
        f.pack(fill="x", padx=6, pady=(6, 2))
        return f

    def message(self, text, button=False):
        self._nblocks, self._ncol = 1, 1
        c = self.area.content
        tk.Label(c, text=text, bg=NOTE_BG, fg=NOTE_MUTED, font=(FONT, 10),
                 justify="center").pack(pady=(40, 10))
        if button:
            make_btn(c, "⚙  설정 열기", self.open_settings, "note").pack()

    # ------------------------------------------------ 그리기
    def render(self, keep_scroll=True):
        if self.sizing:  # 창을 끄는 중에는 그리지 않고 미뤄 둠
            p = self._pending_render
            self._pending_render = keep_scroll if p is None else (p and keep_scroll)
            return
        area = self.area
        y = area.canvas.yview()[0] if keep_scroll else 0
        area.clear()
        self._cbs = []
        self.update_tabs()
        if self.searching():
            self.render_files()
        elif self.view == "done":
            self.render_history()
        else:
            self.render_list()
        tk.Frame(area.content, bg=NOTE_BG, height=10).pack()
        self.update_wrap()
        area.finish(y)

    def task_block(self, task, idxs, search=False):
        """메모에 추가된 체크리스트 하나를 카드로 (idxs: 보여줄 항목 번호)"""
        items = task["items"]
        collapsed = task.get("collapsed") and not search
        editing = id(task) in self.edit_cards and not collapsed
        groups = list(dict.fromkeys(grp(items[i]) for i in idxs))

        def build(col):
            d, t = progress(task)
            done_all = t > 0 and d == t
            pri = task.get("priority")
            pcolor = PRIORITY[pri][1] if pri in PRIORITY else None
            # 카드 색: 중요도 색 → (없으면) 다 끝났으면 초록 → 기본
            ccolor = pcolor or (OK_GREEN if done_all else None)
            band = ccolor or NOTE_HEAD_DARK          # 제목줄 색띠
            on = ccolor is not None
            hfg = "#ffffff" if on else NOTE_TEXT     # 색띠 위 글자
            ifg = "#ffffff" if on else NOTE_MUTED    # 색띠 위 아이콘
            hover = "#fff3c4" if on else ACCENT
            box = self.card(col, done_all, ccolor)   # 테두리도 같은 색
            h = tk.Frame(box, bg=band)
            h.pack(fill="x")

            def icon(text, cmd, fg=None, side="left"):
                lb = tk.Label(h, text=text, bg=band, fg=fg or ifg, cursor="hand2",
                              font=(FONT, 10, "bold"), padx=3, pady=4)
                lb.pack(side=side)
                lb.bind("<Button-1>", lambda e: cmd())
                lb.bind("<Enter>", lambda e: lb.config(fg=hover))
                lb.bind("<Leave>", lambda e: lb.config(fg=fg or ifg))
                return lb

            if not search:
                Tip(icon("▸" if collapsed else "▾", lambda: self.toggle_collapse(task)),
                    "펼치기" if collapsed else "접기")
            else:
                tk.Frame(h, bg=band, width=6).pack(side="left")
            name = tk.Label(h, text=("✔ " if done_all else "") + task["name"], bg=band,
                            fg=hfg, font=(FONT, 10, "bold"), cursor="hand2", anchor="w",
                            pady=4)
            name.pack(side="left")
            name.bind("<Double-Button-1>", lambda e: self.rename_task(task))
            # 중요도 고르기: 빨강 · 주황 · 초록 (작은 칸 안에, 누른 색이 진하게)
            pf = tk.Frame(h, bg=INPUT_BG, padx=3)
            pf.pack(side="left", padx=(6, 0))
            for key, (label, full, light) in PRIORITY.items():
                dot = tk.Label(pf, text="●", bg=INPUT_BG, cursor="hand2",
                               fg=full if pri == key else light,
                               font=(FONT, 11 if pri == key else 9), padx=1)
                dot.pack(side="left")
                dot.bind("<Button-1>", lambda e, k=key: self.set_priority(task, k))
                dot.bind("<Enter>", lambda e, w=dot, c=full: w.config(fg=c))
                dot.bind("<Leave>", lambda e, w=dot, c=full, l=light, k=key:
                         w.config(fg=c if task.get("priority") == k else l))
                Tip(dot, lambda k=key, lb=label: f"중요도: {lb}  (다시 누르면 해제)"
                    if task.get("priority") == k else f"중요도: {lb}")
            x = icon("✕", lambda: self.delete_task(task), side="right")
            Tip(x, lambda: "완료 탭으로 보내기" if progress(task)[1] and
                progress(task)[0] == progress(task)[1] else "삭제  (다 체크하면 완료로 이동)")
            ed = icon("✔" if editing else "✎", lambda: self.toggle_card_edit(task),
                      side="right", fg=(hfg if on else ACCENT) if editing else None)
            Tip(ed, "편집 끝내기" if editing else "편집  (카드 이름·항목 이름 고치기)")
            Tip(icon("＋", lambda: self.add_task_item(task), side="right"), "항목 추가")

            # 진행 막대 + 남은 개수 (펼쳤을 때 / 접었을 때 모두)
            if t:
                pr = tk.Frame(box, bg=NOTE_BG)
                pr.pack(fill="x", padx=10, pady=(6, 0))
                trough = tk.Frame(pr, bg=CHIP_BG, height=6)
                trough.pack(fill="x")
                if d:
                    tk.Frame(trough, bg=ccolor or ACCENT).place(
                        x=0, y=0, relheight=1, relwidth=d / t)
                msg = "✔ 모두 완료" if done_all else f"남은 항목 {t - d}개"
                tk.Label(pr, text=f"{msg} · {d}/{t}", bg=NOTE_BG,
                         fg=OK_GREEN if done_all else NOTE_MUTED,
                         font=(FONT, 8, "bold" if done_all else "normal"),
                         anchor="e").pack(fill="x")

            if editing:  # 편집 모드 안내 줄
                bar = tk.Frame(box, bg=NOTE_BG)
                bar.pack(fill="x", padx=12, pady=(0, 2))
                rn = tk.Label(bar, text="✎ 카드 이름 바꾸기", bg=NOTE_BG, fg=ACCENT,
                              font=(FONT, 9, "underline"), cursor="hand2")
                rn.pack(side="left")
                rn.bind("<Button-1>", lambda e: self.rename_task(task))
                tk.Label(bar, text="  · 항목 옆 ✎로 이름 수정", bg=NOTE_BG, fg=NOTE_MUTED,
                         font=(FONT, 8)).pack(side="left")

            if not collapsed:
                if not items:
                    tk.Label(box, text="(항목 없음)", bg=NOTE_BG, fg=NOTE_MUTED,
                             font=(FONT, 8)).pack(anchor="w", padx=12)
                for g in groups:
                    gi = [i for i in idxs if grp(items[i]) == g]
                    tk.Label(box, text=g, bg=NOTE_BG,
                             fg=NOTE_GROUP, font=(FONT, 8, "bold")).pack(
                        anchor="w", padx=12, pady=(4, 0))
                    for i in gi:
                        self.make_row(box, task, i, tight=True, editing=editing)
            tk.Frame(box, bg=NOTE_BG, height=4).pack()

        rows = 3 if collapsed else 3 + len(idxs) + len(groups) + (1 if editing else 0)
        return (rows, build)

    def render_list(self):
        c = self.area.content
        tasks = self.store.tasks
        d = sum(progress(t)[0] for t in tasks)
        tt = sum(progress(t)[1] for t in tasks)

        if not self.store.cats and not tasks:
            self.message("만들어 둔 체크리스트가 없습니다.\n\n"
                         "⚙ 설정에서 체크리스트를 만든 뒤\n"
                         f"위쪽 [{ADD_TEXT}]로 꺼내 쓰세요.", button=True)
            return
        if not tasks:
            self.message(f"위쪽 [{ADD_TEXT}]를 눌러\n할 체크리스트를 골라 주세요.\n\n"
                         "같은 체크리스트도 여러 번 추가할 수 있어요.\n"
                         "(예: 1톤 장비계획서, 2톤 장비계획서)")
            return
        if tt and d == tt:
            tk.Label(c, text="🎉 모두 완료!  ✕를 누르면 완료 탭으로 옮겨져요",
                     bg=NOTE_BG, fg=OK_GREEN, font=(FONT, 9, "bold"),
                     anchor="w", justify="left").pack(fill="x", padx=10, pady=(6, 0))

        # 중요도 순서로 자동 배치: 빨강 → 주황 → 초록 → 없음 (같은 색은 추가한 순서)
        rank = {"red": 0, "orange": 1, "green": 2}
        ordered = sorted(tasks, key=lambda t: rank.get(t.get("priority"), 3))
        self.layout_blocks(c, [self.task_block(t, group_order(t["items"]))
                               for t in ordered])

    def history_block(self, task):
        """완료 탭 카드: 이름 · 완료 날짜 · ↩ 되돌리기 · 🗑 삭제 (▸ 누르면 항목 보기)"""
        items = task.get("items", [])
        opened = id(task) in self.hist_open
        order = group_order(items)
        groups = list(dict.fromkeys(grp(items[i]) for i in order))

        def build(col):
            pri = task.get("priority")
            pcolor = PRIORITY[pri][1] if pri in PRIORITY else None
            band = pcolor or NOTE_HEAD_DARK           # 진행중 카드와 같은 색띠
            ifg = "#ffffff" if pcolor else NOTE_MUTED
            box = self.card(col, False, pcolor)
            h = tk.Frame(box, bg=band)
            h.pack(fill="x")

            def icon(text, cmd, side="left", hover=None):
                hv = "#fff3c4" if pcolor else (hover or ACCENT)
                lb = tk.Label(h, text=text, bg=band, fg=ifg, cursor="hand2",
                              font=(FONT, 10, "bold"), padx=3, pady=4)
                lb.pack(side=side)
                lb.bind("<Button-1>", lambda e: cmd())
                lb.bind("<Enter>", lambda e: lb.config(fg=hv))
                lb.bind("<Leave>", lambda e: lb.config(fg=ifg))
                return lb

            Tip(icon("▾" if opened else "▸", lambda: self.toggle_hist(task)),
                "항목 접기" if opened else "체크했던 항목 보기")
            name = tk.Label(h, text=task["name"], bg=band,
                            fg="#ffffff" if pcolor else NOTE_TEXT, font=(FONT, 10, "bold"),
                            cursor="hand2", anchor="w", pady=4)
            name.pack(side="left")
            name.bind("<Button-1>", lambda e: self.toggle_hist(task))
            Tip(icon("🗑", lambda: self.delete_history(task), side="right", hover=DANGER),
                "기록 삭제")
            Tip(icon("↩", lambda: self.restore_task(task), side="right"), "다시 진행중으로")

            fin = task.get("finished")
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(fin)) if fin else "-"
            tk.Label(box, text=f"✔ {when} 완료", bg=NOTE_BG, fg=OK_GREEN,
                     font=(FONT, 8), anchor="w").pack(fill="x", padx=12, pady=(4, 2))

            if opened:
                for g in groups:
                    tk.Label(box, text=g, bg=NOTE_BG, fg=NOTE_GROUP,
                             font=(FONT, 8, "bold")).pack(anchor="w", padx=12, pady=(4, 0))
                    for i in order:
                        it = items[i]
                        if grp(it) != g:
                            continue
                        done = it.get("done")
                        off, on = self.check_imgs()
                        lb = tk.Label(box, text="  " + it["text"], image=on if done else off,
                                      compound="left", bg=NOTE_BG,
                                      fg=NOTE_TEXT if done else DANGER,
                                      font=(FONT, 9), anchor="w", justify="left", pady=1)
                        lb.pack(fill="x", padx=(16, 6))
                        self._cbs.append(lb)
            tk.Frame(box, bg=NOTE_BG, height=4).pack()

        rows = 3 + (len(order) + len(groups) if opened else 0)
        return (rows, build)

    def render_history(self):
        c = self.area.content
        hist = self.store.history
        if not hist:
            self.message("완료된 체크리스트가 없습니다.\n\n"
                         "진행중 탭에서 다 체크한 체크리스트의\n"
                         "✕를 누르면 여기로 옮겨져요.")
            return
        tk.Label(c, text="↩ 다시 진행중으로   🗑 기록 삭제   ▸ 항목 보기",
                 bg=NOTE_BG, fg=NOTE_MUTED, font=(FONT, 8), anchor="w").pack(
            fill="x", padx=10, pady=(6, 0))
        self.layout_blocks(c, [self.history_block(t) for t in hist])

    # ------------------------------------------------ PC 문서 검색
    def search_dirs(self):
        d = self.store.settings.get("search_dirs")
        return d if isinstance(d, list) and d else default_search_dirs()

    def set_search_dirs(self, dirs):
        """설정 창에서 폴더를 바꾸면 호출 (None = 기본값)"""
        if dirs:
            self.store.settings["search_dirs"] = dirs
        else:
            self.store.settings.pop("search_dirs", None)
        self.store.save()
        self.reindex(keep_old=False)

    def reindex(self, keep_old=True, force_net=False):
        self.indexer.start(self.search_dirs(), keep_old, force_net)
        if not self._polling:
            self._poll_index()

    def maybe_reindex(self):
        """검색창을 누를 때 목록이 2분 넘게 묵었으면 새로 고침"""
        ix = self.indexer
        if not ix.running and ix.updated and time.time() - ix.updated > 120:
            self.reindex()

    def _periodic_reindex(self):
        if not self.indexer.running:
            self.reindex()
        self.root.after(10 * 60 * 1000, self._periodic_reindex)

    def _poll_index(self):
        self._polling = True
        ix = self.indexer
        try:
            # 처음 만드는 중이면 찾는 대로 보여주고, 다 만들면 한 번 더 보여줌
            if self.searching() and (ix.files is None or not ix.running):
                self.render()
            sw = self.settings_win
            if sw is not None and sw.winfo_exists():
                sw.update_index_status()
        except tk.TclError:
            pass
        if ix.running:
            self.root.after(1000, self._poll_index)
        else:
            self._polling = False

    def index_status(self):
        ix = self.indexer
        if ix.running and ix.files is None:
            return f"PC 문서 목록 만드는 중… {ix.count():,}개 (찾는 대로 보여요)"
        if ix.running:
            return f"파일 {ix.count():,}개 · 목록 새로 고치는 중…"
        when = time.strftime("%H:%M", time.localtime(ix.updated)) if ix.updated else "-"
        return f"파일 {ix.count():,}개에서 찾음 · {when} 기준"

    def set_ftype(self, key):
        self.ftype = key
        self.render(keep_scroll=False)

    def render_files(self):
        c = self.area.content
        self._nblocks, self._ncol = 1, 1
        raw = self.qvar.get().strip()
        res, counts = self.indexer.search(raw, self.ftype)
        total = sum(counts.values())

        # 종류 고르기 (찾은 것이 있는 종류만)
        bar = tk.Frame(c, bg=NOTE_BG)
        bar.pack(fill="x", padx=8, pady=(6, 2))
        for key, label, _ in TYPE_INFO:
            cnt = total if key == "all" else counts.get(key, 0)
            on = self.ftype == key
            if key != "all" and cnt == 0 and not on:
                continue
            chip = tk.Label(bar, text=f"{label} {cnt}",
                            bg=NOTE_HEAD_DARK if on else CHIP_BG, fg=NOTE_TEXT,
                            font=(FONT, 8, "bold" if on else "normal"),
                            padx=6, pady=1, cursor="hand2")
            chip.pack(side="left", padx=(0, 4))
            chip.bind("<Button-1>", lambda e, k=key: self.set_ftype(k))

        # 보기: 큰 아이콘 / 보통 아이콘 / 작은 아이콘
        vb = tk.Frame(c, bg=NOTE_BG)
        vb.pack(fill="x", padx=8, pady=(2, 2))
        tk.Label(vb, text="보기", bg=NOTE_BG, fg=NOTE_MUTED,
                 font=(FONT, 8)).pack(side="left", padx=(2, 4))
        for key, label, tip in (("large", "큰 아이콘", "사진을 크게 미리보기"),
                                ("medium", "보통 아이콘", "사진을 보통 크기로 미리보기"),
                                ("small", "작은 아이콘", "목록으로 보기 (미리보기 없음)")):
            on = self.view_mode == key
            chip = tk.Label(vb, text=label, bg=NOTE_HEAD_DARK if on else CHIP_BG,
                            fg=NOTE_TEXT if on else NOTE_MUTED,
                            font=(FONT, 8, "bold" if on else "normal"),
                            padx=6, pady=1, cursor="hand2")
            chip.pack(side="left", padx=(0, 3))
            chip.bind("<Button-1>", lambda e, k=key: self.set_view_mode(k))
            Tip(chip, tip)

        tk.Label(c, text=self.index_status(), bg=NOTE_BG, fg=NOTE_MUTED,
                 font=(FONT, 8), anchor="w").pack(fill="x", padx=10, pady=(0, 4))

        if not res:
            msg = f"'{raw}' 이름의 파일이 없습니다."
            if self.indexer.running and self.indexer.files is None:
                msg += "\n\n아직 목록을 만드는 중이에요. 잠시만 기다려 주세요."
            else:
                msg += "\n\n다른 폴더에 있다면\n⚙ 설정 → PC 문서 검색에서 폴더를 추가하세요."
            tk.Label(c, text=msg, bg=NOTE_BG, fg=NOTE_MUTED, font=(FONT, 10),
                     justify="center").pack(pady=(30, 10))
            return

        LIMIT = 100
        if self.view_mode != "small":
            self.render_gallery(c, res[:LIMIT])
        else:
            for f in res[:LIMIT]:
                self.file_row(c, f)
        if len(res) > LIMIT:
            tk.Label(c, text=f"… 외 {len(res) - LIMIT:,}개 — 검색어를 더 자세히 써 보세요",
                     bg=NOTE_BG, fg=NOTE_MUTED, font=(FONT, 8)).pack(pady=6)

    # ---------- 파일 형식 아이콘
    def _prefetch_icons(self):
        """(별도 스레드) 찾는 파일 종류마다 프로그램 아이콘을 PNG로 꺼내 둠"""
        small, big = {}, {}
        if IS_WIN:
            try:
                import ctypes
                ctypes.WinDLL("ole32").CoInitialize(None)
            except Exception:
                pass
            for ext in EXT_TYPES:
                small[ext] = shell_icon_png(ext)
                big[ext] = shell_big_icon_png(ext)
        self._icon_png = (small, big)

    def _icons_poll(self):
        """아이콘이 준비되면 화면용 그림으로 바꾸고, 검색 중이면 다시 그림"""
        if self._icon_png is None:
            self.root.after(300, self._icons_poll)
            return
        if not isinstance(self._icon_png, tuple):
            return
        small, big = self._icon_png
        for ext, png in small.items():
            img = None
            if png:
                try:
                    img = tk.PhotoImage(master=self.root, data=base64.b64encode(png))
                except tk.TclError:
                    img = None
            self._icon_cache[ext] = img
        self._icon_big_png = big
        self._icon_png = {}
        if self.searching():
            self.render()

    def check_imgs(self):
        """(안 됨, 됨) 체크칸 그림 — 체크되면 칸만 초록색"""
        theme = self.store.settings.get("theme", "light")
        try:
            scale = self.root.winfo_fpixels("1i") / 96.0
        except tk.TclError:
            scale = 1.0
        n = max(14, int(16 * scale))
        key = ("check2", theme, n)
        if key not in self._icon_cache:
            # 체크 전 테두리 = 글자와 같은 색 (다크 모드면 흰색)
            off = checkbox_png(n, False, NOTE_BG, NOTE_TEXT, "#ffffff")
            on = checkbox_png(n, True, OK_GREEN, OK_GREEN, "#ffffff")
            self._icon_cache[key] = (
                tk.PhotoImage(master=self.root, data=base64.b64encode(off)),
                tk.PhotoImage(master=self.root, data=base64.b64encode(on)))
        return self._icon_cache[key]

    def file_icon(self, path):
        """준비된 프로그램 아이콘 (아직이면 None → 그림 문자로 표시)"""
        return self._icon_cache.get(os.path.splitext(path)[1].lower())

    def big_icon(self, path, px):
        """큰/보통 아이콘 보기에서 쓸 프로그램 아이콘 (px 크기 안으로)"""
        ext = os.path.splitext(path)[1].lower()
        key = ("big", ext, px)
        if key in self._icon_cache:
            return self._icon_cache[key]
        src = self._icon_big_png.get(ext)
        photo = None
        if src:
            try:
                from PIL import Image, ImageTk
                im = Image.open(io.BytesIO(src))
                if max(im.size) > px:
                    im.thumbnail((px, px), Image.LANCZOS)
                photo = ImageTk.PhotoImage(im, master=self.root)
            except ImportError:
                try:
                    photo = tk.PhotoImage(master=self.root, data=base64.b64encode(src))
                    f = -(-max(photo.width(), photo.height()) // px)
                    if f > 1:
                        photo = photo.subsample(f)
                except tk.TclError:
                    photo = None
            except Exception:
                photo = None
        if photo is None:  # 큰 아이콘이 없으면 작은 아이콘을 키워서
            small = self.file_icon(path)
            if small is not None:
                f = max(1, px // max(1, small.width()) // 2)
                photo = small.zoom(f) if f > 1 else small
        self._icon_cache[key] = photo
        return photo

    def set_view_mode(self, mode):
        self.view_mode = mode
        self.store.settings["view"] = mode
        self.store.save()
        self.render(keep_scroll=False)

    # ---------- 이미지 미리보기 (이미지 버튼을 눌렀을 때만)
    def thumb_px(self):
        """큰 아이콘 = 190, 보통 아이콘 = 110 (화면 배율 반영)"""
        try:
            scale = self.root.winfo_fpixels("1i") / 96.0
        except tk.TclError:
            scale = 1.0
        return int((190 if self.view_mode == "large" else 110) * scale)

    def gallery_cols(self, w=None):
        T = self.thumb_px()
        try:
            w = w or self.area.canvas.winfo_width()
        except (tk.TclError, AttributeError):
            w = 0
        if w <= 1:
            w = self.root.winfo_width()
        return max(1, int((w - 12) // (T + 20)))

    def blank_img(self, T):
        key = ("blank", T)
        if key not in self._icon_cache:
            self._icon_cache[key] = tk.PhotoImage(master=self.root, width=T, height=T)
        return self._icon_cache[key]

    def make_thumb(self, path, mtime, T):
        key = (path, mtime, T)
        if key in self._thumb_cache:
            self._thumb_cache.move_to_end(key)
            return self._thumb_cache[key]
        photo = None
        try:
            from PIL import Image, ImageOps, ImageTk
            with Image.open(path) as im:
                im.draft("RGB", (T * 2, T * 2))  # 큰 JPG를 빨리 줄여 읽기
                im = ImageOps.exif_transpose(im)  # 휴대폰 사진 회전 맞추기
                im.thumbnail((T, T))
                if im.mode not in ("RGB", "RGBA"):
                    im = im.convert("RGBA")
                photo = ImageTk.PhotoImage(im, master=self.root)
        except ImportError:  # Pillow 없으면 PNG만 (거칠게) 줄여서
            if path.lower().endswith(".png"):
                try:
                    p = tk.PhotoImage(master=self.root, file=path)
                    f = max(1, -(-max(p.width(), p.height()) // T))
                    photo = p.subsample(f)
                except tk.TclError:
                    photo = None
        except Exception:
            photo = None
        self._thumb_cache[key] = photo
        while len(self._thumb_cache) > 300:
            self._thumb_cache.popitem(last=False)
        return photo

    def render_gallery(self, c, res):
        T = self.thumb_px()
        cols = self.gallery_cols()
        self._gallery_cols = cols
        self._thumb_queue = []
        tk.Label(c, text="누르면 열려요 · 📂 폴더 열기", bg=NOTE_BG, fg=NOTE_MUTED,
                 font=(FONT, 8), anchor="w").pack(fill="x", padx=10)
        grid = tk.Frame(c, bg=NOTE_BG)
        grid.pack(fill="x", padx=6, pady=4)
        blank = self.blank_img(T)
        for k, f in enumerate(res):
            _, name, path, t, mtime, _ = f
            cell = tk.Frame(grid, bg=NOTE_BG, cursor="hand2", highlightthickness=1,
                            highlightbackground=NOTE_CARD)
            cell.grid(row=k // cols, column=k % cols, padx=3, pady=3, sticky="nsew")
            box = tk.Frame(cell, bg=CHIP_BG, width=T, height=T)  # 모든 칸 같은 크기
            box.pack(padx=4, pady=(4, 2))
            box.pack_propagate(False)
            pic = tk.Label(box, image=blank, bg=CHIP_BG, cursor="hand2", bd=0)
            pic.pack(expand=True)
            bot = tk.Frame(cell, bg=NOTE_BG)
            bot.pack(fill="x", padx=4, pady=(0, 4))
            short = name if len(name) <= 24 else name[:22] + "…"
            nm = tk.Label(bot, text=short, bg=NOTE_BG, fg=NOTE_TEXT, font=(FONT, 8),
                          wraplength=T - 20, justify="left", anchor="w", cursor="hand2")
            nm.pack(side="left", fill="x", expand=True)
            fb = tk.Label(bot, text="📂", bg=NOTE_BG, fg=NOTE_MUTED, font=(FONT, 9),
                          cursor="hand2")
            fb.pack(side="right", anchor="n")
            Tip(fb, "파일이 있는 폴더 열기")
            Tip(pic, f"{name}\n{os.path.dirname(path)}\n"
                     f"{time.strftime('%Y-%m-%d %H:%M', time.localtime(mtime))}")

            def do_open(_e=None, p=path):
                try:
                    open_path(p)
                except Exception as ex:
                    messagebox.showerror(APP_TITLE, f"파일을 열 수 없습니다.\n{p}\n\n{ex}",
                                         parent=self.root)

            def do_folder(_e=None, p=path):
                try:
                    open_folder(p)
                except Exception:
                    pass
                return "break"

            for w in (cell, box, pic, bot, nm):
                w.bind("<Button-1>", do_open)
                w.bind("<Enter>", lambda e, x=cell: x.config(highlightbackground=ACCENT), add="+")
                w.bind("<Leave>", lambda e, x=cell: x.config(highlightbackground=NOTE_CARD),
                       add="+")
            fb.bind("<Button-1>", do_folder)
            if t == "image":
                self._thumb_queue.append((pic, path, mtime, T))  # 사진은 미리보기
            else:  # 문서는 그 프로그램의 큰 아이콘
                img = self.big_icon(path, int(T * 0.55)) if t != "folder" else None
                if img is not None:
                    pic.config(image=img)
                    pic.image = img
                else:
                    pic.config(image="", text=TYPE_ICON.get(t, "📄"), fg=NOTE_TEXT,
                               font=(FONT, max(16, T // 5)))
        if self._thumb_job:
            self.root.after_cancel(self._thumb_job)
        self._thumb_job = self.root.after(10, self._load_thumbs)

    def _load_thumbs(self):
        """미리보기를 조금씩 나눠서 만들기 (창이 멈추지 않게)"""
        self._thumb_job = None
        if self.sizing:
            self._thumb_job = self.root.after(150, self._load_thumbs)
            return
        start = time.time()
        while self._thumb_queue and time.time() - start < 0.04:
            pic, path, mtime, T = self._thumb_queue.pop(0)
            try:
                if not pic.winfo_exists():
                    continue
                ph = self.make_thumb(path, mtime, T)
                if ph is not None:
                    pic.config(image=ph)
                    pic.image = ph
                else:
                    pic.config(text="미리보기\n없음", compound="center", fg=NOTE_MUTED,
                               font=(FONT, 8))
            except tk.TclError:
                continue
        if self._thumb_queue:
            self._thumb_job = self.root.after(15, self._load_thumbs)

    def file_row(self, parent, f):
        _, name, path, t, mtime, _ = f
        bg, hover = NOTE_BG, HOVER_BG
        row = tk.Frame(parent, bg=bg, cursor="hand2")
        row.pack(fill="x", padx=6, pady=1)
        img = self.file_icon(path) if t != "folder" else None
        if img is not None:  # 그 파일을 여는 프로그램의 아이콘
            ic = tk.Label(row, image=img, bg=bg)
            ic.image = img
            ic.pack(side="left", anchor="n", padx=(4, 6), pady=4)
        else:
            ic = tk.Label(row, text=TYPE_ICON.get(t, "📄"), bg=bg, font=(FONT, 12))
            ic.pack(side="left", anchor="n", padx=(2, 4), pady=2)
        fb = tk.Label(row, text="📂", bg=bg, fg=NOTE_MUTED, cursor="hand2",
                      font=(FONT, 10), padx=4)
        fb.pack(side="right", anchor="n", pady=2)
        txt = tk.Frame(row, bg=bg)
        txt.pack(side="left", fill="x", expand=True, pady=1)
        nm = tk.Label(txt, text=name, bg=bg, fg=NOTE_TEXT, font=(FONT, 10, "bold"),
                      anchor="w", justify="left", cursor="hand2")
        nm.pack(fill="x")
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(mtime))
        sub = tk.Label(txt, text=f"{os.path.dirname(path)}  ·  {when}", bg=bg,
                       fg=NOTE_MUTED, font=(FONT, 8), anchor="w", justify="left",
                       cursor="hand2")
        sub.pack(fill="x")
        self._cbs += [nm, sub]
        parts = (row, ic, txt, nm, sub, fb)

        def paint(color):
            for w in parts:
                w.config(bg=color)

        def leave(e):
            w = row.winfo_containing(e.x_root, e.y_root)
            if w is None or not str(w).startswith(str(row)):
                paint(bg)

        def do_open(_e=None):
            try:
                open_path(path)
            except Exception as ex:
                messagebox.showerror(APP_TITLE, f"파일을 열 수 없습니다.\n{path}\n\n{ex}",
                                     parent=self.root)

        def do_folder(_e=None):
            try:
                open_folder(path)
            except Exception as ex:
                messagebox.showerror(APP_TITLE, f"폴더를 열 수 없습니다.\n{ex}",
                                     parent=self.root)
            return "break"

        for w in parts:
            w.bind("<Enter>", lambda e: paint(hover))
            w.bind("<Leave>", leave)
        for w in (row, ic, txt, nm, sub):
            w.bind("<Button-1>", do_open)
        fb.bind("<Button-1>", do_folder)
        fb.bind("<Enter>", lambda e: (paint(hover), fb.config(fg=ACCENT)))
        fb.bind("<Leave>", lambda e: (leave(e), fb.config(fg=NOTE_MUTED)))
        Tip(fb, "파일이 있는 폴더 열기")

    def make_row(self, parent, cat, i, tight=False, editing=False):
        it = cat["items"][i]
        done = bool(it.get("done"))
        var = tk.BooleanVar(value=done)
        holder = parent
        if editing:
            holder = tk.Frame(parent, bg=NOTE_BG)
            holder.pack(fill="x", padx=(10, 6))
            for text, cmd, tip, hover in (
                    ("🗑", lambda: self.delete_task_item(cat, i), "삭제", DANGER),
                    ("▼", lambda: self.move_task_item(cat, i, 1), "아래로", ACCENT),
                    ("▲", lambda: self.move_task_item(cat, i, -1), "위로", ACCENT),
                    ("✎", lambda: self.edit_task_item(cat, i), "이름 수정", ACCENT)):
                b = tk.Label(holder, text=text, bg=NOTE_BG, fg=NOTE_MUTED,
                             font=(FONT, 9), cursor="hand2", padx=2)
                b.pack(side="right")
                b.bind("<Button-1>", lambda e, c=cmd: c())
                b.bind("<Enter>", lambda e, w=b, h=hover: w.config(fg=h))
                b.bind("<Leave>", lambda e, w=b: w.config(fg=NOTE_MUTED))
                Tip(b, tip)
        off, on = self.check_imgs()
        cb = tk.Checkbutton(
            holder, text="  " + it["text"], variable=var,
            command=lambda: self.toggle(cat, i, var),
            image=off, selectimage=on, compound="left", indicatoron=False,
            relief="flat", offrelief="flat", overrelief="flat",
            font=(FONT, 10, "overstrike") if done else (FONT, 10),  # 체크하면 줄만 긋기
            fg=NOTE_TEXT, bg=NOTE_BG,  # 글자 색은 체크해도 그대로
            activebackground=NOTE_BG, activeforeground=NOTE_TEXT,
            selectcolor=NOTE_BG,  # 체크돼도 줄 배경은 그대로 (칸만 초록)
            anchor="w", justify="left", cursor="hand2", bd=0,
            highlightthickness=0, pady=3, padx=2,
        )
        cb.var = var
        cb._shrink = 90 if editing else 0  # 옆 버튼 자리만큼 줄바꿈 폭 줄이기
        if editing:
            cb.pack(side="left", fill="x", expand=True)
        else:
            cb.pack(fill="x", padx=(10, 6) if tight else (10, 10))
        cb.bind("<Button-3>", lambda e: self.item_menu(e, cat, i))
        self._cbs.append(cb)


# ================================================================ 설정 창
class SettingsWindow(tk.Toplevel):
    """체크리스트(문서)와 항목을 추가 / 수정 / 삭제 / 순서 변경"""

    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.withdraw()
        self.title(f"설정 - 체크리스트 관리 (버전 {VERSION})")
        self.configure(bg=BG)
        self.minsize(620, 420)
        # 메모 창이 '항상 위'일 때만 설정 창도 항상 위로
        self.attributes("-topmost", bool(app.store.settings.get("topmost", False)))
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda e: self.close())
        self.order = []  # 항목 목록 줄 → 실제 항목 번호
        self.sel = 0     # 설정 창에서 고른 원본 번호

        self.build()
        self.refresh()

        # 메모 창 옆(공간이 없으면 화면 가운데)에 띄우기
        self.update_idletasks()
        w, h = 720, 520
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        rx = app.root.winfo_rootx()
        x = rx - w - 12 if rx - w - 12 > 0 else (sw - w) // 2
        y = max(20, min(app.root.winfo_rooty(), sh - h - 60))
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.deiconify()
        self.lift()
        self.focus_force()

    @property
    def cats(self):
        return self.app.store.cats

    def cur(self):
        if 0 <= self.sel < len(self.cats):
            return self.cats[self.sel]
        return None

    def changed(self, item_sel=None):
        self.app.templates_changed()
        self.refresh(item_sel)

    def close(self):
        self.app.settings_win = None
        self.destroy()

    # ------------------------------------------------ 화면 구성
    def build(self):
        head = tk.Frame(self, bg=NOTE_HEAD)
        head.pack(fill="x")
        tk.Label(head, text="⚙  체크리스트 관리", bg=NOTE_HEAD, fg=NOTE_TEXT,
                 font=(FONT, 13, "bold")).pack(side="left", padx=16, pady=10)
        tk.Label(head, text="체크리스트 원본과 PC 문서 검색 폴더를 관리합니다",
                 bg=NOTE_HEAD, fg=NOTE_MUTED, font=(FONT, 9)).pack(side="left")

        foot = tk.Frame(self, bg=BG)
        foot.pack(side="bottom", fill="x", padx=16, pady=(0, 12))
        make_btn(foot, "닫기", self.close, "primary").pack(side="right")
        tk.Label(foot, text=f"버전 {VERSION}  ·  변경 내용은 자동 저장됩니다", bg=BG, fg=MUTED,
                 font=(FONT, 9)).pack(side="left")
        if IS_WIN:
            tk.Button(foot, text="🧹 옛날 버전 정리", command=lambda: ask_cleanup(self.app, False), bg=INPUT_BG, fg=TEXT,
                      relief="flat", font=(FONT, 9), padx=8, pady=2, cursor="hand2").pack(side="left", padx=(10, 0))
        if IS_WIN:
            self.auto_var = tk.BooleanVar(value=self.app.autostart_on())
            tk.Checkbutton(foot, text="컴퓨터 켜면 자동 실행", variable=self.auto_var,
                           command=lambda: self.app.set_autostart(self.auto_var.get()),
                           bg=BG, fg=TEXT, activebackground=BG, activeforeground=TEXT,
                           selectcolor=INPUT_BG, font=(FONT, 10), highlightthickness=0,
                           bd=0, cursor="hand2").pack(side="right", padx=(0, 14))
            self.tray_var = tk.BooleanVar(value=self.app.tray_close_on())
            tk.Checkbutton(foot, text="✕ 누르면 숨기기", variable=self.tray_var,
                           command=lambda: self.app.set_tray_close(self.tray_var.get()),
                           bg=BG, fg=TEXT, activebackground=BG, activeforeground=TEXT,
                           selectcolor=INPUT_BG, font=(FONT, 10), highlightthickness=0,
                           bd=0, cursor="hand2").pack(side="right", padx=(0, 10))

        tb = tk.Frame(self, bg=BG)
        tb.pack(fill="x", padx=16, pady=(10, 0))
        self.tab_btns = {}
        for key, label in (("check", "📋 체크리스트"), ("files", "🔍 PC 문서 검색"),
                           ("cloud", "☁ 폰 연동")):
            b = tk.Button(tb, highlightthickness=0, text=label, command=lambda k=key: self.show_tab(k),
                          relief="flat", bd=0, cursor="hand2",
                          font=(FONT, 10, "bold"), padx=14, pady=6)
            b.pack(side="left", padx=(0, 4))
            self.tab_btns[key] = b

        body = tk.Frame(self, bg=BG)
        self.tabs = {"check": body, "files": self.build_files_tab(),
                     "cloud": self.build_cloud_tab()}
        tk.Label(body, text="여기서 만든 체크리스트를 메모 창 [＋ 체크리스트 추가]로 꺼내 씁니다. "
                            "여기서 고쳐도 이미 추가된 것은 그대로예요.",
                 bg=BG, fg=MUTED, font=(FONT, 9), anchor="w").pack(fill="x", pady=(0, 6))

        # ---- 왼쪽: 체크리스트(문서) 목록
        left = tk.Frame(body, bg=PANEL, width=230,
                        highlightbackground=LINE, highlightthickness=1)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        tk.Label(left, text="체크리스트", bg=PANEL, fg=MUTED,
                 font=(FONT, 10, "bold")).pack(anchor="w", padx=12, pady=(10, 4))

        lb_btns = tk.Frame(left, bg=PANEL)
        lb_btns.pack(side="bottom", fill="x", padx=8, pady=8)
        make_btn(lb_btns, "+ 새 체크리스트", self.add_cat, "primary").pack(
            fill="x", pady=(0, 4))
        r2 = tk.Frame(lb_btns, bg=PANEL)
        r2.pack(fill="x")
        make_btn(r2, "이름변경", self.rename_cat, small=True).pack(side="left")
        make_btn(r2, "▲", lambda: self.move_cat(-1), small=True).pack(side="left", padx=3)
        make_btn(r2, "▼", lambda: self.move_cat(1), small=True).pack(side="left")
        make_btn(r2, "삭제", self.delete_cat, "danger", small=True).pack(side="right")

        self.cat_lb = tk.Listbox(
            left, font=(FONT, 11), activestyle="none", bd=0, highlightthickness=0,
            selectbackground=ACCENT, selectforeground=ON_ACCENT, fg=TEXT, bg=PANEL,
            exportselection=False)
        self.cat_lb.pack(fill="both", expand=True, padx=6)
        self.cat_lb.bind("<<ListboxSelect>>", self.on_cat_select)
        self.cat_lb.bind("<Double-Button-1>", lambda e: self.rename_cat())

        # ---- 오른쪽: 항목 목록
        right = tk.Frame(body, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        right.pack(side="left", fill="both", expand=True, padx=(12, 0))

        self.item_title = tk.Label(right, text="", bg=PANEL, fg=TEXT,
                                   font=(FONT, 12, "bold"), anchor="w")
        self.item_title.pack(fill="x", padx=14, pady=(10, 4))

        # 빠른 추가 줄
        add = tk.Frame(right, bg=PANEL)
        add.pack(side="bottom", fill="x", padx=12, pady=(4, 12))
        tk.Label(add, text="구분", bg=PANEL, fg=MUTED, font=(FONT, 9)).grid(
            row=0, column=0, sticky="w")
        tk.Label(add, text="내용  (Enter로 계속 추가)", bg=PANEL, fg=MUTED,
                 font=(FONT, 9)).grid(row=0, column=1, sticky="w", padx=(6, 0))
        self.group_cb = ttk.Combobox(add, font=(FONT, 10), width=10)
        self.group_cb.grid(row=1, column=0, sticky="we")
        self.item_entry = tk.Entry(add, highlightthickness=0, font=(FONT, 11), relief="solid", bd=1,
                                   bg=INPUT_BG, fg=TEXT, insertbackground=TEXT,
                                   disabledbackground=BG)
        self.item_entry.grid(row=1, column=1, sticky="we", padx=6, ipady=3)
        self.item_entry.bind("<Return>", lambda e: self.quick_add())
        self.add_btn = make_btn(add, "+ 추가", self.quick_add, "primary")
        self.add_btn.grid(row=1, column=2)
        add.columnconfigure(1, weight=1)

        ib = tk.Frame(right, bg=PANEL)
        ib.pack(side="bottom", fill="x", padx=12, pady=(4, 0))
        make_btn(ib, "수정", self.edit_item, small=True).pack(side="left")
        make_btn(ib, "▲", lambda: self.move_item(-1), small=True).pack(side="left", padx=3)
        make_btn(ib, "▼", lambda: self.move_item(1), small=True).pack(side="left")
        make_btn(ib, "삭제", self.delete_item, "danger", small=True).pack(side="right")

        lf = tk.Frame(right, bg=PANEL)
        lf.pack(fill="both", expand=True, padx=12)
        sb = ttk.Scrollbar(lf, orient="vertical")
        self.item_lb = tk.Listbox(
            lf, font=(FONT, 11), activestyle="none", bd=1, relief="solid",
            highlightthickness=0, selectbackground=SEL_BG,
            selectforeground=TEXT, fg=TEXT, bg=PANEL, exportselection=False,
            yscrollcommand=sb.set)
        sb.config(command=self.item_lb.yview)
        sb.pack(side="right", fill="y")
        self.item_lb.pack(side="left", fill="both", expand=True)
        self.item_lb.bind("<Double-Button-1>", lambda e: self.edit_item())
        self.item_lb.bind("<Delete>", lambda e: self.delete_item())
        self.show_tab("check")

    def show_tab(self, key):
        self.cur_tab = key
        for k, f in self.tabs.items():
            f.pack_forget()
            on = k == key
            self.tab_btns[k].config(bg=PANEL if on else TAB_OFF,
                                    fg=ACCENT if on else MUTED,
                                    activebackground=PANEL)
        self.tabs[key].pack(fill="both", expand=True, padx=16, pady=(0, 12))
        if key == "files":
            self.refresh_dirs()
        if key == "cloud":
            self.refresh_cloud()

    # ------------------------------------------------ 폰 연동 탭
    def build_cloud_tab(self):
        f = tk.Frame(self, bg=BG)
        p = tk.Frame(f, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        p.pack(fill="both", expand=True)
        tk.Label(p, text="☁ 폰 · 웹과 연동", bg=PANEL, fg=TEXT, font=(FONT, 12, "bold"),
                 anchor="w").pack(fill="x", padx=14, pady=(12, 0))
        tk.Label(p, text="폰이나 웹에서 쓰는 '현장 코드'를 똑같이 넣으면, 이 PC 프로그램과 폰이 "
                         "같은 체크리스트를 실시간으로 함께 써요. (몇 초 안에 서로 반영)",
                 bg=PANEL, fg=MUTED, font=(FONT, 9), anchor="w", justify="left",
                 wraplength=640).pack(fill="x", padx=14, pady=(2, 0))
        self.cloud_state_lbl = tk.Label(p, text="", bg=PANEL, fg=TEXT, font=(FONT, 10, "bold"),
                                        anchor="w", justify="left", wraplength=640)
        self.cloud_state_lbl.pack(fill="x", padx=14, pady=(12, 4))
        self.cloud_box = tk.Frame(p, bg=PANEL)
        self.cloud_box.pack(fill="x", padx=14, pady=(4, 0))
        foot = tk.Frame(p, bg=PANEL)
        foot.pack(side="bottom", fill="x", padx=14, pady=12)
        tk.Label(foot, text=f"웹 주소:  {WEB_URL}", bg=PANEL, fg=MUTED, font=(FONT, 9)).pack(side="left")
        make_btn(foot, "웹 열기", lambda: webbrowser.open(WEB_URL), small=True).pack(side="right")
        self._cloud_mode = None
        return f

    def refresh_cloud(self, full=True):
        app = self.app
        c = app.cloud
        try:
            text, kind = App.CLOUD_TEXT.get(c.state, ("", "muted"))
            color = {"ok": OK_GREEN, "bad": DANGER}.get(kind, MUTED)
            self.cloud_state_lbl.config(text=f"{text}   {app.cloud_desc()}", fg=color)
        except (tk.TclError, AttributeError):
            return
        mode = bool(c.cfg)
        if not full and mode == self._cloud_mode:
            return
        self._cloud_mode = mode
        for w in self.cloud_box.winfo_children():
            w.destroy()
        box = self.cloud_box
        if mode:
            row = tk.Frame(box, bg=PANEL)
            row.pack(fill="x", pady=4)
            code_lbl = tk.Label(row, text="연결된 현장 코드:  ●●●●●●", bg=PANEL, fg=TEXT, font=(FONT, 10))
            code_lbl.pack(side="left")
            make_btn(row, "보기", lambda: code_lbl.config(text=f"연결된 현장 코드:  {c.cfg.get('code', '')}"),
                     small=True).pack(side="left", padx=8)
            rem = tk.Frame(box, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
            rem.pack(fill="x", pady=(12, 0))
            tk.Label(rem, text="📱 폰에서 이 PC 문서 쓰기", bg=PANEL, fg=TEXT, font=(FONT, 10, "bold"),
                     anchor="w").pack(fill="x", padx=10, pady=(8, 0))
            tk.Label(rem, text="폰 웹의 [🖥 PC 문서] 탭에서 이 PC의 문서를 검색하고, "
                               "PC 프린터로 인쇄하거나 PC 화면에 열 수 있어요.\n"
                               "· '검색할 폴더' 안의 문서만 돼요   · PC가 켜져 있고 이 프로그램이 실행 중이어야 해요",
                     bg=PANEL, fg=MUTED, font=(FONT, 9), anchor="w", justify="left",
                     wraplength=620).pack(fill="x", padx=10)
            var = tk.BooleanVar(value=app.remote.allowed())

            def set_allow():
                app.store.settings["remote_allow"] = bool(var.get())
                app.store.save()
            r2 = tk.Frame(rem, bg=PANEL)
            r2.pack(fill="x", padx=10, pady=(4, 8))
            tk.Checkbutton(r2, text="폰에서 검색 · 인쇄 · 열기 허용", variable=var, command=set_allow,
                           bg=PANEL, fg=TEXT, activebackground=PANEL, activeforeground=TEXT,
                           selectcolor=INPUT_BG, font=(FONT, 10), highlightthickness=0,
                           bd=0).pack(side="left")
            make_btn(r2, "요청 기록 보기", self.open_remote_log, small=True).pack(side="right")
            make_btn(box, "연동 끊기", app.cloud_disconnect, "danger", small=True).pack(anchor="w", pady=(10, 0))
        else:
            tk.Label(box, text="현장 코드 (폰·웹에서 쓰는 것과 똑같이)", bg=PANEL, fg=MUTED,
                     font=(FONT, 9), anchor="w").pack(fill="x")
            row = tk.Frame(box, bg=PANEL)
            row.pack(fill="x", pady=(4, 0))
            ent = tk.Entry(row, show="●", font=(FONT, 11), relief="solid", bd=1, bg=INPUT_BG,
                           fg=TEXT, insertbackground=TEXT, highlightthickness=0)
            ent.pack(side="left", fill="x", expand=True, ipady=4)
            go = lambda: app.cloud_connect(ent.get())
            ent.bind("<Return>", lambda e: go())
            make_btn(row, "연결하기", go, "primary").pack(side="left", padx=(8, 0))
            tk.Label(box, text="처음 연결할 때 웹에 내용이 있으면, 이 PC를 웹 내용으로 맞춰요. "
                               "(지금 PC 내용은 백업 파일로 저장)",
                     bg=PANEL, fg=MUTED, font=(FONT, 9), anchor="w", justify="left",
                     wraplength=640).pack(fill="x", pady=(8, 0))
            ent.focus_set()

    def open_remote_log(self):
        if not os.path.exists(REMOTE_LOG):
            messagebox.showinfo(APP_TITLE, "아직 폰에서 요청한 기록이 없어요.", parent=self)
            return
        try:
            os.startfile(REMOTE_LOG) if IS_WIN else webbrowser.open(REMOTE_LOG)
        except OSError:
            pass

    # ------------------------------------------------ PC 문서 검색 탭
    def build_files_tab(self):
        f = tk.Frame(self, bg=BG)
        p = tk.Frame(f, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        p.pack(fill="both", expand=True)
        tk.Label(p, text="검색할 폴더", bg=PANEL, fg=TEXT, font=(FONT, 12, "bold"),
                 anchor="w").pack(fill="x", padx=14, pady=(12, 0))
        tk.Label(p, text="아래 폴더와 그 안의 하위 폴더를 모두 찾습니다. "
                         "(AppData, Windows 같은 시스템 폴더는 건너뜀)\n"
                         "🌐 공유폴더는 네트워크 부담을 줄이려고 1시간마다 새로 찾아요. "
                         "바로 반영하려면 [🔄 지금 다시 찾기]",
                 justify="left",
                 bg=PANEL, fg=MUTED, font=(FONT, 9), anchor="w").pack(fill="x", padx=14)

        bottom = tk.Frame(p, bg=PANEL)
        bottom.pack(side="bottom", fill="x", padx=14, pady=(6, 12))
        tk.Label(bottom, text="찾는 파일:  워드(.docx .doc) · 엑셀(.xlsx .xls) · "
                              "PPT(.pptx .ppt) · PDF · 이미지(.jpg .jpeg .png) · 한글(.hwp .hwpx)",
                 bg=PANEL, fg=MUTED, font=(FONT, 9), anchor="w",
                 justify="left", wraplength=640).pack(fill="x")
        st = tk.Frame(bottom, bg=PANEL)
        st.pack(fill="x", pady=(8, 0))
        self.index_lbl = tk.Label(st, text="", bg=PANEL, fg=TEXT, font=(FONT, 10),
                                  anchor="w")
        self.index_lbl.pack(side="left")
        make_btn(st, "🔄 지금 다시 찾기", lambda: self.app.reindex(force_net=True), small=True).pack(
            side="right")

        btns = tk.Frame(p, bg=PANEL)
        btns.pack(side="bottom", fill="x", padx=14, pady=(6, 0))
        make_btn(btns, "+ 폴더 추가", self.add_dir, "primary", small=True).pack(side="left")
        make_btn(btns, "+ 공유폴더 추가", self.add_net_dir, small=True).pack(side="left", padx=(6, 0))
        make_btn(btns, "기본값으로", self.reset_dirs, small=True).pack(side="left", padx=6)
        make_btn(btns, "삭제", self.del_dir, "danger", small=True).pack(side="right")

        self.dir_lb = tk.Listbox(
            p, font=(FONT, 11), activestyle="none", bd=1, relief="solid",
            highlightthickness=0, selectbackground=SEL_BG, selectforeground=TEXT,
            fg=TEXT, bg=PANEL, exportselection=False)
        self.dir_lb.pack(fill="both", expand=True, padx=14, pady=(8, 0))
        self.dir_lb.bind("<Delete>", lambda e: self.del_dir())
        return f

    def refresh_dirs(self):
        self.dir_lb.delete(0, "end")
        for d in self.app.search_dirs():
            self.dir_lb.insert("end", ("  🌐 " if is_network_path(d) else "  📁 ") + d)
        self.update_index_status()

    def update_index_status(self):
        try:
            self.index_lbl.config(text=self.app.index_status())
        except (tk.TclError, AttributeError):
            pass

    def add_dir(self):
        d = filedialog.askdirectory(parent=self, title="검색할 폴더 고르기")
        if not d:
            return
        d = os.path.normpath(d)
        dirs = list(self.app.search_dirs())
        if any(os.path.normcase(d) == os.path.normcase(x) for x in dirs):
            return
        dirs.append(d)
        self.app.set_search_dirs(dirs)
        self.refresh_dirs()

    def add_dir_path(self, d):
        d = os.path.normpath(d.strip().strip('"'))
        dirs = list(self.app.search_dirs())
        if any(os.path.normcase(d) == os.path.normcase(x) for x in dirs):
            messagebox.showinfo(APP_TITLE, "이미 들어 있는 폴더예요.", parent=self)
            return
        dirs.append(d)
        self.app.set_search_dirs(dirs)
        self.refresh_dirs()

    def add_net_dir(self):
        NetDirDialog(self, self.add_dir_path)

    def del_dir(self):
        s = self.dir_lb.curselection()
        if not s:
            return
        dirs = list(self.app.search_dirs())
        if len(dirs) <= 1:
            messagebox.showinfo(APP_TITLE, "폴더가 하나는 있어야 합니다.", parent=self)
            return
        del dirs[s[0]]
        self.app.set_search_dirs(dirs)
        self.refresh_dirs()

    def reset_dirs(self):
        self.app.set_search_dirs(None)
        self.refresh_dirs()

    # ------------------------------------------------ 목록 갱신
    def refresh(self, item_sel=None):
        lb = self.cat_lb
        lb.delete(0, "end")
        if not (0 <= self.sel < len(self.cats)):
            self.sel = max(0, len(self.cats) - 1)
        for c in self.cats:
            lb.insert("end", f"  {c['name']}   ({len(c.get('items', []))}개)")
        cat = self.cur()
        if cat is not None:
            lb.selection_set(self.sel)
            lb.see(self.sel)

        il = self.item_lb
        il.delete(0, "end")
        self.order = []
        if cat is None:
            self.item_title.config(text="← 먼저 [+ 새 체크리스트]를 눌러 주세요")
            self.item_entry.config(state="disabled")
            self.group_cb.config(state="disabled")
            self.add_btn.config(state="disabled")
            return

        self.item_title.config(text=f"'{cat['name']}' 항목")
        self.item_entry.config(state="normal")
        self.group_cb.config(state="normal")
        self.add_btn.config(state="normal")
        items = cat.setdefault("items", [])
        self.order = group_order(items)
        prev = None
        for i in self.order:
            it = items[i]
            g = grp(it)
            label = g if g != prev else ""
            prev = g
            il.insert("end", f"  {label:<8}│  {it['text']}")
        if not items:
            il.insert("end", "  (아래 칸에 내용을 입력하고 Enter)")
            il.itemconfig(0, fg=MUTED)

        groups = list(dict.fromkeys(DEFAULT_GROUPS + [grp(it) for it in items]))
        self.group_cb["values"] = groups
        if not self.group_cb.get():
            self.group_cb.set(self.app.last_group)
        if item_sel is not None and item_sel in self.order:
            pos = self.order.index(item_sel)
            il.selection_set(pos)
            il.see(pos)

    def sel_item(self):
        s = self.item_lb.curselection()
        if not s or s[0] >= len(self.order):
            return None
        return self.order[s[0]]

    def on_cat_select(self, _e=None):
        s = self.cat_lb.curselection()
        if s and s[0] != self.sel:
            self.sel = s[0]
            self.refresh()

    # ------------------------------------------------ 체크리스트(문서)
    def name_exists(self, name, skip=None):
        return any(c["name"] == name for k, c in enumerate(self.cats) if k != skip)

    def add_cat(self):
        dlg = InputDialog(self, "새 체크리스트", "체크리스트 이름 (예: 장비계획서)")
        if dlg.result is None:
            return
        if self.name_exists(dlg.result):
            messagebox.showinfo(APP_TITLE, "같은 이름이 이미 있습니다.", parent=self)
            return
        self.cats.append({"name": dlg.result, "items": []})
        self.sel = len(self.cats) - 1
        self.changed()
        self.item_entry.focus_set()

    def rename_cat(self):
        cat = self.cur()
        if cat is None:
            return
        dlg = InputDialog(self, "이름 변경", "체크리스트 이름", cat["name"])
        if dlg.result is None:
            return
        if self.name_exists(dlg.result, skip=self.sel):
            messagebox.showinfo(APP_TITLE, "같은 이름이 이미 있습니다.", parent=self)
            return
        cat["name"] = dlg.result
        self.changed()

    def delete_cat(self):
        cat = self.cur()
        if cat is None:
            return
        n = len(cat.get("items", []))
        if not messagebox.askyesno(
                APP_TITLE, f"'{cat['name']}' 체크리스트와 항목 {n}개를 삭제할까요?\n"
                           "삭제하면 되돌릴 수 없습니다.", parent=self):
            return
        del self.cats[self.sel]
        self.sel = min(self.sel, len(self.cats) - 1) if self.cats else 0
        self.changed()

    def move_cat(self, d):
        if self.cur() is None:
            return
        i, j = self.sel, self.sel + d
        if 0 <= j < len(self.cats):
            self.cats[i], self.cats[j] = self.cats[j], self.cats[i]
            self.sel = j
            self.changed()

    # ------------------------------------------------ 항목
    def quick_add(self):
        cat = self.cur()
        if cat is None:
            return
        text = self.item_entry.get().strip()
        if not text:
            self.item_entry.focus_set()
            return
        group = self.group_cb.get().strip() or DEFAULT_GROUPS[0]
        self.app.last_group = group
        cat.setdefault("items", []).append({"text": text, "group": group})
        self.item_entry.delete(0, "end")
        self.changed(item_sel=len(cat["items"]) - 1)
        self.item_entry.focus_set()

    def edit_item(self):
        cat, i = self.cur(), self.sel_item()
        if cat is None or i is None:
            return
        it = cat["items"][i]
        groups = [grp(x) for x in cat["items"]]
        dlg = InputDialog(self, "항목 수정", "내용", it["text"],
                          group=grp(it), groups=groups)
        if dlg.result is None:
            return
        it["text"], it["group"] = dlg.result
        self.changed(item_sel=i)

    def delete_item(self):
        cat, i = self.cur(), self.sel_item()
        if cat is None or i is None:
            return
        if messagebox.askyesno(APP_TITLE, f"'{cat['items'][i]['text']}' 항목을 삭제할까요?",
                               parent=self):
            del cat["items"][i]
            self.changed()

    def move_item(self, d):
        """같은 구분 안에서 위/아래로 이동"""
        cat, i = self.cur(), self.sel_item()
        if cat is None or i is None:
            return
        items = cat["items"]
        g = grp(items[i])
        j = i + d
        while 0 <= j < len(items) and grp(items[j]) != g:
            j += d
        if 0 <= j < len(items):
            items[i], items[j] = items[j], items[i]
            self.changed(item_sel=j)


# ================================================================ 설치 / 삭제
# exe 하나가 설치 파일 역할도 함:
#   다른 곳에서 실행 → "설치할까요?" → 사용자 폴더에 복사 + 바탕화면·시작 메뉴 아이콘
#   + Windows [설정 → 앱] 목록에 등록(여기서 삭제 가능)
APP_ID = "DocChecklist"
EXE_NAME = "DocChecklist.exe"
SHORTCUT_NAME = "문서 체크리스트"
VERSION = "4.7"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\DocChecklist"
NO_WINDOW = 0x08000000  # 검은 창 없이 실행


def install_dir():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Programs", APP_ID)


def same_path(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def run_ps(script):
    """PowerShell 명령 실행 (바로가기 만들기용)"""
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                           "-Command", script],
                          creationflags=NO_WINDOW, capture_output=True, timeout=60)


def ps_str(s):
    return "'" + s.replace("'", "''") + "'"


SHORTCUT_DIRS = "@([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))"


def make_shortcuts(exe):
    run_ps(f"""
$ws = New-Object -ComObject WScript.Shell
foreach ($d in {SHORTCUT_DIRS}) {{
  $s = $ws.CreateShortcut((Join-Path $d {ps_str(SHORTCUT_NAME + '.lnk')}))
  $s.TargetPath = {ps_str(exe)}
  $s.WorkingDirectory = {ps_str(os.path.dirname(exe))}
  $s.IconLocation = {ps_str(exe + ',0')}
  $s.Description = {ps_str('문서 체크리스트')}
  $s.Save()
}}""")


def remove_shortcuts():
    run_ps(f"""
foreach ($d in {SHORTCUT_DIRS}) {{
  Remove-Item -LiteralPath (Join-Path $d {ps_str(SHORTCUT_NAME + '.lnk')}) -ErrorAction SilentlyContinue
}}""")


def register_uninstall(exe):
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as k:
        for name, val in (("DisplayName", "문서 체크리스트"),
                          ("DisplayVersion", VERSION),
                          ("DisplayIcon", exe),
                          ("Publisher", "문서 체크리스트"),
                          ("InstallLocation", os.path.dirname(exe)),
                          ("UninstallString", f'"{exe}" --uninstall')):
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, val)
        winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)


def installed_version():
    """설치된 프로그램의 버전 (Windows 앱 목록에 적어 둔 것)"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as k:
            return winreg.QueryValueEx(k, "DisplayVersion")[0]
    except Exception:
        return None


def unregister_uninstall():
    try:
        import winreg
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
    except OSError:
        pass


# ================================================================ 옛날 체크리스트 정리 (옛날 exe·바로가기)
def _recycle(path):
    """휴지통으로 보내기 (되살릴 수 있게) → True/False"""
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                    ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]
    op = SHFILEOPSTRUCTW(None, 3, path + "\0", None, 0x40 | 0x10 | 0x04 | 0x400, False, None, None)
    return ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0 and not os.path.exists(path)


def find_old_copies():
    """이 PC에 남아 있는 옛날 체크리스트 → [{"k": "file"|"lnk"|"uninst", "p": 경로, "t": 설명}]
    지금 실행 중인 프로그램·체크리스트 내용(checklist_data.json)은 절대 넣지 않음"""
    import re as _re
    out = []
    if not (IS_WIN and getattr(sys, "frozen", False)):
        return out
    me = os.path.normcase(os.path.abspath(sys.executable))
    home = os.path.expanduser("~")
    try:
        r = run_ps("[Environment]::GetFolderPath('Desktop'); [Environment]::GetFolderPath('Programs');"
                   " [Environment]::GetFolderPath('MyDocuments')")
        known = [x.strip() for x in r.stdout.decode("utf-8", "replace").splitlines() if x.strip()]
    except Exception:
        known = []
    desk = known[0] if known else os.path.join(home, "Desktop")
    roots = [(desk, 2), (os.path.join(home, "Desktop"), 2), (os.path.join(home, "Downloads"), 2),
             (known[2] if len(known) > 2 else os.path.join(home, "Documents"), 1), (install_dir(), 0)]
    pat = _re.compile(r"(?i)^(docchecklist|문서\s*체크리스트|체크리스트).*\.(exe|zip)$")
    seen = set()

    def walk(d, depth):
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        if e.is_file() and pat.match(e.name):
                            fp = os.path.normcase(os.path.abspath(e.path))
                            if fp != me and fp not in seen:
                                seen.add(fp)
                                st = e.stat()
                                if st.st_size > 3 * 1024 * 1024:          # 진짜 프로그램 크기만
                                    out.append({"k": "file", "p": e.path,
                                                "t": f"다른 곳에 남은 체크리스트 프로그램 · {time.strftime('%Y-%m-%d', time.localtime(st.st_mtime))}"})
                        elif depth > 0 and e.is_dir(follow_symlinks=False) and not e.name.startswith((".", "$")):
                            walk(e.path, depth - 1)
                    except OSError:
                        continue
        except OSError:
            pass
    for d, depth in roots:
        if d and os.path.isdir(d):
            walk(d, depth)
    # 바로가기: 이름에 '체크리스트'가 있고 지금 프로그램이 아닌 exe를 가리키는 것
    try:
        dirs = [desk, os.path.join(home, "Desktop")] + ([known[1]] if len(known) > 1 else [])
        script = "$ws = New-Object -ComObject WScript.Shell; foreach ($d in @(" + ",".join(ps_str(x) for x in dirs) + ")) {" \
                 " Get-ChildItem -LiteralPath $d -Filter '*체크리스트*.lnk' -ErrorAction SilentlyContinue | ForEach-Object {" \
                 " $_.FullName + '|' + $ws.CreateShortcut($_.FullName).TargetPath } }"
        r = run_ps(script)
        for line in r.stdout.decode("utf-8", "replace").splitlines():
            if "|" not in line:
                continue
            lnk, tgt = line.strip().split("|", 1)
            if os.path.normcase(os.path.abspath(lnk)) in seen:
                continue
            seen.add(os.path.normcase(os.path.abspath(lnk)))
            if tgt.lower().endswith(".exe") and os.path.normcase(os.path.abspath(tgt)) != me:
                out.append({"k": "lnk", "p": lnk, "t": "옛날 프로그램으로 가는 바로가기" if os.path.exists(tgt) else "없는 프로그램으로 가는 바로가기"})
    except Exception:
        log_error(traceback.format_exc())
    # Windows '앱 제거' 목록에 남은 옛날 설치
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as k:
            loc = winreg.QueryValueEx(k, "DisplayIcon")[0]
        if os.path.normcase(os.path.abspath(loc)) != me:
            out.append({"k": "uninst", "p": loc, "t": "Windows '앱 제거' 목록의 옛날 설치 기록"})
    except (OSError, TypeError, ValueError):
        pass
    return out


def clean_old_copies(items):
    """골라 둔 것 정리 → (정리한 수, 못 한 것 [(경로, 이유)])"""
    done, fail = 0, []
    for it in items:
        try:
            if it["k"] in ("file", "lnk"):
                if _recycle(it["p"]):
                    done += 1
                else:
                    fail.append((it["p"], "켜져 있거나 막혀 있어요"))
            elif it["k"] == "uninst":
                unregister_uninstall()
                done += 1
        except Exception as e:
            fail.append((it["p"], str(e)))
    if any(it["k"] == "lnk" for it in items):      # 바탕화면·시작 메뉴 바로가기는 지금 프로그램으로 다시 만들어 둠
        try:
            make_shortcuts(sys.executable)
        except Exception:
            log_error(traceback.format_exc())
    return done, fail


class CleanupWindow(tk.Toplevel):
    """🧹 옛날 체크리스트 정리 창"""

    def __init__(self, app, items, auto=False):
        super().__init__(app.root)
        self.app, self.items = app, items
        self.title("옛날 체크리스트 정리")
        self.configure(bg=BG)
        self.resizable(False, False)
        tk.Label(self, text="🧹 옛날 체크리스트 정리", bg=BG, fg=TEXT, font=(FONT, 13, "bold")).pack(anchor="w", padx=16, pady=(14, 2))
        tk.Label(self, text=("이 PC에 예전 버전 체크리스트가 남아 있어요. 켜지면 폰 연동을 방해해요.\n" if auto else "") +
                 "골라서 휴지통으로 보내요. (휴지통에서 되살릴 수 있어요)\n지금 쓰는 프로그램과 체크리스트 내용은 건드리지 않아요.",
                 bg=BG, fg=MUTED, font=(FONT, 9), justify="left").pack(anchor="w", padx=16)
        box = tk.Frame(self, bg=PANEL if "PANEL" in globals() else BG)
        box.pack(fill="both", padx=16, pady=10)
        self.vars = []
        for it in items:
            v = tk.BooleanVar(value=True)
            self.vars.append(v)
            row = tk.Frame(box, bg=BG)
            row.pack(fill="x", pady=2)
            tk.Checkbutton(row, variable=v, bg=BG, activebackground=BG, selectcolor=INPUT_BG,
                           highlightthickness=0, bd=0).pack(side="left", anchor="n")
            tx = tk.Frame(row, bg=BG)
            tx.pack(side="left", fill="x")
            tk.Label(tx, text=it["t"], bg=BG, fg=TEXT, font=(FONT, 10, "bold"), anchor="w").pack(fill="x")
            tk.Label(tx, text=it["p"], bg=BG, fg=MUTED, font=(FONT, 8), anchor="w", wraplength=520, justify="left").pack(fill="x")
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x", padx=16, pady=(0, 14))
        tk.Button(bar, text="휴지통으로 보내기", command=self.go, bg=ACCENT, fg="white", relief="flat",
                  font=(FONT, 10, "bold"), padx=14, pady=6, cursor="hand2").pack(side="right")
        tk.Button(bar, text="다음에" if auto else "닫기", command=self.later, bg=INPUT_BG, fg=TEXT, relief="flat",
                  font=(FONT, 10), padx=14, pady=6, cursor="hand2").pack(side="right", padx=8)
        self.auto = auto
        self.transient(app.root)
        self.lift()
        self.focus_force()

    def later(self):
        if self.auto:      # 같은 목록이면 다시 묻지 않기
            self.app.store.settings["cleanup_skip"] = sorted(x["p"] for x in self.items)
            self.app.store.save()
        self.destroy()

    def go(self):
        pick = [it for it, v in zip(self.items, self.vars) if v.get()]
        done, fail = clean_old_copies(pick)
        msg = f"{done}개 정리했어요. (휴지통에서 되살릴 수 있어요)"
        if any(it["k"] == "lnk" for it in pick):
            msg += "\n바탕화면의 [문서 체크리스트] 아이콘은 지금 프로그램으로 다시 만들어 뒀어요."
        if fail:
            msg += "\n\n못 지운 것:\n" + "\n".join(f"· {os.path.basename(p)} ({why})" for p, why in fail[:8])
            msg += "\n\n옛날 체크리스트가 켜져 있으면, 작업표시줄 트레이에서 종료한 뒤 다시 해 주세요."
        messagebox.showinfo("옛날 체크리스트 정리", msg, parent=self)
        self.destroy()


def ask_cleanup(app, auto):
    """뒤에서 찾아보고, 있으면 정리 창 띄우기 (auto: 켤 때 자동으로)"""
    def scan():
        try:
            items = find_old_copies()
        except Exception:
            log_error(traceback.format_exc())
            items = []

        def show():
            if not items:
                if not auto:
                    messagebox.showinfo("옛날 체크리스트 정리", "정리할 옛날 체크리스트가 없어요. 깨끗해요! 👍", parent=app.root)
                return
            if auto and app.store.settings.get("cleanup_skip") == sorted(x["p"] for x in items):
                return
            CleanupWindow(app, items, auto)
        app.root.after(0, show)
    threading.Thread(target=scan, daemon=True).start()


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def apply_autostart(on):
    """윈도우 시작 프로그램에 등록 / 해제 (관리자 권한 필요 없음)"""
    if not (IS_WIN and getattr(sys, "frozen", False)):
        return True
    try:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            if on:
                want = f'"{sys.executable}" --autostart'
                try:
                    cur = winreg.QueryValueEx(k, APP_ID)[0]
                except OSError:
                    cur = None
                if cur != want:
                    winreg.SetValueEx(k, APP_ID, 0, winreg.REG_SZ, want)
            else:
                try:
                    winreg.DeleteValue(k, APP_ID)
                except OSError:
                    pass
        return True
    except Exception:
        log_error(traceback.format_exc())
        return False


def launch(exe):
    """설치된 exe 실행 (이 exe의 임시 폴더를 물려받지 않게 환경 정리)"""
    env = {k: v for k, v in os.environ.items()
           if not (k.startswith("_PYI") or k == "_MEIPASS2")}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    subprocess.Popen([exe], cwd=os.path.dirname(exe), env=env, close_fds=True)


def remember_no_install(data_file):
    """'설치 안 함'을 고르면 이 자리에서는 다시 묻지 않음"""
    try:
        with open(data_file, "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        d = {"categories": []}
    d.setdefault("settings", {})["no_install"] = True
    try:
        with open(data_file, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


def stop_installed(dst):
    """설치된 프로그램이 켜져 있으면 닫기 (이 exe 자신은 건드리지 않음)"""
    run_ps(f"Get-Process -ErrorAction SilentlyContinue | "
           f"Where-Object {{ $_.Path -eq {ps_str(dst)} }} | Stop-Process -Force")
    time.sleep(1.0)
    # 회사 PC처럼 파워셸이 막혀 있거나 숨김(트레이) 상태여도 확실히 닫기: 이름으로 닫되 나 자신은 제외
    try:
        mine = {os.getpid(), os.getppid()}
        flt = []
        for pid in mine:
            flt += ["/FI", f"PID ne {pid}"]
        subprocess.run(["taskkill", "/F", "/IM", os.path.basename(dst)] + flt,
                       creationflags=NO_WINDOW, capture_output=True, timeout=15)
    except Exception:
        pass
    time.sleep(1.5)


def do_install(here, dst_dir, dst):
    os.makedirs(dst_dir, exist_ok=True)
    tmp = dst + ".new"
    shutil.copyfile(sys.executable, tmp)          # 읽기 전용 같은 속성은 복사하지 않음
    for f in (dst, tmp):                          # 읽기 전용이면 바꿀 수 없으므로 해제
        try:
            if os.path.exists(f):
                os.chmod(f, stat.S_IWRITE | stat.S_IREAD)
        except OSError:
            pass
    try:
        os.replace(tmp, dst)  # 설치된 프로그램이 실행 중이면 여기서 PermissionError
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    # 지금 쓰던 체크리스트가 있으면 설치 폴더로 가져감 (이미 있으면 그대로 둠)
    src_data = os.path.join(here, "checklist_data.json")
    dst_data = os.path.join(dst_dir, "checklist_data.json")
    if os.path.exists(src_data) and not os.path.exists(dst_data):
        with open(src_data, "r", encoding="utf-8") as f:
            d = json.load(f)
        d.get("settings", {}).pop("no_install", None)
        with open(dst_data, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
    make_shortcuts(dst)
    register_uninstall(dst)


def install_flow():
    """True = 이 자리에서 계속 실행 / False = 여기서 끝냄"""
    if not (IS_WIN and getattr(sys, "frozen", False)):
        return True
    here = os.path.dirname(sys.executable)
    dst_dir = install_dir()
    if same_path(here, dst_dir):
        return True  # 설치된 프로그램으로 실행 중
    data_file = os.path.join(here, "checklist_data.json")
    try:
        with open(data_file, "r", encoding="utf-8") as f:
            if json.load(f).get("settings", {}).get("no_install"):
                return True
    except Exception:
        pass

    dst = os.path.join(dst_dir, EXE_NAME)
    tmp = tk.Tk()
    tmp.withdraw()
    try:
        if os.path.exists(dst):
            old = installed_version() or "?"
            if not messagebox.askyesno(
                    APP_TITLE, "이 PC에 이미 설치되어 있어요.\n\n"
                               f"설치된 버전 {old}  →  지금 파일 {VERSION}\n\n"
                               "지금 실행한 파일로 업데이트할까요?\n"
                               "(체크리스트 내용은 그대로 유지됩니다)\n\n"
                               "[아니요]를 누르면 설치된 프로그램을 엽니다.", parent=tmp):
                launch(dst)
                return False
            done_msg = f"업데이트가 끝났어요!  (버전 {VERSION})"
        else:
            if not messagebox.askyesno(
                    APP_TITLE, "문서 체크리스트를 이 PC에 설치할까요?\n\n"
                               "· 바탕화면과 시작 메뉴에 아이콘이 생겨요\n"
                               "· 설치한 뒤에는 이 파일을 지워도 돼요\n\n"
                               "[아니요]를 누르면 설치하지 않고 바로 실행해요.", parent=tmp):
                remember_no_install(data_file)
                return True
            done_msg = ("설치가 끝났어요!\n\n앞으로는 바탕화면의 [문서 체크리스트] 아이콘으로 실행하세요.\n"
                        "컴퓨터를 켜면 자동으로 실행돼요. (⚙ 설정 아래에서 끌 수 있어요)")
        try:
            try:
                do_install(here, dst_dir, dst)
            except PermissionError:
                # 설치된 프로그램이 켜져 있어서 못 바꿈 → 닫고 다시 시도
                if not messagebox.askyesno(
                        APP_TITLE, "문서 체크리스트가 실행 중이에요.\n\n"
                                   "닫고 업데이트할까요?\n"
                                   "(체크한 내용은 이미 저장되어 있어요)", parent=tmp):
                    return False
                stop_installed(dst)
                do_install(here, dst_dir, dst)
        except PermissionError as e:
            log_error(traceback.format_exc())
            if messagebox.askyesno(APP_TITLE, "설치 폴더에 파일을 쓰지 못했어요.\n"
                                              "(회사 보안 프로그램이 막았거나, 프로그램이 아직 켜져 있어요)\n\n"
                                              f"자세한 내용: {e}\n\n"
                                              "설치하지 않고 이 자리에서 바로 실행할까요?\n"
                                              "(☁ 폰 연동을 하면 체크리스트 내용은 그대로 받아와요)",
                                   parent=tmp):
                remember_no_install(data_file)
                return True
            return False
        except Exception as e:
            messagebox.showerror(APP_TITLE, f"설치 중 문제가 생겼어요.\n\n{e}", parent=tmp)
            return False
        messagebox.showinfo(APP_TITLE, done_msg, parent=tmp)
        launch(dst)
        return False
    finally:
        tmp.destroy()


def uninstall_flow():
    """Windows [설정 → 앱]에서 '제거'를 누르면 실행됨"""
    tmp = tk.Tk()
    tmp.withdraw()
    try:
        if not messagebox.askyesno(
                APP_TITLE, "문서 체크리스트를 이 PC에서 삭제할까요?\n\n"
                           "바탕화면·시작 메뉴 아이콘과\n"
                           "체크리스트 기록이 모두 삭제됩니다.", icon="warning", parent=tmp):
            return
        remove_shortcuts()
        unregister_uninstall()
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, APP_ID)
        except OSError:
            pass
        d = install_dir()
        # 이 프로그램이 끝난 뒤 몇 초 있다가 폴더 삭제
        subprocess.Popen(f'cmd /c ping 127.0.0.1 -n 4 >nul & rmdir /s /q "{d}"',
                         creationflags=NO_WINDOW,
                         cwd=os.environ.get("TEMP") or os.path.expanduser("~"))
        messagebox.showinfo(APP_TITLE, "삭제했어요.", parent=tmp)
    finally:
        tmp.destroy()


_single_instance = None


def already_running():
    """같은 프로그램이 이미 켜져 있으면 True (두 개가 같은 파일을 덮어쓰지 않게)"""
    global _single_instance
    if not IS_WIN:
        return False
    try:
        import ctypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        _single_instance = k32.CreateMutexW(None, False, "Local\\DocChecklist_single")
        return ctypes.get_last_error() == 183  # ERROR_ALREADY_EXISTS
    except Exception:
        return False


_crash_fh = None


def setup_logging():
    """창 프로그램(exe)은 오류 출력 창이 없으므로 파일로 남김"""
    global _crash_fh
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w")
    try:
        import faulthandler
        if os.path.exists(CRASH_FILE) and os.path.getsize(CRASH_FILE) > 300_000:
            os.replace(CRASH_FILE, CRASH_FILE + ".old")
        _crash_fh = open(CRASH_FILE, "a", encoding="utf-8")
        _crash_fh.write(f"--- 시작 {time.strftime('%Y-%m-%d %H:%M:%S')} v{VERSION}\n")
        _crash_fh.flush()
        faulthandler.enable(file=_crash_fh)
        # 파이썬 내부의 치명적 오류 메시지도 같은 파일로
        try:
            os.dup2(_crash_fh.fileno(), 2)
            sys.stderr = _crash_fh
        except OSError:
            pass
    except Exception:
        pass


def main():
    setup_logging()
    if IS_WIN:
        try:  # 고해상도 화면에서 글자 흐림 방지
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    if "--uninstall" in sys.argv:
        uninstall_flow()
        return
    auto = "--autostart" in sys.argv
    if not auto and not install_flow():
        return
    if already_running():
        if auto:
            return
        try:                    # 이미 켜져 있는(숨어 있는) 창을 앞으로 띄워 달라고 표시
            with open(SHOW_REQUEST, "w") as f:
                f.write("1")
        except OSError:
            tmp = tk.Tk()
            tmp.withdraw()
            messagebox.showinfo(APP_TITLE, "문서 체크리스트가 이미 실행 중이에요.\n"
                                           "시계 옆 아이콘을 눌러 보세요.", parent=tmp)
            tmp.destroy()
        return
    root = tk.Tk()
    # 오류가 나도 꺼지지 않고 error_log.txt에 기록
    root.report_callback_exception = lambda et, ev, tb: log_error(
        "".join(traceback.format_exception(et, ev, tb)))
    try:
        App(root)
    except Exception:
        log_error(traceback.format_exc())
        messagebox.showerror(APP_TITLE, "시작하다 문제가 생겼어요.\n"
                                        f"기록: {LOG_FILE}", parent=root)
        root.destroy()
        return
    root.mainloop()


if __name__ == "__main__":
    main()
