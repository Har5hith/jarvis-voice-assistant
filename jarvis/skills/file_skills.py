"""File & folder control. Deletes go to the Recycle Bin and are gated by config."""
import os
import shutil
import subprocess
from pathlib import Path

from jarvis.skills.runtime import get_output_dir

_ALLOW_DELETE = False
_DOCS = Path(os.path.expanduser("~")) / "Documents"


def configure(allow_delete: bool):
    global _ALLOW_DELETE
    _ALLOW_DELETE = allow_delete


def _resolve(path: str) -> Path:
    """Expand env vars/~, and treat bare names as living under Documents."""
    raw = os.path.expandvars(os.path.expanduser(path.strip()))
    p = Path(raw)
    if not p.is_absolute():
        p = _DOCS / p
    return p


def create_folder(path: str) -> str:
    """Create a new folder (any missing parents are created too).

    Args:
        path: Folder path or name. Bare names are created under Documents.
    """
    p = _resolve(path)
    try:
        p.mkdir(parents=True, exist_ok=True)
        return f"Created folder {p.name}."
    except Exception as e:
        return f"Couldn't create that folder: {e}"


def create_file(path: str, content: str = "") -> str:
    """Create a text file, optionally with content.

    Args:
        path: File path or name (bare names go under Documents).
        content: Optional initial text.
    """
    p = _resolve(path)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return f"Created file {p.name}."
    except Exception as e:
        return f"Couldn't create that file: {e}"


def rename_path(path: str, new_name: str) -> str:
    """Rename a file or folder (keeps it in the same location).

    Args:
        path: Existing file/folder path.
        new_name: New name only (not a full path).
    """
    p = _resolve(path)
    if not p.exists():
        return f"I can't find {path}."
    try:
        target = p.with_name(new_name.strip())
        p.rename(target)
        return f"Renamed to {target.name}."
    except Exception as e:
        return f"Couldn't rename: {e}"


def move_path(source: str, destination_folder: str) -> str:
    """Move a file or folder into another folder.

    Args:
        source: File/folder to move.
        destination_folder: Target folder (created if needed).
    """
    src, dst = _resolve(source), _resolve(destination_folder)
    if not src.exists():
        return f"I can't find {source}."
    try:
        dst.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst / src.name))
        return f"Moved {src.name} into {dst.name}."
    except Exception as e:
        return f"Couldn't move it: {e}"


def search_files(name: str, root: str = "") -> str:
    """Search for files/folders whose name contains a phrase.

    Args:
        name: Text to look for in file names.
        root: Folder to search under (default: your user home). Bare names
            resolve under Documents.
    """
    base = _resolve(root) if root else Path(os.path.expanduser("~"))
    needle, hits = name.strip().lower(), []
    try:
        for dirpath, dirs, files in os.walk(base):
            # skip noisy/hidden system dirs for speed
            dirs[:] = [d for d in dirs if not d.startswith((".", "$")) and
                       d not in ("node_modules", "AppData", "Windows")]
            for f in files:
                if needle in f.lower():
                    hits.append(str(Path(dirpath) / f))
                    if len(hits) >= 10:
                        break
            if len(hits) >= 10:
                break
    except Exception as e:
        return f"Search error: {e}"
    if not hits:
        return f"No files matching '{name}'."
    listing = "; ".join(Path(h).name for h in hits[:10])
    return f"Found {len(hits)} match(es): {listing}"


def delete_path(path: str) -> str:
    """Delete a file or folder to the Recycle Bin. Disabled unless allowed in config.

    Args:
        path: File/folder to delete.
    """
    if not _ALLOW_DELETE:
        return ("Deleting is off for safety. Enable allow_file_delete in "
                "config.yaml to use it.")
    p = _resolve(path)
    if not p.exists():
        return f"I can't find {path}."
    safe = str(p).replace("'", "''")
    kind = "DeleteDirectory" if p.is_dir() else "DeleteFile"
    ps = ("Add-Type -AssemblyName Microsoft.VisualBasic; "
          f"[Microsoft.VisualBasic.FileIO.FileSystem]::{kind}("
          f"'{safe}','OnlyErrorDialogs','SendToRecycleBin')")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                           capture_output=True, text=True)
        if r.returncode == 0:
            return f"Sent {p.name} to the Recycle Bin."
        return f"Couldn't delete {p.name}."
    except Exception as e:
        return f"Delete error: {e}"


def save_text_to_file(filename: str, content: str) -> str:
    """Save generated text (scripts, captions, descriptions, notes) to a file.

    Use this for long content the user asked you to create so it isn't only
    spoken aloud. Files land in Documents/Jarvis.

    Args:
        filename: Name like 'reel_script.txt'.
        content: The full text to save.
    """
    out = get_output_dir() / filename.strip()
    try:
        out.write_text(content, encoding="utf-8")
        return f"Saved to {out.name} in your Documents/Jarvis folder."
    except Exception as e:
        return f"Couldn't save the file: {e}"
