"""Optional CPU-only caption writer. No server, network or persistent prompt history during inference."""
import os
import re
import threading
import zipfile
from installer import fetch
from pathlib import Path
import subprocess
import tempfile

SYSTEM = """You are a precise caption translator for the Anima anime diffusion model. Translate ONLY the visible details supplied into concise, natural comma-separated English visual phrases (subject, action, clothing, prop, lighting, camera angle, setting). If given a fragment, translate only that fragment. Do NOT write meta wrappers like "The image shows", "A picture of", or "Caption:". Never invent unspecified people, outfits, poses, lighting, camera, or backgrounds. Preserve all names, left/right positions, left/right hands, colors, actions, negations, and camera framing exactly. Output only the English visual description, nothing else."""
REFUSAL = re.compile(
    r"^(?:i(?:'m| am)?\s+(?:sorry|unable|cannot|can't)|sorry,?\s+i\s+(?:cannot|can't)|"
    r"no (?:visual details|description|image|input|prompt) (?:was |is |were )?(?:given|provided|specified)|"
    r"please (?:provide|specify|supply|describe|give me) (?:a |the |your |more |an )?|"
    r"as an ai|i cannot\s+(?:generate|create|translate|assist|fulfill|provide|describe))",
    re.I,
)
WRAPPER_PREFIX = re.compile(
    r'^(?:revised\s+english\s+caption|english\s+caption(?:\s+fragments)?|caption|prompt|output)\s*[:：\-]\s*',
    re.I,
)


def clean_output(text):
    text = text.strip().removesuffix('[end of text]').strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ('"', "'", '`'):
        text = text[1:-1].strip()
    text = WRAPPER_PREFIX.sub('', text).strip()
    text = text.strip(' /\t\r\n,;.')
    text = re.sub(r'\s{2,}', ' ', text)
    text = re.sub(r'\.{2,}', '.', text)
    return text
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
               '-c','2048','-n','192','-t',cpu_threads(),'--temp','0','--seed','17',
               '--no-conversation','--no-display-prompt','--no-warmup','--no-escape','--simple-io','--grammar','root ::= [ -~]+']
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              creationflags=subprocess.CREATE_NO_WINDOW, timeout=150, stdin=subprocess.DEVNULL)
        if proc.returncode:
            raise RuntimeError(f'CPU runtime failed ({proc.returncode}): '+proc.stderr.decode('utf8','replace')[-250:])
        raw_out = clean_output(proc.stdout.decode('utf8'))
        if REFUSAL.match(raw_out):
            raise ValueError('本地助手未能翻译该描述，请换一种具体的画面表达 / Try rephrasing the scene description')
        return raw_out



MODELS = {
    '0.8': (532517120, 'bd258782e35f7f458f8aced1adc053e6e92e89bc735ba3be89d38a06121dc517'),
    '2': (1280835840, 'aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223'),
    '4': (2740937888, '00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4'),
    '9': (5680522464, '03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8'),
}
PREFERRED_ORDER = ('9', '4', '2', '0.8')


