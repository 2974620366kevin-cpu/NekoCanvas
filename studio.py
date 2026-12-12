"""Local image library, recipe storage and preset browser."""
import json
import retouch
from functools import lru_cache
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox

from PIL import Image, ImageTk


FAVORITES = Path(__file__).with_name("favorites.json")
COVERS = Path(__file__).with_name("covers.json")
INK, MUTED, PAPER, PINK = "#332641", "#695976", "#f7f3fc", "#a63f71"


def read_json(path, fallback):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return fallback


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def recipe_path(path):
    return path.parent / ".recipes" / (path.name + ".json")


def picture_index(folder):
    records = []
    for path in folder.glob("*.png"):
        try:
            if path.is_file() and not path.is_symlink():
                records.append((path.stat().st_mtime_ns, path))
        except OSError:
            continue
    return sorted(records, reverse=True)


def pictures(folder):
    return [path for _, path in picture_index(folder)]


def recycle(parent, path):
    try:
        if not path.is_file() or path.is_symlink():
            return False
        stamp = path.stat().st_mtime_ns
    except OSError:
        return False
    if not messagebox.askyesno("移到回收站", f"将 {path.name} 移到系统回收站？\n只移走这张图片，可从回收站恢复。",
                               parent=parent, default="no"):
        return False
    try:
        from send2trash import send2trash
        if path.is_symlink() or not path.is_file() or path.stat().st_mtime_ns != stamp:
            raise OSError("文件已发生变化，请刷新后重试。")
        send2trash(str(path.absolute()))
    except ImportError:
        messagebox.showerror("缺少回收站组件", "请在 ComfyUI 环境安装 Send2Trash，或在资源管理器中删除。", parent=parent)
        return False
    except OSError as error:
        messagebox.showerror("无法移到回收站", str(error), parent=parent)
        return False
    return True


@lru_cache(maxsize=1200)
def metadata(path, modified):
    try:
        with Image.open(path) as image:
            graph = json.loads(image.info.get("prompt", "{}"))
            inputs = graph.get("7", {}).get("inputs", {})
            return (graph.get("4", {}).get("inputs", {}).get("text", ""),
                    inputs.get("seed"), image.size)
    except (OSError, ValueError, AttributeError, TypeError):
        return "", None, ()


def info(path):
    try:
        return metadata(path, path.stat().st_mtime_ns)
    except OSError:
        return "", None, ()


def thumbnail(path, size):
    try:
        with Image.open(path) as image:
            image.thumbnail(size, Image.Resampling.LANCZOS)
            return ImageTk.PhotoImage(image)
    except OSError:
        return None


def viewer(parent, path, restore=None, tools=None):
    if not path.is_file():
        return
    win = tk.Toplevel(parent, bg=PAPER)
    win.title(path.name)
    win.geometry(f"{min(1100, win.winfo_screenwidth()-80)}x{min(810, win.winfo_screenheight()-110)}")
    bar = tk.Frame(win, bg=PAPER, padx=14, pady=10)
    bar.pack(fill="x", side="bottom")
    prompt, seed, size = info(path)
    recipe = read_json(recipe_path(path), {})
    if recipe.get("image_stamp", path.stat().st_mtime_ns) != path.stat().st_mtime_ns:
        recipe = {}
    text = " × ".join(map(str, size))
    if seed is not None:
        text += f"    种子 {seed}"
    tk.Label(bar, text=text, bg=PAPER, fg=INK).pack(side="left")
    def discard():
        if recycle(win, path) and win.winfo_exists():
            win.destroy()
    ttk.Button(bar, text="移到回收站", command=discard).pack(side="left", padx=10)
    def watch():
        if not path.is_file():
            win.destroy()
        else:
            win.after(850, watch)
    win.after(850, watch)
    actions = tk.Frame(win, bg=PAPER, padx=12)
    actions.pack(side="bottom", fill="x")
    original = path.parent / Path(recipe["original"]).name if recipe.get("original") else None
    if tools:
        edit, use_ref = tools
        def reference():
            if use_ref(path):
                win.destroy()
                if isinstance(parent, tk.Toplevel):
                    parent.destroy()
        ttk.Button(actions, text="局部重绘", command=lambda: edit(path),
                   style="Generate.TButton").pack(side="left", padx=3)
        if recipe.get("edit") and original and original.is_file():
            ttk.Button(actions, text="从原图重试", command=lambda: edit(original, recipe)).pack(side="left", padx=3)
        ttk.Button(actions, text="用作参考", command=reference).pack(side="left", padx=3)
    if original and original.is_file():
        ttk.Button(actions, text="对比原图", command=lambda: retouch.compare(win, path, original)).pack(side="left", padx=3)
    ttk.Button(actions, text="选图对比…", command=lambda: retouch.compare(win, path)).pack(side="left", padx=3)
    if restore and (recipe or prompt) and not recipe.get("edit"):
        def apply():
            if restore(path, recipe, prompt, seed):
                win.destroy()
        ttk.Button(bar, text="复用整套设置" if recipe else "取回旧图提示词和种子",
                   style="Generate.TButton", command=apply).pack(side="right")
    panel = tk.Label(win, bg="#261f32")
    panel.pack(fill="both", expand=True)
    pending = None

    def resize(event):
        nonlocal pending
        if pending:
            win.after_cancel(pending)
        def display():
            panel.photo = thumbnail(path, (max(1, event.width), max(1, event.height)))
            panel.configure(image=panel.photo or "", text="" if panel.photo else "图片无法读取", fg="white")
        pending = win.after(100, display)
    panel.bind("<Configure>", resize)
    win.bind("<Escape>", lambda _: win.destroy())


