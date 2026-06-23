#!/usr/bin/env python3

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


def venv_bin(venv_dir: Path, name: str) -> Path:
    scripts_dir = "Scripts" if sys.platform.startswith("win") else "bin"
    suffix = ".exe" if sys.platform.startswith("win") and not name.endswith(".exe") else ""
    return venv_dir / scripts_dir / f"{name}{suffix}"


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    extra_dir = repo_root / "extra"
    dist_dir = extra_dir / "dist"
    requirements = extra_dir / "requirements-cli-build.txt"
    entrypoint = extra_dir / "assessio_cli.py"

    dist_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="assessio-build-") as tmp:
        build_root = Path(tmp)
        venv_dir = build_root / "venv"

        run([sys.executable, "-m", "venv", str(venv_dir)])
        python = venv_bin(venv_dir, "python")
        pyinstaller = venv_bin(venv_dir, "pyinstaller")

        run([str(python), "-m", "pip", "install", "--quiet", "--upgrade", "pip"])
        run([str(python), "-m", "pip", "install", "--quiet", "-r", str(requirements)])

        workpath = build_root / "build"
        specpath = build_root / "spec"
        if sys.platform.startswith("win"):
            binary_path = dist_dir / "assessio.exe"
        else:
            binary_path = dist_dir / "assessio"

        if binary_path.exists():
            binary_path.unlink()

        run(
            [
                str(pyinstaller),
                "--clean",
                "--noconfirm",
                "--onefile",
                "--hidden-import",
                "tkinter",
                "--hidden-import",
                "tkinter.ttk",
                "--hidden-import",
                "tkinter.filedialog",
                "--hidden-import",
                "tkinter.messagebox",
                "--name",
                "assessio",
                "--distpath",
                str(dist_dir),
                "--workpath",
                str(workpath),
                "--specpath",
                str(specpath),
                str(entrypoint),
            ]
        )

        print(f"Built {binary_path}")


if __name__ == "__main__":
    main()
