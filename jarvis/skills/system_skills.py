"""Windows OS-control skills.

Each function is a *tool* exposed to Gemini. The docstring and type hints
ARE the schema the model reads, so keep them clear and accurate.
Return a short human-readable status string — Jarvis speaks it back.
"""
import ctypes
import os
import shutil
import subprocess
import urllib.parse
import webbrowser
from datetime import datetime
from pathlib import Path

from jarvis.skills.runtime import get_output_dir

# ── Safety flag, set from config at startup ──────────────────────────────
_ALLOW_POWER = False
_rec_proc = None  # active screen-recording process, if any


def configure(allow_power: bool):
    global _ALLOW_POWER
    _ALLOW_POWER = allow_power


def _ps(script: str):
    """Run a PowerShell one-liner, returning the CompletedProcess."""
    return subprocess.run(
        ["powershell", "-NoProfile", "-Command", script],
        capture_output=True, text=True,
    )


# ── Friendly name -> launch command ──────────────────────────────────────
_APP_MAP = {
    "chrome": "chrome", "google chrome": "chrome", "browser": "chrome",
    "edge": "msedge", "firefox": "firefox",
    "notepad": "notepad", "notes": "notepad",
    "calculator": "calc", "calc": "calc",
    "explorer": "explorer", "file explorer": "explorer", "files": "explorer",
    "spotify": "spotify", "vscode": "code", "vs code": "code", "code": "code",
    "cmd": "cmd", "command prompt": "cmd", "terminal": "wt",
    "settings": "ms-settings:", "task manager": "taskmgr",
    "paint": "mspaint", "word": "winword", "excel": "excel", "powerpoint": "powerpnt",
    # creative tools (must be on PATH or resolvable by name)
    "after effects": "afterfx", "premiere": "premiere", "photoshop": "photoshop",
    "blender": "blender", "obs": "obs", "discord": "discord", "steam": "steam",
    "notion": "notion", "obsidian": "obsidian", "whatsapp": "whatsapp:",
}

# Virtual-key codes for media/volume keys.
_VK = {
    "vol_up": 0xAF, "vol_down": 0xAE, "mute": 0xAD,
    "play_pause": 0xB3, "next": 0xB0, "prev": 0xB1,
}


def _tap_key(vk: int):
    ctypes.windll.user32.keybd_event(vk, 0, 0, 0)   # key down
    ctypes.windll.user32.keybd_event(vk, 0, 2, 0)   # key up


# ── Tools ────────────────────────────────────────────────────────────────
def open_application(app_name: str) -> str:
    """Open or launch an application on the Windows PC.

    Args:
        app_name: App to open, e.g. 'chrome', 'notepad', 'spotify',
            'calculator', 'vscode', 'settings', 'file explorer'.
    """
    cmd = _APP_MAP.get(app_name.strip().lower(), app_name.strip())
    try:
        subprocess.Popen(f'start "" {cmd}', shell=True)
        return f"Opening {app_name}."
    except Exception as e:
        return f"I couldn't open {app_name}: {e}"


def close_application(app_name: str) -> str:
    """Close or quit a running application by name.

    Args:
        app_name: App/process to close, e.g. 'chrome', 'notepad', 'spotify'.
    """
    proc = _APP_MAP.get(app_name.strip().lower(), app_name.strip())
    exe = proc if proc.endswith(".exe") else proc + ".exe"
    try:
        r = subprocess.run(
            ["taskkill", "/IM", exe, "/F"], capture_output=True, text=True
        )
        if r.returncode == 0:
            return f"Closed {app_name}."
        return f"{app_name} doesn't seem to be running."
    except Exception as e:
        return f"Error closing {app_name}: {e}"


def open_website(query_or_url: str) -> str:
    """Open a website in the default browser, or web-search a phrase.

    Args:
        query_or_url: A full URL ('https://...' or 'github.com') OR a
            search phrase like 'weather in Paris tomorrow'.
    """
    q = query_or_url.strip()
    first = q.split()[0] if q else ""
    if q.startswith(("http://", "https://")) or ("." in first and " " not in q):
        url = q if q.startswith("http") else "https://" + q
    else:
        url = "https://www.google.com/search?q=" + urllib.parse.quote(q)
    webbrowser.open(url)
    return f"Opening {url}"


def adjust_volume(direction: str, steps: int = 3) -> str:
    """Raise, lower, or mute the system volume.

    Args:
        direction: One of 'up', 'down', or 'mute'.
        steps: Number of increments (each ~2%). Ignored for 'mute'.
    """
    d = direction.strip().lower()
    if d == "mute":
        _tap_key(_VK["mute"])
        return "Toggled mute."
    if d not in ("up", "down"):
        return "Say volume up, down, or mute."
    vk = _VK["vol_up"] if d == "up" else _VK["vol_down"]
    for _ in range(max(1, steps)):
        _tap_key(vk)
    return f"Volume {d}."


