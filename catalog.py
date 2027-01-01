"""Anima pack discovery. Resolve public IDs through the provider, never execute repository code."""
from dataclasses import dataclass
from pathlib import Path
import json
import os
from hashlib import sha256
import re
from threading import Event, RLock
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit, parse_qs, quote, unquote
import requests
from concurrent.futures import ThreadPoolExecutor, wait
from time import monotonic
from functools import lru_cache

_SEARCH = ThreadPoolExecutor(max_workers=4)
_DETAILS = ThreadPoolExecutor(max_workers=8)

CIV = "https://civitai.com"
HF = "https://huggingface.co"
HF_MIRROR = "https://hf-mirror.com"
MS = "https://modelscope.cn"
DEFAULT_CHANNEL = "cn"
CHANNELS = ("cn", "modelscope", "hf-mirror", "global")
INDEX = Path(__file__).with_name("pack-library.json")
_INDEX_LOCK = RLock()
MAX_SIZE = 1024**3
_GENERIC_TRIGGERS = frozenset({
    "1girl", "1boy", "2girls", "2boys", "solo", "masterpiece", "best quality", "highres",
    "absurdres", "newest", "year 2025", "year 2024", "very aesthetic", "looking at viewer",
    "simple background", "white background", "upper body", "full body", "cowboy shot",
    "close-up", "portrait", "smile", "open mouth", "blush", "anime", "safe", "general",
    "score_9", "score_8", "score_7", "long hair", "short hair", "blue eyes", "red eyes",
    "green eyes", "brown eyes", "pink hair", "black hair", "blonde hair", "white hair",
    "bangs", "multiple girls", "hetero", "outdoors", "indoors", "sitting", "standing",
})


def hf_base(channel="cn"):
    return HF if channel == "global" else HF_MIRROR


def infer_kind(name, title="", triggers=()):
    blob = " ".join([name, title, *triggers]).lower()
    if any(tok in blob for tok in ("boost", "highres", "detail", "enhanc", "aesth", "quality", "sharp")):
        return "增强", 0.45
    if any(tok in blob for tok in ("style", "aniart", "watercolor", "cel", "painterly", "lokr", "tcg", "zzz", "hiroki", "meion", "sketch", "oil", "anime_style")):
        return "画风", 0.65
    return "角色", 0.75


@dataclass(frozen=True)
class Pack:
    title: str
    name: str
    source: str
    url: str
    digest: str
    size: int
    words: tuple = ()
    version: str = ""
    preview: str = ""
    category: str = ""
    strength: float = 0.65
    provider: str = ""


def session():
    client = requests.Session()
    client.mount("https://", requests.adapters.HTTPAdapter(max_retries=2))
    return client


def get_json(url, method="GET", body=None, timeout=(8, 20), **params):
    with (requests.Session() if timeout[0]<=3 else session()) as client:
        if method == "PUT":
            response = client.put(url, json=body, headers={"User-Agent": "NekoCanvas/2.8.1"}, timeout=timeout)
        else:
            response = client.get(url, params=params, headers={"User-Agent": "NekoCanvas/2.8.1"}, timeout=timeout)
        with response:
            response.raise_for_status()
            return response.json()


def compatible(name, size, digest):
    return (re.fullmatch(r'[^\\/:*?"<>|\x00-\x1f]{1,160}\.safetensors', name, re.I)
            and not name.startswith((".", " ")) and not (os.path.isreserved(name) if hasattr(os.path, "isreserved") else Path(name).is_reserved())
            and 0 < size <= MAX_SIZE and re.fullmatch("[a-f0-9]{64}", digest))


