"""Optional CPU-only caption writer. No server, network or persistent prompt history during inference."""
import re
import threading
import zipfile
from installer import fetch
from pathlib import Path
import subprocess
import tempfile

SYSTEM = """You are a literal caption translator for an anime diffusion model. Translate ONLY the visible details supplied. Use short English visual phrases, with subject then action then prop and setting. If given a fragment, translate only that fragment. Never add a person, pose, clothing, light, camera, or background. Output only natural English visual sentences. Preserve all names, positions, left/right hands, colors, actions, negations and camera framing exactly. Do not invent details. Do not explain."""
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
    instruction = "English caption fragments only: " + text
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


FRAME = re.compile(r'正面全身|全身照?|鞋子入镜|从头到脚|特写|近景|半身照?|大头照|full[- ]body|close[- ]up|upper body|feet (?:visible|in frame)',re.I)
TERMS = {
    '侧面视角':'side view','侧面':'side view','正面':'front view','窗外夕阳':'sunset visible through the window',
    '双手放在琴键上':'both hands on the piano keys','双手放在钢琴键上':'both hands on the piano keys',
    '左手挥手':'waving with the left hand','右手挥手':'waving with the right hand',
    '双手挥手':'waving both hands','举起右手':'raising the right hand','举起左手':'raising the left hand',
    '坐着':'seated','站着':'standing','背对镜头':'back to viewer','闭眼':'closed eyes',
    '不要看镜头':'looking away from viewer','看向镜头':'looking at viewer',
    '跳起来':'jumping, both feet off the ground, knees bent', '跳舞':'dancing, arms extended, mid-step',
    '坐下':'seated','站起来':'standing upright','蹲下':'squatting with both knees bent',
    '双手托腮':'both palms supporting cheeks, elbows resting on a table',
    '双手叉腰':'both hands on hips, elbows out','双手抱胸':'arms crossed over chest',
    '手里拿一束花':'holding a bouquet of flowers','背对镜头回头':'looking back over shoulder',
    '跑步':'running, mid stride','坐在长椅上':'seated on a bench','双手比耶':'double peace sign',
}
FIELDS = ('角色','动作','表情','服装')
MOTION = re.compile(r'弹钢琴|弹吉他|挥手|招手|比耶|看书|撑伞散步|跳舞|跑步|坐着|站着|回眸|转圈')
CLOTHES = re.compile(r'(?:浅蓝|深蓝|蓝|红|白|黑|粉|紫|黄|绿|灰|米白|淡蓝|淡紫)?色?(?:的)?(?:连衣裙|裙子|风衣|校服|和服|衬衫|毛衣|礼服|运动服|外套|长裙|短裙|卫衣|女仆装|巫女服)')
CLEAN = re.compile(r'^(?:(?:请|帮我|让她|让他|改为|换成|改成|穿着|穿上|换上|动作|换个|她|他|再|改一下|其他不变|其余不变|都|在|的|并|穿|是|背景|给她|改|成|把|只|和|两人|一起|姿势|人物不变|然后|保持不变|想要|背景换成|改成|一下|要|一张|一个|图中|画面|为|衣服|笑容|表情|两个人|正|正在|镜头|换|做|了|：|:|\s))+$')


def revise_source(original, text, prior, catalog):
    """Replace only recognizable slots, keeping earlier modifiers outside each span."""
    if not original or not text:
        return ''
    text = re.sub(r'[，,]?(?:其他|其它|其余)(?:都)?不变[。]?$', '', text).strip()
    edit = re.fullmatch(r'(?:请)?(?:把|将)?(.+?)(?:换成|改为|变成|改成)(.+?)[。]?',text)
    if edit:
        old,new = edit.groups()
        if old in ('背景','场景','地点'):
            old = prior.get('location','')
        if old and not re.fullmatch(r'[左右](?:边|侧)(?:的人)?',old) and original.count(old)==1:
            return original.replace(old,new)
    if prior.get('cast'):
        return ''
    fields = prior.get('choices',{})
    for regex,kind,category in [(FRAME,'','构图|镜头|景别'),(MOTION,'动作','动作|姿势'),
                                (CLOTHES,'服装','衣服|衣着|服装|裙子')]:
        value=re.sub(r'^(?:请|把|她|让她|改成|换成|换上|穿上|让他|改为|变成|换|改|再|给她|只|'+category+r')+','',text)
        if not value or not (regex.fullmatch(value) or
            (kind and any(value==v.split(' · ')[-1] for v in catalog[kind]))):
            continue
        exact=fields.get(kind,'').split(' · ')[-1]
        if exact and exact in original:
            return original.replace(exact,value,1)
        if regex.search(original):
            return regex.sub(lambda _:value,original,count=1)
        return original+'，'+value
    return ''


