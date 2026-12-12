"""Single-region edits and wipe comparisons for the local gallery."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from queue import Queue, Empty
from threading import Thread
from pathlib import Path
from PIL import Image, ImageTk, ImageOps

INK = "#463553"
PAPER = "#faf6fc"
PINK = "#ee78a6"
LEVELS = {"轻修": .24, "适中": .42, "明显": .62}
IDEAS = {
    "眼睛": "detailed anime eyes, clear irises, delicate eyelashes, natural catchlights",
    "头发": "fine strands of hair, natural highlights, delicate linework",
    "手部": "anatomically correct hand, five distinct fingers, natural thumb, delicate linework",
    "衣物": "detailed fabric, natural folds, subtle embroidery",
    "背景": "soft dappled light, detailed scenery, atmospheric perspective",
}


def square(width, height, cx, cy, side):
    side = min(max(16, round(side)), width, height)
    def center(value, limit):
        return max(0, min(round(value) - side // 2, limit - side)) + side // 2
    return center(cx, width), center(cy, height), side


def frame(parent, path, title, margin):
    with Image.open(path) as src:
        src = ImageOps.exif_transpose(src)
        size = src.size
        src.thumbnail((min(1080, parent.winfo_screenwidth()-90),
                       max(180, parent.winfo_screenheight()-margin)), Image.Resampling.LANCZOS)
        photo = src.convert("RGB")
    win = tk.Toplevel(parent, bg=PAPER, padx=12, pady=10)
    win.title(title)
    win.resizable(False, False)
    return win, size, photo


def compare(parent, path, original=None):
    if not original or not original.is_file():
        name = filedialog.askopenfilename(parent=parent, initialdir=path.parent,
                title="选择左侧对照图", filetypes=[("图片", "*.png *.jpg *.jpeg *.webp")])
        if not name:
            return
        original = Path(name)
    if not path.is_file():
        return
    try:
        with Image.open(original) as src:
            src = ImageOps.exif_transpose(src)
            win, _, right = frame(parent, path, "左右对比 · 拖动分界线", 190)
            src.thumbnail(right.size, Image.Resampling.LANCZOS)
            left = Image.new("RGB", right.size, "#292234")
            left.paste(src, ((right.width-src.width)//2, (right.height-src.height)//2))
    except OSError:
        messagebox.showerror("无法对比", "图片已移动或无法读取，请重新选择。", parent=parent)
        return
    tk.Label(win, text=f"左 · {original.name}      │      右 · {path.name}",
             bg=PAPER, fg=INK, wraplength=max(430, right.width)).pack(pady=5)
    canvas = tk.Canvas(win, width=right.width, height=right.height, cursor="sb_h_double_arrow",
                       highlightthickness=0)
    canvas.pack()
    canvas.base = ImageTk.PhotoImage(right)
    canvas.create_image(0, 0, image=canvas.base, anchor="nw")
    def draw(x):
        x = min(right.width, max(0, x))
        canvas.delete("wipe")
        if x:
            canvas.photo = ImageTk.PhotoImage(left.crop((0, 0, x, right.height)))
            canvas.create_image(0, 0, image=canvas.photo, anchor="nw", tags="wipe")
        canvas.create_line(x, 0, x, right.height, fill="white", width=3, tags="wipe")
        canvas.create_oval(x-12, right.height//2-12, x+12, right.height//2+12,
                           fill=PINK, outline="white", tags="wipe")
    for event in ("<Button-1>", "<B1-Motion>"):
        canvas.bind(event, lambda e: draw(e.x))
    draw(right.width//2)
    win.bind("<Escape>", lambda _: win.destroy())
    def watch():
        if not original.is_file() or not path.is_file():
            win.destroy()
        else:
            win.after(900, watch)
    watch()


def editor(parent, path, run, completed, *, focus=False, initial=None, previous=None, auto_compare=True):
    stamp = path.stat().st_mtime_ns
    win, (w, h), image = frame(parent, path, "框选参考人物 · 包含发型和脸部" if focus else "局部重绘 · 保留原图", 340)
    win.transient(parent)
    win.lift()
    win.grab_set()
    tk.Label(win, bg=PAPER, fg=INK, text="拖动方框选位置，滚轮或滑条调大小。四周留一点余量。").pack(pady=4)
    canvas = tk.Canvas(win, width=image.width, height=image.height, cursor="crosshair", highlightthickness=0)
    canvas.pack()
    canvas.photo = ImageTk.PhotoImage(image)
    canvas.create_image(0, 0, image=canvas.photo, anchor="nw")
    zoom = tk.IntVar(value=32)
    cx, cy = w//2, h//2
    if initial:
        cx, cy, side = initial
        zoom.set(max(5, min(100, round(side*100/min(w,h)))))
    def draw(*_):
        nonlocal cx, cy
        cx, cy, side = square(w, h, cx, cy, min(w, h)*zoom.get()/100)
        x, y = cx-side//2, cy-side//2
        rect = (x*image.width/w, y*image.height/h, (x+side)*image.width/w, (y+side)*image.height/h)
        canvas.delete("area")
        canvas.create_rectangle(*rect, outline="white", width=4, tags="area")
        canvas.create_rectangle(*rect, outline=PINK, width=2, tags="area")
        return cx, cy, side
    running = False
    def move(event):
        nonlocal cx, cy
        if running:
            return
        cx, cy = event.x*w/image.width, event.y*h/image.height
        draw()
    canvas.bind("<Button-1>", move)
    canvas.bind("<B1-Motion>", move)
    canvas.bind("<MouseWheel>", lambda e: not running and zoom.set(max(5, min(100, zoom.get() + (3 if e.delta>0 else -3)))))
    zoom.trace_add("write", draw)
    slider = tk.Scale(win, variable=zoom, from_=5, to=100, orient="horizontal", bg=PAPER,
             highlightthickness=0, showvalue=False)
    slider.pack(fill="x")
    draw()
    def watch():
        try:
            changed = path.stat().st_mtime_ns != stamp
        except OSError:
            changed = True
        if changed:
            win.destroy()
        else:
            win.after(900, watch)
    watch()
    if focus:
        people = tk.Frame(win, bg=PAPER)
        people.pack(pady=4)
        note = tk.StringVar(value="可手动框选，或先识别人脸再微调。")
        tk.Label(win, textvariable=note, bg=PAPER, fg=INK).pack()
        def jump(box):
            nonlocal cx, cy
            cx, cy, side = box
            zoom.set(min(100, max(5, round(side*145/min(w,h)))))
            draw()
        def find_faces():
            find.configure(state="disabled")
            note.set("正在本机识别人脸…")
            results = Queue()
            def worker():
                try:
                    from detailer import detect
                    with Image.open(path) as src:
                        results.put(detect(ImageOps.exif_transpose(src), "face", 5))
                except Exception:
                    results.put(None)
            def receive():
                try:
                    boxes = results.get_nowait()
                except Empty:
                    win.after(100, receive)
                    return
                if not boxes:
                    note.set("未检测到人脸，请手动框选。" if boxes == [] else "检测器不可用，请手动框选。")
                    return
                find.destroy()
                for index, box in enumerate(boxes, 1):
                    ttk.Button(people, text=f"人物 {index}", width=8, command=lambda b=box: jump(b)).pack(side="left")
                jump(boxes[0])
                note.set("按从左到右排列，已选第一人。请检查框内是否包含完整发型。")
            Thread(target=worker, daemon=True).start()
            receive()
        find = ttk.Button(people, text="识别人脸", command=find_faces)
        find.pack()
        def choose():
            completed(draw())
            win.destroy()
        ttk.Button(win, text="只参考框内人物", command=choose, style="Generate.TButton").pack(pady=6)
        ttk.Button(win, text="恢复整张参考图", command=lambda: (completed(None), win.destroy())).pack()
        win.bind("<Escape>", lambda _: win.destroy())
        return
    text = tk.StringVar(value=(previous or {}).get("prompt", ""))
    row = tk.Frame(win, bg=PAPER)
    row.pack(pady=5)
    for title, words in IDEAS.items():
        ttk.Button(row, text=title, width=8, command=lambda t=words: text.set(t)).pack(side="left", padx=2)
    field = ttk.Entry(win, textvariable=text, width=58)
    field.pack(fill="x", pady=4)
    field.focus_set()
    status = tk.StringVar(value="选择上方示例或填写想看到的细节，支持中文。")
    tk.Label(win, textvariable=status, fg=INK, bg=PAPER, wraplength=420).pack(pady=4)
    bar = tk.Frame(win, bg=PAPER)
    bar.pack(fill="x")
    level = tk.StringVar(value=next((key for key, amount in LEVELS.items() if amount == (previous or {}).get("amount")), "适中"))
    for name in LEVELS:
        ttk.Radiobutton(bar, text=name, variable=level, value=name).pack(side="left", padx=5)
    def close():
        if not running:
            win.destroy()
        else:
            status.set("正在处理，请等待保存完成。")
    win.protocol("WM_DELETE_WINDOW", close)
    win.bind("<Escape>", lambda _: close())
    def lock(state):
        for control in [slider, field, *bar.winfo_children(), *row.winfo_children()]:
            control.configure(state=state)
    def start():
        nonlocal running
        prompt = text.get().strip()
        if not prompt:
            status.set("请填写细节或选择示例。")
            return
        box, amount = draw(), LEVELS[level.get()]
        events = Queue()
        running = True
        lock("disabled")
        status.set("正在准备…")
        def worker():
            try:
                events.put(run(path, prompt, box, amount, events.put))
            except Exception as exc:
                events.put(exc)
        def poll():
            nonlocal running
            try:
                while True:
                    result = events.get_nowait()
                    if isinstance(result, Exception):
                        running = False
                        status.set(str(result)[:160])
                        lock("normal")
                        return
                    if isinstance(result, Path):
                        win.destroy()
                        completed(result)
                        if auto_compare:
                            compare(parent, result, path)
                        return
                    status.set(result)
            except Empty:
                win.after(120, poll)
        Thread(target=worker, daemon=True).start()
        poll()
    go = ttk.Button(bar, text="重绘并另存", command=start, style="Generate.TButton")
    go.pack(side="right")