def media_control(action: str) -> str:
    """Control media playback — works with Spotify, YouTube, most players.

    Args:
        action: One of 'play', 'pause', 'playpause', 'next', 'previous'.
    """
    a = action.strip().lower()
    if a in ("play", "pause", "playpause", "toggle"):
        _tap_key(_VK["play_pause"])
        return "Toggled playback."
    if a in ("next", "skip"):
        _tap_key(_VK["next"])
        return "Next track."
    if a in ("previous", "prev", "back"):
        _tap_key(_VK["prev"])
        return "Previous track."
    return f"Unknown media action: {action}"


def get_current_time() -> str:
    """Get the current date and time."""
    return datetime.now().strftime("It's %A, %B %d, %I:%M %p.")


def lock_computer() -> str:
    """Lock the Windows workstation (sign-in screen)."""
    ctypes.windll.user32.LockWorkStation()
    return "Locking the computer."


def system_power(action: str) -> str:
    """Shut down, restart, or sleep the PC. Disabled unless allowed in config.

    Args:
        action: One of 'shutdown', 'restart', 'sleep'.
    """
    if not _ALLOW_POWER:
        return ("Power control is off for safety. "
                "Enable allow_power_control in config.yaml to use it.")
    a = action.strip().lower()
    if a == "shutdown":
        subprocess.Popen(["shutdown", "/s", "/t", "30"])
        return "Shutting down in 30 seconds. Say cancel shutdown to stop."
    if a == "restart":
        subprocess.Popen(["shutdown", "/r", "/t", "30"])
        return "Restarting in 30 seconds. Say cancel shutdown to stop."
    if a == "sleep":
        subprocess.Popen(
            ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"]
        )
        return "Going to sleep."
    return f"Unknown power action: {action}"


def cancel_shutdown() -> str:
    """Cancel a pending shutdown or restart."""
    subprocess.Popen(["shutdown", "/a"])
    return "Cancelled the pending shutdown."


def set_brightness(level: int) -> str:
    """Set the laptop screen brightness to a percentage (0-100).

    Args:
        level: Brightness percent, 0 to 100.
    """
    level = max(0, min(100, int(level)))
    r = _ps("(Get-WmiObject -Namespace root/WMI -Class "
            f"WmiMonitorBrightnessMethods).WmiSetBrightness(1,{level})")
    if r.returncode == 0:
        return f"Brightness set to {level} percent."
    return "I couldn't change brightness (usually only works on laptop displays)."


_FOLDERS = {
    "desktop": "%USERPROFILE%\\Desktop", "downloads": "%USERPROFILE%\\Downloads",
    "documents": "%USERPROFILE%\\Documents", "pictures": "%USERPROFILE%\\Pictures",
    "music": "%USERPROFILE%\\Music", "videos": "%USERPROFILE%\\Videos",
    "home": "%USERPROFILE%",
}


def open_folder(path_or_name: str) -> str:
    """Open File Explorer at a folder.

    Args:
        path_or_name: A known name ('downloads', 'desktop', 'documents',
            'pictures', 'music', 'videos') or a full folder path.
    """
    key = path_or_name.strip().lower()
    target = os.path.expandvars(_FOLDERS.get(key, path_or_name.strip()))
    if not Path(target).exists():
        return f"I can't find the folder {path_or_name}."
    subprocess.Popen(["explorer", target])
    return f"Opening {path_or_name}."


def take_screenshot() -> str:
    """Capture the whole screen and save it to Documents/Jarvis."""
    out = get_output_dir() / f"screenshot_{datetime.now():%Y%m%d_%H%M%S}.png"
    safe = str(out).replace("'", "''")
    script = (
        "Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
        "$b=[System.Windows.Forms.SystemInformation]::VirtualScreen; "
        "$bmp=New-Object System.Drawing.Bitmap($b.Width,$b.Height); "
        "$g=[System.Drawing.Graphics]::FromImage($bmp); "
        "$g.CopyFromScreen($b.Location,[System.Drawing.Point]::Empty,$b.Size); "
        f"$bmp.Save('{safe}'); $g.Dispose(); $bmp.Dispose()"
    )
    r = _ps(script)
    if r.returncode == 0:
        return f"Screenshot saved as {out.name}."
    return "I couldn't take the screenshot."


def start_screen_recording() -> str:
    """Start recording the screen to a video file (requires ffmpeg on PATH)."""
    global _rec_proc
    if _rec_proc and _rec_proc.poll() is None:
        return "I'm already recording."
    if not shutil.which("ffmpeg"):
        return "Screen recording needs ffmpeg installed and on your PATH."
    out = get_output_dir() / f"recording_{datetime.now():%Y%m%d_%H%M%S}.mp4"
    _rec_proc = subprocess.Popen(
        ["ffmpeg", "-y", "-f", "gdigrab", "-framerate", "30",
         "-i", "desktop", str(out)],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    return "Screen recording started. Say stop recording when you're done."


def stop_screen_recording() -> str:
    """Stop the current screen recording and save the video."""
    global _rec_proc
    if not _rec_proc or _rec_proc.poll() is not None:
        return "I'm not recording right now."
    try:
        _rec_proc.communicate(input=b"q", timeout=5)  # graceful ffmpeg stop
    except Exception:
        _rec_proc.terminate()
    _rec_proc = None
    return "Recording saved to your Documents/Jarvis folder."
