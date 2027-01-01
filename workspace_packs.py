"""Only accept provider results held by the desktop process as download targets."""
import threading
import time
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
        self._search_cache={}
        self._cancel=threading.Event()
        self._lock=threading.RLock()
        self._transfer=threading.Lock()
        self._percent=0

    def _channel(self):
        import studio
        from workbench import PREFS
        ch = studio.read_json(PREFS, {}).get('channel', catalog.DEFAULT_CHANNEL)
        return ch if ch in catalog.CHANNELS else catalog.DEFAULT_CHANNEL

    def set_channel(self, channel):
        import studio
        from workbench import PREFS
        if channel not in catalog.CHANNELS:
            raise ValueError('未知下载通道')
        with self._lock:
            prefs = studio.read_json(PREFS, {})
            prefs['channel'] = channel
            studio.write_json(PREFS, prefs)
        return channel

    def library(self, query=None, channel=None):
        from workbench import CAT
        ch = channel if channel in catalog.CHANNELS else self._channel()
        try:
            terms={'画风':'style','水彩':'watercolor','动漫':'anime','细节':'detail','增强':'detail',
                   '高清':'highres','质感':'detail','写实':'realistic','原神':'genshin',
                   '明日方舟':'arknights','绝区零':'zzz','鸣潮':'wuthering waves','邦邦':'bang dream'}
            for k,v in CAT['角色'].items():
                label=k.split(' · ')[-1]
                terms[label]=v
                if k.startswith('邦邦 · ') and len(label)==4:
                    terms.setdefault(label[-2:],v)
            term=terms.get(query,query)
            key=(ch,term)
            if term is None:
                items=packs.featured(ch)
            elif '://' in term:
                items=catalog.search(term,channel=ch)
            else:
                with self._lock:
                    until,items=self._search_cache.get(key,(0,[]))
                if until<time.monotonic():
                    items=catalog.search(term,channel=ch)
                    if items:
                        with self._lock:
                            if len(self._search_cache)>=64:
                                self._search_cache.pop(next(iter(self._search_cache)))
                            self._search_cache[key]=(time.monotonic()+600,items)
            rows = []
            for item in items:
                self._results[item.digest] = item
                rows.append(dict(
                    id=item.digest, title=item.title, version=item.version, name=item.name,
                    size=round(item.size / 1048576, 1), preview=bool(item.preview),
                    installed=(self._folder / item.name).is_file(), words=list(item.words),
                    category=item.category, strength=item.strength, provider=item.provider,
                ))
            return {'rows': rows, 'channel': ch, 'term': term}
        except Exception as exc:
            return {'error': catalog.explain(exc), 'channel': ch}

    def inspect_installed(self):
        saved = catalog.saved()
        result = {}
        if not self._folder.is_dir():
            return result
        for path in sorted(self._folder.rglob('*.safetensors')):
            if path.is_symlink() or path.name == 'snapref_v2s_pre1_fp8.safetensors':
                continue
            rel = str(path.relative_to(self._folder))
            rec = saved.get(rel, {})
            try:
                info = catalog.inspect_lora(path)
            except Exception as exc:
                info = dict(compatible=False, architecture='未知', reason=str(exc)[:80],
                            needs_clip=False, title=path.stem, suggested_triggers=[],
                            category=rec.get('category', ''), strength=rec.get('strength', 0.65))
            try:
                strength = float(rec.get('strength') or info.get('strength') or 0.65)
                if not 0 < strength <= 1.5:
                    strength = 0.65
            except (TypeError, ValueError):
                strength = 0.65
            result[rel] = dict(
                title=rec.get('title') or info.get('title') or path.stem,
                keyword=rec.get('keyword') or (info['suggested_triggers'][0] if info.get('suggested_triggers') else ''),
                category=rec.get('category') or info.get('category') or '角色',
                strength=strength,
                needs_clip=bool(info.get('needs_clip')),
                suggested_triggers=info.get('suggested_triggers') or [],
                compatible=bool(info.get('compatible')),
                architecture=info.get('architecture') or '未知',
                reason=info.get('reason') or '',
                size_mb=round(info.get('size', 0) / 1048576, 1),
                source=rec.get('source') or '',
            )
        return result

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
                if mode=='browser' and url.startswith((catalog.HF+'/', catalog.HF_MIRROR+'/')):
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
            info = catalog.inspect_lora(self._folder / pack.name)
            catalog.remember(pack, word, pack.category or info['category'],
                             pack.strength or info['strength'], info['needs_clip'])
            return dict(name=pack.name, category=pack.category or info['category'],
                        strength=pack.strength or info['strength'], keyword=word)
        except Exception as exc:
            restricted=isinstance(exc,catalog.requests.HTTPError) and exc.response.status_code in (401,403)
            return dict(error='已取消' if self._cancel.is_set() else catalog.explain(exc),restricted=restricted)
        finally:
            self._transfer.release()
