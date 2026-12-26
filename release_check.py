"""Exercise the packaged application using disposable fixtures only."""

from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import traceback


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_package(root, gui):
    import tkinter as tk
    from PIL import Image
    from threading import Event
    from folder_audit import audit, similar_images
    from organize import move_copies, undo

    window = tk.Tk()
    window.withdraw()
    try:
        gui(window, "ar")
        window.update_idletasks()
        source = root / "source"
        source.mkdir()
        for name in ("keep.txt", "copy.txt"):
            (source / name).write_text("example", encoding="utf-8")
        for width in (32, 64):
            Image.new("RGB", (width, width), "red").save(source / f"{width}.png")
        images = []
        require(len(audit(source, images=images)["duplicate_groups"]) == 1, "Unexpected duplicate count")
        require(len(list(similar_images(images, Event()))) == 1, "Preview failed")
        review = root / "review"
        require(move_copies(source, [("keep.txt", ["copy.txt"])], review) == (1, []), "Move failed")
        require(undo(review, source) == (1, []), "Undo failed")
        require((source / "copy.txt").read_bytes() == b"example", "Content changed")
    finally:
        window.destroy()


def run(gui=None):
    try:
        from folder_audit import __version__
        if len(sys.argv) == 3:
            require("v" + __version__ == sys.argv[2], "Version does not match the release tag")
        with TemporaryDirectory() as directory:
            check_package(Path(directory).resolve(), gui)
    except Exception:
        if sys.stderr is not None:
            traceback.print_exc()
        return 1
    return 0
