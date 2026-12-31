"""Install the Flowmap skill inside a selected project. No network or dependencies."""

import argparse
import shutil
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
START = "<!-- flowmap:begin -->"
END = "<!-- flowmap:end -->"


def install(project, target, rules, update=False):
    project = project.expanduser().resolve(strict=True)
    if not project.is_dir():
        raise ValueError("Choose a project directory.")
    jobs = []
    edits = []
    for tool, folder, guide in (
        ("codex", ".agents", "AGENTS.md"),
        ("claude", ".claude", "CLAUDE.md"),
    ):
        if target not in (tool, "both"):
            continue
        dest = project / folder / "skills" / "flowmap"
        if not dest.resolve().is_relative_to(project) or dest.is_symlink():
            raise ValueError(
                f"Cannot install through a link or outside the project. {dest}"
            )
        if dest.exists():
            if not dest.is_dir():
                raise ValueError(f"Expected a directory at {dest}")

            def files(root):
                return {
                    x.relative_to(root): x.read_bytes()
                    for x in root.rglob("*")
                    if x.is_file()
                    and not {"__pycache__", ".ruff_cache"}.intersection(x.parts)
                    and x.suffix != ".pyc"
                }

            if files(dest) != files(HERE / "flowmap"):
                if not update:
                    raise ValueError(
                        f"Existing skill differs. Use --update to back it up and replace it. {dest}"
                    )
                jobs.append(dest)
        else:
            jobs.append(dest)
        if rules:
            path = project / guide
            if path.is_symlink():
                raise ValueError(
                    f"Cannot append to a symlinked instructions file. {path}"
                )
            current = path.read_bytes().decode("utf-8") if path.exists() else ""
            if START in current and END in current:
                continue
            if START in current or END in current:
                raise ValueError(f"Check the existing rule markers. {path}")
            rule = (
                (HERE / "rules/flowmap.md")
                .read_text(encoding="utf-8")
                .replace("SKILL_PATH", f"{folder}/skills/flowmap/SKILL.md")
            )
            edits.append(
                (
                    path,
                    ("\n\n" if current else "")
                    + START
                    + "\n"
                    + rule.strip()
                    + "\n"
                    + END
                    + "\n",
                )
            )
    for dest in jobs:
        dest.parent.mkdir(parents=True, exist_ok=True)
        root = dest.parent.parent
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            staged = Path(tmp) / "flowmap"
            shutil.copytree(
                HERE / "flowmap",
                staged,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".ruff_cache"),
            )
            backup = None
            if dest.exists():
                if not update or dest.is_symlink():
                    raise ValueError(f"Refusing to replace {dest}")
                backup = (
                    Path(tempfile.mkdtemp(prefix="flowmap-backup-", dir=root))
                    / "flowmap"
                )
                dest.rename(backup)
            try:
                staged.rename(dest)
            except OSError:
                if backup:
                    backup.rename(dest)
                raise
            if backup:
                print("Backup", backup)
        print("Installed", dest)
    for path, block in edits:
        with path.open("ab") as stream:
            stream.write(block.encode("utf-8"))
        print("Rules added", path)
    if not jobs and not edits:
        print("Already installed")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--target", choices=["codex", "claude", "both"], required=True)
    ap.add_argument(
        "--rules",
        action="store_true",
        help="Append architecture notices to the selected tools' project instructions",
    )
    ap.add_argument(
        "--update",
        action="store_true",
        help="Back up and replace a different installed skill",
    )
    args = ap.parse_args()
    try:
        install(args.project, args.target, args.rules, args.update)
    except (OSError, ValueError) as e:
        ap.error(str(e))