def civ_models(models, version_id=None):
    results = []
    for model in models:
        if model.get("type") != "LORA" or model.get("nsfw"):
            continue
        for v in model.get("modelVersions", []):
            if v.get("baseModel") != "Anima" or (version_id and str(v["id"]) != version_id):
                continue
            if v.get("availability") not in (None, "Public"):
                continue
            for f in v.get("files", []):
                name = f["name"]
                digest = f.get("hashes", {}).get("SHA256", "").lower()
                size = round(f.get("sizeKB", 0)*1024)
                if not compatible(name, size, digest) or f.get("type") != "Model":
                    continue
                if any(f.get(k) not in (None, "Success") for k in ("virusScanResult", "pickleScanResult")):
                    continue
                ident = int(v["id"])
                link = urlsplit(f.get("downloadUrl", ""))
                url = f"{CIV}/api/download/models/{ident}"
                if link.path == f"/api/download/models/{ident}" and link.query:
                    url += "?" + link.query
                kind, strength = infer_kind(name, model["name"], v.get("trainedWords") or ())
                results.append(Pack(model["name"], name, f"{CIV}/models/{int(model['id'])}?modelVersionId={ident}",
                                    url, digest, size, tuple(w.strip() for w in v.get("trainedWords") or [] if w.strip()),
                                    v.get("name", ""), next((img["url"] for img in v.get("images", [])
                                    if img.get("nsfwLevel")==1 and img.get("type","image")=="image"
                                    and img.get("url","").startswith("https://image.civitai.com/")), ""),
                                    kind, strength, "civitai"))
    return results


def hf_files(repo, revision="main", filename="", channel="cn"):
    base = hf_base(channel)
    provider = "huggingface" if base == HF else "hf-mirror"
    try:
        data = get_json(f"{base}/api/models/{repo}/revision/{quote(revision, safe='')}", blobs="true",timeout=(2,3))
    except requests.RequestException:
        if base == HF:
            raise
        base = HF
        provider = "huggingface"
        data = get_json(f"{base}/api/models/{repo}/revision/{quote(revision, safe='')}", blobs="true",timeout=(2,3))
    if data.get("gated") or data.get("private"):
        raise ValueError("该仓库需要作者授权，请在原站下载后导入文件。")
    rev = data["sha"]
    if not re.fullmatch("[a-f0-9]{40}", rev):
        raise ValueError("无法确认仓库版本。")
    results = []
    for f in data.get("siblings", []):
        key = f["rfilename"]
        if filename and key != filename:
            continue
        info = f.get("lfs") or {}
        size, digest = info.get("size", 0) or f.get("size", 0), str(info.get("sha256", "")).lower()
        name = key.split("/")[-1]
        tags = " ".join([repo, key, *data.get("tags", [])])
        if not re.search(r"(?<![a-z])anima(?![a-z])", tags, re.I) or not compatible(name, size, digest):
            continue
        if ".." in key.split("/") or "snapref" in tags.lower() or "2.9b" in tags.lower():
            continue
        kind, strength = infer_kind(name, repo)
        results.append(Pack(repo, name, f"{base}/{repo}", f"{base}/{repo}/resolve/{rev}/{quote(key)}",
                            digest, size, (), key, "", kind, strength, provider))
    return results


def _parallel(pool, calls, seconds):
    futures=[pool.submit(fn,*args) for fn,*args in calls]
    if not futures:
        return []
    done,pending=wait(futures,timeout=seconds)
    for f in pending:
        f.cancel()
    rows={}
    errors=[]
    for f in futures:
        if f in done:
            try:
                for item in f.result():
                    rows.setdefault(item.digest,item)
            except Exception as exc:
                errors.append(exc)
    if not rows and (pending or errors):
        raise errors[0] if errors else requests.Timeout()
    return list(rows.values())


@lru_cache(maxsize=4)
def _directory(base,period):
    return get_json(base+'/api/models',search='anima',filter='lora',sort='downloads',
                    direction='-1',limit=300,full='true',timeout=(2,4))


def _terms(text):
    return re.findall(r'[a-z0-9]+|[一-龥]+',text.lower().replace('lora','').replace('anima ',' '))


