"""Native dialogs used from the WebView workspace."""
import sys
from pathlib import Path
import random
import tkinter as tk
from tkinter import ttk
import anima_prompt as a
import studio
import retouch
import catalog
from workbench import gallery_file, LORAS

def main(kind,name,destination):
    root=tk.Tk()
    root.withdraw()
    root.title('NekoCanvas')
    style=ttk.Style(root)
    style.theme_use('clam')
    for key,bg,fg in [('Generate','#dc5969','white'),('Studio','#fce8eb','#5b3547')]:
        style.configure(key+'.TButton',background=bg,foreground=fg,padding=(12,7),borderwidth=0,
                        font=('Microsoft YaHei UI',10))
        style.map(key+'.TButton',background=[('active','#bc526b')],foreground=[('active','white')])
    def finish(data):
        studio.write_json(destination,data)
    if kind in ('packs', 'packs_folder'):
        from tkinter import messagebox, filedialog
        if kind == 'packs_folder':
            folder = filedialog.askdirectory(title="选择包含 Anima LoRA 的文件夹")
            if not folder:
                return
            root_dir = Path(folder)
            candidates = sorted(set([*root_dir.glob("*.safetensors"), *root_dir.glob("*/*.safetensors")]))
        else:
            selected = filedialog.askopenfilenames(title="导入本地 Anima 增强包（可多选）",
                                                   filetypes=[("增强包", "*.safetensors")])
            if not selected:
                return
            candidates = [Path(s) for s in selected]
        result = catalog.import_local(LORAS, candidates)
        imported, skipped = result['packs'], result['skipped']
        if not imported:
            msg = "\n".join(f"{item['name']}: {item['reason']}" for item in skipped[:6]) or "未找到可导入的 Anima LoRA。"
            messagebox.showerror("无法导入", msg)
            return
        finish(dict(pack=imported[0], packs=imported, skipped=skipped))
        return
    elif kind=='crop':
        retouch.editor(root,Path(name),None,lambda box:finish(dict(focus=box)),focus=True)
    elif kind=='edit':
        path=gallery_file(name)
        def render(source,prompt,box,amount,report):
            seed=random.randrange(2**48)
            result=a.generate(prompt,report,mode=a.FAST,seed=seed,patch=(source,box,amount))
            studio.write_json(studio.recipe_path(result),dict(original=source.name,edit=True,prompt=prompt,
                              seed=seed,box=box,amount=amount,image_stamp=result.stat().st_mtime_ns))
            return result
        retouch.editor(root,path,render,lambda result:finish(dict(name=result.name)),auto_compare=False)
    win=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
    win.transient('')
    win.deiconify()
    win.lift()
    win.focus_force()
    root.wait_window(win)
    root.destroy()


if __name__=='__main__':
    main(sys.argv[1],sys.argv[2],Path(sys.argv[3]))
