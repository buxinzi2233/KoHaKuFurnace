"""GUI launch (Kohaku Gems Web UI via aiohttp) + desktop shortcut."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from ._common import PY, ROOT, run

_VALID_LINES = {"", "anima", "moss", "qwen"}


def cmd_gui(extra: list[str] | None = None):
    """Launch the Kohaku Gems Web GUI.

    ``LINE=moss`` or ``LINE=qwen`` opens directly in that model line's mode.
    Extra CLI flags (``--host``, ``--port``, ``--no-browser``) are forwarded to
    ``python -m gui``.
    """
    line = os.environ.get("LINE", "").strip().lower()
    if line not in _VALID_LINES:
        raise SystemExit(f"LINE={line!r}; known: anima, moss, qwen.")
    argv = [PY, "-m", "gui"]
    if line in ("moss", "qwen"):
        argv += ["--mode", line]
    if extra:
        argv += list(extra)
    run(argv)


def _ensure_shortcut_icon() -> Path | None:
    src = ROOT / "icon.png"
    if not src.exists():
        return None
    dst = ROOT / "gui" / "icon.ico"
    if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
        return dst
    try:
        from PIL import Image
    except ImportError:
        print("warn: Pillow not available — skipping icon conversion", file=sys.stderr)
        return None
    try:
        img = Image.open(src)
        if img.mode != "RGBA":
            img = img.convert("RGBA")
        img.save(
            dst,
            format="ICO",
            sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
        )
    except Exception as exc:  # noqa: BLE001
        print(f"warn: could not convert icon.png → icon.ico: {exc}", file=sys.stderr)
        return None
    return dst


def _write_shortcut(shortcut_path: Path, target: Path, icon: Path) -> bool:
    env = {
        **os.environ,
        "_SC_PATH": str(shortcut_path),
        "_SC_TARGET": str(target),
        "_SC_ARGS": f'"{ROOT / "tasks.py"}" gui',
        "_SC_WD": str(ROOT),
        "_SC_DESC": "Anima LoRA Kohaku Web GUI",
        "_SC_ICON": str(icon),
    }
    ps = (
        "$ws = New-Object -ComObject WScript.Shell;"
        "$sc = $ws.CreateShortcut($env:_SC_PATH);"
        "$sc.TargetPath = $env:_SC_TARGET;"
        "$sc.Arguments = $env:_SC_ARGS;"
        "$sc.WorkingDirectory = $env:_SC_WD;"
        "$sc.Description = $env:_SC_DESC;"
        "$sc.IconLocation = $env:_SC_ICON;"
        "$sc.Save()"
    )
    print(f"  > Creating shortcut: {shortcut_path}")
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps], cwd=ROOT, env=env
    )
    return result.returncode == 0


def cmd_gui_shortcut(_extra):
    """Create Windows shortcuts ('Anima LoRA GUI.lnk') that launch the Kohaku Gems Web GUI."""
    if sys.platform != "win32":
        raise SystemExit("gui-shortcut is Windows-only.")
    pythonw = Path(PY).with_name("pythonw.exe")
    target = pythonw if pythonw.exists() else Path(PY)
    icon = _ensure_shortcut_icon() or target

    install_shortcut = ROOT / "Anima LoRA GUI.lnk"
    install_ok = _write_shortcut(install_shortcut, target, icon)

    user = Path(os.environ.get("USERPROFILE", ""))
    candidates = [user / "Desktop", user / "OneDrive" / "Desktop", Path.home() / "Desktop"]
    desktop = next((d for d in candidates if d.is_dir()), None)
    desktop_ok = False
    if desktop is not None:
        desktop_ok = _write_shortcut(desktop / "Anima LoRA GUI.lnk", target, icon)

    if not install_ok and not desktop_ok:
        raise SystemExit("Failed to create Windows shortcut.")
