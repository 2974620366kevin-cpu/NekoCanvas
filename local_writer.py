"""Optional CPU-only caption writer. No server, network or persistent prompt history during inference."""
import re
import threading
import zipfile
from installer import fetch
from pathlib import Path
import subprocess
import tempfile

SYSTEM = """Translate the Chinese illustration brief into a concise English image prompt. Output only natural English visual sentences. Preserve all names, positions, left/right hands, colors, actions, negations and camera framing exactly. Do not invent details. Do not explain."""
CASES = (
    '放学后的雨天，Alice害羞地撑着伞，Bella开心地挽着Alice的手臂，两人并肩走在街上。',
    '右边的Alice穿灰色格纹背带裙，左边的Bella穿深蓝风衣，只有Alice在挥手。',
    '她左手拿红伞，右手抱着一本蓝色的书，正面全身，鞋子完整入镜。',
    '不要看镜头，闭着眼微笑，背景不要有文字。',
    '窗外在下雪，室内是暖黄色灯光，女孩坐在窗边看书，桌上有一杯热茶。',
    '不是夜晚，而是清晨，空荡荡的站台上只有一只黑猫，没有人。',
    'Alice把白花递给Bella，Bella双手接过，Cara在后面拍照。',
    '保留蓝色长发和黑色发带，把校服换成白色连衣裙，背景改为海边。',
)


def infer(folder, size, text, previous=""):
    if size not in MODELS:
        raise ValueError('Unknown model')
    folder = Path(folder)
    if not text.strip() or len(text)>600 or '<|' in text:
        raise ValueError('请使用 1–600 字的普通描述 / Enter 1–600 plain characters')
    instruction = "Translate to English only: " + text
    system = SYSTEM
    if previous:
        if len(previous)>1300 or '<|' in previous:
            raise ValueError('请重新描述画面')
        system = ("Edit the existing English image caption following the Chinese change request. "
                  "Output ONLY the revised English caption. Keep names and all unchanged details. "
                  "Remove replaced details. Never describe the editing process.")
        if re.search(r'[\u3400-\u9fff]',text):
            text = infer(folder,size,text)
        instruction = f"Original: {previous}\nChange: {text}\nRevised English caption:"
    prompt = (f'<|im_start|>system\n{system}<|im_end|>\n<|im_start|>user\n{instruction}<|im_end|>\n'
              '<|im_start|>assistant\n<think>\n\n</think>\n\n')
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp)/'brief.txt'
        f.write_text(prompt, encoding='utf8')
        cmd = [folder/'llama-completion.exe','-m',folder/(size+'.gguf'),'-f',f,
               '-c','2048','-n','192','-t','6','--temp','0','--seed','17',
               '--no-conversation','--no-display-prompt','--no-warmup','--no-escape','--simple-io','--grammar','root ::= [ -~]+']
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              creationflags=subprocess.CREATE_NO_WINDOW, timeout=100, stdin=subprocess.DEVNULL)
        if proc.returncode:
            raise RuntimeError(f'CPU runtime failed ({proc.returncode}): '+proc.stderr.decode('utf8','replace')[-250:])
        return proc.stdout.decode('utf8').strip().removesuffix('[end of text]').strip()



MODELS = {
    '0.8': (532517120, 'bd258782e35f7f458f8aced1adc053e6e92e89bc735ba3be89d38a06121dc517'),
    '2': (1280835840, 'aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223')
}
ZIP = ('https://github.com/ggml-org/llama.cpp/releases/download/b13517/llama-b13517-bin-win-cpu-x64.zip',
       27718423, 'd8922051ffc4eff0dd0cb9a23d2fb511849cc980c830030008da40e889ddeee3')
LOCK = threading.Lock()
progress = 0


def installed(folder, size):
    return ((folder/'ready-b13517').is_file() and (folder/'llama-completion.exe').is_file()
            and (folder/(size+'.gguf')).is_file()
            and (folder/(size+'.gguf')).stat().st_size == MODELS[size][0])


def install(folder, size):
    global progress
    progress = 0
    length, sha = MODELS[size]
    url, count, digest = ZIP
    path = folder/'llama.zip'
    def report(n):
        global progress
        progress = int(100*n/(count+length))
    fetch(url, path, count, digest, lambda x: report(count*x))
    marker = folder/'ready-b13517'
    if not marker.exists() or not (folder/'llama-completion.exe').exists():
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if Path(name).name == name and (name.endswith('.dll') or name=='llama-completion.exe'):
                    z.extract(name, folder)
        marker.touch()
    base = f'https://huggingface.co/unsloth/Qwen3.5-{size}B-GGUF/resolve/main/'
    fetch(base+f'Qwen3.5-{size}B-Q4_K_M.gguf?download=true', folder/(size+'.gguf'),
          length, sha, lambda x: report(count+length*x))


