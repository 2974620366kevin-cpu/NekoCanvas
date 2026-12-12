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
    if kind=='packs':
        import shutil
        from tempfile import TemporaryDirectory
        from tkinter import messagebox,filedialog
        selected=filedialog.askopenfilename(title="导入本地 Anima 增强包",filetypes=[("增强包","*.safetensors")])
        if selected:
            try:
                source=Path(selected)
                if source.name==a.REFERENCE_ADAPTER:
                    raise ValueError("这是一份参考图适配器。")
                catalog.check_weights(source)
                LORAS.mkdir(parents=True,exist_ok=True)
                target=LORAS/source.name
                if target.exists() and not target.samefile(source):
                    raise ValueError("目标中已有同名文件，未覆盖。")
                if not target.exists():
                    with TemporaryDirectory(dir=LORAS) as temp:
                        part=Path(temp)/"import.part"
                        shutil.copyfile(source,part)
                        part.rename(target)
                finish(dict(pack=target.name))
            except Exception as error:
                messagebox.showerror("无法导入",str(error))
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
