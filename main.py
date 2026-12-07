"""
Entry point of Manga Panel Extractor.

Without arguments the GUI is started, otherwise the arguments are handled by the CLI.
Run `python main.py --help` to see the CLI options.
"""

import os
import sys


def main() -> int:
    # Windowed executables have no console, so stdout/stderr are None and any
    # print or progress bar would crash
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")

    if len(sys.argv) == 1:
        from app.gui.main import start_gui

        start_gui()
        return 0

    from app.cli.main import main as cli_main

    return cli_main()


if __name__ == "__main__":
    sys.exit(main())
