# Backlog

Planned and proposed work, roughly in priority order.

## 1. Run the AI model with ONNX Runtime instead of PyTorch

**Why:** PyTorch and `yolov5` are the source of most packaging and installation problems:

- Release executables are several hundred MB with CPU PyTorch, and over 3 GB with CUDA, above GitHub's 2 GB release file limit. That is why the released apps cannot use the GPU.
- On Windows a plain `pip install torch` silently installs the CPU-only build.
- `yolov5` needs workarounds: `setuptools<82` (it imports `pkg_resources`), a forced reinstall of `opencv-contrib-python-headless` (it pulls `opencv-python`), loading the checkpoint with `weights_only=False` (PyTorch 2.6 or newer), and shipping its sources unpacked in the PyInstaller bundle.
- The model takes 5 to 7 seconds to load at startup.

**What:**

1. Export `app/core/resources/best.pt` to ONNX with YOLOv5's `export.py` (`--include onnx`, input size 640), and check that its detections match `best.pt` on `tests/data/test_performance/input`.
2. Rewrite `app/core/model.py` with `onnxruntime`: letterbox resize, inference, confidence filtering and NMS (`cv2.dnn.NMSBoxes`), returning the same `(x1, y1, x2, y2, conf, cls)` boxes `panel.py` uses now.
3. Choose the execution provider at runtime: `DmlExecutionProvider` (`onnxruntime-directml`, any DirectX 12 GPU on Windows), `CUDAExecutionProvider` (`onnxruntime-gpu`), `CoreMLExecutionProvider` (macOS), falling back to `CPUExecutionProvider`.
4. Remove `torch`, `torchvision`, `yolov5` and the `setuptools` pin from `requirements.txt`, remove the yolov5 parts of `main.spec`, and simplify the CI and build workflows.

**Expected result:** executables in the tens of MB with GPU support, faster startup, and a plain `pip install -r requirements.txt` that works everywhere.

## 2. AI model on the website

With an ONNX model, the website (`docs/`) can also run the AI method in the browser with `onnxruntime-web` (WebGPU or WebAssembly), next to the classical method it runs now with OpenCV.js.

## 3. Housekeeping

- `INSIGHT.md` repeats `tests/data/test_performance/README.md` with image paths that no longer exist (`/test-in/...`). Remove it or merge it into the examples page.
- `tests/data/test_performance/README.md` has no section for the AI method results in `output/ai`.
- The website loads OpenCV.js 3.4 from `docs.opencv.org`. Pin a newer version, or host it in `docs/`.
- The GUI only offers the AI method. Expose the classical method and its options (split joint panels, fallback) in the GUI as well.
- macOS releases are not signed or notarized, so users have to bypass Gatekeeper on first launch.

## Decided against

- **Rewriting the program in C++** (branch `migration_to_cpp`, removed). Panel detection already takes about 12 ms per page on a GPU, and the classical method is OpenCV calls that already run in C++, so a rewrite would bring no noticeable speedup. The gains it would bring (small executable, fast startup) are covered by item 1, at a fraction of the cost of rewriting the extraction logic, the Qt GUI, YOLOv5 pre and post processing and the build system.
