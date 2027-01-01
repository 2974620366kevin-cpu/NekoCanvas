"""Check the official stable channel. Never execute downloaded files."""
import re
from pathlib import Path
from threading import Lock
import requests

VERSION = (2, 8, 1)
PREVIEW = False
REPO = '2974620366kevin-cpu/NekoCanvas'
BASE = 'https://github.com/' + REPO + '/releases'
LOCK = Lock()


def latest():
    r = requests.get('https://api.github.com/repos/' + REPO + '/releases/latest', timeout=12)
    if r.status_code in (403,429):
        # The public release redirect remains useful without an API token.
        page = requests.get(BASE + '/latest', timeout=12, stream=True)
        with page:
            page.raise_for_status()
            prefix = BASE + '/tag/'
            if not page.url.startswith(prefix):
                raise ValueError('Unexpected release location')
            return inspect_release({'tag_name':page.url[len(prefix):]})
    r.raise_for_status()
    return inspect_release(r.json())


def inspect_release(data):
    tag = data['tag_name']
    if not re.fullmatch(r'v\d+\.\d+\.\d+', tag) or data.get('draft') or data.get('prerelease'):
        raise ValueError('Unsupported release')
    version = tuple(map(int, tag[1:].split('.')))
    if version < VERSION or (version == VERSION and not PREVIEW):
        return {}
    name = f'NekoCanvas-{tag}.zip'
    url = f'{BASE}/download/{tag}/{name}'
    for asset in data.get('assets', []):
        digest = asset.get('digest') or ''
        if (asset.get('browser_download_url') == url and re.fullmatch('sha256:[0-9a-f]{64}', digest)
                and 0 < asset['size'] <= 100*1024**2):
            return dict(tag=tag, name=name, url=url, size=asset['size'], sha=digest[7:])
    return dict(tag=tag)


def download(expected, folder):
    from installer import fetch
    with LOCK:
        item = latest()
        if not item.get('sha') or item['tag'] != expected:
            raise ValueError('Check again')
        target = Path(folder) / item['name']
        fetch(item['url'], target, item['size'], item['sha'])
        return target


def stage(archive, root, install, output):
    """Install a verified release in a fresh sibling folder, leaving this version intact."""
    import json
    import shutil
    import tempfile
    from zipfile import ZipFile
    from pathlib import PureWindowsPath
    import os
    reserved = getattr(os.path,"isreserved",lambda name: PureWindowsPath(name).is_reserved())
    personal = {'conversations.json','preferences.json','custom-presets.json','anima-characters.json',
                'draft.json','bindings.json','favorites.json','covers.json','pack-library.json'}
    target = root.parent / archive.stem
    if target.exists():
        raise FileExistsError(target)
    with LOCK, tempfile.TemporaryDirectory(dir=root.parent) as tmp, ZipFile(archive) as z:
        base = Path(tmp)/'NekoCanvas'
        if sum(i.file_size for i in z.infolist()) > 250*1024**2:
            raise ValueError('Update too large')
        for member in z.infolist():
            name = member.filename
            parts = name.rstrip('/').split('/')
            if (parts[0]!='NekoCanvas' or ':' in name or chr(92) in name or
                any(not s or s.endswith((' ','.')) or reserved(s)
                    for s in parts) or
                (len(parts)>1 and parts[1].lower() in personal | {'local.json','generated','updates'})):
                raise ValueError('Unexpected archive entry')
        z.extractall(tmp)
        for name in ('anima_prompt.py','Start-NekoCanvas.bat','workbench.py','ui.js'):
            if not (base/name).is_file():
                raise ValueError('Incomplete update')
        config=root/'local.json'
        settings=json.loads(config.read_text('utf-8-sig')) if config.exists() else {}
        settings.update(comfy=str(install.resolve()),output=str(output.resolve()))
        (base/'local.json').write_text(json.dumps(settings,ensure_ascii=False),'utf8')
        for name in personal:
            source=root/name
            if source.is_file() and not source.is_symlink():
                shutil.copyfile(source,base/name)
        base.rename(target)
    return target
