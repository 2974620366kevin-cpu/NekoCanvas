"""Optional Anima packs. Online catalog and offline presets."""
from pathlib import Path
from queue import Queue, Empty
from threading import Thread, Event
from urllib.parse import quote
import tkinter as tk
from tkinter import ttk, filedialog
import catalog
from catalog import verify
import webbrowser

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


def featured():
    return [catalog.Pack(title, name, f"{catalog.HF}/{repo}",
                         f"{catalog.HF}/{repo}/resolve/{rev}/{quote(name)}", digest, size,
                         (word,) if word else (), "精选")
            for name, (title, word, repo, rev, size, digest) in PACKS.items()]


def install(folder, name, report):
    pack = next(item for item in featured() if item.name == name)
    catalog.install(folder, pack, report, Event())


def lookup(text, aliases):
    query = aliases.get(text.strip(), text.strip())
    results = catalog.search(query)
    if not results and "://" not in query and len(query.split()) > 1:
        query = query.split()[-1]
        results = catalog.search(query)
    return query, results


def library(parent, folder, apply, aliases=None, initial=""):
    win = tk.Toplevel(parent, padx=18, pady=16, bg="#faf7fc")
    win.title("NekoCanvas   /   增强包库")
    win.transient(parent)
    win.geometry(f"{min(1040,win.winfo_screenwidth()-80)}x{min(700,win.winfo_screenheight()-100)}")
    win.minsize(795, 535)
    win.grab_set()
    aliases = aliases or {}
    cancel = Event()
    running = False
    records = []
    website_required = set()
    query = tk.StringVar(value=initial)
    status = tk.StringVar()
    keyword = tk.StringVar()
    detail = tk.StringVar()
    source = tk.StringVar()
    def row():
        frame = tk.Frame(win, bg="#faf7fc")
        frame.pack(fill="x", pady=4)
        return frame
    def close():
        cancel.set()
        win.destroy()
        parent.grab_set()
    win.protocol("WM_DELETE_WINDOW", close)
    win.bind("<Escape>", lambda _: close())
    header = row()
    tk.Label(header, text="增强包库", font=("Microsoft YaHei UI", 17, "bold"),
             bg="#faf7fc", fg="#452e58").pack(side="left")
    tk.Label(header, text="   ANIMA   /   角色与画风", bg="#faf7fc", fg="#99617f").pack(side="left")
    manual_btn = ttk.Button(header, text="选文件", command=lambda: select(manual=True))
    manual_btn.pack(side="right", padx=5)
    browser = ttk.Button(header, text="浏览器下载", command=lambda: select(browser_mode=True), style="Studio.TButton")
    browser.pack(side="right")
    line = row()
    entry = ttk.Entry(line, textvariable=query, font=("Microsoft YaHei UI", 11))
    entry.pack(side="left", fill="x", expand=True, ipady=5)
    search_btn = ttk.Button(line, text="在线搜索", command=lambda: search(), style="Generate.TButton")
    search_btn.pack(side="right", padx=(8, 0))
    entry.bind("<Return>", lambda _: search())
    nav = row()
    def local():
        entries = catalog.saved()
        known = {p.name:p for p in featured()}
        items = []
        for path in sorted(folder.rglob("*.safetensors")):
            if path.is_symlink() or "snapref" in path.name.lower():
                continue
            key = str(path.relative_to(folder))
            info = entries.get(key, {})
            if key in known and not info:
                items.append(known[key])
            else:
                items.append(catalog.Pack(info.get("title",path.stem), key, info.get("source",""),
                       "", info.get("digest",""), path.stat().st_size, (info.get("keyword",""),), "本机"))
        show("本机", items)
    home = ttk.Button(nav, text="精选", command=lambda: show("精选", featured()))
    home.pack(side="left")
    installed = ttk.Button(nav, text="已安装", command=local)
    installed.pack(side="left", padx=5)
    tk.Label(nav, text="输入角色名搜 Civitai，或粘贴 Civitai / Hugging Face 链接",
             fg="#705f7b", bg="#faf7fc").pack(side="left", padx=5)
    foot = tk.Frame(win, bg="#faf7fc")
    foot.pack(side="bottom", fill="x")
    tk.Label(foot, textvariable=detail, anchor="w", bg="#faf7fc", fg="#50375c",
             font=("Microsoft YaHei UI", 10, "bold")).pack(fill="x", pady=(8, 2))
    words = tk.Frame(foot, bg="#faf7fc")
    words.pack(fill="x", pady=4)
    tk.Label(words, text="触发词", bg="#faf7fc", fg="#705f7b").pack(side="left")
    triggers = ttk.Combobox(words, textvariable=keyword)
    triggers.pack(side="left", fill="x", expand=True, padx=8)
    def visit():
        url = source.get()
        if url.startswith((catalog.CIV+"/models/", catalog.HF+"/")):
            webbrowser.open(url)
    original = ttk.Button(words, text="作者页面", command=visit)
    original.pack(side="right")
    bar = ttk.Progressbar(foot, maximum=100, style="Studio.Horizontal.TProgressbar")
    bar.pack(fill="x", pady=6)
    commands = tk.Frame(foot, bg="#faf7fc")
    commands.pack(fill="x")
    use = ttk.Button(commands, text="下载并选用", style="Generate.TButton", command=lambda: select(browser_mode=current() in website_required))
    use.pack(side="right")
    stop = ttk.Button(commands, text="取消", command=cancel.set, state="disabled")
    stop.pack(side="right", padx=5)
    tk.Label(commands, textvariable=status, bg="#faf7fc", fg="#874769", anchor="w",
             justify="left", wraplength=435).pack(side="left", fill="x", expand=True)
    area = tk.Frame(win, bg="white")
    area.pack(fill="both", expand=True, pady=5)
    art = tk.Frame(area, width=218, bg="#f0e9fb")
    art.pack(side="left", fill="y", padx=(0,8))
    art.pack_propagate(False)
    caption = tk.Label(art, text="", bg="#f0e9fb", fg="#71416d", font=("Microsoft YaHei UI",10,"bold"),
                       wraplength=195)
    caption.pack(side="bottom",pady=8)
    picture = tk.Label(art, bg="#f0e9fb",fg="#795981", font=("Microsoft YaHei UI",11),
                       text="选择增强包", wraplength=186)
    picture.pack(expand=True, fill="both")
    version = 0
    cache = {}
    def preview(pack):
        nonlocal version
        version += 1
        ticket = version
        caption.configure(text=pack.title[:50] if pack else "")
        picture.configure(image="", text="  ᓚᘏᗢ  \n( • ᴗ • )\n暂无作者预览" if pack else "暂无结果")
        picture.photo = None
        if not pack or not pack.preview:
            return
        picture.configure(text="正在载入作者示例…")
        def display(image):
            if ticket != version:
                return
            if image is None:
                picture.configure(text="预览暂不可用")
                return
            from PIL import ImageTk
            if len(cache)>=20:
                cache.pop(next(iter(cache)))
            cache[pack.preview] = image
            picture.photo = ImageTk.PhotoImage(image)
            picture.configure(image=picture.photo,text="")
        if pack.preview in cache:
            display(cache[pack.preview])
            return
        def fetch():
            if ticket!=version:
                return
            result = Queue()
            def worker():
                try:
                    result.put(catalog.preview_image(pack.preview))
                except Exception:
                    result.put(None)
            def poll():
                if ticket!=version:
                    return
                try:
                    display(result.get_nowait())
                except Empty:
                    win.after(100,poll)
            Thread(target=worker,daemon=True).start()
            poll()
        win.after(300,fetch)
    tree = ttk.Treeview(area, columns=("title","version","size","state"), show="headings", selectmode="browse")
    for key, title, width in (("title","名称",355),("version","版本 / 文件",220),("size","大小",86),("state","状态",85)):
        tree.heading(key,text=title)
        tree.column(key,width=width,minwidth=60,stretch=key in ("title","version"))
    scroll = ttk.Scrollbar(area, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y")
    tree.pack(fill="both",expand=True)
    tree.tag_configure("odd",background="#f5eff9")
    def current():
        return records[int(tree.selection()[0])] if tree.selection() else None
    def changed(_=None):
        pack = current()
        if running or not pack:
            return
        preview(pack)
        browser.configure(state="normal" if pack.url else "disabled")
        source.set(pack.source)
        detail.set(pack.name)
        original.configure(state="normal" if pack.source else "disabled")
        options = pack.words or ((PACKS[pack.name][1],) if pack.name in PACKS else ())
        triggers.configure(values=options)
        keyword.set(options[0] if options else "")
        use.configure(text="浏览器下载" if pack in website_required else
                      "选用" if (folder/pack.name).exists() else "下载并选用", state="normal")
    tree.bind("<<TreeviewSelect>>", changed)
    for event in ("<Button-1>", "<KeyPress>"):
        tree.bind(event, lambda _: "break" if running else None)
    def show(label, items):
        preview(None)
        browser.configure(state="disabled")
        records[:] = items
        tree.delete(*tree.get_children())
        detail.set("")
        keyword.set("")
        triggers.configure(values=())
        original.configure(state="disabled")
        use.configure(state="disabled")
        for i, pack in enumerate(items):
            tree.insert("", "end", iid=str(i), values=(pack.title, pack.version,
                        f"{pack.size/1048576:.1f} MB", "本机已有" if (folder/pack.name).is_file() else "未安装"),
                        tags=("odd" if i%2 else "even",))
        if items:
            tree.selection_set("0")
            changed()
        status.set(f"{label or '热门'} · {len(items)} 项。请核对作者说明与触发词。" if items else
                   "没有符合条件的包。试试英文短名、作者链接或导入本地文件。")
    def background(job, done, downloading=False):
        nonlocal running
        if running:
            return
        running = True
        cancel.clear()
        events = Queue()
        for w in (home, installed, search_btn, use, entry, triggers, manual_btn, browser):
            w.configure(state="disabled")
        stop.configure(state="normal")
        bar["value"] = 0
        def worker():
            try:
                events.put((True, job(events.put)))
            except Exception as error:
                events.put((False,error))
        def poll():
            nonlocal running
            try:
                while True:
                    item = events.get_nowait()
                    if isinstance(item,int):
                        bar["value"] = item
                        status.set(f"正在下载  {item}%" if item < 99 else "正在校验文件…")
                        continue
                    running = False
                    for w in (home, installed, search_btn, entry, triggers, manual_btn, browser):
                        w.configure(state="normal")
                    browser.configure(state="normal" if current() and current().url else "disabled")
                    stop.configure(state="disabled")
                    use.configure(state="normal" if current() else "disabled")
                    bar["value"] = 0
                    if cancel.is_set():
                        status.set("已取消。")
                    elif item[0]:
                        done(item[1])
                    else:
                        if (isinstance(item[1], catalog.requests.HTTPError) and current()
                                and item[1].response.status_code in (401,403) and downloading):
                            website_required.add(current())
                            use.configure(text="浏览器下载")
                        status.set(catalog.explain(item[1]))
                    return
            except Empty:
                win.after(100,poll)
        Thread(target=worker, daemon=True).start()
        poll()
    def search():
        if running:
            return
        text = query.get().strip()
        status.set("正在查找 Anima 增强包…")
        def display(result):
            label, items = result
            show("链接导入" if "://" in label else label, items)
        background(lambda _: lookup(text,aliases), display)
    def select(manual=False, browser_mode=False):
        pack = current()
        value = keyword.get().strip()
        if not pack or running:
            return
        local_file = None
        if manual:
            if not pack.url:
                status.set("请先在在线结果中选中对应的版本。本地其他文件可从「角色增强」导入。")
                return
            path = filedialog.askopenfilename(parent=win, title="选择与当前版本校验值相同的文件",
                                              filetypes=[("增强包", "*.safetensors")])
            if not path:
                return
            local_file = Path(path)
        if browser_mode:
            if not pack.url:
                return
            landing = pack.source if pack.source.startswith(catalog.CIV+"/") else pack.source+"/blob/"+pack.url.split("/resolve/",1)[-1]
            if not webbrowser.open(landing):
                status.set("无法启动浏览器，请手动下载后点「选文件」。")
                return
            status.set("请在网站下载当前版本。正在等待系统下载文件夹，另存到其他目录可取消后点「选文件」。")
        else:
            status.set("正在准备并核对文件…")
        def job(report):
            if pack.url:
                downloaded = local_file
                if browser_mode:
                    downloaded = catalog.wait_for_pack(catalog.downloads(),pack,cancel)
                elif not manual and not (folder/pack.name).exists():
                    downloaded = catalog.matching_file(catalog.downloads(),pack,set())
                catalog.install(folder,pack,report,cancel,downloaded)
            else:
                if pack.digest:
                    verify(folder/pack.name,pack.size,pack.digest)
                catalog.check_weights(folder/pack.name)
            if not cancel.is_set():
                catalog.remember(pack,value)
        def done(_):
            close()
            apply(pack.name)
        background(job,done,downloading=True)
    show("精选", featured())
    entry.focus_set()
    entry.selection_range(0,"end")
