"""Only accept provider results held by the desktop process as download targets."""
import threading
import webbrowser
from base64 import b64encode
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import webview
import packs
import catalog


@lru_cache(maxsize=24)
def preview(url):
    try:
        pic=catalog.preview_image(url)
        if pic:
            data=BytesIO()
            pic.save(data,'JPEG',quality=90)
            return 'data:image/jpeg;base64,'+b64encode(data.getvalue()).decode()
    except Exception:
        pass
    return ''


class PackLibrary:
    def __init__(self,folder):
        self._folder=folder
        self._results={}
        self._cancel=threading.Event()
        self._transfer=threading.Lock()
        self._percent=0

    def library(self,query=None):
        from workbench import CAT
        try:
            items=packs.featured() if query is None else packs.lookup(query,
                {k.split(' · ')[-1]:v for k,v in CAT['角色'].items()})[1]
            rows=[]
            for item in items:
                self._results[item.digest]=item
                rows.append(dict(id=item.digest,title=item.title,version=item.version,name=item.name,
                                 size=round(item.size/1048576,1),preview=bool(item.preview),
                                 installed=(self._folder/item.name).is_file(),words=item.words))
            return {'rows':rows}
        except Exception as exc:
            return {'error':catalog.explain(exc)}

    def poster(self,ident):
        return preview(self._results[ident].preview)

    def download_state(self,cancel=False):
        if cancel:
            self._cancel.set()
        return self._percent

    def download(self,ident,mode,word):
        if not self._transfer.acquire(False):
            return dict(error='已有下载任务正在进行')
        self._percent=0
        self._cancel.clear()
        try:
            pack=self._results[ident]
            def report(value):
                self._percent=value
            local=None
            if mode in ('browser','source'):
                url=pack.source
                if mode=='browser' and url.startswith(catalog.HF+'/'):
                    url+='/blob/'+pack.url.split('/resolve/',1)[-1]
                if not webbrowser.open(url):
                    return dict(error='无法打开浏览器')
                if mode=='source':
                    return {}
                local=catalog.wait_for_pack(catalog.downloads(),pack,self._cancel)
            elif mode=='file':
                result=self._window.create_file_dialog(webview.FileDialog.OPEN,file_types=('增强包 (*.safetensors)',))
                if not result:
                    return dict(error='已取消')
                local=Path(result[0])
            elif not (self._folder/pack.name).exists():
                local=catalog.matching_file(catalog.downloads(),pack,set())
            catalog.install(self._folder,pack,report,self._cancel,local)
            if self._cancel.is_set():
                return dict(error='已取消')
            catalog.remember(pack,word)
            return dict(name=pack.name)
        except Exception as exc:
            restricted=isinstance(exc,catalog.requests.HTTPError) and exc.response.status_code in (401,403)
            return dict(error='已取消' if self._cancel.is_set() else catalog.explain(exc),restricted=restricted)
        finally:
            self._transfer.release()
