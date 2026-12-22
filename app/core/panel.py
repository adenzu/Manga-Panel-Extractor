import os
import cv2
import warnings
import numpy as np
from tqdm import tqdm
from typing import Callable
from app.core.model import model
from app.core.utils import (
    load_image,
    get_file_names,
    get_file_extension,
    supported_types,
)
from app.core.image import (
    is_contour_rectangular,
    apply_adaptive_threshold,
    group_contours_horizontally,
    group_contours_vertically,
    adaptive_hconcat,
    adaptive_vconcat,
    group_bounding_boxes_horizontally,
    group_bounding_boxes_vertically,
)


class OutputMode:
    BOUNDING = "bounding"
    MASKED = "masked"

    def from_index(index: int) -> str:
        return [OutputMode.BOUNDING, OutputMode.MASKED][index]


class MergeMode:
    NONE = "none"
    VERTICAL = "vertical"
    HORIZONTAL = "horizontal"

    def from_index(index: int) -> str:
        return [MergeMode.NONE, MergeMode.VERTICAL, MergeMode.HORIZONTAL][index]


def _find_best_cut(
    intervals: list[tuple[int, int]], min_overlap_ratio: float = 0.15
) -> int | None:
    """
    Finds a split coordinate along a 1D axis (Y or X) that separates intervals into two
    non-empty sets with zero (or minimal) box crossings.
    """
    if len(intervals) < 2:
        return None

    # Candidate cut points at every interval start and end
    candidates = sorted({pt for start, end in intervals for pt in (start, end)})
    best_cut = None
    best_score = None

    for cut in candidates:
        before = 0
        after = 0
        crossings = 0
        for start, end in intervals:
            length = max(end - start, 1)
            if end <= cut:
                before += 1
            elif start >= cut:
                after += 1
            else:
                # Box crosses `cut`; allow minor overlap (e.g., protruding speech bubble)
                overlap_before = cut - start
                overlap_after = end - cut
                if min(overlap_before, overlap_after) / length <= min_overlap_ratio:
                    if overlap_before >= overlap_after:
                        before += 1
                    else:
                        after += 1
                else:
                    crossings += 1

        if before > 0 and after > 0 and crossings == 0:
            # Prefer balanced cuts or earliest clean gutter
            score = abs(before - after)
            if best_score is None or score < best_score:
                best_score = score
                best_cut = cut

    return best_cut


def _xy_cut_sort(
    indexed_boxes: list[tuple[int, int, int, int, int]],
    rtl: bool = True,
) -> list[tuple[int, int, int, int, int]]:
    """
    Recursively orders bounding boxes `(x, y, w, h, idx)` into manga reading order
    using Recursive XY-Cut (horizontal row cuts first, then vertical column cuts).
    """
    if len(indexed_boxes) <= 1:
        return indexed_boxes

    # 1. Try horizontal cut (Top -> Bottom)
    y_intervals = [(b[1], b[1] + b[3]) for b in indexed_boxes]
    y_cut = _find_best_cut(y_intervals)
    if y_cut is not None:
        top = [b for b in indexed_boxes if (b[1] + b[3] / 2) < y_cut]
        bottom = [b for b in indexed_boxes if (b[1] + b[3] / 2) >= y_cut]
        if top and bottom:
            return _xy_cut_sort(top, rtl=rtl) + _xy_cut_sort(bottom, rtl=rtl)

    # 2. Try vertical cut (Right -> Left for RTL, Left -> Right for LTR)
    x_intervals = [(b[0], b[0] + b[2]) for b in indexed_boxes]
    x_cut = _find_best_cut(x_intervals)
    if x_cut is not None:
        left = [b for b in indexed_boxes if (b[0] + b[2] / 2) < x_cut]
        right = [b for b in indexed_boxes if (b[0] + b[2] / 2) >= x_cut]
        if left and right:
            if rtl:
                return _xy_cut_sort(right, rtl=rtl) + _xy_cut_sort(left, rtl=rtl)
            return _xy_cut_sort(left, rtl=rtl) + _xy_cut_sort(right, rtl=rtl)

    # 3. Fallback for heavily overlapping/diagonal panels: top-to-bottom, then RTL/LTR
    return sorted(
        indexed_boxes,
        key=lambda b: (b[1], -(b[0] + b[2]) if rtl else b[0]),
    )


