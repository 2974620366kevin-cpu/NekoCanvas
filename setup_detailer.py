"""Download the two optional anime detectors from pinned upstream revisions."""
import hashlib
import importlib.util
from pathlib import Path
import subprocess
import sys
from threading import Lock
from urllib.request import urlopen

LOCK = Lock()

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
        path = (f"deepghs/anime_{kind}_detection/resolve/{revision}/"
                f"{kind}_detect_v{version}_n/model.onnx")
        for host in ("hf-mirror.com", "huggingface.co"):
            try:
                with urlopen(f"https://{host}/{path}", timeout=60) as response:
                    data = response.read(32*1024**2)
                if hashlib.sha256(data).hexdigest() != digest:
                    raise RuntimeError(f"{kind} model checksum mismatch")
                break
            except (OSError, RuntimeError):
                if host=="huggingface.co":
                    raise
        pending = target.with_suffix(".part")
        pending.write_bytes(data)
        pending.replace(target)
        print(f"{kind} installed")


def _is_system_python(exe_path):
    """Return True only for OS/Program-Files global Python installs (allow .venv, python_embeded, NekoCanvasRuntime)."""
    import os

    resolved = str(Path(exe_path).resolve()).lower()
    for env_key in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)"):
        root = os.environ.get(env_key)
        if root and resolved.startswith(str(Path(root).resolve()).lower()):
            return True
    return False


def ensure_runtime():
    """Called only after confirmation. Allows .venv, python_embeded, and NekoCanvasRuntime."""
    if importlib.util.find_spec('onnxruntime') is None:
        python=Path(sys.executable).with_name('python.exe')
        if not python.is_file():
            raise RuntimeError('未找到可用 Python 解释器，无法安装定位组件。')
        if sys.prefix==sys.base_prefix and _is_system_python(python):
            raise RuntimeError('请勿向系统全局 Python 写入组件，请使用 ComfyUI 环境或 NekoCanvasRuntime 启动。')
        subprocess.run([str(python),'-I','-m','pip','install','--disable-pip-version-check',
                        '--only-binary=:all:','onnxruntime'],check=True,timeout=360,
                       creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        importlib.invalidate_caches()
    importlib.import_module('onnxruntime')
    install()


if __name__ == "__main__":
    install()