def translate(folder, size, text, plan, catalog, profiles, previous=""):
    """Use reversible names so translated text still points to the exact catalog entries."""
    roles = [row[0] for row in plan['cast']]
    if plan['choices'].get('角色'):
        roles.append(plan['choices']['角色'])
    aliases = {name: words for name, _, words, _ in profiles}
    mapping = {}
    for role, token in zip(roles, ('Alice','Bella','Cara','Diana')):
        tag = catalog['角色'][role]
        label = role.split(' · ')[-1]
        keys = [role, label, tag, *aliases.get(tag, ())]
        if role.startswith('邦邦 · ') and len(label)==4:
            keys.append(label[-2:])
        if re.search(r'\b'+token+r'\b',text,re.I):
            raise ValueError('请用角色中文名 / Please use Chinese character names')
        mapping[token] = tag
        for key in sorted(keys,key=len,reverse=True):
            if len(key)>1:
                expr = re.escape(key)
                if key.isascii():
                    expr = r'(?<![a-z0-9])'+expr+r'(?![a-z0-9])'
                text = re.sub(expr,token,text,flags=re.I)
        if previous:
            previous = re.sub(re.escape(tag), token, previous, flags=re.I)
    result = infer(folder, size, text, previous) if previous else infer(folder, size, text)
    if not re.search('[a-zA-Z]',result) or len(result)>950 or '<|' in result:
        raise ValueError('输出异常，请缩短描述 / Try a shorter prompt')
    for token, tag in mapping.items():
        result, hits = re.subn(r'\b'+token+r'\b',lambda _:tag.title(),result,flags=re.I)
        if not hits:
            raise ValueError('翻译遗漏了角色，请分句重试 / Missing character, split the description')
    plan['text'] = result
    return plan


EXCLUDE = {'文字':'text, lettering','字幕':'subtitles','水印':'watermark','路人':'bystanders, crowd',
           '其他人':'extra people','多余的人':'extra people','眼镜':'eyeglasses','帽子':'hat',
           '雨伞':'umbrella','伞':'umbrella','人物':'people, human','行人':'pedestrians'}
EXCLUSION = re.compile(r'(?:背景(?:里|中)?)?(?:不要(?:出现|有|画|加|戴)?|避免|去掉|禁止|不戴|没有)'
                       r'('+'|'.join(EXCLUDE)+r')(?=[，,。；;、\s]|$)')


def compose(folder, size, brief, parse, catalog, profiles, prior=None):
    if not brief.strip() or len(brief)>600:
        raise ValueError('请用 1–600 字描述画面 / Enter 1–600 characters')
    excluded = list(prior.get('excluded', [])) if prior else []
    def remove(match):
        excluded.append(match[1])
        return ''
    text = EXCLUSION.sub(remove,brief).strip(' ,，。；;')
    text = re.sub(r'^(?:请)?(?:帮我|给我|我想要)?(?:生成|画)(?:一张|一幅|一个)', '', text).strip()
    source = text
    revised = False
    if prior and prior.get('source'):
        original = prior['source']
        edit = re.fullmatch(r'(?:请)?(?:把|将)?(.+?)(?:换成|改为|变成|改成)([^，。；,]+)(?:[，,]其他不变)?[。]?', text)
        if edit:
            old, new = edit.groups()
            if old in ('背景','场景','地点'):
                old = prior.get('location', '')
            if old and original.count(old)==1:
                source = text = original.replace(old,new)
                revised = True
    plan = parse(text)
    location = plan.get('choices',{}).get('场景','')
    if revised and edit[1] in ('背景','场景','地点'):
        location = edit[2]
    if 'error' in plan:
        raise ValueError(plan['error'])
    def roles(p):
        return [r[0] for r in p['cast']] or ([p['choices']['角色']] if p['choices'].get('角色') else [])
    names = roles(plan)
    previous = ''
    if prior:
        if any(n not in roles(prior) for n in names):
            raise ValueError('换角色请重新描述完整画面 / Start a new brief to change cast')
        names = roles(prior)
        previous = '' if revised else prior['text']
        if not text and excluded == prior.get('excluded', []):
            raise ValueError('请说说要调整什么')
    elif not text:
        raise ValueError('请也描述想画的主体 / Describe the subject too')
    if len(names)>4 or any(name not in catalog['角色'] for name in names):
        raise ValueError('请重新指定角色')
    positive = re.sub(r'(?:不要|避免|别画|不是|不想要)[^，,。；;]+','',text)
    if prior:
        excluded = [k for k in excluded if k not in positive]
    close = bool(re.search('特写|近景|半身|大头照|close.up|upper body',positive,re.I))
    full = bool(re.search('全身|鞋子入镜|脚也|从头到脚|full body',positive,re.I))
    if close and full:
        raise ValueError('同时提到了特写和全身，请选一个景别 / Choose close-up or full body')
    plan['choices'] = {'角色':names[0]} if len(names)==1 else {}
    plan['cast'] = [[name,'','',''] for name in names] if len(names)>1 else []
    plan['interaction'] = prior['interaction'] if prior and not close else '各自动作'
    plan['regional'] = bool(len(names)>1 and (prior or {}).get('regional', True))
    if text:
        if re.search(r'[\u3400-\u9fff]',text) or previous:
            translate(folder,size,text,plan,catalog,profiles,previous)
        else:
            plan['text'] = text
        if previous and plan['text'].strip().lower()==previous.strip().lower() and not (full or close or excluded!=prior['excluded']):
            raise ValueError('未识别到变化，请更具体地描述需要替换的内容 / Specify what to replace')
    else:
        plan['text'] = previous
    if (not prior or revised) and len(names)>1:
        for k,v in [('并肩散步','并肩走|并肩散步|一起散步'),('一起奔跑','一起奔跑|一起跑步')]:
            if not close and re.search(v,positive) and not re.search('左边|右边|左侧|右侧',positive):
                plan.update(interaction=k,regional=False)
                break
    framing = 'full body, feet in frame' if full else ('upper body' if '半身' in positive else 'close-up') if close else ''
    if framing:
        plan['text'] = framing + '. ' + plan['text']
    plan['excluded'] = list(dict.fromkeys(excluded))
    plan['negativeExtra'] = ', '.join(EXCLUDE[k] for k in plan['excluded'])
    plan['source'] = source if not previous else prior.get('source','') if not text else ''
    plan['location'] = location if not previous else prior.get('location','')
    plan['engine'] = size
    return plan