def browse(parent, folder, catalogs, choose, restore, initial, tools=None):
    win = tk.Toplevel(parent, bg=PAPER, padx=18, pady=16)
    win.title("NekoCanvas  ·  灵感库")
    win.geometry(f"{min(1100, win.winfo_screenwidth()-80)}x{min(810, win.winfo_screenheight()-100)}")
    win.minsize(780, 500)
    index_state = picture_index(folder)
    paths = [p for _, p in index_state]
    covers = read_json(COVERS, {})
    favorites = set(read_json(FAVORITES, []))
    category = tk.StringVar(value=initial)
    query = tk.StringVar()
    series = tk.StringVar(value="全部作品")
    only_favorites = tk.BooleanVar()
    page = 0
    hero = tk.Frame(win, bg=PAPER)
    hero.pack(fill="x",pady=(0,10))
    heading = tk.Label(hero, font=("Microsoft YaHei UI",16,"bold"),fg=INK,bg=PAPER)
    heading.pack(side="left")
    tk.Label(hero,text="NEKO   /   COLLECTION     ✦",font=("Segoe UI",10,"bold"),bg=PAPER,fg=PINK).pack(side="right")
    tabs = tk.Frame(win, bg=PAPER)
    tabs.pack(fill="x")
    controls = tk.Frame(win, bg=PAPER, pady=12)
    controls.pack(fill="x")
    tk.Label(controls, text="搜索", bg=PAPER, fg=MUTED).pack(side="left")
    search = ttk.Entry(controls, textvariable=query, font=("Microsoft YaHei UI", 11))
    titles = dict.fromkeys(name.split(" · ")[0] for name in catalogs["角色"])
    series_picker = ttk.Combobox(controls, values=("全部作品", *titles), state="readonly",
                                 textvariable=series, width=17)
    series_picker.pack(side="left", padx=5)
    search.pack(side="left", expand=True, fill="x", padx=8)
    foot = tk.Frame(win, bg=PAPER, pady=5)
    foot.pack(fill="x", side="bottom")
    area = tk.Frame(win,bg=PAPER)
    area.pack(fill="both",expand=True)
    viewport = tk.Canvas(area,bg=PAPER,highlightthickness=0,yscrollincrement=20)
    scrollbar = ttk.Scrollbar(area,orient="vertical",command=viewport.yview)
    scrollbar.pack(side="right",fill="y")
    viewport.configure(yscrollcommand=scrollbar.set)
    viewport.pack(fill="both",expand=True)
    grid = tk.Frame(viewport,bg=PAPER)
    mount = viewport.create_window(0,0,window=grid,anchor="nw")
    def bounds(_=None):
        viewport.configure(scrollregion=viewport.bbox("all"))
    grid.bind("<Configure>",bounds)
    def wheel(event):
        if str(event.widget).startswith(str(area)) and grid.winfo_height()>viewport.winfo_height():
            viewport.yview_scroll(-3 if event.delta>0 else 3,"units")
    win.bind("<MouseWheel>",wheel)
    resize_id = None
    def resize(event):
        nonlocal resize_id
        viewport.itemconfigure(mount,width=event.width)
        if resize_id:
            win.after_cancel(resize_id)
        resize_id = win.after(200,lambda: refresh(page,True))
    viewport.bind("<Configure>",resize)
    summary = tk.Label(foot, bg=PAPER, fg=MUTED)
    summary.pack(side="left")
    examples = {}
    generation = 0

    def favorite(key):
        nonlocal favorites
        favorites = set(read_json(FAVORITES, []))
        favorites.symmetric_difference_update([key])
        write_json(FAVORITES, sorted(favorites))
        refresh(page,True)

    def cover(key):
        nonlocal covers
        from tkinter import filedialog
        selected = filedialog.askopenfilename(parent=win, initialdir=folder, title="从图库选一张封面",
                                               filetypes=[("图库图片", "*.png")])
        if not selected:
            return
        path = Path(selected)
        if path not in pictures(folder):
            messagebox.showinfo("选择封面", "请选择当前输出目录中的 PNG 图片。", parent=win)
            return
        covers = read_json(COVERS, {})
        covers[key] = path.name
        write_json(COVERS, covers)
        refresh(page,True)

    def use(name, value):
        if category.get() == "历史":
            def recover(*args):
                if restore(*args):
                    win.after_idle(win.destroy)
                    return True
                return False
            viewer(win, value, recover, tools)
        elif choose(category.get(), name):
            win.destroy()

    def refresh(target=0,keep=False):
        nonlocal page, generation
        generation += 1
        token = generation
        group = category.get()
        history = group == "历史"
        series_picker.configure(state="readonly" if group == "角色" else "disabled")
        options = {p.name: p for p in paths} if history else catalogs[group]
        term = query.get().strip().casefold()
        rows = []
        for name, value in options.items():
            key = group + "/" + name
            if group == "角色" and series.get() != "全部作品" and not name.startswith(series.get() + " · "):
                continue
            if only_favorites.get() and key not in favorites:
                continue
            if term and term not in name.casefold():
                content = info(value)[0] if history else value
                if term not in content.casefold() and not (history and any(
                        term in label.casefold() and tag in content for label, tag in catalogs["角色"].items())):
                    continue
            rows.append((name, value, key))
        per_page = 32 if history else 20
        pages = max(1, (len(rows)+per_page-1)//per_page)
        heading.configure(text="我的画册" if history else ("角色图鉴" if group=="角色" else group+"灵感"))
        scroll_position = viewport.yview()[0] if keep else 0
        width = max(720, viewport.winfo_width())
        count = max(3,min(6,width//225))
        card_width = width//count-12
        heights = [0]*count
        page = min(max(0, target), pages - 1)
        for child in grid.winfo_children():
            child.destroy()
        columns = []
        for _ in range(count):
            column = tk.Frame(grid,bg=PAPER,width=card_width)
            column.pack(side="left",anchor="n",fill="x",expand=True)
            columns.append(column)
        summary.configure(text=f"{len(rows)} 项    第 {page+1} / {pages} 页")
        previous.configure(state="normal" if page else "disabled")
        following.configure(state="normal" if page + 1 < pages else "disabled")
        if not rows:
            for column in columns:
                column.destroy()
            tk.Label(grid, text="没有匹配项，试试其他关键词或取消收藏筛选。", bg=PAPER,
                     fg=MUTED).pack(pady=60)
        for index, (name, value, key) in enumerate(rows[page*per_page:(page+1)*per_page]):
            size = info(value)[2] if history else ()
            aspect = size[1]/size[0] if size else .78
            height = int((card_width-14)*min(1.85,max(.52,aspect))) + (58 if history else 100)
            col = heights.index(min(heights))
            heights[col] += height+12
            card = tk.Frame(columns[col], bg="white", width=card_width,height=height,padx=7,pady=6,
                            highlightthickness=1, highlightbackground="#e9e0ef")
            card.pack(padx=5,pady=6,fill="x")
            card.bind("<Enter>", lambda _,f=card: f.configure(highlightbackground=PINK))
            card.bind("<Leave>", lambda _,f=card: f.configure(highlightbackground="#e9e0ef"))
            card.pack_propagate(False)
            line = tk.Frame(card, bg="white")
            line.pack(side="bottom", fill="x")
            if history:
                action = lambda p=value: recycle(win, p)
            else:
                action = lambda k=key: cover(k)
            tk.Button(line, text="删除" if history else "封面", bg="white", fg=MUTED, relief="flat",
                      command=action).pack(side="right")
            tk.Button(line, text="★" if key in favorites else "☆", fg=PINK, bg="white", relief="flat",
                      font=("Segoe UI", 14), command=lambda k=key: favorite(k)).pack(side="right")
            title = name.removesuffix(".png") if history else name.split(" · ")[-1]
            if history:
                title = (title.replace("NekoCanvas_Detail_", "细化 ").replace("NekoCanvas_Edit_", "重绘 ")
                         .replace("NekoCanvas_Ref_", "参考 ").replace("NekoCanvas_", "画作 ").rstrip("_"))
            command = lambda n=name, v=value: use(n, v)
            tk.Button(line, text=title, wraplength=95, bg="white", fg=INK, relief="flat",
                      font=("Microsoft YaHei UI", 9, "bold"), command=command).pack(side="left")
            colors = ("#f9e6ee", "#ece6ff", "#e0f3ef", "#fff0d9")
            subtitle = name.split(" · ")[0] if " · " in name else group
            if not history:
                meta = tk.Frame(card,bg="white")
                meta.pack(side="bottom",fill="x")
                tk.Label(meta,text=subtitle,fg=PINK,bg="white",anchor="w",font=("Microsoft YaHei UI",9,"bold")).pack(fill="x")
                if group=="角色":
                    tk.Label(meta,text=value.title(),anchor="w",fg=MUTED,bg="white",
                             font=("Segoe UI",9)).pack(fill="x")
            tile = tk.Button(card, bg=colors[index % 4], fg=INK, relief="flat", cursor="hand2",
                             text=("ฅ^•ﻌ•^ฅ\n\n" if group=="角色" else "✦\n\n") + title, font=("Microsoft YaHei UI", 11, "bold"),
                             wraplength=155, command=command)
            tile.pack(fill="both", expand=True)

            def draw(button=tile, item=value, identity=key):
                if token != generation:
                    return
                if history:
                    path = item
                elif identity in covers and folder / covers[identity] in paths:
                    path = folder / covers[identity]
                else:
                    if identity not in examples:
                        examples[identity] = next((p for p in paths if item in info(p)[0]
                                                   and "distinct people" not in info(p)[0]
                                                   and (group != "角色" or item in info(p)[0].split(", ")
                                                        or item + " \\(" in info(p)[0])), None)
                    path = examples[identity]
                if path:
                    button.photo = thumbnail(path, (max(40, button.winfo_width()-6), max(40, button.winfo_height()-6)))
                    if button.photo:
                        button.configure(image=button.photo, text="")
            win.after(60 + 22*index, draw)
        win.after_idle(lambda: viewport.yview_moveto(scroll_position) if token==generation else None)

    def change():
        query.set("")

    for name in (*catalogs, "历史"):
        tk.Radiobutton(tabs, text=name, variable=category, value=name, indicatoron=False,
                       font=("Microsoft YaHei UI", 10, "bold"), bg="white", fg=INK,
                       selectcolor="#efd0e5", relief="flat", padx=10, pady=6,
                       command=change).pack(side="left", padx=2)
    tk.Checkbutton(controls, text="★ 只看收藏", variable=only_favorites, bg=PAPER, fg=PINK,
                   command=refresh).pack(side="right")
    following = ttk.Button(foot, text="下一页", command=lambda: refresh(page+1))
    following.pack(side="right")
    previous = ttk.Button(foot, text="上一页", command=lambda: refresh(page-1))
    previous.pack(side="right", padx=6)
    query.trace_add("write", lambda *_: refresh())
    series_picker.bind("<<ComboboxSelected>>", lambda _: refresh())
    win.bind("<Escape>", lambda _: win.destroy())
    def sync():
        nonlocal paths, favorites, covers, index_state
        latest = picture_index(folder)
        saved = set(read_json(FAVORITES, []))
        pinned = read_json(COVERS, {})
        if latest != index_state or favorites != saved or covers != pinned:
            index_state = latest
            paths, favorites, covers = [p for _, p in latest], saved, pinned
            examples.clear()
            refresh(page,True)
        win.after(1100, sync)
    win.after(1100, sync)
    refresh()
    search.focus_set()