def hf_search(query, channel="cn", limit=8):
    base=hf_base(channel)
    period=int(monotonic()//900)
    try:
        items=_directory(base,period)
    except requests.RequestException:
        items=_directory(HF,period)
        channel='global'
    terms=_terms(query)
    def matches(value):
        blob=''.join(_terms(value))
        return all(t in blob for t in terms)
    def candidates(items):
        for item in items:
            repo=item.get('id','')
            if not re.fullmatch(r'[\w.-]+/[\w.-]+',repo) or not re.search(r'(?<![a-z])anima(?![a-z])',repo,re.I):
                continue
            if item.get('gated') or item.get('private') or re.search(r'gguf|fp8|checkpoint|base[-_]?v|snapref|2\.9b|controlnet|lllite|nsfw|sexy',repo,re.I):
                continue
            if matches(repo) or any(matches(repo+' '+f.get('rfilename','')) for f in item.get('siblings',[])):
                yield repo
    repos=list(candidates(items))
    if terms and not repos:
        repos=list(candidates(get_json(hf_base(channel)+'/api/models',search=max(terms,key=len),limit=60,full='true',timeout=(2,3))))
    rows=_parallel(_DETAILS,[(hf_files,r,'main','',channel) for r in repos[:limit]],5)
    return [p for p in rows if matches(p.title+' '+p.version)][:48]


def ms_files(owner, name, revision="master", filename=""):
    repo = f"{owner}/{name}"
    data = get_json(f"{MS}/api/v1/models/{quote(owner, safe='')}/{quote(name, safe='')}/repo/files",
                    Revision=revision, Recursive="True",timeout=(2,3))
    files = (data.get("Data") or {}).get("Files") or []
    results = []
    for f in files:
        key = str(f.get("Path") or f.get("Name") or "")
        if not key.lower().endswith(".safetensors"):
            continue
        if filename and key != filename:
            continue
        tags = f"{repo} {key}".lower()
        if (not re.search(r"(?<![a-z])anima(?![a-z])", tags)
                or ".." in key.split("/") or any(bad in tags for bad in ("snapref", "2.9b"))):
            continue
        basename = key.split("/")[-1]
        size = int(f.get("Size") or 0)
        digest = str(f.get("Sha256") or "").lower()
        if not compatible(basename, size, digest):
            continue
        kind, strength = infer_kind(basename, name)
        results.append(Pack(repo, basename, f"{MS}/models/{repo}",
                            f"{MS}/models/{repo}/resolve/{quote(revision, safe='')}/{quote(key)}",
                            digest, size, (), key, "", kind, strength, "modelscope"))
    return results


def ms_search(query, limit=10):
    term = f"anima {query}".strip() if query else "anima lora"
    data = get_json(f"{MS}/api/v1/dolphin/models", method="PUT", timeout=(2,4), body={
        "PageSize": limit, "PageNumber": 1, "SortBy": "Default", "Name": term, "SingleCriterion": [],
    })
    payload = data.get("Data") or {}
    models = payload.get("Model", {}).get("Models", []) if isinstance(payload.get("Model"), dict) else payload.get("Models", [])
    results, seen = [], set()
    candidates = []
    for m in models or []:
        owner, name = str(m.get("Path") or ""), str(m.get("Name") or "")
        label = f"{owner}/{name} {m.get('ChineseName') or ''}".lower()
        if not owner or not name or "anima" not in label:
            continue
        if any(bad in label for bad in ("gguf", "fp8", "snapref", "2.9b", "base-v1.0", "turbo-v1", "krea2")):
            continue
        if f"{owner}/{name}".lower() == "circlestone-labs/anima":
            continue
        candidates.append((owner, name, m.get("ChineseName") or ""))
    def resolve(owner,name,zh):
        from dataclasses import replace
        return [replace(p,title=zh or p.title) for p in ms_files(owner,name)]
    return _parallel(_DETAILS,[(resolve,o,n,z) for o,n,z in candidates[:5]
                               if not re.search('controlnet|lllite|checkpoint',n,re.I)],5)[:32]


def search(query, channel=None):
    query = query.strip()
    if "://" not in query and ("token=" in query.lower() or len(query)>180):
        raise ValueError("请仅输入简短关键词或公开链接。")
    ch = channel or DEFAULT_CHANNEL
    if "://" not in query:
        if ch in ("global", "civitai"):
            params = dict(types="LORA", baseModels="Anima", nsfw="false", limit=30)
            if query:
                params["query"] = query
            return civ_models(get_json(CIV+"/api/v1/models", timeout=(3,5), **params)["items"])
        if ch == "modelscope":
            return ms_search(query)
        if ch == "hf-mirror":
            return hf_search(query, channel="cn")
        # Default domestic direct channel: combine ModelScope + hf-mirror
        return _parallel(_SEARCH,[(ms_search,query),(hf_search,query)],9)
    link = urlsplit(query)
    if link.scheme == "https" and link.hostname in ("civitai.com", "www.civitai.com"):
        match = re.fullmatch(r"/(models|api/download/models|api/v1/model-versions)/(\d+)(?:/[^/]*)?/?", link.path)
        if match:
            kind, num = match.groups()
            if kind == "models":
                version = parse_qs(link.query).get("modelVersionId", [None])[0]
                return civ_models([get_json(CIV+"/api/v1/models/"+num)], version)
            data = get_json(CIV+"/api/v1/model-versions/"+num)
            return civ_models([dict(data["model"], id=data["modelId"], modelVersions=[data])], num)
    if link.scheme == "https" and link.hostname in ("huggingface.co", "hf-mirror.com"):
        match = re.fullmatch(r"/([\w.-]+/[\w.-]+)(?:/(blob|resolve|tree)/([\w.-]+)(?:/(.+))?)?/?", link.path)
        if match and not set(match[1].split("/")) & {".", ".."}:
            use_ch = "cn" if link.hostname == "hf-mirror.com" or ch != "global" else "global"
            return hf_files(match[1], match[3] or "main", unquote(match[4] or ""), channel=use_ch)
    if link.scheme == "https" and link.hostname in ("modelscope.cn", "www.modelscope.cn"):
        match = re.fullmatch(r"/models/([\w.-]+/[\w.-]+)(?:/(?:file/view|resolve|files)/([\w.-]+)(?:/(.+))?)?/?", link.path)
        if match and not set(match[1].split("/")) & {".", ".."}:
            owner, name = match[1].split("/")
            return ms_files(owner, name, match[2] or "master", unquote(match[3] or ""))
    raise ValueError("请输入角色名、ModelScope / HF 镜像 / Hugging Face 或 Civitai 链接。")


def verify(path, size, digest):
    with path.open("rb") as stream:
        checksum = sha256()
        for block in iter(lambda: stream.read(1024*1024), b""):
            checksum.update(block)
        if abs(path.stat().st_size-size)>1024 or checksum.hexdigest() != digest:
            raise ValueError("文件校验失败。已有同名文件时请先核对，程序不会覆盖它。")


def file_sha256(path):
    with Path(path).open("rb") as stream:
        checksum = sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(block)
        return checksum.hexdigest()


def _extract_triggers(meta):
    raw = meta.get("ss_tag_frequency")
    if not raw:
        return []
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
    except (ValueError, TypeError):
        return []
    counts = {}
    if isinstance(data, dict):
        for bucket in data.values():
            if not isinstance(bucket, dict):
                continue
            for tag, count in bucket.items():
                clean = str(tag).lstrip("\ufeff").strip()
                norm = clean.replace("_", " ").lower()
                if not clean or norm in _GENERIC_TRIGGERS:
                    continue
                if isinstance(count, (int, float)):
                    counts[clean] = counts.get(clean, 0) + count
    return [k for k, _ in sorted(counts.items(), key=lambda kv: (0 if kv[0].startswith("@") else 1, -kv[1], kv[0]))[:8]]


def inspect_lora(path):
    """Validate Anima compatibility and extract metadata without loading tensor weights."""
    from safetensors import safe_open
    target = Path(path)
    size = target.stat().st_size if target.is_file() else 0
    with safe_open(str(target), framework="numpy") as tensors:
        meta = tensors.metadata() or {}
        keys = list(tensors.keys())
    lower_keys = [k.lower() for k in keys]
    has_lora = any(tok in k for k in lower_keys for tok in ("lora", "lokr", "loha", "hada"))
    title = str(meta.get("modelspec.title") or meta.get("ss_output_name") or target.stem).strip()
    arch_blob = " ".join(str(meta.get(k, "")) for k in ("modelspec.architecture", "ss_base_model_version", "ss_network_module")).lower()
    suggested = _extract_triggers(meta)
    needs_clip = any(tok in k for k in lower_keys for tok in ("lora_te", "text_encoder", "qwen", "llm_adapter"))
    category, strength = infer_kind(target.name, title, suggested[:3])

    def result(compatible, architecture, reason=""):
        return dict(compatible=compatible, architecture=architecture, reason=reason,
                    needs_clip=needs_clip, title=title, suggested_triggers=suggested,
                    category=category, strength=strength, size=size)

    if not has_lora:
        return result(False, "未知", "没有找到 LoRA 权重，请核对作者说明。")
    if any(x in k for k in lower_keys for x in ("down_blocks", "up_blocks", "lora_te1", "lora_te2")) or any(
            x in arch_blob for x in ("sdxl", "stable-diffusion-xl", "pony", "illustrious")):
        return result(False, "SDXL", "这是 SDXL/Pony/Illustrious 增强包，与 Anima 架构不兼容。")
    if any("lora_te_text_model" in k for k in lower_keys) or any(
            x in arch_blob for x in ("sd1", "sd_v1", "stable-diffusion-v1")):
        return result(False, "SD1.5", "这是 SD 1.5 增强包，与 Anima 架构不兼容。")
    if any(x in k for k in lower_keys for x in ("double_blocks", "single_blocks")) or "flux" in arch_blob:
        return result(False, "Flux", "这是 Flux 增强包，与 Anima 架构不兼容。")
    if any(re.search(r"blocks[._](?:2[89]|3\d)[._]", k) for k in lower_keys):
        return result(False, "Anima-2.9B (40层)", "这是 40 层 Anima 2.9B 增强包，当前仅支持 28 层 Anima v1.1。")
    return result(True, "Anima")


def check_weights(path):
    info = inspect_lora(path)
    if not info["compatible"]:
        raise ValueError(info["reason"])
    return info


def lookup_by_hash(digest):
    """Best-effort Civitai SHA-256 lookup for official trigger words and title."""
    if not re.fullmatch("[a-f0-9]{64}", str(digest or "").lower()):
        return None
    try:
        data = get_json(f"{CIV}/api/v1/model-versions/by-hash/{digest.lower()}", timeout=(4, 6))
        if not isinstance(data, dict):
            return None
        model = data.get("model") or {}
        words = [w.strip() for w in (data.get("trainedWords") or []) if str(w).strip()]
        preview = next((img.get("url", "") for img in (data.get("images") or [])
                        if img.get("nsfwLevel") == 1 and str(img.get("url", "")).startswith("https://image.civitai.com/")), "")
        model_id = model.get("id") or data.get("modelId")
        ver_id = data.get("id")
        source = f"{CIV}/models/{int(model_id)}?modelVersionId={int(ver_id)}" if model_id and ver_id else ""
        return dict(title=str(model.get("name") or ""), words=words,
                    base_model=str(data.get("baseModel") or ""), source=source, preview=preview)
    except Exception:
        return None


def install(folder, pack, report, cancel, local_file=None):
    folder.mkdir(parents=True, exist_ok=True)
    if not compatible(pack.name, pack.size, pack.digest):
        raise ValueError("文件名、大小或校验信息不符合要求。")
    target = folder / pack.name
    if target.is_symlink():
        raise ValueError("目标为快捷链接，已跳过。")
    if target.exists():
        verify(target, pack.size, pack.digest)
        check_weights(target)
        return
    with TemporaryDirectory(dir=folder) as temp:
        part = Path(temp) / "download.part"
        if local_file:
            import shutil
            if local_file.stat().st_size > MAX_SIZE:
                raise ValueError("该文件超出 1 GB 限制。")
            shutil.copyfile(local_file, part)
        else:
            with session() as client, client.get(pack.url, stream=True, timeout=(10, 40)) as r:
                r.raise_for_status()
                if "text/html" in r.headers.get("Content-Type", ""):
                    raise ValueError("需要在作者页面登录或同意条款，请下载后导入。")
                with part.open("wb") as stream:
                    for block in r.iter_content(512*1024):
                        if cancel.is_set():
                            raise ValueError("已取消下载。")
                        stream.write(block)
                        if stream.tell() > pack.size + 1024:
                            raise ValueError("大小超出预期，已停止。")
                        report(min(99, stream.tell()*100//pack.size))
        verify(part, pack.size, pack.digest)
        check_weights(part)
        if cancel.is_set():
            raise ValueError("已取消下载。")
        part.rename(target)


def saved():
    try:
        records = json.loads(INDEX.read_text("utf8"))
        if not isinstance(records, dict):
            return {}
        return {name: rec for name, rec in records.items() if isinstance(rec, dict)}
    except (OSError, ValueError):
        return {}


def remember(pack, keyword, category="", strength=None, needs_clip=False):
    import studio
    with _INDEX_LOCK:
        records = saved()
        records[pack.name] = dict(
            title=pack.title, keyword=keyword, source=pack.source, digest=pack.digest,
            category=category or pack.category,
            strength=float(pack.strength if strength is None else strength),
            needs_clip=bool(needs_clip),
        )
        studio.write_json(INDEX, records)


def import_local(folder, paths):
    """Import dialog selections offline. Only explicit metadata refresh contacts Civitai."""
    folder.mkdir(parents=True, exist_ok=True)
    imported, skipped = [], []
    for source in dict.fromkeys(map(Path, paths)):
        try:
            if source.is_symlink() or not source.is_file() or source.suffix.lower() != ".safetensors":
                raise ValueError("请选择本机 safetensors 文件。")
            if "snapref" in source.name.lower():
                raise ValueError("参考图适配器")
            if source.is_relative_to(folder):
                if not source.resolve().is_relative_to(folder.resolve()):
                    raise ValueError("增强包目录外的链接，已跳过")
                target = source
            else:
                target = folder / source.name
            if target.is_symlink() or (target.exists() and not target.samefile(source)):
                raise ValueError("已有同名文件，未覆盖")
            size = source.stat().st_size
            if size > MAX_SIZE:
                raise ValueError("该文件超出 1 GB 限制。")
            info = check_weights(source)
            digest = file_sha256(source)
            words = tuple(info["suggested_triggers"])
            pack = Pack(info["title"], str(target.relative_to(folder)), "", "", digest, size,
                        words, "本机导入", "", info["category"], info["strength"], "local")
            if not target.exists():
                install(folder, pack, lambda _: None, Event(), local_file=source)
            if saved().get(pack.name, {}).get("digest") != digest:
                remember(pack, words[0] if words else "", needs_clip=info["needs_clip"])
            imported.append(pack.name)
        except Exception as exc:
            skipped.append(dict(name=source.name, reason=str(exc)[:120]))
    return dict(packs=imported, skipped=skipped)


def explain(exc):
    if isinstance(exc, requests.HTTPError):
        code = exc.response.status_code
        return {401: "此包需在网站登录。点「浏览器下载」，下载完成后自动导入。",
                403: "需要网站授权。点「浏览器下载」，在作者页面确认权限。",
                404: "没有找到该资源，请检查链接。", 429: "请求过多，请稍后再试。"}.get(code, f"模型库暂不可用（{code}）。")
    if isinstance(exc, requests.RequestException):
        return "连接模型库失败，请检查网络后重试。已安装的包仍可使用。"
    return str(exc)[:150] if isinstance(exc, ValueError) else "无法读取资源，请检查模型格式和磁盘空间。"

def downloads():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
            return Path(os.path.expandvars(winreg.QueryValueEx(key, "{374DE290-123F-4565-9164-39C4925E467B}")[0]))
    except (ImportError, OSError):
        return Path.home() / "Downloads"


def matching_file(folder, pack, seen):
    """Only inspect completed files named for this version and verify their digest."""
    stem = re.escape(Path(pack.name).stem)
    for path in folder.glob("*.safetensors"):
        if not re.fullmatch(stem + r"(?: \(\d+\))?\.safetensors", path.name, re.I):
            continue
        try:
            if path.is_symlink() or not path.is_file():
                continue
            stat = path.stat()
            key = (path, stat.st_size, stat.st_mtime_ns)
            if key in seen or abs(stat.st_size - pack.size)>1024:
                continue
            try:
                verify(path, pack.size, pack.digest)
            except ValueError:
                seen.add(key)
                continue
            return path
        except OSError:
            continue


def wait_for_pack(folder, pack, cancel, timeout=600):
    import time
    deadline = time.monotonic() + timeout
    seen = set()
    while time.monotonic() < deadline and not cancel.is_set():
        result = matching_file(folder, pack, seen)
        if result:
            return result
        cancel.wait(1.5)
    raise ValueError("未检测到对应文件。如果另存到了其他目录，点「选文件」导入。")


def preview_image(url):
    from io import BytesIO
    from PIL import Image, ImageOps
    if not url.startswith("https://image.civitai.com/"):
        return None
    data = BytesIO()
    with session() as client, client.get(url, stream=True, timeout=(6,10)) as response:
        response.raise_for_status()
        for part in response.iter_content(65536):
            if data.tell() + len(part) > 8*1024*1024:
                return None
            data.write(part)
    data.seek(0)
    with Image.open(data) as src:
        if src.width*src.height>20000000:
            return None
        src.thumbnail((200,255),Image.Resampling.LANCZOS)
        return ImageOps.exif_transpose(src).convert("RGB")
