"""Optional Anima packs. Network access only on explicit installation."""
from hashlib import sha256
from pathlib import Path
from queue import Queue, Empty
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import quote
import tkinter as tk
from tkinter import ttk

PACKS = {
    "zzz_style_anima_r16.safetensors": (
        "画风 · 绝区零线条", "zenlesszonezero_style", "wesjos/Anima-ZenlessZoneZero-Lora",
        "f8de86559600b48af889b03bf0c7f79e6daec2d7", 69389512,
        "0fc196aeb2d364c2cc98ba7df2235572e841d465a46fdb746899896dd2bcff71"),
    "genshintcg_anima.safetensors": (
        "画风 · 原神卡牌", "", "wesjos/Anima-Genshin-TCG-Lora",
        "692f09861384e0444ffd12476c7939bddd58395e", 138661712,
        "bde3e55bdf2ef102fac319ee12111307cb7d9fa5d616e0804c8bdfd8ad945855"),
    "BACKGWA-Anima (Release 2).safetensors": (
        "角色 · BackGwa 专用", "backgwa", "BackGwa/Character-LoRA-Anima",
        "5603414c4db7c7685a9a8a62ed186c5961f05d82", 91862448,
        "22d2e63f62e36a14c8c4f21d2d325d3b23799a95f357fda194c9826c140b97ea"),
}


def verify(path, size, digest):
    with path.open("rb") as stream:
        checksum = sha256()
        for block in iter(lambda: stream.read(1024*1024), b""):
            checksum.update(block)
        if path.stat().st_size != size or checksum.hexdigest() != digest:
            raise ValueError("文件校验失败。已有同名文件时请先核对，程序不会覆盖它。")


def install(folder, name, report):
    import requests
    _, _, repo, revision, size, digest = PACKS[name]
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / name
    if target.exists():
        verify(target, size, digest)
        return
    url = f"https://huggingface.co/{repo}/resolve/{revision}/{quote(name)}"
    with TemporaryDirectory(dir=folder) as temp:
        part = Path(temp) / "download.part"
        with requests.get(url, stream=True, timeout=(12, 45)) as response, part.open("wb") as stream:
            response.raise_for_status()
            for block in response.iter_content(1024 * 512):
                stream.write(block)
                if stream.tell() > size:
                    raise ValueError("文件大小不符合预期。")
                report(f"正在下载  {stream.tell()*100//size}%")
        verify(part, size, digest)
        part.rename(target)  # Windows refuses existing targets


def library(parent, folder, apply):
    win = tk.Toplevel(parent, padx=20, pady=18, bg="white")
    win.title("增强包小铺")
    win.transient(parent)
    win.grab_set()
    def close():
        win.destroy()
        parent.grab_set()
    win.protocol("WM_DELETE_WINDOW", close)
    tk.Label(win, text="选择你想改变的效果", bg="white", fg="#523d64",
             font=("Microsoft YaHei UI", 14, "bold")).pack(anchor="w")
    tk.Label(win, text="画风包影响整幅画。角色包只用于指定人物。", bg="white").pack(anchor="w", pady=6)
    status = tk.StringVar(value="仅点下载时连接 Hugging Face。选好后回到上一页确认。")
    buttons = []
    def select(name):
        events = Queue()
        for button in buttons:
            button.configure(state="disabled")
        status.set("准备中…")
        def worker():
            try:
                install(folder, name, events.put)
                events.put(True)
            except Exception as error:
                events.put(error)
        def poll():
            try:
                while True:
                    item = events.get_nowait()
                    if item is True:
                        close()
                        apply(name)
                        return
                    if isinstance(item, Exception):
                        status.set(str(item) if isinstance(item, ValueError) else "安装失败，请检查网络和磁盘空间，或手动导入。")
                        for button in buttons:
                            button.configure(state="normal")
                        return
                    status.set(item)
            except Empty:
                win.after(100, poll)
        Thread(target=worker, daemon=True).start()
        poll()
    for name, (title, _, repo, _, size, _) in PACKS.items():
        row = tk.Frame(win, bg="#faf4fc", padx=12, pady=9)
        row.pack(fill="x", pady=4)
        tk.Label(row, text=f"{title}   ·   {size/1e6:.0f} MB", bg="#faf4fc", fg="#503854").pack(side="left")
        button = ttk.Button(row, text="校验并选用" if (folder/name).exists() else "下载并选用",
                            command=lambda n=name: select(n))
        button.pack(side="right", padx=(25, 0))
        buttons.append(button)
    tk.Label(win, textvariable=status, bg="white", wraplength=390, fg="#934c78").pack(pady=8)
