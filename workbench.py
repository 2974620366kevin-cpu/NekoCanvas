"""Local desktop workspace. Only expose UI operations and gallery IDs to WebView2."""
from base64 import b64encode
from collections import deque
from functools import lru_cache
from io import BytesIO
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
from PIL import Image, ImageOps
import webview
from workspace_packs import PackLibrary
import anima_prompt as a
import studio
import updates
from quality import layout_edges

ROOT = a.ROOT
PREFS = ROOT / "preferences.json"
SAMPLES=json.loads((ROOT/'samples/index.json').read_text('utf8'))
DRAFT = ROOT/'draft.json'
LORAS = a.INSTALL/'models'/'loras'
CAT = {'角色':a.character_catalog(), '场景':a.SCENES, '画风':a.STYLES, '服装':a.OUTFITS,
       '动作':a.ACTIONS, '表情':a.EXPRESSIONS, '袜装':a.HOSIERY,'面部细节':a.FACIAL_DETAILS}
import custom_presets as cards
BASE = {k:dict(v) for k,v in CAT.items() if k!='角色'}


def merge_cards(data):
    for key, defaults in BASE.items():
        CAT[key] = {**data.get(key, {}), **defaults}


GROUP = ('角色','动作','表情','服装')
SIZES = {'原尺寸':0,'长边 2K':2048,'长边 4K':3840}


def gallery_file(name):
    if not name or Path(name).name != name or ':' in name or not name.lower().endswith('.png'):
        raise ValueError('无效的作品名称')
    path = a.OUTPUT/name
    if path.is_symlink() or not path.is_file():
        raise FileNotFoundError('图片已移动')
    return path


@lru_cache(maxsize=96)
def photo(path, version, size):
    with Image.open(path) as im:
        im.thumbnail((size,size),Image.Resampling.LANCZOS)
        stream = BytesIO()
        ImageOps.exif_transpose(im).convert('RGB').save(stream,'JPEG',quality=95 if size>500 else 85)
        return 'data:image/jpeg;base64,'+b64encode(stream.getvalue()).decode()


def _ai_dir():
    return a.ai_dir()


def local_packs():
    return sorted(str(p.relative_to(LORAS)) for p in LORAS.rglob('*.safetensors')
                  if p.name!=a.REFERENCE_ADAPTER and not p.is_symlink())


def validate_packs(names):
    """Check the files actually selected, including old drafts and bindings."""
    import catalog
    names=set(names)
    if not names:
        return
    if not names.issubset(local_packs()):
        raise ValueError('请重新选择已安装的增强包')
    for name in sorted(names):
        try:
            info=catalog.inspect_lora(LORAS/name)
        except Exception as exc:
            raise ValueError(f'无法读取增强包 {name}，请检查文件是否完整。') from exc
        if not info['compatible']:
            raise ValueError(f"{name} · {info['reason']}")


def prepare(d):
    cast = []
    if d['multi']:
        if not 2 <= len(d['cast']) <= 4:
            raise ValueError('请选择 2 至 4 人')
        for row in d['cast']:
            name = row[0]
            if name not in CAT['角色'] or any(x[0]==CAT['角色'][name] for x in cast):
                raise ValueError('请为每个站位选择不同的角色')
            cast.append(tuple(CAT[k].get(v,'') for k,v in zip(GROUP,row)))
        if len(cast)!=2 and d['interaction'] in a.PAIR_ACTIONS:
            raise ValueError('此互动仅适用于双人')
    fragments = {k:values[v] for k,values in CAT.items() if (v:=d['choices'].get(k)) in values
                 and (not cast or k in ('场景','画风'))}
    if not cast and '服装' in fragments and '袜装' not in fragments:
        socks = a.DEFAULT_HOSIERY.get(d['choices']['服装'])
        if socks:
            fragments['袜装']=socks
    prompt = '\n'.join(dict.fromkeys([*fragments.values(),d['text'].strip()])).strip()
    if not prompt and not cast:
        raise ValueError('请先输入画面描述或选择预设')
    if d.get('seed') and not (str(d['seed']).isdecimal() and int(d['seed'])<2**64):
        raise ValueError('种子应为 0 到 18446744073709551615 之间的整数')
    if d['count'] not in range(1,9):
        raise ValueError('每组可生成 1 至 8 张')
    names=[d['pack']] if d['pack'] else []
    if d.get('loras'):
        if len(d['loras']) > 3:
            raise ValueError('最多同时叠加 3 个增强包')
        for item in d['loras']:
            if not isinstance(item, dict) or not isinstance(item.get('name'),str) or not item['name']:
                raise ValueError('请重新选择已安装的增强包')
            names.append(item['name'])
    validate_packs(names)
    return prompt,fragments,cast


