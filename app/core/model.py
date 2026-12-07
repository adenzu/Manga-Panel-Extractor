import os
import sys
import warnings
import threading
from contextlib import contextmanager

from app.core.utils import execute_with_unix_path, resource_path

MODEL_PATH = "app/core/resources/best.pt"


@contextmanager
def _trusted_torch_load():
    """
    PyTorch 2.6 changed the default of `torch.load(weights_only=...)` to True, which
    refuses to unpickle YOLOv5 checkpoints. The checkpoint is shipped with this
    project, so it is trusted and loaded with weights_only=False while loading the model.
    """
    import torch

    original_load = torch.load

    def load(*args, **kwargs):
        kwargs.setdefault("weights_only", False)
        return original_load(*args, **kwargs)

    torch.load = load
    try:
        yield
    finally:
        torch.load = original_load


class Model:
    """
    Lazily loaded YOLOv5 panel detection model.
    Runs on the first CUDA GPU when one is available, otherwise on the CPU.
    """

    def __init__(self):
        self.model = None
        self.device = None
        self._lock = threading.Lock()

    @property
    def loaded(self) -> bool:
        return self.model is not None

    def load(self):
        with self._lock:
            if self.model is None:
                self.__load()

    def __load(self):
        import torch
        import yolov5

        # In windowed PyInstaller builds there is no stderr, which breaks some loggers
        if sys.stderr is None:
            sys.stderr = open(os.devnull, "w")
        if sys.stdout is None:
            sys.stdout = open(os.devnull, "w")

        self.device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")

        if self.device.type == "cpu":
            reason = (
                "the installed PyTorch build has no CUDA support"
                if torch.version.cuda is None
                else "no CUDA capable GPU was found"
            )
            print(f"The YOLOv5 model will run on the CPU because {reason}.")
        else:
            print(
                f"The YOLOv5 model will run on {torch.cuda.get_device_name(self.device)}."
            )

        with _trusted_torch_load(), warnings.catch_warnings():
            warnings.simplefilter("ignore", FutureWarning)
            self.model = execute_with_unix_path(
                lambda: yolov5.load(resource_path(MODEL_PATH), device=str(self.device))
            )

    def __call__(self, *args, **kwargs):
        self.load()
        with warnings.catch_warnings():
            # 'torch.cuda.amp.autocast(args...)' is deprecated, raised inside yolov5
            warnings.simplefilter("ignore", FutureWarning)
            return self.model(*args, **kwargs)


model = Model()
