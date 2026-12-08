# -*- coding: utf-8 -*-
"""문서 체크리스트 실행기 (껍데기 exe)

켤 때마다 GitHub에서 최신 프로그램(app/checklist.py)이 있는지 확인하고,
새 버전이 있으면 받아서 실행한다. 인터넷이 안 되면 마지막으로 받아 둔 것,
그것도 없으면 exe 안에 같이 묶어 둔 것을 실행한다.
"""
import os
import sys
import time
import runpy
import ssl
import urllib.request

# ---- 아래 모듈들은 실제 프로그램(checklist.py)이 쓰는 것들. exe에 같이 묶이도록 여기서 미리 불러 둠
import base64, ctypes, faulthandler, hashlib, io, json, pathlib, queue, random   # noqa: E401,F401
import shutil, stat, string, struct, subprocess, threading, traceback, uuid       # noqa: E401,F401
import urllib.error, urllib.parse, webbrowser, zlib                                # noqa: E401,F401
from collections import OrderedDict                                                # noqa: F401
from ctypes import wintypes                                                        # noqa: F401
import tkinter                                                                     # noqa: F401
from tkinter import ttk, messagebox, filedialog                                    # noqa: F401
from PIL import Image, ImageDraw, ImageOps, ImageTk                                # noqa: F401
try:
    import winreg                                                                  # noqa: F401
    import pystray                                                                 # noqa: F401
    import pystray._win32                                                          # noqa: F401
except Exception:
    pass

REPO = "qheoakfqh/doc-checklist"
RAW = f"https://raw.githubusercontent.com/{REPO}/main/app/"
LAUNCHER_VERSION = "1"


def cache_dir():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    d = os.path.join(base, "DocChecklist", "app")
    os.makedirs(d, exist_ok=True)
    return d


def bundled():
    return os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "app", "checklist.py")


def fetch(name, timeout):
    req = urllib.request.Request(RAW + name + f"?t={int(time.time())}",
                                 headers={"Cache-Control": "no-cache", "User-Agent": "DocChecklist"})
    with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as r:
        return r.read()


def read(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def update():
    """최신 프로그램을 받아 두고, 실행할 파일 경로를 돌려줌"""
    d = cache_dir()
    code_p, ver_p = os.path.join(d, "checklist.py"), os.path.join(d, "version.txt")
    have = (read(ver_p) or b"").strip()
    try:
        remote = fetch("version.txt", 5).strip()
        if remote and (remote != have or not os.path.exists(code_p)):
            code = fetch("checklist.py", 30)
            compile(code, "checklist.py", "exec")          # 깨진 파일이면 여기서 걸러짐
            tmp = code_p + ".new"
            with open(tmp, "wb") as f:
                f.write(code)
            os.replace(tmp, code_p)
            with open(ver_p, "wb") as f:
                f.write(remote)
    except Exception:
        pass                                               # 인터넷 안 됨 → 받아 둔 것으로 실행
    if os.path.exists(code_p):
        try:
            compile(read(code_p), "checklist.py", "exec")
            return code_p
        except Exception:
            pass
    return bundled()


def main():
    path = bundled() if "--offline" in sys.argv else update()
    sys.argv = [a for a in sys.argv if a != "--offline"]
    try:
        runpy.run_path(path, run_name="__main__")
    except SystemExit:
        raise
    except Exception:
        if path != bundled():                              # 받은 프로그램이 고장 → 묶여 있던 것으로 실행
            runpy.run_path(bundled(), run_name="__main__")
        else:
            raise


if __name__ == "__main__":
    main()