def sort_bounding_boxes(
    bounding_boxes: list[tuple[int, int, int, int]],
    rtl: bool = True,
) -> list[tuple[int, int, int, int]]:
    """
    Sorts bounding boxes into manga reading order (RTL or LTR).
    """
    if not bounding_boxes:
        return bounding_boxes

    indexed = [(x, y, w, h, i) for i, (x, y, w, h) in enumerate(bounding_boxes)]
    ordered = _xy_cut_sort(indexed, rtl=rtl)
    return [bounding_boxes[item[4]] for item in ordered]


def sort_contours(
    contours: list[np.ndarray],
    rtl: bool = True,
) -> list[np.ndarray]:
    """
    Sorts contours into manga reading order (RTL or LTR).
    """
    if not contours:
        return contours

    indexed = [
        (x, y, w, h, i)
        for i, c in enumerate(contours)
        for x, y, w, h in [cv2.boundingRect(c)]
    ]
    ordered = _xy_cut_sort(indexed, rtl=rtl)
    return [contours[item[4]] for item in ordered]


def get_background_intensity_range(
    grayscale_image: np.ndarray, min_range: int = 1
) -> tuple[int, int]:
    """
    Returns the minimum and maximum intensity values of the background of the image
    """
    edges = [
        grayscale_image[-1, :],
        grayscale_image[0, :],
        grayscale_image[:, 0],
        grayscale_image[:, -1],
    ]
    sorted_edges = sorted(edges, key=lambda x: np.var(x))

    least_varied_edge = sorted_edges[0]

    max_intensity = max(least_varied_edge)
    min_intensity = max(min(min(least_varied_edge), max_intensity - min_range), 0)

    return min_intensity, max_intensity


def generate_background_mask(grayscale_image: np.ndarray) -> np.ndarray:
    """
    Generates a mask by focusing on the largest area of white pixels
    """
    WHITE = 255
    LESS_WHITE, _ = get_background_intensity_range(grayscale_image, 25)
    LESS_WHITE = max(LESS_WHITE, 240)

    ret, thresh = cv2.threshold(grayscale_image, LESS_WHITE, WHITE, cv2.THRESH_BINARY)
    nlabels, labels, stats, centroids = cv2.connectedComponentsWithStats(thresh)

    mask = np.zeros_like(thresh)

    PAGE_TO_SEGMENT_RATIO = 1024

    halting_area_size = mask.size // PAGE_TO_SEGMENT_RATIO

    mask_height, mask_width = mask.shape
    base_background_size_error_threshold = 0.05
    whole_background_min_width = mask_width * (1 - base_background_size_error_threshold)
    whole_background_min_height = mask_height * (
        1 - base_background_size_error_threshold
    )

    for i in np.argsort(stats[1:, 4])[::-1]:
        contour_index = i + 1
        x, y, w, h, area = stats[contour_index]
        if area < halting_area_size:
            break
        if (
            (w > whole_background_min_width)
            or (h > whole_background_min_height)
            or (
                is_contour_rectangular(
                    cv2.findContours(
                        (labels == contour_index).astype(np.uint8),
                        cv2.RETR_EXTERNAL,
                        cv2.CHAIN_APPROX_SIMPLE,
                    )[0][0]
                )
            )
        ):
            mask[labels == contour_index] = WHITE

    mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=2)

    return mask


def extract_panels(
    image: np.ndarray,
    panel_contours: list[np.ndarray],
    accept_page_as_panel: bool = True,
    mode: str = OutputMode.BOUNDING,
    fill_in_color: tuple[int, int, int] = (0, 0, 0),
) -> list[np.ndarray]:
    """
    Extracts panels from the image using the given contours corresponding to the panels

    Parameters:
- image: The image to extract the panels from
- panel_contours: The contours corresponding to the panels
- accept_page_as_panel: Whether to accept the whole page as a panel
- mode: The mode to use for extraction
  - 'masked': Extracts the panels by cuting out only the inside of the contours
  - 'bounding': Extracts the panels by using the bounding boxes of the contours
- fill_in_color: The color to fill in the background of the panel images
    """
    height, width = image.shape[:2]

    returned_panels = []

    for contour in panel_contours:
        x, y, w, h = cv2.boundingRect(contour)

        if not accept_page_as_panel and ((w >= width * 0.99) or (h >= height * 0.99)):
            continue

        if mode == "masked":
            mask = np.zeros_like(image)
            cv2.drawContours(mask, [contour], -1, (255, 255, 255), -1)
            masked_image = cv2.bitwise_and(image, mask)
            fitted_panel = masked_image[y : y + h, x : x + w]
            fitted_panel = cv2.bitwise_or(
                cv2.bitwise_and(
                    cv2.bitwise_not(mask[y : y + h, x : x + w]), fill_in_color
                ),
                fitted_panel,
            )
        else:
            fitted_panel = image[y : y + h, x : x + w]

        returned_panels.append(fitted_panel)

    return returned_panels


