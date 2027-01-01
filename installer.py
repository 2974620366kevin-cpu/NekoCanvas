"""Install the pinned Windows runtime. Runs under the private CPython from Setup-NekoCanvas.ps1."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.request import Request, urlopen
from zipfile import ZipFile

APP = Path(__file__).resolve().parent
COMMIT = "77a66bf383752e8de414fded865bbe72d27e7e7f"
COMFY_HASH = "520379fc90efce61b12b4a3a67563586440d513461e772446b45c1fb3b6792a0"
PIP = ["-m", "pip", "install", "--disable-pip-version-check", "--timeout", "90",
       "--retries", "6", "--resume-retries", "8", "--prefer-binary"]
UI = ["pywebview==6.2.1", "Pillow", "Send2Trash", "requests", "safetensors"]
MARKER = ".nekocanvas-runtime"
MIB = 1024**2


def step(percent, text):
    print(f"@{int(percent)}|{text}", flush=True)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fetch(url, target, size, sha, progress=lambda x: None, *, attempts=5, timeout=90):
    """Only publish verified bytes. Resume interrupted downloads without touching installed files."""
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    if target.is_symlink() or partial.is_symlink():
        raise RuntimeError(f"Linked target: {target}")
    if target.exists():
        if target.stat().st_size == size and digest(target) == sha:
            progress(1)
            return
        raise RuntimeError(f"Existing file differs; not overwritten: {target}")
    for attempt in range(attempts):
        try:
            offset = partial.stat().st_size if partial.exists() else 0
            if offset > size:
                raise ValueError(f"Unexpected partial file: {partial}")
            if offset < size:
                headers = {"Accept-Encoding": "identity", "User-Agent": "NekoCanvas/2.8.1"}
                if offset:
                    headers["Range"] = f"bytes={offset}-"
                with urlopen(Request(url, headers=headers), timeout=timeout) as response:
                    if response.status == 206:
                        if not response.headers.get("Content-Range", "").startswith(f"bytes {offset}-"):
                            raise ValueError("Invalid range response")
                    elif response.status == 200:
                        offset = 0
                    else:
                        raise OSError(f"HTTP {response.status}")
                    with partial.open("ab" if offset else "wb") as out:
                        mark = -1
                        while chunk := response.read(2*MIB):
                            if out.tell()+len(chunk)>size:
                                raise ValueError("Unexpected download size")
                            out.write(chunk)
                            new = out.tell()*100//size
                            if new != mark:
                                mark = new
                                progress(out.tell()/size)
            if partial.stat().st_size != size:
                raise OSError("Incomplete response")
            if digest(partial) != sha:
                # Keep failed data separate so the next attempt can start clean.
                partial.rename(partial.with_name(partial.name+f".bad-{time.time_ns()}"))
                raise ValueError(f"SHA-256 mismatch: {target.name}")
            partial.rename(target)
            progress(1)
            return
        except OSError as error:
            if attempt + 1 == attempts or isinstance(error, PermissionError):
                raise
            print(f"Retry {attempt+1}: {error}", flush=True)
            time.sleep(2**attempt)


def manifest(fine=False, chinese=False):
    models=json.loads((APP/"models.json").read_text("utf8"))
    for group, prefix, remote in [(models,"models","split_files/"),
                                  (models["translation"],"prompt-translation/opus-mt-zh-en","")]:
        if not chinese and group is models["translation"]:
            continue
        for item in group["files"]:
            name=item["path"]
            if "aesthetic" in name and not fine:
                continue
            url=f"https://huggingface.co/{group['repo']}/resolve/{group['revision']}/{remote}{name}"
            yield url, Path(prefix)/name, item["size"], item["sha256"]


def install_models(base, fine, chinese):
    files=list(manifest(fine,chinese))
    total=sum(row[2] for row in files)
    done=0
    for url,rel,size,sha in files:
        def report(fraction):
            step(55+40*(done+fraction*size)/total, f"{rel.name}    {fraction:.0%}")
        report(0)
        fetch(url,base/rel,size,sha,report)
        done+=size
    if fine:
        # Keep optional guidance independent of the required Anima files.
        step(95, "Optional solo and duet poses · 51 MB")
        try:
            pose=json.loads((APP/"models.json").read_text("utf8"))["duet"]
            url="https://huggingface.co/{repo}/resolve/{revision}/{file}".format(**pose)
            fetch(url, base/"models"/"model_patches"/pose["file"], pose["size"], pose["sha256"],
                  attempts=1, timeout=20)
        except (OSError, RuntimeError, ValueError, KeyError) as exc:
            print(f"Optional pose guidance unavailable. Text generation remains enabled. {exc}", flush=True)


def run(args, cwd):
    with subprocess.Popen([str(x) for x in args], cwd=cwd, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, encoding="utf8", errors="replace") as p:
        for line in p.stdout:
            print(line.rstrip(), flush=True)
        if p.wait():
            raise RuntimeError(f"{Path(args[0]).name} failed (exit {p.returncode}). See output above.")


def unpack(root):
    base=root/"ComfyUI"
    revision=root/"comfy-revision.txt"
    if base.exists():
        if (not revision.exists() or revision.read_text().strip()!=COMMIT or not (base/"main.py").is_file()):
            raise ValueError("Choose a new folder. This ComfyUI installation is not managed by NekoCanvas.")
        return base
    url=f"https://codeload.github.com/Comfy-Org/ComfyUI/zip/{COMMIT}"
    archive=root/"comfy.zip"
    fetch(url,archive,13819954,COMFY_HASH)
    with TemporaryDirectory(dir=root) as tmp:
        with ZipFile(archive) as z:
            z.extractall(tmp)
        source=Path(tmp)/("ComfyUI-"+COMMIT)
        if not (source/"main.py").is_file():
            raise ValueError("Missing ComfyUI/main.py")
        revision.write_text(COMMIT,encoding="ascii")
        source.rename(base)
    return base


def validate(base, gpu=True):
    python=base/".venv/Scripts/python.exe"
    if not (base/"main.py").is_file() or not python.is_file():
        raise ValueError("Choose the ComfyUI root containing main.py and .venv")
    check="import tkinter, PIL, webview, requests, safetensors, send2trash, torch, torchvision, aiohttp; print(torch.__version__)"
    if gpu:
        check+="; assert torch.cuda.is_available(), 'CUDA unavailable'; print(torch.ones(1,device='cuda').cpu())"
    run([python,"-I","-c",check],base)


def setup(root,fine=False,chinese=False):
    root=root.resolve()
    if not (root/MARKER).is_file() or (root/MARKER).read_text(encoding="utf-8-sig").strip()!="1":
        raise ValueError("Run the NekoCanvas launcher to initialize a new runtime.")
    os.environ.update(PIP_CACHE_DIR=str(root/"pip-cache"),TMP=str(root),TEMP=str(root),
                      PYTHONNOUSERSITE="1",PYTHONUTF8="1",PIP_PROGRESS_BAR="off")
    step(10,"ComfyUI  ·  0.46.0")
    base=unpack(root)
    step(15,"Python  ·  3.13")
    python=base/".venv/Scripts/python.exe"
    if not python.exists():
        run([sys.executable,"-I","-m","venv",base/".venv"],base)
    step(20,"PyTorch  ·  CUDA 13.0  /  ~2 GB")
    run([python,*PIP,"--index-url","https://download.pytorch.org/whl/cu130",
         "torch==2.14.1","torchvision==0.29.1"],base)
    step(36,"ComfyUI  +  NekoCanvas")
    run([python,*PIP,"-r","requirements.txt",*UI,*(["sacremoses"] if chinese else [])],base)
    step(52,"CUDA  ·  GPU test")
    validate(base)
    install_models(base,fine,chinese)
    step(96,"ComfyUI  ·  startup check")
    run([python,"-s","main.py","--offline","--disable-all-custom-nodes","--disable-auto-launch",
         "--quick-test-for-ci"],base)
    step(99,"Ready")


def install_models_only(target, fine=False, chinese=False):
    """Download verified Anima (and optional translation/pose) models into an existing ComfyUI folder."""
    base = Path(target).resolve()
    if not base.is_dir() or (not (base / "main.py").is_file() and not (base / "models").is_dir()):
        raise ValueError(f"请选择包含 main.py 或 models 目录的 ComfyUI 根目录：{base}")
    os.environ.update(PYTHONNOUSERSITE="1", PYTHONUTF8="1")
    step(55, "Checking and downloading Anima models...")
    install_models(base, fine, chinese)
    step(99, "Models ready")


if __name__=="__main__":
    args=argparse.ArgumentParser()
    args.add_argument("root",type=Path)
    args.add_argument("--fine",action="store_true")
    args.add_argument("--chinese",action="store_true")
    args.add_argument("--models-only",action="store_true")
    opts=args.parse_args()
    if opts.models_only:
        install_models_only(opts.root,opts.fine,opts.chinese)
    else:
        setup(opts.root,opts.fine,opts.chinese)
