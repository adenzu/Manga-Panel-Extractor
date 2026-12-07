# Manga Panel Extractor

A program that takes manga pages and extracts the panels on them, either with a YOLOv5 based AI model or with a classical image processing method. The classical method was inspired by this [paper](reports/external/related-paper.pdf). Thanks to Xufang Pang, Ying Cao, Rynson W.H. Lau, and Antoni B. Chan for their work.

Please read the [report](reports/internal/report.pdf) for a detailed explanation of the implemented algorithm(s), and see the [examples](tests/data/test_performance/README.md#examples) to check in advance whether it works on your images.

> [!NOTE]
> This program is designed specifically for manga and may not work correctly with manhwas, webtoons or other similar formats.

## Features

- **Two extraction methods**
  - **AI:** a YOLOv5 model trained to detect panels, runs on an NVIDIA GPU when available.
  - **Classical:** background and contour analysis, with optional *split joint panels* and a more aggressive *fallback* method.
- **Merge modes:** extract every panel separately, or merge the panels of vertical or horizontal stripes into single images.
- **Output to separate folders:** each page's panels go into a folder of their own.
- **GUI and CLI:** a desktop app for Windows, Linux and macOS, and a command line interface for batch processing.

## Usage

### Website by [avan06](https://github.com/avan06) (Recommended)

1. Go to https://huggingface.co/spaces/avans06/AdenzuMangaPanelExtractor
2. Usage is explained through the interface.

### Website

Runs the classical method in your browser, nothing is uploaded.

1. Go to https://adenzu.github.io/Manga-Panel-Extractor/
2. Select image files of the manga pages you want to extract panels of.
3. Optionally check `Fallback` to apply a more aggressive method when the first one fails.
4. Click `Start`. Click `Cancel` to cancel the extraction whenever you want.
5. Click `Download` to download a zip file containing all the panels.

- **Note:** Too many images at once may make your computer lag.

### Desktop App

1. [Download the latest release](https://github.com/adenzu/Manga-Panel-Extractor/releases/latest) for your operating system and extract it:
   - **Windows:** `MangaPanelExtractor-<version>-windows-x64.zip`, run `MangaPanelExtractor.exe` inside it.
   - **Linux:** `MangaPanelExtractor-<version>-linux-x64.tar.gz`, run `./MangaPanelExtractor` inside it.
   - **macOS (Apple Silicon):** `MangaPanelExtractor-<version>-macos-arm64.zip`, open `MangaPanelExtractor.app`. The app is not signed, so the first time right click it and choose `Open`.
2. Wait for the splash screen to finish loading the AI model.
3. Select the input directory containing the manga page images. Each image should be one manga page.
4. Choose the output directory where the extracted panels will be saved.
5. Optionally check "Output To Separate Folders" to extract each page's panels into a folder of its own.
6. Optionally pick a "Merge Mode": "None" extracts all panels separately, "Vertical"/"Horizontal" merge the panels of vertical/horizontal stripes.
7. Click "Start" to begin. The progress is shown at the bottom of the window. Click "Cancel" to stop.

The desktop app always uses the AI model. The released builds run it on the CPU, because a build with GPU support exceeds GitHub's 2 GB file limit; [run from source](#from-source) to use an NVIDIA GPU.

### Command Line

The released executables and `main.py` accept the same arguments. Without arguments the GUI starts.

```bash
python main.py [input_dir] [output_dir] [-a] [-s] [-f]
python main.py [input_img_path] [output_dir] [-a] [-s] [-f]
python main.py -g
```

- `[input_dir]` / `[input_img_path]`: Input directory, or a single input image.
- `[output_dir]` (optional): Output directory, created if missing. Defaults to the input directory, or the image's directory.
- `-a` or `--ai` (optional): Use the AI model instead of the classical method.
- `-s` or `--split-joint-panels` (optional): Split joint panels (classical method only). **This slows down the extraction up to ten fold.**
- `-f` or `--fallback` (optional): Fall back to a more aggressive method if the first one fails (classical method only).
- `-g` or `--gui` (optional): Start the GUI.

Panels are saved as `<page name>_<index>.<page extension>`. On Windows the released executable has no console window, so it prints nothing; check the output directory.

## From Source

Requires Python 3.10 (3.10.1 or newer to build the executable, PyInstaller crashes on 3.10.0).

```bash
git clone https://github.com/adenzu/Manga-Panel-Extractor.git
cd Manga-Panel-Extractor
python -m venv .venv
# Windows:      .venv\Scripts\activate
# Linux/macOS:  source .venv/bin/activate

# 1. Install PyTorch first. With an NVIDIA GPU install a CUDA build:
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126
#    Without an NVIDIA GPU install the CPU build instead (on macOS just `pip install torch torchvision`):
#    pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu

# 2. Install the rest
pip install -r requirements.txt

# 3. yolov5 pulls opencv-python, make sure the contrib build of OpenCV is the one in place
pip install --force-reinstall --no-deps opencv-contrib-python-headless

# 4. Run, without arguments for the GUI or with the arguments described in Command Line
python main.py
```

- **GPU:** a plain `pip install torch` on Windows installs the **CPU-only** build, so the AI model silently runs on the CPU. Check with `python -c "import torch; print(torch.cuda.is_available())"`, it should print `True` on a machine with an NVIDIA GPU. The `cu126` build works with NVIDIA drivers 528 or newer.
- The program prints which device the AI model runs on when it is loaded, and why when it falls back to the CPU.

## Development

### Project Structure

```
main.py                       entry point: GUI without arguments, CLI otherwise
VERSION                       major.minor version of the releases
app/cli/                      command line interface
app/core/panel.py             classical and AI panel extraction
app/core/model.py             YOLOv5 model loading (GPU/CPU)
app/core/resources/           trained model checkpoint (best.pt)
app/gui/                      PyQt6 GUI, .ui files are in app/gui/resources/ui
docs/                         website (GitHub Pages)
scripts/build.py              UI conversion and executable build
scripts/generate_examples.py  regenerates the examples page
tests/                        tests, sample pages and example results
```

### Testing

```bash
pip install pytest
pytest -v
```

The AI tests are skipped when `torch` or `yolov5` is not installed. `python tests/test_performance.py` runs the AI on all sample pages and prints the elapsed time.

### Building the Executable

```bash
pip install pyinstaller
python scripts/build.py            # or scripts\compile.bat on Windows
```

This regenerates the `*_ui.py` files from the `.ui` files in `app/gui/resources/ui` and builds the executable into `dist/MangaPanelExtractor` using `main.spec`. Use `python scripts/build.py --ui-only` to only regenerate the UI files after editing them in Qt Designer. The executable uses whichever PyTorch build (CUDA or CPU) is installed in the building environment.

### Continuous Integration and Releases

- Every push and pull request to `main` runs the linter and tests on Windows and Linux.
- Every push to `main` builds the Windows, Linux and macOS executables, smoke tests them and publishes them as the latest [release](https://github.com/adenzu/Manga-Panel-Extractor/releases), tagged `v<major>.<minor>.<YYYYMMDD>`. `<major>.<minor>` comes from the [`VERSION`](VERSION) file, and several pushes on the same day replace that day's release.
- Pushes that only change documentation (Markdown files, `docs/`, `reports/`) run neither workflow.

Planned work is listed in the [backlog](BACKLOG.md).

## Troubleshooting

- **Extraction fails:** the output image may then look like the whole input page. Try the other method (`--ai` or the classical one), or `--fallback`.
- **The AI model runs on the CPU although there is an NVIDIA GPU:** install a CUDA build of PyTorch, see [From Source](#from-source).
- **`module 'cv2' has no attribute 'ximgproc'`:** run `pip install --force-reinstall --no-deps opencv-contrib-python-headless`.
- **Linux, the GUI does not start (`Could not load the Qt platform plugin "xcb"`):** install the XCB cursor library, e.g. `sudo apt install libxcb-cursor0`.
- **macOS, "the app cannot be opened":** right click the app and choose `Open`, or run `xattr -cr MangaPanelExtractor.app`.

## Contributing

Feel free to contribute by submitting bug reports, feature requests or pull requests through the [Issues](https://github.com/adenzu/Manga-Panel-Extractor/issues) section.

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.

## Contact

If you have any questions, issues, or suggestions, please open an issue in the [Issues](https://github.com/adenzu/Manga-Panel-Extractor/issues) section.
