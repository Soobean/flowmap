"""Install the optional macOS Flowmap panel for a trusted local map directory."""

from pathlib import Path
import argparse
import json
import os
import sys
import tempfile


def install(maps, home):
    if sys.platform != "darwin":
        raise ValueError("This extension requires macOS.")
    maps = maps.expanduser().resolve(strict=True)
    if not maps.is_dir():
        raise ValueError("Choose a map directory.")
    parent = home.expanduser().resolve(strict=True) / "mods"
    if not parent.is_dir():
        raise ValueError("Start Herdr once to create the configuration folder.")
    dest = parent / "flowmap"
    if dest.exists() or dest.is_symlink():
        raise ValueError(f"Existing panel preserved. Move it before installing. {dest}")
    src = Path(__file__).resolve().parent / "flowmap"
    with tempfile.TemporaryDirectory(dir=parent.parent) as folder:
        tmp = Path(folder) / "flowmap"
        tmp.mkdir()
        for name in ("main.js", "icon.svg", "mod.json"):
            data = (src / name).read_text(encoding="utf-8")
            if name == "main.js":
                data = data.replace("__MAP_DIR__", json.dumps(str(maps)))
            (tmp / name).write_text(data, encoding="utf-8")
        tmp.rename(dest)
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
    args = ap.parse_args()
    try:
        install(args.maps, args.home)
    except (ValueError, OSError) as e:
        ap.error(str(e))