EDIT_PREFIX = re.compile(r'^(?:(?:让她|让他|请|改为|变成|换成|改成|换上|穿上|把|给她|动作|姿势|衣服|服装|表情|背景|场景|镜头|然后|这次|再|只|为|改|：|:|\s))+')
POSE = re.compile(r'挥手|托腮|叉腰|双手抱胸|跳起来|跳舞|跑步|坐下|站起来|蹲下|比耶|弹奏|琴键|举起|手里拿|双手拿|双手捧|读书|拍照')
PLACE = re.compile(r'海边|沙滩|图书馆|街道|教室|车站|花园|公园|天台|森林|咖啡馆|校园|背景|场景')
CAMERA = re.compile(r'侧面|正面|背面|俯视|仰视|背对镜头|拍摄角度')


def residual(folder, size, raw):
    """Translate unresolved fragments separately from preset fields."""
    cues,unknown=[],[]
    for fragment in re.split(r'[,，。；;\n]',raw):
        part=FRAME.sub('',fragment).strip(' .')
        if not part or CLEAN.fullmatch(part) or part in ('其他不变','其它不变','其余不变'):
            continue
        part=EDIT_PREFIX.sub('',part)
        if part in TERMS:
            cues.append(TERMS[part])
        elif re.search(r'[\u3400-\u9fff]',part):
            unknown.append(part)
        elif part:
            cues.append(part)
    if unknown:
        line=infer(folder,size,'，'.join(unknown))
        if not re.search('[a-zA-Z]',line) or '<|' in line:
            raise ValueError('未识别画面细节，请缩短描述 / Shorten the details')
        cues.append(line)
    return ', '.join(dict.fromkeys(cues))


def update_layers(folder,size,raw,plan,prior,changes):
    layers=dict(prior.get('layers',{})) if prior else {}
    if prior and not layers:
        previous=FRAME.sub('',prior.get('detail',prior.get('text',''))).strip(' .,')
        if previous:
            layers['other']=previous
    for key in changes:
        layers.pop(key,None)
    groups={}
    for fragment in re.split(r'[,，。；;\n]',raw):
        key='other'
        for pattern,k in [(CLOTHES,'服装'),(POSE,'动作'),(CAMERA,'角度'),(PLACE,'场景')]:
            if pattern.search(fragment):
                key=k
                break
        groups.setdefault(key,[]).append(fragment)
    for key,parts in groups.items():
        cue=residual(folder,size,','.join(parts))
        if not cue:
            continue
        if key=='other':
            cue=', '.join(dict.fromkeys(filter(None,[layers.get(key),cue])))
        elif key not in changes:
            plan['choices'].pop(key,None)
        layers[key]=cue
    return layers