def cpu_threads():
    return str(min(12, max(6, (os.cpu_count() or 8) // 2)))


def pick_installed(folder, preferred=''):
    if preferred in MODELS and installed(folder, preferred):
        return preferred
    return next((n for n in PREFERRED_ORDER if installed(folder, n)), None)
ZIP = ('https://github.com/ggml-org/llama.cpp/releases/download/b13517/llama-b13517-bin-win-cpu-x64.zip',
       27718423, 'd8922051ffc4eff0dd0cb9a23d2fb511849cc980c830030008da40e889ddeee3')
LOCK = threading.Lock()
progress = 0


def installed(folder, size):
    folder = Path(folder)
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
    filename = f'Qwen3.5-{size}B-Q4_K_M.gguf'
    mirrors = (
        f'https://modelscope.cn/models/unsloth/Qwen3.5-{size}B-GGUF/resolve/master/{filename}',
        f'https://hf-mirror.com/unsloth/Qwen3.5-{size}B-GGUF/resolve/main/{filename}?download=true',
        f'https://huggingface.co/unsloth/Qwen3.5-{size}B-GGUF/resolve/main/{filename}?download=true',
    )
    last_error = None
    for url in mirrors:
        try:
            fetch(url, folder/(size+'.gguf'), length, sha, lambda x: report(count+length*x))
            return
        except Exception as exc:
            last_error = exc
    raise last_error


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


EXCLUDE = {
    '路人甲':'bystanders, crowd', '多余的人':'extra people', '其他人':'extra people',
    '暗色调':'dark, dim lighting, heavy shadows', '太暗':'dark, underexposed, heavy shadows',
    '过曝':'overexposed, blown out highlights', '模糊':'blurry, out of focus',
    '文字':'text, lettering', '字幕':'subtitles', '水印':'watermark',
    '路人':'bystanders, crowd', '人群':'crowd, bystanders', '行人':'pedestrians',
    '眼镜':'eyeglasses', '口罩':'face mask, surgical mask', '帽子':'hat',
    '耳机':'headphones', '耳环':'earrings', '项链':'necklace',
    '背包':'backpack', '书包':'school bag',
    '发夹':'hairpin, hairclip', '发卡':'hairpin, hairclip', '发带':'hairband, headband',
    '蝴蝶结':'bow, ribbon', '雨伞':'umbrella', '伞':'umbrella',
    '人物':'people, human', '露齿':'open mouth, teeth', '张嘴':'open mouth',
    '微笑':'smile, smiling', '笑':'smile, smiling',
}
EXCLUSION = re.compile(
    r'(?:背景(?:里|中)?)?(?:不要再?(?:出现|有|画|加|戴)?|避免|去掉|禁止|不戴|没有)'
    r'('+'|'.join(sorted(EXCLUDE, key=len, reverse=True))+r')(?=[，,。；;、\s]|$)'
)
CUSTOM_EXCLUSION = re.compile(
    r'^(?:背景(?:里|中)?)?(?:不要再?(?:出现|有|画|加|戴)|避免出现|去掉|禁止出现|别再?画)\s*(.+?)$'
)
EXCLUSION_SKIP = re.compile(r'看镜头|改|换|各看各|击掌|牵手|撑伞|闭眼|合十|而是|变成')
LIGHT_VERB = re.compile(r'^(?:在|坐在|站在|躺在|靠在|走到|来到)')

ASPECT_PATTERNS = (
    ('wide', re.compile(r'(?:16\s*[:：比]\s*9|宽屏|电脑壁纸|桌面壁纸|横屏壁纸|电影宽屏)')),
    ('tall', re.compile(r'(?:9\s*[:：比]\s*16|手机壁纸|竖屏壁纸)')),
    ('square', re.compile(r'(?:1\s*[:：比]\s*1|正方形|正方构图|方图|头像)')),
    ('landscape', re.compile(r'(?:横图|横屏|横向构图|宽图|4\s*[:：比]\s*3|3\s*[:：比]\s*2)')),
    ('portrait', re.compile(r'(?:竖图|竖屏|竖向构图|2\s*[:：比]\s*3|3\s*[:：比]\s*4)')),
)


def extract_aspect(text):
    """Extract explicit aspect ratio/format tokens and whether avatar framing was requested."""
    aspect = ''
    is_avatar = bool(re.search(r'头像', text))
    cleaned = text
    for name, pattern in ASPECT_PATTERNS:
        if pattern.search(cleaned):
            if not aspect:
                aspect = name
            cleaned = pattern.sub('', cleaned)
    cleaned = re.sub(r'[，,、；;]{2,}', '，', cleaned).strip(' ,，。；;')
    return aspect, is_avatar, cleaned


FRAME = re.compile(r'(?:要求)?(?:完整)?(?:正面)?全身(?:出现在画面内|都在画面里|出镜|入镜|照)?|露出双脚|看到双脚|看到脚|画出双脚|把脚画出来|双脚入镜|鞋子完整入镜|鞋子入镜|脚也|从头到脚|特写|近景|半身照?|大头照|full[- ]body|close[- ]up|upper body|feet (?:visible|in frame)',re.I)
TERMS = {
    '书摊在桌上':'one open book lying flat on the table', '书放在桌上':'book on the table',
    '掌心完全贴合':'palms pressed flat against each other', '手指并拢朝上':'straight fingers together pointing up',
    '指尖对齐':'matching fingertips touching', '掌心相对':'palms facing each other',
    '面对面':'facing each other', '面对面站着':'standing face to face', '低头':'looking down',
    '侧面视角':'side view','侧面':'side view','正面':'front view','窗外夕阳':'sunset visible through the window',
    '仰视':'low angle shot, looking up', '低角度':'low angle shot',
    '俯视':'high angle shot, looking down', '高角度':'high angle shot',
    '平视':'eye level', '背影':'from behind, back view',
    '侧脸':'profile view, looking to the side', '四分之三侧面':'three-quarter view',
    '七分身':'cowboy shot', '膝上':'cowboy shot', '广角':'wide shot', '远景':'wide shot, distant view',
    '景深':'shallow depth of field, soft bokeh background', '背景虚化':'shallow depth of field, soft bokeh background',
    '长发飘动':'long hair blowing in the wind', '微风吹起长发':'long hair gently blowing in the wind',
    '逆光':'backlighting, luminous rim light on hair',
    '黄昏逆光':'golden hour backlighting, warm rim light, sunset glow',
    '夕阳逆光':'golden hour backlighting, warm rim light, sunset glow',
    '夕阳':'warm golden sunset light', '日落':'warm golden sunset light',
    '晨光':'soft morning sunlight, airy atmosphere', '清晨阳光':'soft morning sunlight, airy atmosphere',
    '丁达尔光':'volumetric light rays, sunlit dust motes', '斑驳光影':'dappled sunlight through leaves',
    '暖光':'warm golden lighting', '暖色灯光':'warm golden indoor lighting',
    '暖黄色灯光':'warm yellow indoor lighting', '冷色调':'cool blue color palette, crisp lighting',
    '月光':'pale silver moonlight, soft night shadows', '月色':'pale silver moonlight, soft night shadows',
    '霓虹灯光':'vivid neon lighting, colorful reflections', '烛光':'warm flickering candlelight',
    '柔光':'soft diffused lighting', '樱花飘落':'falling cherry blossom petals',
    '飘雪':'softly falling snow', '下雪':'softly falling snow',
    '细雨':'gentle falling rain, glistening surfaces', '下雨':'falling rain, wet surfaces',
    '萤火虫':'glowing fireflies in the night air', '星光':'starry night sky, shimmering starlight',
    '烟花夜空':'colorful fireworks bursting in the night sky', '烟花':'colorful fireworks in the night sky',
    '夜空':'starry night sky', '星空':'clear starry night sky',
    '唯美':'ethereal atmospheric lighting, delicate details',
    '唯美梦幻':'ethereal dreamy atmosphere, soft luminous glow',
    '回眸微笑':'looking back over shoulder with a gentle smile', '眼神温柔':'gentle warm gaze',
    '高冷':'cool aloof gaze, composed expression', '脸红':'soft blush on cheeks',
    '害羞脸红':'blushing cheeks, shy expression', '不看镜头':'looking away from viewer',
    '看向窗外':'looking out the window', '抬头看天空':'looking up at the sky',
    '双手放在琴键上':'both hands on the piano keys','双手放在钢琴键上':'both hands on the piano keys',
    '左手挥手':'waving with the left hand','右手挥手':'waving with the right hand',
    '双手挥手':'waving both hands','举起右手':'raising the right hand','举起左手':'raising the left hand',
    '坐着':'seated','站着':'standing','背对镜头':'back to viewer','闭眼':'closed eyes',
    '不要看镜头':'looking away from viewer','看向镜头':'looking at viewer',
    '跳起来':'dynamic mid-air jump, both feet clearly off the ground, knees bent, arms raised cheerfully, hair and clothes floating in air',
    '跳舞':'graceful mid-dance pose, one foot planted, arms extended elegantly, flowing skirt and hair in motion',
    '坐下':'seated','站起来':'standing upright','蹲下':'crouching low with both knees bent, heels near ground, full body',
    '拉小提琴':'playing violin, chin resting on chinrest, left hand on violin neck, right hand drawing bow across strings',
    '拉大提琴':'seated playing cello, cello braced between knees, left hand on fingerboard, right hand holding bow',
    '吹长笛':'playing flute, holding silver flute horizontally to lips with both hands',
    '伸懒腰':'stretching both arms overhead, arching back gently, relaxed posture',
    '单手插兜':'one hand tucked casually in pocket, other arm relaxed',
    '整理头发':'tucking loose hair behind one ear with one hand',
    '撩头发':'brushing loose hair behind one ear with one hand',
    '单膝跪地':'kneeling on one knee, one foot planted flat on the ground, upright torso',
    '蹲着逗猫':'crouching low with knees bent, reaching one gentle hand toward a small cat on the ground',
    '双手合十':'hands clasped together in prayer at chest height, fingers neatly aligned',
    '双手捧杯':'cupping a warm mug with both hands near chest',
    '比心':'forming a small heart shape with both hands near chest',
    '捂脸':'covering blushing cheeks lightly with both hands',
    '转身回眸':'from behind, torso turned away, looking back over one shoulder toward the viewer',
    '回头看':'looking back over one shoulder toward the viewer',
    '举杯':'raising a cup cheerfully in one hand',
    '看手机':'holding a smartphone and looking down at the screen',
    '玩手机':'holding a smartphone with both hands and looking at the screen',
    '双手托腮':'both palms supporting cheeks, elbows resting on a table',
    '双手叉腰':'both hands on hips, elbows out','双手抱胸':'arms crossed over chest',
    '手里拿一束花':'holding a bouquet of flowers','背对镜头回头':'looking back over shoulder',
    '手捧一束向日葵':'holding a bouquet of sunflowers with both hands',
    '一束向日葵':'bouquet of sunflowers',
    '手捧一束花':'holding a bouquet of flowers with both hands',
    '跑步':'running, mid stride','坐在长椅上':'seated on a bench','双手比耶':'double peace sign',
    '亲吻额头':'forehead kiss, kissing on the forehead',
    '亲额头':'forehead kiss, kissing on the forehead',
    '亲吻脸颊':'cheek kiss, kissing on the cheek',
    '亲脸颊':'cheek kiss, kissing on the cheek',
}
FIELDS = ('角色','动作','表情','服装')
MOTION = re.compile(r'弹钢琴|弹吉他|挥手|招手|比耶|看书|撑伞散步|跳舞|跑步|坐着|站着|回眸|转圈')
CLOTHES = re.compile(r'(?:浅蓝|深蓝|蓝|红|白|黑|粉|紫|黄|绿|灰|米白|淡蓝|淡紫)?色?(?:的)?(?:连衣裙|裙子|风衣|校服|和服|衬衫|毛衣|礼服|运动服|外套|长裙|短裙|卫衣|女仆装|巫女服)')
CLEAN = re.compile(r'^(?:(?:请|帮我|让她|让他|改为|换成|改成|穿着|穿上|换上|动作|换个|她|他|再|改一下|其他不变|其余不变|都|在|的|并|穿|是|背景|给她|改|成|把|只|和|两人|一起|姿势|人物不变|然后|保持不变|想要|背景换成|改成|一下|要|一张|一个|图中|画面|为|衣服|笑容|表情|两个人|正|正在|镜头|换|做|了|：|:|\s))+$')


def revise_source(original, text, prior, catalog):
    """Replace only recognizable slots, keeping earlier modifiers outside each span."""
    # Replacing text in a multi-person sentence can delete an actor or turn
    # "中间是…" into "挥手是…". Revise the existing cast slots instead.
    if not original or not text or prior.get('cast'):
        return ''
    text = re.sub(r'[，,]?(?:其他|其它|其余)(?:都)?不变[。]?$', '', text).strip()
    edit = re.fullmatch(r'(?:请)?(?:把|将)?(.+?)(?:换成|改为|变成|改成)(.+?)[。]?',text)
    if edit:
        old,new = edit.groups()
        if old in ('背景','场景','地点'):
            old = prior.get('location','')
        if old and not re.fullmatch(r'[左右](?:边|侧)(?:的人)?',old) and original.count(old)==1:
            return original.replace(old,new)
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


EDIT_PREFIX = re.compile(r'^(?:(?:让她|让他|请|改为|变成|换成|改成|换上|穿上|把|给她|动作|姿势|衣服|服装|表情|背景|场景|镜头|光线|氛围|画风|风格|然后|这次|再|只|为|改|：|:|\s))+')
POSE = re.compile(r'挥手|托腮|叉腰|双手抱胸|跳起来|跳舞|跑步|坐下|站起来|蹲下|比耶|弹奏|琴键|举起|手里拿|双手拿|双手捧|读书|拍照|看手机|拉小提琴|拉大提琴|吹长笛|伸懒腰|插兜|整理头发|撩头发|单膝跪地|蹲着|逗猫|双手合十|捧杯|比心|捂脸|回眸|回头|举杯|碰杯|干杯|拥抱|背靠背|靠肩|自拍|亲吻|接吻|亲脸|吻脸|亲额头|吻额头|公主抱|摸头|贴额头')
CONTACT_ZH = re.compile(r'亲吻|接吻|吻|拥抱|相拥|抱在一起|抱住|公主抱|贴贴|靠在一起|牵手|挽手|挽着|击掌|碰杯|干杯|摸头|捏脸|靠肩|背靠背|贴额头|额头相贴|共舞|跳舞|共撑|喂|擦泪|互相|彼此|对方')
FULL_BODY_POSE = re.compile(r'跳起来|跳跃|跃起|起跳|蹲下|蹲着|跪坐|单膝跪地|跨步|跨过|转圈|跳舞|奔跑|跑步|踢腿|滑板|骑自行车|骑车|牵手奔跑')
PLACE = re.compile(r'海边|沙滩|图书馆|街道|教室|车站|花园|公园|天台|森林|咖啡馆|校园|背景|场景|樱花树下')
CAMERA = re.compile(r'侧面|正面|背面|俯视|仰视|低角度|高角度|背对镜头|背影|侧脸|广角|远景|景深|虚化|拍摄角度')
LIGHTING = re.compile(r'光|夕阳|日落|黄昏|清晨|晨光|夜晚|夜色|月光|月色|星空|霓虹|烛光|逆光|柔光|暖色|冷色|阴天|晴天|下雪|飘雪|下雨|细雨|雨天|樱花飘|萤火虫|阴影|光影|氛围|色调')
STYLE_CUE = re.compile(r'画风|风格|水彩|赛璐珞|厚涂|油画|素描|线稿|漫画|胶片|绘本|唯美|梦幻|复古|二次元|写实|电影感')
EXPR_CUE = re.compile(r'微笑|笑着|笑|害羞|脸红|冷眼|高冷|冷漠|生气|愤怒|委屈|惊讶|开心|高兴|认真|专注|温柔|哭|流泪|闭眼|眨眼|看镜头|看向|眼神|表情|神情|嘟嘴|发呆')


def _role_alias_map(cast_roles, catalog, profiles):
    """Build reversible Alice/Bella/... token mapping for cast roles."""
    aliases = {name: words for name, _, words, _ in (profiles or ())}
    mapping = {}
    replacements = []
    if not cast_roles or not catalog:
        return mapping, replacements
    for role, token in zip(cast_roles, ('Alice','Bella','Cara','Diana')):
        tag = catalog['角色'].get(role)
        if not tag:
            continue
        label = role.split(' · ')[-1]
        keys = [role, label, tag, *aliases.get(tag, ())]
        if role.startswith('邦邦 · ') and len(label)==4:
            keys.append(label[-2:])
        mapping[token] = tag
        for key in sorted(set(keys), key=len, reverse=True):
            if len(key) > 1:
                replacements.append((key, token))
    replacements.sort(key=lambda pair: len(pair[0]), reverse=True)
    return mapping, replacements


def residual(folder, size, raw, cast_roles=(), catalog=None, profiles=()):
    """Translate unresolved fragments separately from preset fields."""
    cues,unknown=[],[]
    for fragment in re.split(r'[,，。；;\n]',raw):
        part=FRAME.sub('',fragment).strip(' .')
        if not part or CLEAN.fullmatch(part) or part in ('其他不变','其它不变','其余不变'):
            continue
        part=EDIT_PREFIX.sub('',part)
        if part in TERMS:
            cues.append(TERMS[part])
        elif re.fullmatch(r'(?:@[a-z0-9_]+(?:\([a-z0-9_]+\))?[\s,]*)+', part, re.I):
            cues.append(part)
        elif re.search(r'[\u3400-\u9fff]',part):
            unknown.append(part)
        elif part:
            cues.append(part)
    if unknown:
        joined='，'.join(unknown)
        used_tokens={}
        if len(cast_roles)>=2 and catalog:
            mapping, replacements = _role_alias_map(cast_roles, catalog, profiles)
            if not any(re.search(r'\b'+tok+r'\b', joined, re.I) for tok in mapping):
                temp = joined
                for key, token in replacements:
                    expr = re.escape(key)
                    if key.isascii():
                        expr = r'(?<![a-z0-9])'+expr+r'(?![a-z0-9])'
                    updated, n = re.subn(expr, token, temp, flags=re.I)
                    if n:
                        temp = updated
                        used_tokens[token] = mapping[token]
                if used_tokens:
                    joined = temp
        line=infer(folder,size,joined)
        if not re.search('[a-zA-Z]',line) or '<|' in line:
            raise ValueError('未识别画面细节，请缩短描述 / Shorten the details')
        for token, tag in used_tokens.items():
            line = re.sub(r'\b'+token+r'\b', lambda _: tag.title(), line, flags=re.I)
        cues.append(line)
    return ', '.join(dict.fromkeys(cues))


TOGETHER = re.compile(r'面对面|肩并肩|相互|互相|一起|共同|共用|共拼|同一[本张幅件把块个]|彼此|对方|together|each other|sharing ', re.I)
INDEPENDENT = re.compile(r'各自|各看各|分开|分别|不要|不想|避免|不一起|不再|单独|左边|右边|独自|separately',re.I)


def joint_description(text):
    return bool(TOGETHER.search(text) and not INDEPENDENT.search(text))


def _mentions_multiple_roles(text, cast_roles, catalog, profiles):
    if len(cast_roles) < 2 or not catalog:
        return False
    aliases = {name: words for name, _, words, _ in (profiles or ())}
    hits = 0
    for role in cast_roles:
        tag = catalog['角色'].get(role)
        if not tag:
            continue
        label = role.split(' · ')[-1]
        keys = [role, label, tag, *aliases.get(tag, ())]
        if role.startswith('邦邦 · ') and len(label)==4:
            keys.append(label[-2:])
        if any(len(k) > 1 and k.lower() in text.lower() for k in keys):
            hits += 1
    return hits >= 2


def update_layers(folder,size,raw,plan,prior,changes,cast_roles=(),catalog=None,profiles=()):
    layers=dict(prior.get('layers',{})) if prior else {}
    if prior and not layers:
        previous=FRAME.sub('',prior.get('detail',prior.get('text',''))).strip(' .,')
        if previous:
            layers['other']=previous
    if prior and prior.get('interaction')!=plan.get('interaction'):
        layers.pop('互动',None)
        layers.pop('手部',None)
        layers.pop('道具',None)
    for key in changes:
        layers.pop(key,None)
    # Explicit in-place replacement on an existing English layer when revise_source couldn't match Chinese source
    updating = bool(prior)
    if updating and layers:
        edit_match = re.fullmatch(r'(?:请)?(?:把|将)?(.+?)(?:换成|改为|变成|改成)(.+?)[。]?', raw.strip())
        if edit_match and not any(k in TERMS for k in (edit_match.group(2).strip(),)):
            old_part, new_part = edit_match.group(1).strip(), edit_match.group(2).strip()
            target_key = next((k for label, k in (
                (('光线','光影','色调','氛围'), '光线'),
                (('画风','风格'), '画风'),
                (('表情','神情'), '表情'),
                (('服装','衣服','衣着'), '服装'),
                (('背景','场景','地点'), '场景'),
                (('镜头','角度','视角'), '角度'),
                (('动作','姿势'), '动作'),
            ) if old_part in label), None)
            if target_key and target_key in layers:
                cue = residual(folder, size, new_part, cast_roles, catalog, profiles)
                if cue:
                    layers[target_key] = cue
                    return layers
            elif not target_key and layers.get('other'):
                edited_eng = infer(folder, size, raw.strip(), previous=layers['other'])
                if re.search('[a-zA-Z]', edited_eng) and '<|' not in edited_eng:
                    layers['other'] = edited_eng
                    return layers
    groups={}
    categories = (
        (CLOTHES,'服装'),
        (POSE,'动作'),
        (EXPR_CUE,'表情'),
        (CAMERA,'角度'),
        (PLACE,'场景'),
        (LIGHTING,'光线'),
        (STYLE_CUE,'画风'),
    )
    for fragment in re.split(r'[,，。；;\n]',raw):
        if not fragment.strip():
            continue
        key='other'
        if len(plan['cast'])==2 and re.search('掌心|指尖|手指|手掌',fragment):
            key='手部'
        elif len(plan['cast'])==2 and re.search('书摊在|书放在|伞柄|伞面',fragment):
            key='道具'
        elif len(plan['cast'])==2 and not PLACE.search(fragment) and (
                joint_description(fragment) or re.search(r'overhead|低头|对视|靠近',fragment)):
            key='互动'
        else:
            matched_keys = [k for pattern, k in categories if pattern.search(fragment)]
            if len(matched_keys) == 1:
                key = matched_keys[0]
            # If multiple categories match the same compound fragment, keep in 'other' so
            # changing one category later doesn't erase the other details in that clause.
        groups.setdefault(key,[]).append(fragment)
    for key,parts in groups.items():
        cue=residual(folder,size,','.join(parts),cast_roles,catalog,profiles)
        if not cue:
            continue
        if key=='other':
            cue=', '.join(dict.fromkeys(filter(None,[layers.get(key),cue])))
        elif key not in changes:
            plan['choices'].pop(key,None)
        layers[key]=cue
    return layers


# Resolve the relationship before the single-person action parser consumes its verb.
# Keep other clauses (scene, clothes, camera) available for regular parsing.
SHARED = (
    ('一起看书', r'(?:一起|共同|共用|合|共)(?:低头)?(?:看|读|阅读)(?:着)?(?:同一|一)?本?书|(?:看|读|阅读)着?同一本书|共读一本书'),
    ('双人 · 共撑一把伞', r'(?:一起|共同|共用|合用|共|同)撑着?(?:同一|一)把(?:雨)?伞|(?:共用|合用|共撑|同撑)(?:同一|一)把(?:雨)?伞|一起撑伞|同一把(?:雨)?伞下'),
    ('双人 · 击掌', r'(?:互相|一起)?击掌|(?:两只)?手掌(?:要|在中间|真的|紧紧|必须|互相)*(?:贴在一起|碰在一起|相碰|相贴|相接)|high[ -]five'),
    ('双人 · 牵手奔跑', r'(?:手牵手|牵着手|牵手)(?:一起)?(?:奔跑|跑步|跑)'),
    ('双人 · 亲吻', r'(?:互相|轻轻|温柔地?|深情地?|踮脚|弯腰|闭眼)?(?:亲吻|接吻|吻在一起|亲在一起|唇相贴|嘴唇相贴|亲对方|吻对方|亲了对方|吻了对方|kiss(?:ing)?)'),
    ('双人 · 拥抱', r'(?:紧紧)?(?:拥抱|相拥|抱在一起|互相拥抱|抱住对方)'),
    ('双人 · 背靠背', r'背靠背(?:站着|坐着|靠着)?'),
    ('双人 · 干杯碰杯', r'(?:一起|互相)?(?:碰杯|干杯)(?:喝咖啡|喝茶|庆祝)?'),
    ('双人 · 靠肩小憩', r'头靠(?:在.{0,4})?肩上|靠在(?:对方|她|他|.{1,4})?(?:的)?肩(?:膀)?上|靠肩(?:小憩|休息)?'),
    ('双人 · 一起自拍', r'(?:一起|合拍|两人)?自拍'),
    ('双人 · 牵手散步', r'(?:手牵手|牵着手|牵手)(?:一起)?(?:走路|散步)?'),
    ('相视而笑', r'相视而笑|对视微笑|对视着笑|相视一笑'),
)
SHARED_RE = [(name,re.compile(pattern,re.I)) for name,pattern in SHARED]
JOINT_ACTIONS = {name for name,_ in SHARED} | {'双人 · 递花','双人 · 送礼物'}
# A critique before an explicit replacement describes the failed result.
# Do not send the failed result to the caption model as a requested detail.
CRITIQUE = re.compile(
    r'^(?:看着|看起来|感觉|还是|这张|她们|他们|两个人|两人|的|都|又|还|有点|太)*'
    r'(?:像.+|各看各的|各干各的|各撑各的|各自撑伞|各自看书|一人一把伞|一人一本书|'
    r'两把伞|两本书|各自挥手|手(?:掌)?没(?:有)?碰到|没(?:有)?碰到)(?:了|啊|呀)?$')
REJECT = re.compile(r'^(?:不要再?|别再?|不是|避免|不想要?|没有)')
REPLACE = re.compile(r'^(?:请|让|她们|他们|两个人|两人|俩人|双方|一起|改为|改成|换成|而是|应该是|我要|希望|要|都|在|只|给我|帮我|动作|互动|是)+')
OVERHEAD = re.compile(r'(?:两只)?(?:手掌|双手|掌心|手)?(?:要)?在(?:两人|她们|他们)?(?:的)?头顶(?:的)?(?:上方|上空|之上)(?:碰到|碰在一起|相碰|接触|相接|击掌)?')


def shared_request(source,previous):
    clauses=[c.strip() for c in re.split(r'[,，。；;\n]',source) if c.strip()]
    if previous and any(re.match(r'^(?:请)?(?:改成|改为|换成|而是|应该是)',c) for c in clauses[1:]):
        if CRITIQUE.fullmatch(clauses[0]):
            clauses.pop(0)
    relation=''
    kept=[]
    for part in clauses:
        if REJECT.match(part):
            kept.append(part)
            continue
        for name,pattern in SHARED_RE:
            if not pattern.search(part):
                continue
            if relation and relation!=name:
                raise ValueError('这次想先画哪个互动？ / Which interaction should I draw first?')
            relation=name
            if name=='双人 · 亲吻':
                if re.search(r'脸颊|脸蛋|亲脸|吻脸',part):
                    kept.append('cheek kiss, kissing on the cheek')
                elif re.search(r'额头',part):
                    kept.append('forehead kiss, kissing on the forehead')
            part=REPLACE.sub('',pattern.sub('',part))
            part=re.sub(r'(?:两个人|她们|他们|两人|一起|共同|正在|要|吧|啊|一下)+$','',part)
            part=re.sub(r'^(?:的)?(?:脸颊|脸蛋|额头)(?:上)?','',part).strip(' ,，。')
        if part:
            kept.append(part)
    if relation:
        # Do not reintroduce the rejected action via the free-text translator.
        def rejected(part):
            value=REJECT.sub('',part)
            if previous and CRITIQUE.fullmatch(value):
                return True
            return value!=part and any(p.search(value) for _,p in SHARED_RE)
        kept=[part for part in kept if not rejected(part)]
    if relation=='相视而笑' and previous in ('双人 · 共撑一把伞','双人 · 牵手散步','双人 · 递花','双人 · 送礼物'):
        relation=previous
        kept.append('looking at each other and smiling')
    if (relation or previous)=='双人 · 击掌' and any(OVERHEAD.search(p) and not REJECT.match(p) for p in clauses):
        relation='双人 · 击掌'
        kept=[OVERHEAD.sub('',part).replace('高举手臂','') for part in kept]
        kept.append('high five overhead with arms raised high above their heads')
    return relation,'，'.join('both smiling' if p=='笑着' else p for p in kept if p)


def _cast_slot(text,names):
    match=re.search(r'([左右])(?:边|侧|方|面)|中间|中央|正中',text)
    if not match:
        return None
    if match[1]:
        return 0 if match[1]=='左' else len(names)-1
    if len(names)!=3:
        raise ValueError('这张图没有唯一的中间位置，请直接说角色名。')
    return 1


def resolve_followup(brief,prior):
    """Bind a short singular follow-up only after one unambiguous actor edit."""
    rows=(prior or {}).get('cast') or []
    if len(rows) not in (2,3):
        return brief
    match=re.match(r'^(?:然后|接着|再|请|帮我|这次|就|我想|能不能)*(只)?(?:让|给|把)?[她他](?!们)(?:的)?',brief.strip())
    if not match:
        return brief
    rest=brief.strip()[match.end():]
    if (not rest or re.search(r'[左右](?:边|侧|面)|中间|中央|一起|彼此|互相|对方|两人|三人|(?<!其)[他她]|递给|牵手|拥抱|亲吻|击掌',rest)
            or any(row[0].split(' · ')[-1] in rest for row in rows)):
        return brief
    names=[r[0] for r in rows]
    focus=prior.get('focusRole')
    if names.count(focus)!=1:
        raise ValueError('请说左边、中间还是右边，或直接说角色名。' if len(rows)==3
                         else '请说左边还是右边，或直接说角色名。')
    slots=('左边','中间','右边') if len(rows)==3 else ('左边','右边')
    return ('只让' if match[1] else '')+slots[names.index(focus)]+rest


def compose(folder,size,brief,parse,catalog,profiles,prior=None):
    if not brief.strip() or len(brief)>600:
        raise ValueError('请用 1–600 字描述画面 / Enter 1–600 characters')
    if prior and (prior.get('blueprint') or {}).get('duet_control'):
        from duet_control import replace_pair
        replacement = replace_pair(brief,prior,catalog,profiles)
        if replacement:
            return replacement
    # Separate explicitly addressed changes before the single-target parser
    # chooses one side. A transfer between people must stay one instruction.
    if prior and len(prior.get('cast',[])) in (2,3):
        brief=resolve_followup(brief,prior)
        clauses=[p.strip() for p in re.split('[，,；;。]',brief) if p.strip()]
        addressed=[re.match(r'^(?:请|让|把|给|再|然后|只)*([左右](?:边|侧|方|面)|中间|中央|正中)',p) for p in clauses]
        if (2<=len(clauses)<=4 and all(addressed) and len({m[1] for m in addressed})>=2
                and not re.search('递|交给|接过|相互|互相|一起|共用|牵手|击掌|交换|对调',brief)):
            current=prior
            for clause in clauses:
                current=compose(folder,size,clause,parse,catalog,profiles,current)
            current.pop('focusRole',None)
            return current
    previous=prior or {}
    excluded=[]
    terms={}
    def remove(match):
        excluded.append(match[1])
        return ''
    text=EXCLUSION.sub(remove,brief).strip(' ,，。；;')
    # Extract free-form negative exclusion clauses (e.g. 背景不要有电线杆 / 不要出现猫)
    kept_clauses=[]
    for clause in re.split(r'([,，。；;]+)',text):
        stripped=clause.strip()
        if not stripped or re.fullmatch(r'[,，。；;]+',stripped):
            continue
        m=CUSTOM_EXCLUSION.match(stripped)
        if m and not EXCLUSION_SKIP.search(stripped):
            noun=m.group(1).strip(' ,，。；;')
            if noun:
                translated=TERMS.get(noun)
                if not translated:
                    if re.search(r'[\u3400-\u9fff]',noun):
                        translated=infer(folder,size,noun)
                    else:
                        translated=noun
                if translated and re.search(r'[a-zA-Z]',translated):
                    terms[noun]=translated
                continue
        if stripped:
            kept_clauses.append(stripped)
    text='，'.join(kept_clauses).strip(' ,，。；;')
    text=re.sub(r'^(?:请)?(?:帮我|给我|我想要)?(?:生成|画)(?:一张|一幅|一个)','',text).strip()
    if not text and not prior:
        raise ValueError('请也描述想画的主体 / Describe the subject too')
    # Reconcile earlier exclusions against this turn only. Keep the Chinese noun
    # alongside its translation, as a later request can use different English.
    mentioned={value for key,value in EXCLUDE.items() if key in text}
    excluded=list(dict.fromkeys([*(k for k in previous.get('excluded',[]) if k in EXCLUDE and EXCLUDE[k] not in mentioned),*excluded]))
    old_terms=previous.get('customExclusionTerms',{})
    legacy=[value for value in previous.get('customExcluded',[]) if value not in old_terms.values()]
    folded=text.casefold()
    active={key:value for key,value in old_terms.items()
            if key.casefold() not in folded and value.casefold() not in folded}
    active.update(terms)
    custom_excluded=list(dict.fromkeys([*(v for v in legacy if v.casefold() not in folded),*active.values()]))
    negatives=dict(excluded=excluded,customExcluded=custom_excluded,customExclusionTerms=active,
                   negativeExtra=', '.join(dict.fromkeys([*(EXCLUDE[k] for k in excluded),*custom_excluded])))
    aspect, is_avatar, text = extract_aspect(text)
    artist_tags = re.findall(r'@[a-z0-9_]+(?:\([a-z0-9_]+\))?', text, re.I)
    if artist_tags:
        text = re.sub(r'(?:用|使用|换成|改成|画风为?)?\s*@[a-z0-9_]+(?:\([a-z0-9_]+\))?(?:\s*[和与,，]\s*@[a-z0-9_]+(?:\([a-z0-9_]+\))?)*\s*(?:的)?(?:画风|风格)?', '', text, flags=re.I)
        text = re.sub(r'[，,、；;]{2,}', '，', text).strip(' ,，。；;')
    if not aspect and prior:
        aspect = prior.get('aspect', '')
    if not text and not is_avatar and not artist_tags and prior:
        result=dict(prior,aspect=aspect,**negatives)
        if prior.get('blueprint'):
            result['blueprint']=dict(prior['blueprint'],aspect=aspect)
        return result
    revised=revise_source((prior or {}).get('source',''),text,prior,catalog)
    updating=bool(prior and not revised)
    source=revised or text
    parsed=parse(source)
    duet=bool((updating and len(prior['cast'])==2) or len(parsed.get('cast',[]))==2)
    zoom_out=False
    if duet:
        if updating:
            # Positive continuity instructions should not cause a second prop.
            prop={'双人 · 共撑一把伞':'把伞','一起看书':'本书','双人 · 递花':'束花'}.get(prior['interaction'])
            if prop:
                source=re.sub(r'(?:保留|保持)(?:这|那|原来那|原来的一)?'+prop+r'(?:不变)?(?=[，,。；;]|$)','',source)
            zoom_out=bool(re.search(r'(?:镜头|画面)(?:再)?拉远(?:一点|些)?',source))
            if zoom_out:
                source=re.sub(r'(?:镜头|画面)(?:再)?拉远(?:一点|些)?','',source)
        source=re.sub(r'(?:两个人|她们|两人|他们)?(?:都)?(?:转头)?(?:看着对方|互相看着|看向彼此|看向对方)(?:微)?笑','相视而笑',source)
        if source!=text and updating:
            parsed=parse(source)
        shared,rest=shared_request(source,prior['interaction'] if updating else '')
        if shared:
            parsed=parse(rest)
            parsed['interaction']=shared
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
    index=None
    if plan['cast'] and not parsed['cast']:
        target=choices.pop('角色',None)
        index=_cast_slot(source,names) if not parsed.get('interaction') else None
        if target:
            if index is not None and names[index]!=target:
                raise ValueError('名字和站位不一致，请直接说要改的角色名。')
            index=names.index(target)
        if updating and index is None and not parsed.get('interaction'):
            from pose_edit import ACTION_EN
            action=EDIT_PREFIX.sub('',source).strip()
            if action in ACTION_EN or action in ('双手抱胸','双手叉腰','双手比耶'):
                raise ValueError('请说左边、中间还是右边，或说「三人都」。' if len(names)==3
                                 else '请说左边还是右边，或说「两人都」。')
        for k in FIELDS[1:]:
            if k not in choices:
                continue
            if index is None and not re.search('都|两人|三人|一起|大家',source):
                if len(names)==3:
                    raise ValueError('请说左边、中间还是右边，或说「三人都」。')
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
    full=bool(re.search(r'全身|鞋子入镜|露出双脚|看到双脚|看到脚|画出双脚|把脚画|双脚入镜|脚也|从头到脚|full[- ]body',positive,re.I))
    if close and full:
        raise ValueError('请在特写和全身中选一个 / Choose close-up or full body')
    framing='full body, wide shot, head to toe, feet in frame' if full else ('upper body' if '半身' in positive else 'close-up') if close else ('close-up portrait, head and shoulders, centered face' if is_avatar else '')
    if '正面全身' in source:
        framing='front view, '+framing
    if not close and not full and not is_avatar and not framing and (not updating or FULL_BODY_POSE.search(positive)) and (
            FULL_BODY_POSE.search(positive) or parsed.get('interaction') == '双人 · 牵手奔跑'):
        framing='full body, wide shot, feet in frame'
    if zoom_out and not framing:
        framing='medium shot, waist up, room above heads'
    if prior and not framing and (updating or prior.get('framing','').startswith('close-up portrait')):
        framing=prior.get('framing','full body, feet in frame' if re.search('full body',prior['text'],re.I) else '')
    if parsed['interaction']:
        plan['interaction']=parsed['interaction']
        if len(plan['cast'])==2:
            plan['regional']=plan['interaction'] not in JOINT_ACTIONS
        for row in plan['cast']:
            row[1]=''
    elif len(names)>1 and not close:
        for key,pattern in [('并肩散步','并肩走|并肩散步|一起散步'),('一起奔跑','一起奔跑|一起跑步')]:
            if re.search(pattern,positive) and not re.search('左边|右边|左侧|右侧',positive):
                plan.update(interaction=key,regional=False)
                break
    raw=parsed['text']
    cast_roles=[r[0] for r in plan['cast']] if plan['cast'] else []
    if len(plan['cast'])==2:
        # Do not split novel shared activities or two-character relational clauses into isolated regions.
        # Keep the original layout for named individual poses and explicit sides.
        joint=(joint_description(raw) or (not INDEPENDENT.search(raw) and _mentions_multiple_roles(raw,cast_roles,catalog,profiles))) and not any(row[1] for row in plan['cast'])
        if plan['interaction'] in JOINT_ACTIONS or joint:
            plan['regional']=False
        if updating and not parsed['interaction']:
            if re.search(r'^(?:改为|改成|换成|让|她们|他们|两人|两个人)*(?:各自|分别|各看各)',positive):
                plan.update(interaction='各自动作',regional=True)
            elif joint and re.search('改为|改成|换成',source):
                plan['interaction']='各自动作'
    if updating:
        raw=re.sub(r'^(?:让)?(?:[左右](?:边|侧|方|面)|中间|中央|正中)(?:的)?(?:那个人|人|角色|女孩|她)?','',raw)
        if index is not None and raw.strip() in ('也','也要','也来','也让'):
            raw=''
    import qwen_bridge
    subject_details=dict(prior.get('subjectDetails',{})) if updating else {}
    if updating and plan['cast']:
        old_rows={row[0]:row for row in prior['cast']}
        shared_change=plan['interaction']!=prior['interaction'] and plan['interaction']!='各自动作'
        for row in plan['cast']:
            role=row[0]
            changed={k for i,k in enumerate(FIELDS[1:],1) if row[i]!=old_rows[role][i]}
            if shared_change:
                changed.add('动作')
            if changed and role in subject_details:
                subject_details[role]=qwen_bridge.merge_detail(subject_details[role],replace=changed)
    layers=None
    if installed(folder,size) and raw.strip():
        cjk_count=len(re.findall(r'[\u3400-\u9fff]',raw))
        if not updating and len(plan['cast'])>=2 and cjk_count>=4 and (
                plan['interaction'] not in JOINT_ACTIONS or plan['interaction']=='双人 · 亲吻'
                or CLOTHES.search(source) or '穿' in source):
            mapping,replacements=_role_alias_map(cast_roles,catalog,profiles)
            # Use original Chinese `source` (not stripped `raw`) so Qwen sees which details belong to which character
            token_text=source
            used_tokens={}
            if not any(re.search(r'\b'+tok+r'\b',token_text,re.I) for tok in mapping):
                for key,token in replacements:
                    expr=re.escape(key)
                    if key.isascii():
                        expr=r'(?<![a-z0-9])'+expr+r'(?![a-z0-9])'
                    updated,n=re.subn(expr,token,token_text,flags=re.I)
                    if n:
                        token_text=updated
                        used_tokens[token]=mapping[token]
            active_tokens=[tok for tok in ('Alice','Bella','Cara','Diana') if tok in mapping][:len(plan['cast'])]
            if active_tokens and used_tokens:
                try:
                    decomp=qwen_bridge.sanitize_decomp(source, qwen_bridge.decompose_group(folder,size,token_text,active_tokens))
                    rev_role={tok:role for role,tok in zip(cast_roles,('Alice','Bella','Cara','Diana'))}
                    layers={}
                    if decomp['scene'] and '场景' not in plan['choices']:
                        layers['场景']=decomp['scene']
                    if decomp.get('lighting'):
                        layers['光线']=decomp['lighting']
                    inter=decomp['interaction']
                    if inter:
                        for tok,tag in mapping.items():
                            inter=re.sub(r'\b'+tok+r'\b',lambda _,t=tag:t.title(),inter,flags=re.I)
                    for tok,val in decomp['subjects'].items():
                        if not val:
                            continue
                        for other_tok,other_tag in mapping.items():
                            val=re.sub(r'\b'+other_tok+r'\b',lambda _,t=other_tag:t.title(),val,flags=re.I)
                        role=rev_role.get(tok)
                        if role:
                            subject_details[role]=val
                    if plan['interaction'] in JOINT_ACTIONS:
                        # Keep clothing bound to its wearer even for a shared activity.
                        plan['regional']=False
                        if inter:
                            layers['互动']=inter
                        # Preserve explicit scene/sky/lighting phrases (e.g. 烟花夜空) that decompose_group may omit.
                        light_blob = ' '.join((layers.get('光线', ''), layers.get('场景', ''))).lower()
                        _light_cov = (
                            (('夕阳', '黄昏', '日落'), r'sunset|dusk|golden'),
                            (('逆光',), r'backligh|rim light'),
                            (('烟花',), r'firework'),
                            (('夜空', '星空'), r'night sky|starry'),
                            (('月光',), r'moonlight'),
                            (('飘雪', '下雪'), r'snow'),
                            (('细雨', '下雨'), r'rain'),
                            (('萤火虫',), r'firefl'),
                            (('霓虹',), r'neon'),
                            (('烛光',), r'candle'),
                        )
                        for term_zh, term_en in TERMS.items():
                            if term_zh in raw and term_en.lower() not in str(layers).lower():
                                if any(k in term_zh for k in ('烟花', '夜空', '星空', '夕阳', '逆光', '月光', '飘雪', '细雨', '萤火虫', '霓虹', '烛光')):
                                    covered = any(
                                        any(k in term_zh for k in keys) and re.search(pat, light_blob)
                                        for keys, pat in _light_cov
                                    )
                                    if covered:
                                        continue
                                    layers['光线'] = ', '.join(dict.fromkeys(filter(None, (layers.get('光线', ''), term_en))))
                                    light_blob += ' ' + term_en.lower()
                    elif inter and qwen_bridge.is_joint_interaction(inter):
                        layers['互动']=inter
                        plan['regional']=False
                    elif inter:
                        layers['互动']=inter
                        if len(plan['cast'])==2 and (all(mapping[t].lower() in inter.lower() for t in active_tokens)
                                or re.search(r'递给|递一|送给|接过|交给|帮.+戴|替.+戴',source)):
                            plan['regional']=False
                    elif len(plan['cast'])==3 and sum(1 for v in subject_details.values() if v)>=2:
                        # Use 3-person overlapping soft_regional_anchor instead of hard non-overlapping thirds.
                        plan['regional']=False
                    elif sum(1 for v in subject_details.values() if v)>=2:
                        plan['regional']=True
                    if not layers and not subject_details:
                        layers=None
                except ValueError as exc:
                    if '未能翻译' in str(exc):
                        raise
                    layers=None
        elif not updating and len(plan['cast'])==0 and cjk_count>=12:
            attr_hits=sum(1 for pat in (CLOTHES,POSE,PLACE,LIGHTING) if pat.search(raw))
            if attr_hits>=2:
                try:
                    decomp=qwen_bridge.sanitize_decomp(source, qwen_bridge.decompose_solo(folder,size,raw))
                    layers={}
                    if decomp['pose'] and '动作' not in plan['choices']:
                        layers['动作']=decomp['pose']
                    if decomp['outfit'] and '服装' not in plan['choices']:
                        layers['服装']=decomp['outfit']
                    if decomp['scene'] and '场景' not in plan['choices']:
                        layers['场景']=decomp['scene']
                    if decomp.get('lighting'):
                        layers['光线']=decomp['lighting']
                    if not layers:
                        layers=None
                except ValueError as exc:
                    if '未能翻译' in str(exc):
                        raise
                    layers=None
        elif updating and len(plan['cast'])>=2 and cjk_count>=2:
            target_idx=index
            if target_idx is None:
                for i,role in enumerate(cast_roles):
                    label=role.split(' · ')[-1]
                    short_name=label[-2:] if role.startswith('邦邦 · ') and len(label)==4 else label
                    if label in source or (len(short_name)>=2 and short_name in source):
                        target_idx=i
                        break
            if target_idx is not None:
                role=cast_roles[target_idx]
                # Translate the replacement only. The part before 换成 can be
                # a rejected garment, not a second garment to wear underneath.
                target_raw=re.sub(r'^[^，,。]+?(?:换成|改成|改为|换为|变成)', '',raw)
                from pose_edit import ACTION_EN
                cue=ACTION_EN.get(EDIT_PREFIX.sub('',target_raw).strip()) or residual(
                    folder,size,target_raw,cast_roles,catalog,profiles)
                if cue:
                    new_parts=qwen_bridge.subject_parts(cue)
                    row=plan['cast'][target_idx]
                    for i,key in enumerate(FIELDS[1:],1):
                        if key in new_parts and row[i]==prior['cast'][target_idx][i]:
                            row[i]=''
                    if '动作' in new_parts and not parsed.get('interaction'):
                        plan.update(interaction='各自动作',regional=True)
                    subject_details[role]=qwen_bridge.merge_detail(subject_details.get(role,''),cue)
                    layers=update_layers(folder,size,'',plan,prior,choices,cast_roles,catalog,profiles)
    if layers is None:
        layers=update_layers(folder,size,raw,plan,prior if updating else None,choices,cast_roles,catalog,profiles)
    if artist_tags:
        unique_artists = list(dict.fromkeys(artist_tags))[:2]
        plan['choices'].pop('画风', None)
        layers['画风'] = unique_artists[0] if len(unique_artists) == 1 else f'using artist {unique_artists[0]} and {unique_artists[1]}'
    if updating and ('场景' in choices or re.search('背景|场景|地点',text)) and layers.get('动作'):
        # The writer sometimes repeats the old location inside an action.
        old_scene=(prior.get('layers') or {}).get('场景','').lower()
        def remove_location(match):
            place=match[2].strip().lower()
            return match[1] if place and place in old_scene else match[0]
        layers['动作']=re.sub(r'\b(standing|walking|sitting) (?:on|in|at|by) (?:a |the )?([^,.;]+)',
                            remove_location,layers['动作'],flags=re.I)
    plan['layers']=layers
    plan['subjectDetails']=subject_details
    if updating and cast_roles and not parsed.get('interaction'):
        if index is not None:
            plan['focusRole']=cast_roles[index]
        elif (prior.get('focusRole') in cast_roles and not parsed.get('cast')
              and not re.search('她们|他们|一起|两人|三人|都|大家|所有人',source)
              and plan['cast']==prior['cast'] and subject_details==prior.get('subjectDetails',{})):
            plan['focusRole']=prior['focusRole']
    if source and not updating:
        qwen_bridge.rescue_missing_semantics(source, plan)
        layers = plan['layers']
    elif source and updating and any(k in source for k in ('烟花', '星空', '夜空', '逆光', '月光', '飘雪', '细雨', '樱花飘落')):
        qwen_bridge.rescue_missing_semantics(source, plan)
        layers = plan['layers']
    detail=', '.join(dict.fromkeys(v.strip(' .,;') for v in layers.values() if v and v.strip(' .,;')))
    if updating and not any(k in choices for k in ('场景','画风')) and (
        layers.get('场景') == (prior.get('layers') or {}).get('场景')
        and layers.get('光线') == (prior.get('layers') or {}).get('光线')
        and (plan['cast'] != prior.get('cast') or subject_details != (prior.get('subjectDetails') or {}))
    ):
        plan['_pose_only_revision'] = True
    if not detail and not framing and not plan['choices'] and not plan['cast'] and not any(subject_details.values()):
        raise ValueError('请描述要画的主体 / Describe a subject')
    combined_text='. '.join(filter(None,[framing.strip(' .'),detail.strip(' .')]))
    combined_text=re.sub(r'\.{2,}','.',combined_text).strip(' ,.')
    if any(v.rstrip().endswith('.') for v in layers.values()) and combined_text and not combined_text.endswith('.'):
        combined_text += '.'
    # A layered delta has no complete Chinese source. Reusing the old sentence
    # on the next edit would silently restore its old actions, scene or light.
    plan.update(text=combined_text,detail=detail,framing=framing,aspect=aspect,**negatives,
                source=source if not updating else '',
                location=plan['choices'].get('场景',''),engine=size)
    if revised and re.search('背景|场景|地点',text):
        found=re.search(r'(?:换成|改成|改为|变成)([^，,。]+)',text)
        if found:
            plan['location']=found[1]
    if len(plan['cast'])==2 and CONTACT_ZH.search(source) and not INDEPENDENT.search(source):
        plan['regional']=False
    if qwen_bridge.shared_table(plan) or qwen_bridge.independent_trio(plan) or qwen_bridge.shared_portrait(plan):
        plan['regional']=False
    elif updating and (prior.get('blueprint') or {}).get('layout') and plan['interaction']=='各自动作' and not layers.get('互动'):
        plan['regional']=True
    plan['blueprint']=qwen_bridge.build_blueprint(plan,catalog,profiles)
    from duet_control import annotate
    annotate(plan,plan['source'],prior,text)
    return plan
