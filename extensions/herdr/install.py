"""Install the optional macOS Flowmap panel for a trusted local map directory."""

from pathlib import Path
import argparse
import json
import os
import sys
import tempfile


def install(maps, home, update=False):
    if sys.platform != "darwin":
        raise ValueError("This extension requires macOS.")
    maps = maps.expanduser().resolve(strict=True)
    if not maps.is_dir():
        raise ValueError("Choose a map directory.")
    parent = home.expanduser().resolve(strict=True) / "mods"
    if not parent.is_dir():
        raise ValueError("Start Herdr once to create the configuration folder.")
    dest = parent / "flowmap"
    if dest.is_symlink() or (dest.exists() and (not update or not dest.is_dir())):
        raise ValueError(
            f"Existing panel preserved. Use --update for an installed directory. {dest}"
        )
    src = Path(__file__).resolve().parent / "flowmap"
    status = src.parent / "status.json"
    if not status.exists():
        status = src.parents[2] / "flowmap/scripts/status.json"
    stages = json.loads(status.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(dir=parent.parent) as folder:
        tmp = Path(folder) / "flowmap"
        tmp.mkdir()
        for name in ("main.js", "icon.svg", "mod.json"):
            data = (src / name).read_text(encoding="utf-8")
            if name == "main.js":
                data = data.replace("__STAGES__", json.dumps(stages))
                data = data.replace("__MAP_DIR__", json.dumps(str(maps)))
            (tmp / name).write_text(data, encoding="utf-8")
        backup = None
        if dest.exists():
            if not update or dest.is_symlink():
                raise ValueError(f"Refusing to replace {dest}")
            backup = (
                Path(tempfile.mkdtemp(prefix="flowmap-backup-", dir=parent.parent))
                / "flowmap"
            )
            dest.rename(backup)
        try:
            tmp.rename(dest)
        except OSError:
            if backup:
                backup.rename(dest)
            raise
        if backup:
            print("Backup", backup)
    print("Installed", dest)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--maps", type=Path, required=True)
    ap.add_argument(
        "--home",
        type=Path,
        default=Path(
            os.environ.get("HERDR_APP_HOME") or Path.home() / ".config/herdr-app"
        ),
    )
    ap.add_argument(
        "--update", action="store_true", help="Back up and replace the installed panel"
    )
    args = ap.parse_args()
    try:
        install(args.maps, args.home, args.update)
    except (ValueError, OSError) as e:
        ap.error(str(e))