def compose(folder,size,brief,parse,catalog,profiles,prior=None):
    if not brief.strip() or len(brief)>600:
        raise ValueError('请用 1–600 字描述画面 / Enter 1–600 characters')
    excluded=list((prior or {}).get('excluded',[]))
    def remove(match):
        excluded.append(match[1])
        return ''
    text=EXCLUSION.sub(remove,brief).strip(' ,，。；;')
    text=re.sub(r'^(?:请)?(?:帮我|给我|我想要)?(?:生成|画)(?:一张|一幅|一个)','',text).strip()
    if not text and not prior:
        raise ValueError('请也描述想画的主体 / Describe the subject too')
    excluded=[k for k in excluded if k not in text]
    if not text:
        return dict(prior,excluded=list(dict.fromkeys(excluded)),
                    negativeExtra=', '.join(dict.fromkeys(EXCLUDE[k] for k in excluded)))
    revised=revise_source((prior or {}).get('source',''),text,prior,catalog)
    updating=bool(prior and not revised)
    source=revised or text
    parsed=parse(source)
    if updating and len(prior['cast'])==2 and 'error' in parsed and '双人互动' in parsed['error']:
        parsed=parse('，'.join([r[0] for r in prior['cast']]+[source]))
    if 'error' in parsed:
        raise ValueError(parsed['error'])
    def roles(p):
        return [r[0] for r in p['cast']] or ([p['choices']['角色']] if p['choices'].get('角色') else [])
    names=roles(parsed)
    if prior and any(n not in roles(prior) for n in names):
        raise ValueError('换角色请新建对话 / Start a new chat to change cast')
    if updating:
        names=roles(prior)
    if any(n not in catalog['角色'] for n in names):
        raise ValueError('角色已移除，请重新选择')
    plan=dict(choices={},cast=[],interaction='各自动作',regional=len(names)>1)
    if updating:
        plan.update(choices=dict(prior['choices']),cast=[list(r) for r in prior['cast']],
                    interaction=prior['interaction'],regional=prior['regional'])
    choices=dict(parsed['choices'])
    if plan['cast'] and not parsed['cast']:
        target=choices.pop('角色',None)
        side=re.search(r'([左右])(?:边|侧|方)',source)
        index=(0 if side[1]=='左' else len(names)-1) if side else None
        if target:
            index=names.index(target)
        for k in FIELDS[1:]:
            if k not in choices:
                continue
            if index is None and not re.search('都|两人|一起|大家',source):
                raise ValueError('请说左边还是右边，或说「两人都」 / Specify left, right or both')
            val=choices.pop(k)
            for i,row in enumerate(plan['cast']):
                if index in (None,i):
                    row[FIELDS.index(k)]=val
            if k=='动作':
                plan.update(interaction='各自动作',regional=True)
    elif parsed['cast']:
        if updating:
            if any(row[1] for row in parsed['cast']):
                plan.update(interaction='各自动作',regional=True)
            for row in parsed['cast']:
                old=plan['cast'][names.index(row[0])]
                old[:]=[v or old[i] for i,v in enumerate(row)]
        else:
            plan['cast']=parsed['cast']
    plan['choices'].update(choices)
    positive=re.sub(r'(?:不要|避免|别画|不是|不想要)[^，,。；;]+','',source)
    close=bool(re.search(r'特写|近景|半身|大头照|close.up|upper body',positive,re.I))
    full=bool(re.search(r'全身|鞋子入镜|脚也|从头到脚|full.body',positive,re.I))
    if close and full:
        raise ValueError('请在特写和全身中选一个 / Choose close-up or full body')
    framing='full body, feet in frame' if full else ('upper body' if '半身' in positive else 'close-up') if close else ''
    if '正面全身' in source:
        framing='front view, '+framing
    if updating and not framing:
        framing=prior.get('framing','full body, feet in frame' if re.search('full body',prior['text'],re.I) else '')
    if parsed['interaction']:
        plan['interaction']=parsed['interaction']
        for row in plan['cast']:
            row[1]=''
    elif len(names)>1 and not close:
        for key,pattern in [('并肩散步','并肩走|并肩散步|一起散步'),('一起奔跑','一起奔跑|一起跑步')]:
            if re.search(pattern,positive) and not re.search('左边|右边|左侧|右侧',positive):
                plan.update(interaction=key,regional=False)
                break
    raw=parsed['text']
    if updating:
        raw=re.sub(r'^(?:让)?(?:左边|右边|左侧|右侧)(?:的)?(?:人|角色|女孩|她)?','',raw)
    layers=update_layers(folder,size,raw,plan,prior if updating else None,choices)
    detail=', '.join(dict.fromkeys(layers.values()))
    plan['layers']=layers
    if not detail and not framing and not plan['choices'] and not plan['cast']:
        raise ValueError('请描述要画的主体 / Describe a subject')
    plan.update(text='. '.join(filter(None,[framing,detail])),detail=detail,framing=framing,
                excluded=list(dict.fromkeys(excluded)),negativeExtra=', '.join(dict.fromkeys(EXCLUDE[k] for k in excluded)),
                source=source if not updating else '',location=plan['choices'].get('场景',''),engine=size)
    if revised and re.search('背景|场景|地点',text):
        found=re.search(r'(?:换成|改成|改为|变成)([^，,。]+)',text)
        if found:
            plan['location']=found[1]
    return plan