def preprocess_image(grayscale_image: np.ndarray) -> np.ndarray:
    """
    Preprocesses the image for panel extraction
    """
    processed_image = cv2.GaussianBlur(grayscale_image, (3, 3), 0)
    processed_image = cv2.Laplacian(processed_image, -1)
    return processed_image


def preprocess_image_with_dilation(grayscale_image: np.ndarray) -> np.ndarray:
    """
    Preprocesses the image for panel extraction
    """
    processed_image = cv2.GaussianBlur(grayscale_image, (3, 3), 0)
    processed_image = cv2.Laplacian(processed_image, -1)
    processed_image = cv2.dilate(
        processed_image, np.ones((5, 5), np.uint8), iterations=1
    )
    processed_image = 255 - processed_image
    return processed_image


def joint_panel_split_extraction(
    grayscale_image: np.ndarray, background_mask: np.ndarray
) -> np.ndarray:
    """
    Extracts the panels from the image with splitting the joint panels
    """
    pixels_before = np.count_nonzero(background_mask)
    background_mask = cv2.ximgproc.thinning(background_mask)

    up_kernel = np.array([[0, 0, 0], [0, 1, 0], [0, 1, 0]], np.uint8)
    down_kernel = np.array([[0, 1, 0], [0, 1, 0], [0, 0, 0]], np.uint8)
    left_kernel = np.array([[0, 0, 0], [0, 1, 1], [0, 0, 0]], np.uint8)
    right_kernel = np.array([[0, 0, 0], [1, 1, 0], [0, 0, 0]], np.uint8)

    down_right_diagonal_kernel = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 0]], np.uint8)
    down_left_diagonal_kernel = np.array([[0, 0, 1], [0, 1, 0], [0, 0, 0]], np.uint8)
    up_left_diagonal_kernel = np.array([[0, 0, 0], [0, 1, 0], [0, 0, 1]], np.uint8)
    up_right_diagonal_kernel = np.array([[0, 0, 0], [0, 1, 0], [1, 0, 0]], np.uint8)

    PAGE_TO_JOINT_OBJECT_RATIO = 3
    image_height, image_width = grayscale_image.shape

    height_based_size = image_height // PAGE_TO_JOINT_OBJECT_RATIO
    width_based_size = (2 * image_width) // PAGE_TO_JOINT_OBJECT_RATIO

    height_based_size += height_based_size % 2 + 1
    width_based_size += width_based_size % 2 + 1

    up_dilation_kernel = np.zeros((height_based_size, height_based_size), np.uint8)
    up_dilation_kernel[height_based_size // 2 :, height_based_size // 2] = 1

    down_dilation_kernel = np.zeros((height_based_size, height_based_size), np.uint8)
    down_dilation_kernel[: height_based_size // 2 + 1, height_based_size // 2] = 1

    left_dilation_kernel = np.zeros((width_based_size, width_based_size), np.uint8)
    left_dilation_kernel[width_based_size // 2, width_based_size // 2 :] = 1

    right_dilation_kernel = np.zeros((width_based_size, width_based_size), np.uint8)
    right_dilation_kernel[width_based_size // 2, : width_based_size // 2 + 1] = 1

    min_based_size = min(width_based_size, height_based_size)

    down_right_dilation_kernel = np.identity(min_based_size // 2 + 1, dtype=np.uint8)
    down_right_dilation_kernel = np.pad(
        down_right_dilation_kernel, ((0, min_based_size // 2), (0, min_based_size // 2))
    )

    up_left_dilation_kernel = np.identity(min_based_size // 2 + 1, dtype=np.uint8)
    up_left_dilation_kernel = np.pad(
        up_left_dilation_kernel, ((min_based_size // 2, 0), (0, min_based_size // 2))
    )

    up_right_dilation_kernel = np.flip(
        np.identity(min_based_size // 2 + 1, dtype=np.uint8), axis=1
    )
    up_right_dilation_kernel = np.pad(
        up_right_dilation_kernel, ((min_based_size // 2, 0), (0, min_based_size // 2))
    )

    down_left_dilation_kernel = np.flip(
        np.identity(min_based_size // 2 + 1, dtype=np.uint8), axis=1
    )
    down_left_dilation_kernel = np.pad(
        down_left_dilation_kernel, ((0, min_based_size // 2), (min_based_size // 2, 0))
    )

    match_kernels = [
        up_kernel,
        down_kernel,
        left_kernel,
        right_kernel,
        down_right_diagonal_kernel,
        down_left_diagonal_kernel,
        up_left_diagonal_kernel,
        up_right_diagonal_kernel,
    ]

    dilation_kernels = [
        up_dilation_kernel,
        down_dilation_kernel,
        left_dilation_kernel,
        right_dilation_kernel,
        down_right_dilation_kernel,
        down_left_dilation_kernel,
        up_left_dilation_kernel,
        up_right_dilation_kernel,
    ]

    def get_dots(
        grayscale_image: np.ndarray, kernel: np.ndarray
    ) -> tuple[np.ndarray, int]:
        temp = cv2.matchTemplate(grayscale_image, kernel, cv2.TM_CCOEFF_NORMED)
        _, temp = cv2.threshold(temp, 0.9, 1, cv2.THRESH_BINARY)
        temp = np.where(temp == 1, 255, 0).astype(np.uint8)
        pad_height = (kernel.shape[0] - 1) // 2
        pad_width = (kernel.shape[1] - 1) // 2
        temp = cv2.copyMakeBorder(
            temp,
            pad_height,
            kernel.shape[0] - pad_height - 1,
            pad_width,
            kernel.shape[1] - pad_width - 1,
            cv2.BORDER_CONSTANT,
            value=0,
        )
        return temp

    for match_kernel, dilation_kernel in zip(match_kernels, dilation_kernels):
        dots = get_dots(background_mask, match_kernel)
        lines = cv2.dilate(dots, dilation_kernel, iterations=1)
        background_mask = cv2.bitwise_or(background_mask, lines)

    pixels_now = np.count_nonzero(background_mask)
    dilation_size = pixels_before // (4 * pixels_now)
    dilation_size += dilation_size % 2 + 1
    background_mask = cv2.dilate(
        background_mask, np.ones((dilation_size, dilation_size), np.uint8), iterations=1
    )

    page_without_background = 255 - background_mask

    return page_without_background


def is_contour_sufficiently_big(
    contour: np.ndarray, image_height: int, image_width: int
) -> bool:
    PAGE_TO_PANEL_RATIO = 32
    image_area = image_width * image_height
    area_threshold = image_area // PAGE_TO_PANEL_RATIO
    area = cv2.contourArea(contour)
    return area > area_threshold


def threshold_extraction(
    image: np.ndarray,
    grayscale_image: np.ndarray,
    mode: str = OutputMode.BOUNDING,
) -> list[np.ndarray]:
    """
    Extracts panels from the image using thresholding
    """
    processed_image = cv2.GaussianBlur(grayscale_image, (3, 3), 0)
    processed_image = cv2.Laplacian(processed_image, -1)
    _, thresh = cv2.threshold(processed_image, 8, 255, cv2.THRESH_BINARY)
    processed_image = apply_adaptive_threshold(processed_image)
    processed_image = cv2.subtract(processed_image, thresh)
    processed_image = cv2.dilate(
        processed_image, np.ones((3, 3), np.uint8), iterations=2
    )
    contours, _ = cv2.findContours(
        processed_image, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )
    contours = list(
        filter(
            lambda c: is_contour_sufficiently_big(c, image.shape[0], image.shape[1]),
            contours,
        )
    )
    contours = sort_contours(contours, rtl=True)
    panels = extract_panels(image, contours, False, mode=mode)

    return panels


def get_page_without_background(
    grayscale_image: np.ndarray, background_mask: np.ndarray, split_joint_panels=False
) -> np.ndarray:
    """
    Returns the page without the background
    """
    STRIPE_FORMAT_MASK_AREA_RATIO = 0.3

    mask_area = np.count_nonzero(background_mask)
    mask_area_ratio = mask_area / background_mask.size

    if STRIPE_FORMAT_MASK_AREA_RATIO > mask_area_ratio and split_joint_panels:
        page_without_background = joint_panel_split_extraction(
            grayscale_image, background_mask
        )
    else:
        page_without_background = cv2.subtract(grayscale_image, background_mask)

    return page_without_background


def get_fallback_panels(
    image: np.ndarray,
    grayscale_image: np.ndarray,
    fallback: bool,
    panels: list[np.ndarray],
    mode: str = OutputMode.BOUNDING,
) -> list[np.ndarray]:
    """
    Checks if the fallback is needed and returns the appropriate panels

    Parameters:
- mode: The mode to use for extraction
  - 'masked': Extracts the panels by cuting out only the inside of the contours
  - 'bounding': Extracts the panels by using the bounding boxes of the contours
    """
    if fallback and len(panels) < 2:
        tmp = threshold_extraction(image, grayscale_image, mode=mode)
        if len(tmp) > len(panels):
            return tmp

    return panels


def generate_panel_blocks(
    image: np.ndarray,
    background_generator: Callable[[np.ndarray], np.ndarray] = generate_background_mask,
    split_joint_panels: bool = False,
    fallback: bool = True,
    mode: str = OutputMode.BOUNDING,
    merge: str = MergeMode.NONE,
    rtl: bool = True,
) -> list[np.ndarray]:
    """
    Generates the separate panel images from the base image

    Parameters:
- mode: The mode to use for extraction
  - 'masked': Extracts the panels by cuting out only the inside of the contours
  - 'bounding': Extracts the panels by using the bounding boxes of the contours
    """

    grayscale_image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    processed_image = preprocess_image_with_dilation(grayscale_image)
    background_mask = background_generator(processed_image)
    page_without_background = get_page_without_background(
        grayscale_image, background_mask, split_joint_panels
    )
    contours, _ = cv2.findContours(
        page_without_background, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )
    contours = list(
        filter(
            lambda c: is_contour_sufficiently_big(c, image.shape[0], image.shape[1]),
            contours,
        )
    )
    contours = sort_contours(contours, rtl=rtl)

    def get_panels(contours):
        panels = extract_panels(image, contours, mode=mode)
        panels = get_fallback_panels(
            image, grayscale_image, fallback, panels, mode=mode
        )
        return panels

    panels = []
    if merge == MergeMode.NONE:
        panels = get_panels(contours)
    elif merge == MergeMode.HORIZONTAL:
        grouped_contours = group_contours_horizontally(contours)
        for group in grouped_contours:
            panels.append(adaptive_hconcat(get_panels(group)))
    elif merge == MergeMode.VERTICAL:
        grouped_contours = group_contours_vertically(contours)
        for group in grouped_contours:
            panels.append(adaptive_vconcat(get_panels(group)))

    return panels


def generate_panel_blocks_by_ai(
    image: np.ndarray, merge: str = MergeMode.NONE, rtl: bool = True
) -> list[np.ndarray]:
    """
    Generates the separate panel images from the base image using AI with merge
    """
    grayscale_image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    processed_image = preprocess_image(grayscale_image)

    results = model(processed_image)

    bounding_boxes = []
    for detection in results.xyxy[
        0
    ]:  # Access predictions in (x1, y1, x2, y2, confidence, class) format
        x1, y1, x2, y2, conf, cls = detection.tolist()  # Convert to Python list
        x1, y1, x2, y2 = map(int, [x1, y1, x2, y2])
        bounding_boxes.append((x1, y1, x2 - x1, y2 - y1))

    bounding_boxes = sort_bounding_boxes(bounding_boxes, rtl=rtl)

    def get_panels(bounding_boxes):
        panels = []
        for x, y, w, h in bounding_boxes:
            panel = image[y : y + h, x : x + w]
            panels.append(panel)
        return panels

    panels = []
    if merge == MergeMode.NONE:
        panels = get_panels(bounding_boxes)
    elif merge == MergeMode.HORIZONTAL:
        grouped_bounding_boxes = group_bounding_boxes_horizontally(bounding_boxes)
        for group in grouped_bounding_boxes:
            panels.append(adaptive_hconcat(get_panels(group)))
    elif merge == MergeMode.VERTICAL:
        grouped_bounding_boxes = group_bounding_boxes_vertically(bounding_boxes)
        for group in grouped_bounding_boxes:
            panels.append(adaptive_vconcat(get_panels(group)))

    return panels


def save_panels(panels: list[np.ndarray], output_dir: str, image_name: str) -> int:
    """
    Saves the panels of an image as `<name>_<index><ext>` into the output directory
    and returns the number of saved panels
    """
    os.makedirs(output_dir, exist_ok=True)
    name, ext = os.path.splitext(os.path.basename(image_name))
    for k, panel in enumerate(panels):
        cv2.imwrite(os.path.join(output_dir, f"{name}_{k}{ext}"), panel)
    return len(panels)


def iterate_images(input_dir: str):
    """
    Lazily loads the supported images in the given directory one by one
    """
    image_names = [
        name
        for name in get_file_names(input_dir)
        if get_file_extension(name).lower() in supported_types
    ]
    for image_name in tqdm(image_names):
        image = load_image(input_dir, image_name)
        if image.image is None:
            warnings.warn(f"Could not read image: {image_name}")
            continue
        yield image


def extract_panels_for_image(
    image_path: str,
    output_dir: str,
    fallback: bool = True,
    split_joint_panels: bool = False,
    mode: str = OutputMode.BOUNDING,
    merge: str = MergeMode.NONE,
    rtl: bool = True,
) -> int:
    """
    Extracts panels for a single image, returns the number of panels
    """
    if not os.path.isfile(image_path):
        return 0
    image_path = os.path.abspath(image_path)
    image = load_image(os.path.dirname(image_path), os.path.basename(image_path))
    panel_blocks = generate_panel_blocks(
        image.image,
        split_joint_panels=split_joint_panels,
        fallback=fallback,
        mode=mode,
        merge=merge,
        rtl=rtl,
    )
    return save_panels(panel_blocks, output_dir, image.image_name)


def extract_panels_for_image_by_ai(
    image_path: str, output_dir: str, merge: str = MergeMode.NONE, rtl: bool = True
) -> int:
    """
    Extracts panels for a single image using AI, returns the number of panels
    """
    if not os.path.isfile(image_path):
        return 0
    image_path = os.path.abspath(image_path)
    image = load_image(os.path.dirname(image_path), os.path.basename(image_path))
    panel_blocks = generate_panel_blocks_by_ai(image.image, merge=merge, rtl=rtl)
    return save_panels(panel_blocks, output_dir, image.image_name)


def extract_panels_for_images_in_folder(
    input_dir: str,
    output_dir: str,
    fallback: bool = True,
    split_joint_panels: bool = False,
    mode: str = OutputMode.BOUNDING,
    merge: str = MergeMode.NONE,
    rtl: bool = True,
) -> tuple[int, int]:
    """
    Basically the main function of the program,
    this is written with cli usage in mind.
    Returns the number of processed images and extracted panels
    """
    num_files = 0
    num_panels = 0
    for image in iterate_images(input_dir):
        panel_blocks = generate_panel_blocks(
            image.image,
            fallback=fallback,
            split_joint_panels=split_joint_panels,
            mode=mode,
            merge=merge,
            rtl=rtl,
        )
        num_panels += save_panels(panel_blocks, output_dir, image.image_name)
        num_files += 1
    return (num_files, num_panels)


def extract_panels_for_images_in_folder_by_ai(
    input_dir: str, output_dir: str, merge: str = MergeMode.NONE, rtl: bool = True
) -> tuple[int, int]:
    """
    Same as extract_panels_for_images_in_folder but uses AI.
    Returns the number of processed images and extracted panels
    """
    num_files = 0
    num_panels = 0
    for image in iterate_images(input_dir):
        panel_blocks = generate_panel_blocks_by_ai(image.image, merge=merge, rtl=rtl)
        num_panels += save_panels(panel_blocks, output_dir, image.image_name)
        num_files += 1
    return (num_files, num_panels)