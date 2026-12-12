"""Download the two optional anime detectors from pinned upstream revisions."""
import hashlib
from pathlib import Path
from urllib.request import urlopen


MODELS = {
    "face": ("1.4", "784dc4c0bb692351ddcdbe6131a050b17d3025d5",
             "fd860b650a4377046842c3cd80d01b0b408bdfbdb4acee5759630f82c6ef04a9"),
    "hand": ("1.0", "dba2c5bec15fcee9ac4909b244a84e8783cf46a2",
             "b2ebc532c852ae0f09c109f3779573d6f43f67645344484d4a187f91ff4da14e"),
}


def install():
    folder = Path(__file__).resolve().parent / "detectors"
    folder.mkdir(exist_ok=True)
    for kind, (version, revision, digest) in MODELS.items():
        target = folder / f"{kind}.onnx"
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == digest:
            print(f"{kind} verified")
            continue
        url = (f"https://huggingface.co/deepghs/anime_{kind}_detection/resolve/{revision}/"
               f"{kind}_detect_v{version}_n/model.onnx")
        with urlopen(url, timeout=120) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise RuntimeError(f"{kind} model checksum mismatch")
        pending = target.with_suffix(".part")
        pending.write_bytes(data)
        pending.replace(target)
        print(f"{kind} installed")


if __name__ == "__main__":
    install()
