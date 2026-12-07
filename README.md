# Manga Panel Extractor

A simple program that takes manga pages and outputs panels on them. The current way of working of this program was inspired from this [paper](reports/external/related-paper.pdf). Thanks to Xufang Pang, Ying Cao, Rynson W.H. Lau, and Antoni B. Chan for their work.

Please read [report](reports/internal/report.pdf) for detailed explanation of the implemented algorithm(s).

- Please note that this program is designed specifically for manga and may not work correctly with manhwas or other similar formats.

## Installation

Visit the [Releases](https://github.com/adenzu/Manga-Panel-Extractor/releases) section of the repository and download the executable for Windows. Currently, only the Windows7+ versions are supported. However, you can build for other platforms using the provided source code.

### From Source

Requires Python 3.10 (3.10.1 or newer to build the executable, PyInstaller crashes on 3.10.0).

```bash
python -m venv .venv
.venv\Scriptsctivate            # Linux/macOS: source .venv/bin/activate

# 1. Install PyTorch first. With an NVIDIA GPU install a CUDA build:
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126
#    Without a GPU install the CPU build instead:
#    pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu

# 2. Install the rest
pip install -r requirements.txt

# 3. yolov5 pulls opencv-python, make sure the contrib build of OpenCV is the one in place
pip install --force-reinstall --no-deps opencv-contrib-python-headless
```

- **GPU note:** a plain `pip install torch` on Windows installs the **CPU-only** build, so the AI model silently runs on the CPU. Check with `python -c "import torch; print(torch.cuda.is_available())"`; it should print `True` on a machine with an NVIDIA GPU. The `cu126` build works with NVIDIA drivers 528 or newer.
- The program prints which device the AI model runs on when it is loaded.

## Usage

### [avan06](https://github.com/avan06)'s Website (Recommended)

1. Go to the website https://huggingface.co/spaces/avans06/AdenzuMangaPanelExtractor
2. Usage is explained through the interface

### My Website
1. Go to the website https://adenzu.github.io/Manga-Panel-Extractor/
2. Select image files of manga pages you want to extract panels of
3. Click `Start`
4. Click `Cancel` to cancel panel extraction process whenever you want to
5. Click `Download` to download a zip file containing all the panels

- **Note:** Too many images may cause computer lag.

### Executable

0. You can check examples in advance to see if this program can help you with your images, see examples [here](tests/data/test_performance/README.md#what-it-does).
1. [Download the latest executable](https://github.com/adenzu/Manga-Panel-Extractor/releases/latest) for your operating system.
2. Execute the downloaded executable and wait for the splash screen to finish loading the AI model.
3. Select the input directory containing the manga page images. Each image should represent one manga page.
4. Choose the output directory where the extracted panels will be saved.
5. You can check the checkbox named "Output To Separate Folders" to extract each image's panels into their respective folder.
6. You can pick a "Merge Mode": "None" extracts all panels separately, "Vertical"/"Horizontal" merge panels of vertical/horizontal stripes.
7. Click "Start" to initiate the panel extraction process. You can monitor the progress in the bottom left corner of the program window.
8. To cancel the process, click "Cancel".

- Please note that this program is designed specifically for manga and may not work correctly with manhwas or other similar formats.

### From Source

Running without arguments starts the GUI:

```bash
python main.py
```

Running with arguments uses the CLI:

```bash
python main.py [input_dir] [output_dir] [-a] [-s] [-f]
python main.py [input_img_path] [output_dir] [-a] [-s] [-f]
python main.py -g
```

- `[input_dir]` / `[input_img_path]`: Input directory or a single input image.
- `[output_dir]` (optional): Output directory, created if missing. Defaults to the input directory, or the image's directory.
- `-a` or `--ai` (optional): Use the AI (YOLOv5) model instead of the classical method.
- `-s` or `--split-joint-panels` (optional): Split joint panels (classical method only).
- `-f` or `--fallback` (optional): Fallback to a more aggressive method if the first one fails (classical method only).
- `-g` or `--gui` (optional): Use GUI.

The GUI always uses the AI model.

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

Every push to `main` also builds the Windows, Linux and macOS executables on GitHub Actions; download them from the run's **Artifacts** section in the [Actions tab](https://github.com/adenzu/Manga-Panel-Extractor/actions/workflows/build.yml). Pushing a version tag (`git tag v2.1.0 && git push origin v2.1.0`) also publishes them as a [release](https://github.com/adenzu/Manga-Panel-Extractor/releases). These builds use the CPU version of PyTorch, because a CUDA build exceeds GitHub's 2 GB file limit; run from source to use an NVIDIA GPU.

## Program Explanation and Examples

See explanation and examples [here](tests/data/test_performance/README.md).

## Features

The key feature of Manga Panel Extractor is its ability to analyze manga pages and extract panels from them.

## Configuration

Manga Panel Extractor does not require any additional configuration. It is ready to use out of the box.

## Contributing

Currently, there is limited community involvement in this project. Feel free to contribute by submitting bug reports or feature requests through the [Issues](https://github.com/adenzu/Manga-Panel-Extractor/issues) section.

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.

## Troubleshooting

- If the extraction process is unsuccessful, the output image may resemble the input manga page image itself.

## Contact

If you have any questions, issues, or suggestions, please open an issue in the [Issues](https://github.com/adenzu/Manga-Panel-Extractor/issues) section.
