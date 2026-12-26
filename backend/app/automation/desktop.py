import ctypes
import os
import platform
import subprocess
from urllib.parse import urlparse
import webbrowser

from backend.app.core.config import settings

ALLOWED_WINDOWS_APPS: dict[str, list[str]] = {
    "notepad": ["notepad.exe"],
    "calculator": ["calc.exe"],
    "explorer": ["explorer.exe"],
    "terminal": ["wt.exe"],
    "powershell": ["powershell.exe"],
    "cmd": ["cmd.exe"],
    "vscode": ["cmd.exe", "/c", "start", "", "code"],
    "chrome": ["cmd.exe", "/c", "start", "", "chrome"],
    "edge": ["cmd.exe", "/c", "start", "", "msedge"],
    "taskmgr": ["taskmgr.exe"],
    "settings": ["cmd.exe", "/c", "start", "", "ms-settings:"],
}

MEDIA_VIRTUAL_KEYS: dict[str, int] = {
    "mute": 0xAD,
    "volume_down": 0xAE,
    "volume_up": 0xAF,
    "next_track": 0xB0,
    "prev_track": 0xB1,
    "play_pause": 0xB3,
}


def _send_virtual_key(vk_code: int) -> None:
    if platform.system() != "Windows":
        raise PermissionError("Media controls are currently limited to Windows")
    user32 = ctypes.windll.user32
    user32.keybd_event(vk_code, 0, 0, 0)
    user32.keybd_event(vk_code, 0, 2, 0)


def run_desktop_action(action: str, value: str = "") -> dict:
    """Execute an allowlisted desktop automation action when enabled."""
    if not settings.automation_enabled:
        raise PermissionError("Desktop automation is disabled")

    action = action.strip().lower()
    value = value.strip()

    if action == "open_url":
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("Only http(s) URLs are allowed")
        webbrowser.open(value)
        return {"action": action, "status": "opened", "value": value}

    if action == "open_folder":
        if platform.system() != "Windows":
            raise PermissionError("Folder automation is currently limited to Windows")
        folder = os.path.abspath(os.path.expandvars(value))
        if not os.path.isdir(folder):
            raise ValueError("Folder does not exist")
        subprocess.Popen(["explorer.exe", folder], shell=False)
        return {"action": action, "status": "opened", "value": folder}

    if action == "open_app":
        command = ALLOWED_WINDOWS_APPS.get(value.lower())
        if platform.system() != "Windows" or command is None:
            raise ValueError("App is not supported")
        subprocess.Popen(command, shell=False)
        return {"action": action, "status": "opened", "value": value.lower()}

    if action == "media_control":
        vk_code = MEDIA_VIRTUAL_KEYS.get(value.lower())
        if vk_code is None:
            raise ValueError(
                f"Unsupported media control '{value}'. Allowed: {', '.join(MEDIA_VIRTUAL_KEYS)}"
            )
        _send_virtual_key(vk_code)
        return {"action": action, "status": "executed", "value": value.lower()}

    if action == "set_clipboard":
        if platform.system() != "Windows":
            raise PermissionError("Clipboard automation is currently limited to Windows")
        subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", "Set-Clipboard -Value $input"],
            input=value,
            text=True,
            check=True,
        )
        return {"action": action, "status": "copied", "length": len(value)}

    if action == "get_clipboard":
        if platform.system() != "Windows":
            raise PermissionError("Clipboard automation is currently limited to Windows")
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", "Get-Clipboard"],
            capture_output=True,
            text=True,
            check=True,
        )
        return {"action": action, "status": "read", "value": result.stdout.strip()}

    if action == "search_files":
        parts = value.split("|", 1)
        folder = os.path.abspath(os.path.expandvars(parts[0].strip()))
        pattern = parts[1].strip().lower() if len(parts) > 1 else ""
        if not os.path.isdir(folder):
            raise ValueError("Folder does not exist")
        matches: list[str] = []
        for root, _, files in os.walk(folder):
            for name in files:
                if not pattern or pattern in name.lower():
                    matches.append(os.path.join(root, name))
                    if len(matches) >= 25:
                        return {"action": action, "status": "found", "files": matches}
        return {"action": action, "status": "found", "files": matches}

    raise ValueError("Unsupported desktop action")
