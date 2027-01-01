"""Write the optional external volume with repeatable ZIP metadata."""
import hashlib
from pathlib import Path
import shutil
import sys
import zipfile


def build(root, output):
    model = root / "speech/ggml-small-q5_1.bin"
    with model.open("rb") as fp:
        if hashlib.file_digest(fp, "sha256").hexdigest() != "ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb":
            raise ValueError("Unexpected speech model")
    info = zipfile.ZipInfo("Wallfice/speech/" + model.name, (2027, 1, 1, 0, 0, 0))
    info.create_system = 0
    info.external_attr = 32
    with zipfile.ZipFile(output, "x") as archive:
        with model.open("rb") as src, archive.open(info, "w") as dest:
            shutil.copyfileobj(src, dest, length=1 << 20)
    with output.open("rb") as fp:
        print(hashlib.file_digest(fp, "sha256").hexdigest(), output.stat().st_size)


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
