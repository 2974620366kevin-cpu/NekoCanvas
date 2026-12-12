"""Anima pack discovery. Resolve public IDs through the provider, never execute repository code."""
from dataclasses import dataclass
from pathlib import Path
import json
import os
from hashlib import sha256
import re
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit, parse_qs, quote, unquote
import requests

CIV = "https://civitai.com"
HF = "https://huggingface.co"
INDEX = Path(__file__).with_name("pack-library.json")
MAX_SIZE = 1024**3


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


def session():
    client = requests.Session()
    client.mount("https://", requests.adapters.HTTPAdapter(max_retries=2))
    return client


def get_json(url, **params):
    with session() as client, client.get(url, params=params, timeout=(8, 20)) as response:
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
                results.append(Pack(model["name"], name, f"{CIV}/models/{int(model['id'])}?modelVersionId={ident}",
                                    url, digest, size, tuple(w.strip() for w in v.get("trainedWords") or [] if w.strip()),
                                    v.get("name", "")))
    return results


def hf_files(repo, revision="main", filename=""):
    data = get_json(f"{HF}/api/models/{repo}/revision/{quote(revision, safe='')}", blobs="true")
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
        info = f.get("lfs", {})
        size, digest = info.get("size", 0), info.get("sha256", "")
        name = key.split("/")[-1]
        tags = " ".join([repo, key, *data.get("tags", [])])
        if not re.search(r"(?<![a-z])anima(?![a-z])", tags, re.I) or not compatible(name, size, digest):
            continue
        if ".." in key.split("/") or "snapref" in tags.lower():
            continue
        results.append(Pack(repo, name, f"{HF}/{repo}", f"{HF}/{repo}/resolve/{rev}/{quote(key)}",
                            digest, size, (), key))
    return results


def search(query):
    query = query.strip()
    if "://" not in query and ("token=" in query.lower() or len(query)>180):
        raise ValueError("请仅输入简短关键词，密钥请填入「临时授权」。")
    if "://" not in query:
        params = dict(types="LORA", baseModels="Anima", nsfw="false", limit=30)
        if query:
            params["query"] = query
        return civ_models(get_json(CIV+"/api/v1/models", **params)["items"])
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
    if link.scheme == "https" and link.hostname == "huggingface.co":
        match = re.fullmatch(r"/([\w.-]+/[\w.-]+)(?:/(blob|resolve|tree)/([\w.-]+)(?:/(.+))?)?/?", link.path)
        if match and not set(match[1].split("/")) & {".", ".."}:
            return hf_files(match[1], match[3] or "main", unquote(match[4] or ""))
    raise ValueError("请输入角色名、Civitai 模型链接或 Hugging Face 仓库 / 文件链接。")


def verify(path, size, digest):
    with path.open("rb") as stream:
        checksum = sha256()
        for block in iter(lambda: stream.read(1024*1024), b""):
            checksum.update(block)
        if abs(path.stat().st_size-size)>1024 or checksum.hexdigest() != digest:
            raise ValueError("文件校验失败。已有同名文件时请先核对，程序不会覆盖它。")


def check_weights(path):
    from safetensors import safe_open
    with safe_open(path, framework="numpy") as tensors:
        if not any("lora" in k.lower() for k in tensors.keys()):
            raise ValueError("没有找到 LoRA 权重，请核对作者说明。")


def install(folder, pack, report, cancel, token="", local_file=None):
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
    headers = {}
    if token and pack.url.startswith(CIV+"/api/download/models/"):
        headers["Authorization"] = "Bearer " + token
    with TemporaryDirectory(dir=folder) as temp:
        part = Path(temp) / "download.part"
        if local_file:
            import shutil
            if local_file.stat().st_size > MAX_SIZE:
                raise ValueError("该文件超出 1 GB 限制。")
            shutil.copyfile(local_file, part)
        else:
            with session() as client, client.get(pack.url, headers=headers, stream=True, timeout=(10, 40)) as r:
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
        return json.loads(INDEX.read_text("utf8"))
    except (OSError, ValueError):
        return {}


def remember(pack, keyword):
    import studio
    records = saved()
    records[pack.name] = dict(title=pack.title, keyword=keyword, source=pack.source, digest=pack.digest)
    studio.write_json(INDEX, records)


def explain(exc):
    if isinstance(exc, requests.HTTPError):
        code = exc.response.status_code
        return {401: "作者要求登录。可在「临时授权」填写 Civitai 密钥再试，或从原站下载后导入。",
                403: "当前账号没有下载权限，请在作者页面核对授权。",
                404: "没有找到该资源，请检查链接。", 429: "请求过多，请稍后再试。"}.get(code, f"模型库暂不可用（{code}）。")
    if isinstance(exc, requests.RequestException):
        return "连接模型库失败，请检查网络后重试。已安装的包仍可使用。"
    return str(exc)[:150] if isinstance(exc, ValueError) else "无法读取资源，请检查模型格式和磁盘空间。"
