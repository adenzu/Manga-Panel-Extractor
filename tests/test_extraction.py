import os
import shutil
import importlib.util

import pytest

from app.cli.main import main as cli_main
from app.core.panel import (
    MergeMode,
    extract_panels_for_image,
    extract_panels_for_images_in_folder,
)

INPUT_DIR = os.path.join(os.path.dirname(__file__), "data", "test_performance", "input")
SAMPLE_IMAGES = ["simple.jpg", "1-2-3-4.jpg", "colored_page.jpg"]

has_ai_dependencies = all(
    importlib.util.find_spec(name) is not None for name in ("torch", "yolov5")
)
requires_ai = pytest.mark.skipif(
    not has_ai_dependencies, reason="torch and yolov5 are not installed"
)


@pytest.fixture
def sample_dir(tmp_path):
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    for name in SAMPLE_IMAGES:
        shutil.copy(os.path.join(INPUT_DIR, name), input_dir / name)
    (input_dir / "notes.txt").write_text("not an image")
    return input_dir


def test_opencv_contrib_available():
    import cv2

    # Needed by the split joint panels option
    assert hasattr(cv2, "ximgproc"), "install opencv-contrib-python-headless"


def test_classical_split_extraction_runs():
    import numpy as np
    from app.core.panel import joint_panel_split_extraction

    page = np.full((300, 200), 255, np.uint8)
    page[20:140, 20:180] = 0
    page[160:280, 20:180] = 0
    mask = np.where(page == 255, 255, 0).astype(np.uint8)
    result = joint_panel_split_extraction(page, mask)
    assert result.shape == page.shape


def test_classical_single_image(tmp_path):
    output_dir = tmp_path / "out"
    panels = extract_panels_for_image(os.path.join(INPUT_DIR, "simple.jpg"), str(output_dir))
    assert panels > 1
    assert sorted(os.listdir(output_dir))[0] == "simple_0.jpg"


def test_classical_folder_skips_non_images(sample_dir, tmp_path):
    output_dir = tmp_path / "out"
    files, panels = extract_panels_for_images_in_folder(str(sample_dir), str(output_dir))
    assert files == len(SAMPLE_IMAGES)
    assert panels == len(os.listdir(output_dir))
    assert panels >= len(SAMPLE_IMAGES)


@pytest.mark.parametrize("merge", [MergeMode.VERTICAL, MergeMode.HORIZONTAL])
def test_classical_merge_modes(tmp_path, merge):
    panels = extract_panels_for_image(
        os.path.join(INPUT_DIR, "1-2-3-4.jpg"), str(tmp_path), merge=merge
    )
    assert panels >= 1


def test_classical_split_joint_panels(tmp_path):
    panels = extract_panels_for_image(
        os.path.join(INPUT_DIR, "simple.jpg"), str(tmp_path), split_joint_panels=True
    )
    assert panels >= 1


def test_cli_rejects_missing_input(capsys):
    assert cli_main(["does-not-exist"]) == 1


def test_cli_classical_folder(sample_dir, tmp_path):
    output_dir = tmp_path / "out"
    assert cli_main([str(sample_dir), str(output_dir), "-f"]) == 0
    assert len(os.listdir(output_dir)) >= len(SAMPLE_IMAGES)


@requires_ai
def test_model_uses_gpu_when_available():
    import torch
    from app.core.model import model

    model.load()
    expected = "cuda" if torch.cuda.is_available() else "cpu"
    assert model.device.type == expected
    assert next(model.model.parameters()).device.type == expected


@requires_ai
def test_ai_folder(sample_dir, tmp_path):
    from app.core.panel import extract_panels_for_images_in_folder_by_ai

    output_dir = tmp_path / "out"
    files, panels = extract_panels_for_images_in_folder_by_ai(str(sample_dir), str(output_dir))
    assert files == len(SAMPLE_IMAGES)
    assert panels >= len(SAMPLE_IMAGES)
    assert panels == len(os.listdir(output_dir))


@requires_ai
def test_cli_ai_single_image(tmp_path):
    assert cli_main([os.path.join(INPUT_DIR, "simple.jpg"), str(tmp_path), "--ai"]) == 0
    assert len(os.listdir(tmp_path)) > 1
