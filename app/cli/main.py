import os
import sys
import argparse
from app.core.panel import (
    extract_panels_for_image,
    extract_panels_for_images_in_folder,
    extract_panels_for_image_by_ai,
    extract_panels_for_images_in_folder_by_ai,
)


def make_parser() -> argparse.ArgumentParser:
    """
    Create the argument parser
    """
    parser = argparse.ArgumentParser(description="Extract panels from manga pages")

    parser.add_argument(
        "input", type=str, nargs="?", help="Input image path or input directory"
    )
    parser.add_argument(
        "output_dir",
        type=str,
        nargs="?",
        help="Output directory (defaults to the input image's directory)",
    )
    parser.add_argument(
        "-a",
        "--ai",
        action="store_true",
        help="Use the AI (YOLOv5) model instead of the classical method",
    )
    parser.add_argument(
        "-s",
        "--split-joint-panels",
        action="store_true",
        help="Split joint panels (classical method only)",
    )
    parser.add_argument(
        "-f",
        "--fallback",
        action="store_true",
        help="Fallback to a more aggressive method if the first one fails (classical method only)",
    )
    parser.add_argument(
        "-g",
        "--gui",
        action="store_true",
        help="Use GUI",
    )

    return parser


def handle_parameters(parser: argparse.ArgumentParser, argv: list[str] | None = None) -> int:
    """
    Handle the parameters passed to the program
    """
    args = parser.parse_args(argv)

    if args.gui:
        from app.gui.main import start_gui

        start_gui()
        return 0

    if not args.input or not os.path.exists(args.input):
        print("Invalid arguments: input path is missing or does not exist")
        parser.print_help()
        return 1

    if os.path.isdir(args.input):
        output_dir = args.output_dir or args.input
        if args.ai:
            files, panels = extract_panels_for_images_in_folder_by_ai(args.input, output_dir)
        else:
            files, panels = extract_panels_for_images_in_folder(
                args.input, output_dir, args.fallback, args.split_joint_panels
            )
        print(f"Extracted {panels} panels from {files} images into {output_dir}")
    else:
        output_dir = args.output_dir or os.path.dirname(os.path.abspath(args.input))
        if args.ai:
            panels = extract_panels_for_image_by_ai(args.input, output_dir)
        else:
            panels = extract_panels_for_image(
                args.input, output_dir, args.fallback, args.split_joint_panels
            )
        print(f"Extracted {panels} panels into {output_dir}")

    return 0


def main(argv: list[str] | None = None) -> int:
    parser = make_parser()
    return handle_parameters(parser, argv)


if __name__ == "__main__":
    sys.exit(main())
