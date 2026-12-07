"""
Build script of Manga Panel Extractor.

    python scripts/build.py            # convert .ui files and build the executable
    python scripts/build.py --ui-only  # only convert .ui files to .py files

The .ui files in app/gui/resources/ui are converted with pyuic6 into
<name>_ui.py files next to them, then PyInstaller builds the executable
using main.spec into the dist directory.
"""

import os
import sys
import glob
import argparse
import subprocess

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI_DIR = os.path.join(PROJECT_ROOT, "app", "gui", "resources", "ui")
SPEC_FILE = os.path.join(PROJECT_ROOT, "main.spec")


def convert_ui_to_py() -> None:
    """
    Convert all .ui files in UI_DIR into <name>_ui.py files in the same directory
    """
    ui_files = glob.glob(os.path.join(UI_DIR, "*.ui"))

    print(f"Converting {len(ui_files)} .ui files to .py")

    for ui_file in ui_files:
        # Relative paths keep the generated file headers machine independent
        ui_file = os.path.relpath(ui_file, PROJECT_ROOT).replace(os.sep, "/")
        py_file = os.path.splitext(ui_file)[0] + "_ui.py"
        subprocess.run(
            [sys.executable, "-m", "PyQt6.uic.pyuic", "-x", ui_file, "-o", py_file],
            check=True,
            cwd=PROJECT_ROOT,
        )
        print(f"Converted: {ui_file} -> {py_file}")


def build_executable() -> None:
    """
    Build the executable with PyInstaller
    """
    if sys.version_info[:3] == (3, 10, 0):
        sys.exit(
            "Python 3.10.0 has a bug in its dis module that makes PyInstaller crash "
            "(IndexError: tuple index out of range). Use Python 3.10.1 or newer."
        )
    subprocess.run(
        [sys.executable, "-m", "PyInstaller", "--noconfirm", SPEC_FILE],
        check=True,
        cwd=PROJECT_ROOT,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Manga Panel Extractor")
    parser.add_argument(
        "--ui-only", action="store_true", help="Only convert .ui files to .py files"
    )
    args = parser.parse_args()

    convert_ui_to_py()
    if not args.ui_only:
        build_executable()


if __name__ == "__main__":
    main()