class Desktop(PackLibrary):
    def __init__(self):
        super().__init__(LORAS)
        self._lock=threading.RLock()
        self._pending=deque()
        self._active=None
        self._active_ref=None
        self._recent=deque(maxlen=10)
        self._serial=0
        self._output=None
        self._ref={}
        self._list=[]
        self._index=0
        self._save_id=0

    def change_preset(self,key,old,name,words,delete):
        try:
            with cards.LOCK:
                if not delete:
                    if any('一' <= c <= '鿿' for c in words) and not a.TRANSLATOR.is_dir():
                        raise ValueError('请使用英文描述，或运行 Setup-NekoCanvas.bat 补装中文翻译。')
                    words=a.translate_caption(words.strip(),lambda _:None)
                data=cards.change(BASE,key,old,name,words,delete)
                merge_cards(data)
                with self._lock:
                    covers=studio.read_json(studio.COVERS,{})
                    if old and key+'/'+old in covers:
                        previous=covers.pop(key+'/'+old)
                        if not delete:
                            covers[key+'/'+name.strip()]=previous
                        studio.write_json(studio.COVERS,covers)
                return dict(custom=data,values=CAT[key],covers=covers)
        except Exception as exc:
            return dict(error=str(exc))

    def star_role(self,name):
        with self._lock:
            if name not in CAT['角色']:
                raise ValueError('Unknown character')
            prefs=studio.read_json(PREFS,{})
            roles=set(prefs.get('roles',[]))
            roles.symmetric_difference_update([name])
            prefs['roles']=sorted(roles)
            studio.write_json(PREFS,prefs)
            return prefs['roles']

    def preferences(self,lang,auto,seen):
        if lang not in ('zh','en'):
            raise ValueError('Unknown locale')
        with self._lock:
            prefs=studio.read_json(PREFS,{})
            prefs.update(lang=lang,auto=bool(auto),seen=bool(seen))
            studio.write_json(PREFS,prefs)
        return True

    def shortcut(self):
        script = ROOT/'Create-Shortcut.ps1'
        shell = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
        return subprocess.run([str(shell),'-NoProfile','-ExecutionPolicy','Bypass',
                               '-File',str(script)],cwd=ROOT,
                              creationflags=subprocess.CREATE_NO_WINDOW).returncode

    def check_version(self):
        try:
            return updates.latest()
        except Exception:
            return dict(error=True)

    def get_version(self,tag):
        try:
            target=updates.download(tag,ROOT/'updates')
            folder=updates.stage(target,ROOT,a.INSTALL,a.OUTPUT)
            os.startfile(str(folder))
            return True
        except Exception:
            return False

    def releases(self):
        import webbrowser
        webbrowser.open(updates.BASE)

    def init(self):
        import catalog
        CAT['角色']=a.character_catalog()
        draft=studio.read_json(DRAFT,{})
        if draft.get('reference') and not self._allow(draft['reference']):
            draft['reference']=''
        try:
            custom=cards.read()
        except (ValueError,OSError):
            custom={}
        merge_cards(custom)
        prefs=studio.read_json(PREFS,{})
        return dict(aliases={name:[series,*aliases] for name,series,aliases,_ in a.CHARACTERS},
                    profiles={name:traits for name,_,_,traits in a.CHARACTERS},samples=list(SAMPLES),cards=json.loads((ROOT/'cards.json').read_text('utf8')),prefs=prefs,chatPrefs=prefs.get('chat',{}),catalog=CAT, custom=custom, draft=draft, packs=local_packs(), packMeta=self.inspect_installed(), channel=self._channel(), keywords=catalog.saved(),
                    bindings=studio.read_json(a.BINDINGS,{}), covers=studio.read_json(studio.COVERS,{}),
                    fast=(a.model_available('diffusion_models', a.FAST_MODEL) if not a.EXTERNAL_COMFY else False),
                    fine=(a.model_available('diffusion_models', a.FINE_MODEL) if not a.EXTERNAL_COMFY else False),
                    externalComfy=bool(a.EXTERNAL_COMFY),
                    interactions=list(a.INTERACTIONS),pairs=list(a.PAIR_ACTIONS))

    def save_chat_prefs(self, data):
        if not isinstance(data, dict):
            raise ValueError('Invalid chat preferences')
        style = str(data.get('style') or '')
        if style and style not in CAT['画风']:
            style = ''
        quality = str(data.get('quality') or '快速预览')
        if quality not in ('快速预览', '精细插画', '高清细化'):
            quality = '快速预览'
        aspect = str(data.get('aspect') or '')
        if aspect not in ('', 'portrait', 'landscape', 'wide', 'square', 'tall'):
            aspect = ''
        installed = set(local_packs())
        clean_loras = []
        for item in (data.get('loras') or [])[:3]:
            if not isinstance(item, dict):
                continue
            name = str(item.get('name') or '')
            if not name or name not in installed:
                continue
            try:
                strength = max(0.0, min(1.5, float(item.get('strength', 0.65))))
            except (TypeError, ValueError):
                strength = 0.65
            clean_loras.append(dict(
                name=name,
                strength=round(strength, 2),
                trigger=str(item.get('trigger') or '').strip()[:120],
                kind=str(item.get('kind') or '')[:16],
            ))
        cleaned = dict(
            style=style,
            loras=clean_loras,
            rescaleCfg=bool(data.get('rescaleCfg', True)),
            cfgZeroStar=bool(data.get('cfgZeroStar', False)),
            autoHand=bool(data.get('autoHand', False)),
            quality=quality,
            aspect=aspect,
        )
        with self._lock:
            prefs = studio.read_json(PREFS, {})
            prefs['chat'] = cleaned
            studio.write_json(PREFS, prefs)
        return cleaned

    def lora_folder(self):
        LORAS.mkdir(parents=True, exist_ok=True)
        os.startfile(LORAS)
        return True

    def refresh_pack_hash(self, name):
        import catalog
        if not name or name not in local_packs():
            raise ValueError('找不到此增强包')
        target = LORAS / name
        digest = catalog.file_sha256(target)
        hit = catalog.lookup_by_hash(digest)
        if hit:
            info = catalog.inspect_lora(target)
            words = hit.get('words') or info.get('suggested_triggers') or []
            keyword = words[0] if words else ''
            pack = catalog.Pack(
                hit.get('title') or info.get('title') or target.stem,
                name,
                hit.get('source') or '',
                '',
                digest,
                target.stat().st_size,
                tuple(words),
                '本机',
                hit.get('preview') or '',
                info.get('category') or '角色',
                info.get('strength') or 0.65,
                'civitai',
            )
            catalog.remember(pack, keyword, pack.category, pack.strength, info.get('needs_clip', False))
        return dict(found=bool(hit), packMeta=self.inspect_installed(), keywords=catalog.saved())

    def chat_history(self):
        with self._lock:
            return studio.read_json(PREFS.with_name('conversations.json'), [])

    def save_chats(self, chats, serial):
        if not isinstance(chats,list) or len(chats)>60:
            raise ValueError('Invalid conversation list')
        with self._lock:
            if serial>getattr(self,'_chat_serial',0):
                studio.write_json(PREFS.with_name('conversations.json'),chats)
                self._chat_serial=serial
        return True

    def save(self,data,serial):
        with self._lock:
            if serial>self._save_id:
                studio.write_json(DRAFT,data)
                self._save_id=serial

    def _allow(self,filename):
        path=Path(filename)
        if path.suffix.lower() in ('.png','.jpg','.jpeg','.webp') and path.is_file():
            self._ref[str(path)]=path
            return True
        return False

    def sample(self,slot):
        relative={'idea0':'idea0.webp','idea1':'idea1.webp','idea2':'idea2.webp'}.get(slot) or SAMPLES[slot]
        path=ROOT/'samples'/relative
        return 'data:image/webp;base64,'+b64encode(path.read_bytes()).decode()

    def image(self,name,size):
        path=gallery_file(name)
        return photo(path,path.stat().st_mtime_ns,min(4096,int(size)))

    def reference(self,name):
        if name:
            path=gallery_file(name)
        else:
            chosen=self._window.create_file_dialog(webview.FileDialog.OPEN,file_types=('图片 (*.png;*.jpg;*.jpeg;*.webp)',))
            if not chosen:
                return ''
            path=Path(chosen[0])
        return str(path) if self._allow(path) else ''

    def ref_image(self,path):
        p=self._ref.get(path)
        if not p or not p.is_file():
            return ''
        with Image.open(p) as im:
            if im.width*im.height>32_000_000:
                return ''
        return photo(p,p.stat().st_mtime_ns,180)

    def read_picture(self,path,mode='auto'):
        import image_reader
        selected=self._ref.get(path)
        if not selected or not selected.is_file() or mode not in image_reader.QUESTIONS:
            return dict(error='请重新选择图片 / Select the picture again')
        try:
            return image_reader.read(selected,_ai_dir(),mode)
        except ValueError as exc:
            return dict(error=str(exc))
        except Exception:
            return dict(error='反推未完成，请检查图片或稍后重试 / Could not read image. Check the file or retry.')

    def read_drop(self,payload,mode='auto'):
        import base64
        import image_reader
        if mode not in image_reader.QUESTIONS or not isinstance(payload,str) or len(payload)>28_000_000:
            return dict(error='图片过大，请选择文件 / Select a file instead')
        try:
            with TemporaryDirectory(prefix='neko-drop-') as folder:
                selected=Path(folder)/'input'
                raw=base64.b64decode(payload,validate=True)
                if len(raw)>20*1024**2:
                    return dict(error='图片过大，请选择文件 / Select a file instead')
                selected.write_bytes(raw)
                del raw
                return image_reader.read(selected,_ai_dir(),mode)
        except Exception:
            return dict(error='无法读取图片，请稍后重试 / Could not read image. Retry later.')

    def caption_chinese(self,caption):
        import image_reader
        import local_writer
        if not isinstance(caption,str) or not 1<=len(caption)<=1800:
            return dict(error='请选择整图反推 / Analyze the image first')
        if not local_writer.LOCK.acquire(False):
            return dict(error='助手忙，请稍后再试 / Assistant busy')
        try:
            zh=image_reader.summarize(_ai_dir(),caption)
            return dict(zh=zh) if zh else dict(error='中文摘要未完成，请重试 / Retry translation')
        except (OSError,subprocess.SubprocessError,UnicodeError):
            return dict(error='中文摘要未完成，请重试 / Retry translation')
        finally:
            local_writer.LOCK.release()

    def revise_caption(self,caption,change):
        import image_reader
        import local_writer as writer
        if not caption.strip() or not change.strip() or len(caption)>1300 or len(change)>600:
            return dict(error='请缩短描述或重新表述 / Try a shorter caption or instruction')
        try:
            replacement=image_reader.revise(caption,change,self.direct(change).get('choices',{}),CAT,a.CHARACTERS)
        except ValueError as exc:
            return dict(error=str(exc))
        if replacement:
            return dict(text=replacement)
        folder=_ai_dir()
        pref_size=studio.read_json(PREFS,{}).get('writerModel','')
        size=writer.pick_installed(folder,pref_size)
        if not size:
            return dict(install=True)
        if not writer.LOCK.acquire(False):
            return dict(error='助手忙，请稍后再试 / Assistant busy')
        try:
            text=writer.infer(folder,size,change,caption)
            if re.sub(r'\W','',text).casefold()==re.sub(r'\W','',caption).casefold():
                return dict(error='没有检测到改动，请换一种说法或直接编辑。 / No change detected.')
            return dict(text=text)
        except Exception:
            return dict(error='请缩短描述或重新表述 / Try a shorter caption or instruction')
        finally:
            writer.LOCK.release()

    def stage_drop(self,payload):
        import base64
        from uuid import uuid4
        from PIL import ImageOps
        if not isinstance(payload,str) or len(payload)>28_000_000:
            return dict(error='图片过大，请选择文件 / Select a file instead')
        try:
            raw=base64.b64decode(payload,validate=True)
            if len(raw)>20*1024**2:
                return dict(error='图片过大，请选择文件 / Select a file instead')
            folder=a.REFERENCE_INPUT/'.staged-drops'
            folder.mkdir(parents=True,exist_ok=True)
            target=folder/(uuid4().hex[:12]+'.png')
            with TemporaryDirectory(prefix='neko-stage-') as tmp:
                temp=Path(tmp)/'input'
                temp.write_bytes(raw)
                del raw
                with Image.open(temp) as img:
                    if img.format not in ('PNG','JPEG','WEBP') or img.width*img.height>32_000_000:
                        return dict(error='请选择不超过 3200 万像素的 PNG、JPEG 或 WebP')
                    ImageOps.exif_transpose(img).convert('RGB').save(target)
            with self._lock:
                keep={target,self._active_ref,*(job[-1] for job in self._pending)}
                old=sorted(folder.glob('*.png'),key=lambda p:p.stat().st_mtime,reverse=True)
                for extra in old[8:]:
                    if extra in keep or not re.fullmatch(r'[a-f0-9]{12}\.png',extra.name):
                        continue
                    try:
                        extra.unlink()
                        self._ref.pop(str(extra),None)
                    except OSError:
                        pass
            return dict(path=str(target)) if self._allow(target) else dict(error='无法保存拖入图片')
        except Exception:
            return dict(error='无法读取图片，请稍后重试 / Could not read image. Retry later.')

    def moss_status(self):
        import moss
        models=a.INSTALL/'models'
        return dict(ready=moss.ready(models),editReady=moss.edit_ready(models),busy=moss.LOCK.locked(),progress=moss.progress)

    def install_moss(self):
        import moss
        try:
            if not (a.INSTALL/'comfy_extras'/'nodes_moss_image.py').is_file():
                return dict(error='请先更新 ComfyUI 至 0.46.0 或更高版本 / Update ComfyUI first')
            moss.install(a.INSTALL/'models')
            return self.moss_status()
        except Exception as exc:
            return dict(error=str(exc)[:240])

    def install_moss_edit(self):
        import moss
        try:
            if not (a.INSTALL/'comfy_extras'/'nodes_moss_image.py').is_file():
                return dict(error='请先更新 ComfyUI 至 0.46.0 或更高版本 / Update ComfyUI first')
            moss.install_edit(a.INSTALL/'models')
            return self.moss_status()
        except Exception as exc:
            return dict(error=str(exc)[:240])

    def info(self,name):
        p=gallery_file(name)
        text,seed,size=studio.info(p)
        recipe=studio.read_json(studio.recipe_path(p),{})
        if recipe.get('image_stamp',p.stat().st_mtime_ns)!=p.stat().st_mtime_ns:
            recipe={}
        ref=recipe.get('reference')
        if ref and not self._allow(ref):
            recipe['reference']=''
        if recipe.get('seed') is not None:
            recipe['seed']=str(recipe['seed'])
        return dict(text=text,seed=str(seed) if seed is not None else '',size=size,recipe=recipe)

    def find(self,term):
        term=term.casefold().strip()
        aliases={v.casefold() for k,v in CAT['角色'].items() if term in k.casefold()}
        results=[]
        for stamp,name in self._list:
            if term in name.casefold():
                results.append(name)
                continue
            try:
                path=gallery_file(name)
                text=studio.info(path)[0].casefold()
                if term in text or any(t in text for t in aliases):
                    results.append(name)
                    continue
                if any(ord(c)>127 for c in term):
                    record=studio.read_json(studio.recipe_path(path),{})
                    if term in (record.get('prompt','')+' '+str(record.get('choices',{}))).casefold():
                        results.append(name)
            except OSError:
                continue
        return results

    def check_local(self,name,plan,text):
        """Validate a chat handoff without starting inference or queuing a redraw."""
        import pose_edit
        try:
            gallery_file(name)
            edit=pose_edit.intent(text,plan,has_source=True)
            if not edit:
                return dict(error='请明确指定位置和动作，例如“只让左边的人挥手”。当前无法局部处理此指令。')
            return dict(kind=edit['kind'])
        except (ValueError,FileNotFoundError) as exc:
            return dict(error=str(exc))

    def imagine(self, brief, prior=None, image_name=None):
        if prior and image_name is not None:
            import pose_edit
            try:
                edit=pose_edit.intent(brief,prior,has_source=bool(image_name))
                if edit:
                    gallery_file(image_name)
                    plan=pose_edit.revised_plan(prior,edit,CAT,a.CHARACTERS)
                    return dict(plan,localEdit=dict(edit,source=image_name))
            except (ValueError,FileNotFoundError) as exc:
                return dict(error=str(exc),localOnly=True)
        import local_writer as writer
        folder=_ai_dir()
        pref_size=studio.read_json(PREFS,{}).get('writerModel','')
        size=writer.pick_installed(folder,pref_size)
        if not size:
            return dict(missing=True)
        if not writer.LOCK.acquire(False):
            return dict(error='助手忙，请稍后再试 / Assistant busy')
        try:
            return writer.compose(folder,size,brief,self.direct,CAT,a.CHARACTERS,prior)
        except Exception as exc:
            return dict(error=str(exc))
        finally:
            writer.LOCK.release()

    def vision_mode(self,mode):
        if mode not in ('off','check','repair'):
            raise ValueError('Unknown mode')
        with self._lock:
            prefs=studio.read_json(PREFS,{})
            prefs['vision']=mode
            studio.write_json(PREFS,prefs)
        return True

    def install_detectors(self):
        import setup_detailer
        if not setup_detailer.LOCK.acquire(False):
            return dict(error='定位组件正在安装，请稍后再试。')
        try:
            setup_detailer.ensure_runtime()
            return dict(ready=True)
        except Exception as exc:
            return dict(error='定位组件安装未完成，原图未改。'+str(exc))
        finally:
            setup_detailer.LOCK.release()

    def install_vision(self):
        import vision
        if not vision.writer.LOCK.acquire(False):
            return dict(error='助手忙，请稍后再试 / Assistant busy')
        try:
            vision.install(_ai_dir())
            return dict(ready=True)
        except Exception as exc:
            return dict(error=str(exc))
        finally:
            vision.writer.LOCK.release()

    def writer_status(self):
        import vision
        import local_writer as writer
        folder=_ai_dir()
        pref_size=studio.read_json(PREFS,{}).get('writerModel','')
        return dict(vision=vision.ready(folder),ready=[n for n in writer.MODELS if writer.installed(folder,n)],
                    active=writer.pick_installed(folder,pref_size),
                    busy=writer.LOCK.locked(),progress=writer.progress)

    def writer_select(self,size):
        import local_writer as writer
        if size not in writer.MODELS:
            raise ValueError('Unknown model')
        folder=_ai_dir()
        with self._lock:
            prefs=studio.read_json(PREFS,{})
            prefs['writerModel']=size
            studio.write_json(PREFS,prefs)
        return dict(active=writer.pick_installed(folder,size))

    def writer_run(self,size,text,install=False):
        import local_writer as writer
        folder=_ai_dir()
        if size not in writer.MODELS or not writer.LOCK.acquire(False):
            return dict(error='助手忙，请稍后再试 / Assistant busy')
        try:
            if install:
                writer.install(folder,size)
                return dict(ready=True)
            if not writer.installed(folder,size):
                return dict(error='请先安装 / Install first')
            plan=self.direct(text)
            if 'error' in plan:
                return plan
            return writer.translate(folder,size,text,plan,CAT,a.CHARACTERS)
        except Exception as exc:
            return dict(error=str(exc))
        finally:
            writer.LOCK.release()

    def direct(self, text):
        import director
        return director.parse(text, CAT, a.CHARACTERS, a.PAIR_ACTIONS)

    def preview_prompt(self, d):
        try:
            text, fragments, cast = prepare(d)
            active_loras = a._normalize_loras(d.get('loras'), d.get('pack', ''), d.get('strength', 0.65), d.get('trigger', ''))
            merged_trigger = a._merge_unique_terms(*(x['trigger'] for x in active_loras if x['trigger']))
            style_active = a._style_lora_active(active_loras) or a._has_artist_tag(text)
            pos, neg, regions = a.compile_prompt(
                text, lambda _: None, d['mode'], preset=d['preset'], cast=cast,
                interaction=d['interaction'], regional=d['regional'],
                repairs=d['face'] or d['hand'], selected_role=fragments.get('角色'),
                reference=self._ref.get(d.get('reference')) if not cast else None,
                reference_mode=a.REFERENCE_MODES[d['refMode']], compiled=d.get('compiled', False),
                extra_negative=d.get('negativeExtra',''), trigger=merged_trigger,
                style_active=style_active)
            return dict(positive=pos, negative=neg, regions=regions or [])
        except Exception as exc:
            return dict(error=str(exc))

    def inspect_prompt(self,data):
        try:
            text,fragments,cast=prepare(data)
            previews=[]
            if cast:
                for i,(role,action,face,outfit) in enumerate(cast):
                    move=a.PAIR_ACTIONS.get(data['interaction'],())
                    action=move[i] if move else a.INTERACTIONS.get(data['interaction']) or action
                    bounds=layout_edges(len(cast),data.get('splits'))
                    zone=f"{round(bounds[i]*100)}–{round(bounds[i+1]*100)}% " if data.get('regional') else ''
                    previews.append(zone+' · '.join(x for x in (role,outfit,action,face) if x))
            return dict(text=text,people=previews,fragments=fragments)
        except ValueError as exc:
            return dict(error=str(exc))

    def favorites(self,name=None):
        with self._lock:
            keys=set(studio.read_json(studio.FAVORITES,[]))
            if name:
                gallery_file(name)
                keys.symmetric_difference_update(['历史/'+name])
                studio.write_json(studio.FAVORITES,sorted(keys))
            return [k[3:] for k in keys if k.startswith('历史/')]

    def recycle(self,name,stamp):
        from send2trash import send2trash
        path=gallery_file(name)
        if str(path.stat().st_mtime_ns)!=stamp:
            raise ValueError('图片已变化，请重新确认')
        send2trash(str(path))

    def folder(self):
        a.OUTPUT.mkdir(parents=True,exist_ok=True)
        os.startfile(a.OUTPUT)

    def bind_pack(self,key,name,amount,word):
        tag=CAT['角色'][key]
        bindings=studio.read_json(a.BINDINGS,{})
        if name:
            validate_packs([name])
            bindings[tag]=dict(lora=name,strength=amount,trigger=word)
        else:
            bindings.pop(tag,None)
        studio.write_json(a.BINDINGS,bindings)
        return bindings

    def cover(self,key,name):
        return self.pin_card('角色',key,name)

    def pin_card(self,group,key,name):
        if group not in ('角色','服装','场景','动作') or key not in CAT[group]:
            raise ValueError('请选择有效预设')
        with self._lock:
            covers=studio.read_json(studio.COVERS,{})
            slot=group+'/'+key
            if name:
                covers[slot]=gallery_file(name).name
            else:
                covers.pop(slot,None)
            studio.write_json(studio.COVERS,covers)
            return covers

    def examples(self):
        by_tag={tag.lower():name for name,tag in CAT['角色'].items()}
        result={}
        for p in studio.pictures(a.OUTPUT)[:600]:
            record=studio.read_json(studio.recipe_path(p),{})
            try:
                if record.get('image_stamp')==p.stat().st_mtime_ns:
                    for group in ('角色','场景','服装','动作'):
                        label=record.get('choices',{}).get(group)
                        if label in CAT[group] and record.get('fragments',{}).get(group)==CAT[group][label]:
                            result.setdefault(group+'/'+label,p.name)
                text=studio.info(p)[0].lower()
            except (OSError,AttributeError,TypeError):
                continue
            if 'distinct people' in text or 'solo' not in text:
                continue
            for part in text.split(',')[:24]:
                key=by_tag.get(part.strip().split(' \\(')[0])
                if key:
                    result.setdefault('角色/'+key,p.name)
                    break
        return result

    def add_person(self,fields):
        try:
            a.save_character(*(f.strip() for f in fields))
            CAT['角色']=a.character_catalog()
            return dict(key='自定义 · '+fields[0].strip(),people=CAT['角色'])
        except Exception as exc:
            return dict(error=str(exc))

    def tidy(self,text,multi):
        return a.tidy_prompt(text,multi=multi)

    def setup(self,lang="zh"):
        from importlib.util import find_spec
        models=a.INSTALL/'models'
        diffusion=models/'diffusion_models'
        fast_ok = a.model_available('diffusion_models', a.FAST_MODEL)
        fine_ok = a.model_available('diffusion_models', a.FINE_MODEL)
        checks={
            '快速预览': fast_ok,
            '精细插画': fine_ok,
            '文本编码': a.model_available('text_encoders','qwen_3_06b_base.safetensors'),
            '图像解码': a.model_available('vae','qwen_image_vae.safetensors'),
            '参考图': (a.model_available('diffusion_models', a.REFERENCE_MODEL) and a.model_available('loras', a.REFERENCE_ADAPTER)
                  and ((a.INSTALL/'custom_nodes'/'snapref'/'__init__.py').is_file() or a.EXTERNAL_COMFY)),
            '中文翻译': (a.TRANSLATOR/'config.json').is_file() and bool(find_spec('transformers')),
            '面部细化': (ROOT/'detectors'/'face.onnx').is_file() and bool(find_spec('onnxruntime')),
            '手部修复': (ROOT/'detectors'/'hand.onnx').is_file() and bool(find_spec('onnxruntime'))
        }
        root_label = a.ADDRESS if a.EXTERNAL_COMFY else str(a.INSTALL)
        return dict(checks=checks,root=root_label,guide=(ROOT/('README.en.md' if lang=='en' else 'README.md')).read_text('utf8').split('<!-- APP_GUIDE -->')[-1])

    def guide_link(self,url):
        import webbrowser
        if url in re.findall(r"\]\((https://[^)]+)\)",''.join((ROOT/file).read_text('utf8') for file in ('README.md','README.en.md'))):
            webbrowser.open(url)

    def classic(self):
        subprocess.Popen([sys.executable,str(ROOT/'anima_prompt.py'),'--classic'],cwd=ROOT,
                         creationflags=subprocess.CREATE_NO_WINDOW)

    def tool(self,kind,name):
        if kind=='edit':
            gallery_file(name)
        elif kind=='crop':
            if not self._ref.get(name):
                raise ValueError('请选择参考图')
        elif kind not in ('packs', 'packs_folder'):
            raise ValueError('未知工具')
        with TemporaryDirectory() as tmp:
            result=Path(tmp)/'result.json'
            subprocess.run([sys.executable,str(ROOT/'desktop_tools.py'),kind,name,str(result)],cwd=ROOT,
                           creationflags=subprocess.CREATE_NO_WINDOW,check=True)
            return studio.read_json(result,{})

    def status(self,revision,refresh):
        if refresh:
            files=[(str(t),p.name) for t,p in studio.picture_index(a.OUTPUT)]
            if files!=self._list:
                self._index+=1
                self._list=files
        with self._lock:
            return dict(revision=self._index, files=self._list if revision!=self._index else None,
                        current=self._active.copy() if self._active else None, pending=[j[0].copy() for j in self._pending],
                        recent=list(self._recent), output=self._output)

    def control(self,num,action):
        with self._lock:
            if self._active and num==self._active['id']:
                if action=='stop':
                    self._active['stop']=True
                return
            for item in list(self._pending):
                if item[0]['id']==num:
                    self._pending.remove(item)
                    if action=='top':
                        self._pending.appendleft(item)
                    elif action=='stop':
                        item[0].update(message='已取消',error=True)
                        self._recent.appendleft(item[0])
                    break

    def submit(self,d):
        try:
            if d.get('engine','anima') not in ('anima','moss'):
                raise ValueError('Unknown image model')
            if d.get('engine')=='moss':
                import moss
                moss_edit=bool(d.get('mossEdit'))
                if moss_edit:
                    if not moss.edit_ready(a.INSTALL/'models'):
                        raise ValueError('请先安装 MOSS 原图编辑包 / Install MOSS Image Edit first')
                    if (any(d.get(k) for k in ('multi','choices','face','hand','enhance','pack','loras','localEdit','blueprint'))
                            or d.get('vision','off')!='off' or d.get('export')!='原尺寸'):
                        raise ValueError('MOSS 原图编辑不支持此选项 / Unsupported option for MOSS Image Edit')
                    if not d.get('reference'):
                        raise ValueError('请先选择要编辑的原图 / Choose a source image first')
                else:
                    if not moss.ready(a.INSTALL/'models'):
                        raise ValueError('请先安装 MOSS-Image / Install MOSS-Image first')
                    if (any(d.get(k) for k in ('multi','choices','reference','face','hand','enhance','pack','loras','localEdit','blueprint'))
                            or d.get('vision','off')!='off' or d.get('export')!='原尺寸'):
                        raise ValueError('MOSS-Image 当前只支持文字生成 / MOSS supports text to image only')
                if not 1<=len(d['text'].strip())<=4096:
                    raise ValueError('请输入 1–4096 字的描述')
            prompt,fragments,cast=prepare(d)
            if cast: layout_edges(len(cast),d.get('splits'))
            ref=self._ref.get(d.get('reference')) if not cast else None
            if d.get('reference') and not cast and (not ref or not ref.exists()):
                raise ValueError('参考图已移动，请重新选择')
            if ref and (d['pack'] or d.get('loras')):
                raise ValueError('参考图和全图增强包请保留一个')
            if not d.get('seed'):
                d['seed']=str(random.randrange(2**48))
            with self._lock:
                self._serial+=1
                title='、'.join(row[0].split(' · ')[-1] for row in d['cast']) if cast else d['choices'].get('角色','')
                job=dict(id=self._serial,title=title or prompt[:36],count=d['count'],message='正在准备',step=0)
                self._pending.append((job,d,prompt,fragments,cast,ref))
                if self._active is None:
                    self._next()
            return {'id':job['id']}
        except Exception as exc:
            return {'error':str(exc)}

    def _next(self):
        if self._pending:
            item=self._pending.popleft()
            self._active=item[0]
            self._active_ref=item[-1]
            threading.Thread(target=self._work,args=item,daemon=True).start()
        else:
            self._active=None
            self._active_ref=None

    def _work(self,job,d,prompt,fragments,cast,ref):
        def report(message):
            step=re.search(r'采样 (\d+)/(\d+) 步',message)
            with self._lock:
                job.update(message=message,step=int(step[1])*100/int(step[2]) if step else 0)
        try:
            settings=dict(splits=d.get('splits',[]) if cast else [],mode=d['mode'],preset=d['preset'],regional=d['regional'],enhance=d['enhance'],
                          face=d['face'],hand=d['hand'],export=d['export'],aspect=d.get('aspect',''),lora=d['pack'] or '关闭',
                          loras=d.get('loras') or [],rescaleCfg=d.get('rescaleCfg',True),cfgZeroStar=d.get('cfgZeroStar',False),
                          strength=d['strength'],trigger=d['trigger'],ref_mode=d['refMode'],fidelity=d['fidelity'])
            bindings=studio.read_json(a.BINDINGS,{})
            edit=d.get('localEdit')
            if d.get('engine')=='moss':
                settings.update(engine='moss',regional=False,rescaleCfg=False,cfgZeroStar=False)
            if edit:
                settings.update(face=False,hand=False,enhance=False,rescaleCfg=False)
            repairs=[k for k in ('face','hand') if settings[k]]
            if any(not (ROOT/'detectors'/f'{k}.onnx').is_file() for k in repairs):
                raise ValueError('请先安装细化检测模型，或取消对应选项')
            faces=[bindings.get(person[0]) for person in cast] if settings['face'] else []
            validate_packs(b['lora'] for b in faces if b)
            import vision
            checking=not edit and d.get('vision') in ('check','repair') and d['count']==1
            message='已保存'
            # Ordinary batches and legacy framing/count retries use a new seed.
            # A targeted repair can retain the original composition.
            advance_seed=True
            for i in range(2 if checking else d['count']):
                if i and job.get('stop'):
                    break
                job['position']=1 if checking else i+1
                seed=(int(d['seed'])+(i if advance_seed else 0))%2**64
                recipe=dict(negativeExtra=d.get('negativeExtra',''),prompt=prompt,fragments=fragments,seed=seed,choices=d['choices'],settings=settings,
                            multi=bool(cast),cast=d['cast'] if cast else [],interaction=d['interaction'],
                            reference=str(ref or ''),focus=d.get('focus'),compiled=d.get('compiled',False),
                            blueprint=d.get('blueprint'),
                            face_bindings={p[0]:b for p,b in zip(cast,faces)},description=d['text'])
                if settings.get('engine')=='moss':
                    import moss
                    if d.get('mossEdit'):
                        settings['mossEdit']=True
                        negative=d.get('negativeExtra') or moss.EDIT_NEGATIVE
                        recipe.update(positive=prompt,negative=negative)
                        result=moss.edit(a,ref,prompt,report,seed,settings,negative)
                    else:
                        negative=d.get('negativeExtra') or moss.NEGATIVE
                        recipe.update(positive=prompt,negative=negative)
                        result=moss.generate(a,prompt,report,seed,settings,negative)
                elif edit:
                    import pose_edit
                    result=pose_edit.run(gallery_file(edit['source']),edit,d['mode'],seed,report,recipe,a.generate)
                else:
                    result=a.generate(prompt,report,d['mode'],seed=seed,cast=cast,interaction=d['interaction'],
                        selected_role=fragments.get('角色'),preset=d['preset'],regional=d['regional'],splits=settings['splits'],enhance=d['enhance'],repairs=repairs,
                        reference=ref,reference_mode=a.REFERENCE_MODES[d['refMode']],focus=d.get('focus'),
                        fidelity=a.FIDELITY[d['fidelity']],face_bindings=faces,lora=d['pack'],strength=d['strength'],
                        loras=d.get('loras') or (),rescale_cfg=d.get('rescaleCfg',True),cfg_zero_star=d.get('cfgZeroStar',False),
                        extra_negative=d.get('negativeExtra',''),trigger=d['trigger'] if d['pack'] else '',export_size=SIZES[d['export']],compiled=recipe['compiled'],
                        aspect=d.get('aspect',''),blueprint=d.get('blueprint'),
                        on_prompt=lambda pos,neg:recipe.update(positive=pos,negative=neg),
                        on_original=lambda p:recipe.update(original=p.name))
                recipe['image_stamp']=result.stat().st_mtime_ns
                studio.write_json(studio.recipe_path(result),recipe)
                # A second generation stays in the gallery until review approves it.
                candidate = checking and i == 1
                if not candidate:
                    with self._lock:
                        job.update(image=result.name,seed=str(seed))
                        self._output=dict(id=job['id'],index=i,name=result.name)
                if checking:
                    try:
                        report('猫猫正在看图 · 人数、构图与场景')
                        review=vision.inspect(_ai_dir(),result,d)
                        recipe['vision']=review
                        if result.is_file() and result.stat().st_mtime_ns==recipe['image_stamp']:
                            studio.write_json(studio.recipe_path(result),recipe)
                        if candidate:
                            if (job.get('stop') or not result.is_file()
                                    or not vision.retry_improved(job['vision'],review)):
                                job['vision']=dict(job['vision'],retained=True)
                                message='补画未确认改善，继续使用原图。两版均已保存在图库。'
                                break
                            with self._lock:
                                job.update(first=job['image'],image=result.name,seed=str(seed))
                                self._output=dict(id=job['id'],index=i,name=result.name)
                        job['vision']=review
                        repair_patch=review.get('repair_patch')
                        fix=vision.correction(review)
                        if (repair_patch or fix) and not i and d['vision']=='repair' and not job.get('stop') and result.is_file():
                            if repair_patch and d.get('blueprint'):
                                advance_seed=repair_patch.get('bump_seed',True)
                                bp=dict(d['blueprint'])
                                bp['anchor']=', '.join(filter(None,[repair_patch.get('anchor_boost'),bp.get('anchor','')]))
                                bp['anchor_end']=repair_patch.get('anchor_end',0.58)
                                bp['region_strength']=repair_patch.get('region_strength',bp.get('region_strength',0.38))
                                cues=repair_patch.get('regional_cues',{})
                                slots=tuple(bp.get('region_prompts') or ())
                                if cues and len(slots) in (2,3):
                                    sides=('left','center','right') if len(slots)==3 else ('left','right')
                                    bp['region_prompts']=[', '.join(filter(None,[cues.get(side),description]))
                                        for side,description in zip(sides,slots)]
                                next_regional=d['regional'] if repair_patch.get('regional') is None else bool(repair_patch['regional'])
                                d=dict(d,blueprint=bp,regional=next_regional,
                                       negativeExtra=', '.join(filter(None,[d.get('negativeExtra'),repair_patch.get('negative_add')])))
                                report('已保留原图 · '+repair_patch.get('summary','闭环修正重试'))
                            elif review.get('count_confirmed') and review.get('expected',0)!=review.get('people'):
                                d=dict(d,text=fix[0]+d['text'],negativeExtra=', '.join(filter(None,[d.get('negativeExtra'),fix[1]])),regional=bool(cast and review['expected']>=2))
                                report('已保留原图 · 补画修正人数')
                            elif cast and d['interaction']=='各自动作' and re.search(r'walk(?:ing)? (?:together|side by side)',d['text'],re.I):
                                # The walking preset already supplies the framing tags.
                                caption=re.sub(r'^full body, feet in frame[.]\s*','',d['text'],flags=re.I)
                                d=dict(d,text=caption,interaction='并肩散步',regional=False)
                                report('已保留原图 · 补画全身构图')
                            else:
                                d=dict(d,text=fix[0]+d['text'],negativeExtra=', '.join(filter(None,[d.get('negativeExtra'),fix[1]])),regional=False)
                                report('已保留原图 · 补画全身构图')
                            prompt,fragments,cast=prepare(d)
                            settings=dict(settings,regional=d['regional'])
                            continue
                        message='已保留两版' if i else '已保存'
                        if review['problems']:
                            message+=' · '+review['problems'][0]
                        break
                    except Exception:
                        if candidate:
                            job['vision']=dict(job['vision'],retained=True)
                            message='补画检查未完成，继续使用原图'
                            break
                        message='图片已保存 · 本次看图未完成'
                        break
            job.update(message='已停止' if job.get('stop') else message,step=100)
        except Exception as exc:
            job.update(error=True,message=str(exc)[:400])
        finally:
            with self._lock:
                self._recent.appendleft(job)
                self._next()


def launch(test=None):
    ui=Desktop()
    html=(ROOT/'ui.html').read_text('utf8')
    for filename in ('ui.css','ui.js','welcome.js','cards.js','studio15.js','room.js','room.css','room.html'):
        html=html.replace('{{'+filename+'}}',(ROOT/filename).read_text('utf8'))
    import ctypes
    screen=ctypes.windll.user32.GetSystemMetrics
    width=max(970,min(1430,screen(0)-60))
    height=max(680,min(940,screen(1)-86))
    ui._window=webview.create_window('NekoCanvas   ·   v2.8.1',html=html,js_api=ui,width=width,height=height,
                       min_size=(970,680),background_color='#fffdf9',text_select=True)
    def closing():
        if ui._active or ui._transfer.locked() or ui.writer_status()["busy"] or ui.moss_status()['busy']:
            return ui._window.create_confirmation_dialog('退出 NekoCanvas','还有任务在运行，退出会中断队列或下载。确定退出？')
    ui._window.events.closing+=closing
    webview.start(test,ui,gui='edgechromium',icon=str(ROOT/'docs/neko.ico'))
