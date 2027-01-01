"""Structured Qwen <-> Anima bridge: GBNF decomposition, scene blueprints, and closed-loop repair."""
from pathlib import Path
import re
import subprocess
import tempfile


NONE_VALUES = frozenset({'none', 'n/a', 'na', 'unspecified', 'empty', 'null', '-', 'nothing'})
JOINT_RE = re.compile(
    r'holding hands|hand in hand|high[- ]?five|hug|embrac|arm in arm|sharing|same book|same umbrella|'
    r'handing|passing|giving|scarf|leaning|facing each other|looking at each other|'
    r'kiss|patting|touching|back to back|clinking|toasting|head on.*shoulder|selfie|'
    r'dancing together|running together|together',
    re.I,
)
HAIR_COLORS = (
    'pale blue', 'light blue', 'mint-green', 'ash-gray', 'light brown',
    'blue', 'pink', 'brown', 'chestnut', 'black', 'blonde', 'blond',
    'silver', 'white', 'green', 'purple', 'lavender', 'red', 'orange',
    'gray', 'grey', 'indigo', 'auburn', 'violet', 'teal', 'turquoise',
    'burgundy', 'dark',
)
HAIR_CANON = {
    'pale blue': 'blue', 'light blue': 'blue', 'indigo': 'blue', 'teal': 'blue', 'turquoise': 'blue',
    'light brown': 'brown', 'auburn': 'brown', 'chestnut': 'brown',
    'mint-green': 'green', 'ash-gray': 'gray', 'grey': 'gray',
    'blond': 'blonde', 'dark': 'black',
    'lavender': 'purple', 'violet': 'purple',
}
OUTFIT_COLORS = ('white', 'navy', 'blue', 'red', 'black', 'pink', 'green', 'purple', 'yellow', 'gray', 'grey', 'brown')
PROP_PATTERNS = (
    ('umbrella', r'\bumbrella\b'),
    ('book', r'\bbooks?\b|\bpages?\b'),
    ('sunflower', r'\bsunflowers?\b'),
    ('bouquet', r'\bbouquet\b'),
    ('flower', r'\bflowers?\b|\bpetals?\b'),
    ('coffee', r'\bcoffee\b|\bmug\b'),
    ('teacup', r'\bteacup\b|\btea\b'),
    ('piano', r'\bpiano\b|\bkeys\b'),
    ('violin', r'\bviolin\b|\bfiddle\b'),
    ('cello', r'\bcello\b'),
    ('flute', r'\bflute\b'),
    ('guitar', r'\bguitar\b'),
    ('microphone', r'\bmicrophone\b|\bmic\b'),
    ('camera', r'\bcamera\b'),
    ('scarf', r'\bscarf\b'),
    ('fan', r'\bfolding fan\b|\bfan\b'),
    ('gift', r'\bgift\b|\bpresent\b'),
    ('cat', r'\bcat\b'),
    ('phone', r'\bphone\b|\bsmartphone\b'),
    ('letter', r'\bletter\b|\benvelope\b'),
)
PROP_SYNONYMS = {
    'umbrella': r'umbrella|parasol',
    'book': r'book|page|notebook|novel',
    'sunflower': r'sunflower|flower|bouquet|yellow flower',
    'bouquet': r'bouquet|flower|rose|petal',
    'flower': r'flower|bouquet|petal|blossom|sunflower',
    'coffee': r'coffee|cup|mug|drink|beverage|tea|teacup',
    'teacup': r'tea|cup|teacup|mug|saucer|drink',
    'piano': r'piano|keyboard|key',
    'violin': r'violin|bow|fiddle|instrument',
    'cello': r'cello|bow|instrument',
    'flute': r'flute|instrument',
    'guitar': r'guitar|instrument|string',
    'microphone': r'microphone|mic\b|sing',
    'camera': r'camera|photo',
    'scarf': r'scarf|muffler',
    'fan': r'fan\b',
    'gift': r'gift|present|box\b',
    'cat': r'cat\b|kitten',
    'phone': r'phone|smartphone|mobile',
    'letter': r'letter|envelope|paper',
}
PROP_ZH = {
    'umbrella': '雨伞', 'book': '书本', 'sunflower': '向日葵', 'bouquet': '花束',
    'flower': '花朵', 'coffee': '咖啡杯', 'teacup': '茶杯', 'piano': '钢琴',
    'violin': '小提琴', 'cello': '大提琴', 'flute': '长笛',
    'guitar': '吉他', 'microphone': '话筒', 'camera': '相机', 'scarf': '围巾',
    'fan': '折扇', 'gift': '礼物', 'cat': '猫咪', 'phone': '手机', 'letter': '信件',
}
COLOR_ZH = {
    'white': '白色', 'navy': '深蓝', 'blue': '蓝色', 'red': '红色',
    'black': '黑色', 'pink': '粉色', 'green': '绿色', 'purple': '紫色',
    'yellow': '黄色', 'gray': '灰色', 'grey': '灰色', 'brown': '棕色',
}
POSITIONS = {
    1: ('main',),
    2: ('left', 'right'),
    3: ('left', 'center', 'right'),
    4: ('far left', 'center left', 'center right', 'far right'),
}


def _normalize_value(value, clean_fn, refusal_re):
    text = clean_fn(value)
    if refusal_re.match(text):
        raise ValueError('本地助手未能翻译该描述，请换一种具体的画面表达 / Try rephrasing the scene description')
    if not text or text.lower().strip(' .') in NONE_VALUES:
        return ''
    return text


def run_grammar(folder, size, system, user, fields, max_chars=95, max_tokens=150):
    """Run llama-completion.exe constrained to exact Key: Value lines."""
    import local_writer as lw

    if size not in lw.MODELS:
        raise ValueError('Unknown model')
    if not user.strip() or len(user) > 600 or '<|' in user:
        raise ValueError('请使用 1–600 字的普通描述 / Enter 1–600 plain characters')
    folder = Path(folder)
    grammar = 'root ::= ' + ' "\\n" '.join(f'"{k}: " val' for k in fields) + f'\nval ::= [ -~]{{1,{int(max_chars)}}}\n'
    prompt = (
        f'<|im_start|>system\n{system}<|im_end|>\n'
        f'<|im_start|>user\n{user}<|im_end|>\n'
        '<|im_start|>assistant\n<think>\n\n</think>\n\n'
    )
    with tempfile.TemporaryDirectory() as tmp:
        pf = Path(tmp) / 'brief.txt'
        gf = Path(tmp) / 'schema.gbnf'
        pf.write_text(prompt, encoding='utf8')
        gf.write_text(grammar, encoding='utf8')
        cmd = [
            folder / 'llama-completion.exe', '-m', folder / (size + '.gguf'),
            '-f', pf, '--grammar-file', gf,
            '-c', '2048', '-n', str(int(max_tokens)), '-t', lw.cpu_threads(),
            '--temp', '0', '--seed', '17',
            '--no-conversation', '--no-display-prompt', '--no-warmup',
            '--no-escape', '--simple-io',
        ]
        proc = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW, timeout=150, stdin=subprocess.DEVNULL,
        )
        if proc.returncode:
            raise RuntimeError(
                f'CPU runtime failed ({proc.returncode}): ' + proc.stderr.decode('utf8', 'replace')[-250:]
            )
        raw = proc.stdout.decode('utf8', 'replace').strip().removesuffix('[end of text]').strip()
    parsed = {k: '' for k in fields}
    for line in raw.splitlines():
        key, sep, val = line.partition(':')
        key = key.strip()
        if sep and key in parsed:
            parsed[key] = _normalize_value(val, lw.clean_output, lw.REFUSAL)
    return parsed


_INTERACTION_VERB_RE = re.compile(
    r'facing each other|looking at each other|leaning on|handing|passing|giving|helping|'
    r'clinking|toasting|hugging|embracing|holding hands|high[- ]?five|back to back|'
    r'together|same |sharing|between them|each other|arm around|on .*shoulder|selfie',
    re.I,
)
_VERB_OBJECT_FIXES = (
    (re.compile(r'\bholding (?:a )?(grand )?piano\b', re.I), r'playing \1piano'),
    (re.compile(r'\bholding (?:a )?(?:cafe |wooden )?table\b', re.I), 'sitting at a table'),
    (re.compile(r'\bholding (?:a )?(?:bench|chair)\b', re.I), 'sitting on a bench'),
    (re.compile(r'\bholding (?:a )?bicycle\b', re.I), 'riding a bicycle'),
)


def _reconcile_lighting(source, text):
    """Drop contradictory English lighting/time phrases that conflict with the Chinese brief."""
    if not text:
        return ''
    src = source or ''
    out = text
    if re.search(r'黄昏|夕阳|日落|傍晚', src) and not re.search(r'白天|清晨|早晨|夜晚|深夜', src):
        out = re.sub(r',?\s*\b(?:bright daylight|daylight|midday sun|morning light|night sky|midnight)\b', '', out, flags=re.I)
    elif re.search(r'夜晚|夜空|星空|月光|深夜|晚上', src) and not re.search(r'白天|清晨|黄昏|夕阳', src):
        out = re.sub(r',?\s*\b(?:bright daylight|daylight|morning light|sunny day|afternoon sun)\b', '', out, flags=re.I)
    elif re.search(r'清晨|早晨|晨光', src) and not re.search(r'黄昏|夕阳|夜晚|深夜', src):
        out = re.sub(r',?\s*\b(?:sunset|dusk|night sky|midnight)\b', '', out, flags=re.I)
    out = re.sub(r',\s*,+', ', ', out).strip(' ,.;')
    return out


def _dedupe_lighting(text):
    """Collapse repeated sunset/backlighting synonyms while preserving distinct atmosphere cues."""
    if not text:
        return ''
    parts = [p.strip(' .,;') for p in re.split(r',\s*', text) if p.strip(' .,;')]
    out = []
    has_sunset = False
    has_backlight = False
    seen = set()
    for part in parts:
        low = part.lower()
        if low in seen:
            continue
        is_sunset = bool(re.search(r'\b(?:sunset|dusk|golden hour)\b', low))
        is_back = bool(re.search(r'\b(?:backligh\w*|rim light)\b', low))
        if is_sunset and is_back:
            if has_sunset and has_backlight:
                continue
            has_sunset = True
            has_backlight = True
        elif is_sunset and not is_back:
            if has_sunset:
                continue
            has_sunset = True
        elif is_back and not is_sunset:
            if has_backlight:
                continue
            has_backlight = True
        seen.add(low)
        out.append(part)
    return ', '.join(out)


def reconcile_lighting_layers(source, plan):
    """Reconcile lighting contradictions across existing plan layers."""
    if not source or not plan:
        return plan
    layers = plan.get('layers')
    if not layers:
        return plan
    for key in ('光线', '场景', 'other'):
        if layers.get(key):
            cleaned = _reconcile_lighting(source, layers[key])
            if key == '光线':
                cleaned = _dedupe_lighting(cleaned)
            if cleaned != layers[key]:
                layers[key] = cleaned
    return plan


def sanitize_decomp(source, decomp):
    """Post-align Qwen3.5-2B decomposition: fix impossible verbs, lighting clashes, and fake interactions."""
    if not decomp:
        return decomp
    out = dict(decomp)
    def fix_phrase(val):
        text = (val or '').strip()
        for pat, repl in _VERB_OBJECT_FIXES:
            text = pat.sub(repl, text)
        return _reconcile_lighting(source, text)

    if 'subjects' in out and isinstance(out['subjects'], dict):
        out['subjects'] = {k: fix_phrase(v) for k, v in out['subjects'].items()}
        for key,description in out['subjects'].items():
            if re.search(r'\bplaying (?:a |the )?guitar\b',description,re.I) and not re.search('弓奏|用弓|弓拉',source or ''):
                description=re.sub(r'\bdrawing (?:the |a )?bow\b','strumming the strings',description,flags=re.I)
            if re.search(r'\bplaying (?:a |the )?violin\b',description,re.I) and not re.search('拨弦|左撇子|左手持弓',source or ''):
                description=re.sub(r'\bboth hands on (?:the )?strings\b','left hand on neck, right hand drawing bow',description,flags=re.I)
            out['subjects'][key]=description
        src = source or ''
        wants_full = bool(re.search(r'全身|从头到脚|露出双脚|看到脚', src))
        wants_table = bool(re.search(r'桌|坐', src))
        for k, v in list(out['subjects'].items()):
            # Drop hallucinated hands-to-lips gestures from kiss prompts.
            v = re.sub(r',?\s*\bholding (?:(?:her|his) )?(?:(?:left|right) )?hand to [^,;]+lips\b', '', v, flags=re.I)
            if wants_full and not wants_table and re.search(r'亲吻|接吻|拥抱|相拥', src):
                v = re.sub(r',?\s*\bseated at (?:a |the )?(?:cafe |wooden )?table\b', '', v, flags=re.I)
                v = re.sub(r',?\s*\b(?:standing beside|at) (?:a |the )?(?:cafe |wooden )?table\b', '', v, flags=re.I)
            out['subjects'][k] = re.sub(r',\s*,+', ', ', v).strip(' ,.;')
        if re.search(r'(?:手捧|捧着|双手捧).{0,6}一束向日葵', src):
            for k, v in out['subjects'].items():
                if re.search(r'\bholding (?:a )?sunflower\b', v, re.I) and not re.search(r'\bbouquet\b', v, re.I):
                    out['subjects'][k] = re.sub(
                        r'\bholding (?:a )?sunflower\b',
                        'holding a bouquet of sunflowers with both hands', v, flags=re.I,
                    )
        elif re.search(r'一束向日葵', src):
            for k, v in out['subjects'].items():
                if re.search(r'\bsunflower\b', v, re.I) and not re.search(r'\bbouquet\b', v, re.I):
                    out['subjects'][k] = re.sub(r'\b(?:a )?sunflower\b', 'a bouquet of sunflowers', v, flags=re.I)
        if re.search(r'(?:手捧|捧着|双手捧).{0,6}一束花', src):
            for k, v in out['subjects'].items():
                if re.search(r'\bholding (?:a )?flowers?\b', v, re.I) and not re.search(r'\bbouquet\b', v, re.I):
                    out['subjects'][k] = re.sub(
                        r'\bholding (?:a )?flowers?\b',
                        'holding a bouquet of flowers with both hands', v, flags=re.I,
                    )
        if (len(out['subjects'])==2 and '背靠背' in source
                and re.search(r'(?:都|一起|同时)(?:转头|回头)?看(?:向|着)?镜头',source)
                and not re.search('不要|不看|别看',source)):
            for k,v in out['subjects'].items():
                parts=[part.strip() for part in v.split(',') if part.strip()
                       and not re.fullmatch(r'facing .+|(?:standing )?with (?:her |his )?back to (?:the )?camera|'
                                            r'(?:looking|gazing) (?:back )?(?:away|(?:away from |at |towards? )?(?:the )?(?:camera|viewer|lens))',part.strip(),re.I)]
                out['subjects'][k]=', '.join([*parts,'looking back at the viewer'])
    for k in ('scene', 'lighting', 'pose', 'outfit'):
        if k in out:
            val = fix_phrase(out[k])
            if k == 'scene':
                val = re.sub(
                    r'\b(?:intimate|romantic|sweet|tender)\s+(?:moment|scene|atmosphere)(?:\s+between\s+two\s+(?:characters|girls|people))?\b',
                    '', val, flags=re.I,
                )
                if re.search(r'全身|从头到脚|露出双脚|看到脚', source or '') and not re.search(r'桌|坐', source or ''):
                    if not re.search(r'咖啡馆|咖啡厅|茶室', source or ''):
                        val = re.sub(r',?\s*\b(?:cafe |wooden )?table(?:\s+beside\s+window)?\b', '', val, flags=re.I)
                    elif re.search(r'亲吻|接吻|拥抱|相拥', source or ''):
                        val = re.sub(r'\bcafe table\b', 'cafe interior', val, flags=re.I)
                val = re.sub(r',\s*,+', ', ', val).strip(' ,.;')
            if k == 'lighting':
                val = _dedupe_lighting(val)
            out[k] = val
    if 'interaction' in out and out['interaction']:
        inter = fix_phrase(out['interaction'])
        if inter and not is_joint_interaction(inter) and not _INTERACTION_VERB_RE.search(inter):
            inter = ''
        out['interaction'] = inter
    if (source and re.search(r'亲吻|接吻|吻在一起|亲在一起', source)
            and not out.get('interaction')):
        if re.search(r'额头', source):
            out['interaction'] = 'forehead kiss, standing close together, eyes closed'
        elif re.search(r'脸颊|脸蛋|亲脸|吻脸', source):
            out['interaction'] = 'cheek kiss, standing close together'
        else:
            out['interaction'] = 'standing close together, embracing and kissing on the lips, eyes closed'
    return out


def decompose_group(folder, size, text, token_names):
    """Decompose a multi-character Chinese brief into per-subject, scene, lighting, and interaction fields."""
    fields = ['Scene', 'Lighting', 'Interaction', *token_names]
    system = (
        'Decompose the Chinese anime image brief into concise English visual phrases per line. '
        'For actions, state concrete body orientation, arm/hand positions, held-object contact, and gaze direction. '
        'Use Interaction ONLY for shared physical contact or joint actions between characters; write none when characters do separate actions. '
        'Write none if Scene or Lighting is not mentioned; never invent tables, indoor lighting, abstract moods, or hands on lips. '
        'Write none if a field is not mentioned. Never invent unmentioned clothes, props, poses, or backgrounds. '
        'Keep exact colors, left/right hands, props, time of day, and character roles.\n'
        'Example 1 (separate actions):\n'
        'User: Alice穿红裙子拉小提琴，Bella穿白衬衫弹钢琴，音乐教室\n'
        'Scene: music room with grand piano\n'
        'Lighting: none\n'
        'Interaction: none\n'
        'Alice: red dress, playing violin, left hand on neck, right hand drawing bow\n'
        'Bella: white shirt, seated playing piano, both hands on keys\n'
        'Example 2 (joint contact):\n'
        'User: Alice穿白毛衣，Bella穿绿外套，两人在咖啡馆碰杯干杯，黄昏逆光\n'
        'Scene: cafe beside tall window\n'
        'Lighting: warm sunset backlighting\n'
        'Interaction: facing each other, clinking cups together in the center\n'
        'Alice: white sweater, raising a cup toward the center\n'
        'Bella: green jacket, raising a cup toward the center\n'
        'Example 3 (three people):\n'
        'User: 左边Alice穿米色毛衣端茶杯，中间Bella穿粉外套比耶，右边Cara穿黑夹克抱胸，窗边咖啡馆\n'
        'Scene: cafe table beside window\n'
        'Lighting: none\n'
        'Interaction: none\n'
        'Alice: beige sweater, holding a teacup\n'
        'Bella: pink jacket, making a peace sign with both hands\n'
        'Cara: black jacket, arms crossed over chest\n'
        'Example 4 (full-body close contact):\n'
        'User: Alice和Bella在夕阳海边亲吻，全身\n'
        'Scene: seaside beach at sunset\n'
        'Lighting: warm golden sunset light\n'
        'Interaction: standing close together from head to toe, embracing and kissing on the lips with eyes closed\n'
        'Alice: full body standing, leaning in to kiss Bella, eyes closed\n'
        'Bella: full body standing, embracing Alice and kissing on the lips, eyes closed'
    )
    out = run_grammar(folder, size, system, text, fields, max_chars=120, max_tokens=230)
    return sanitize_decomp(text, {
        'scene': out.get('Scene', ''),
        'lighting': out.get('Lighting', ''),
        'interaction': out.get('Interaction', ''),
        'subjects': {tok: out.get(tok, '') for tok in token_names},
    })


def decompose_solo(folder, size, text):
    """Decompose a compound solo Chinese brief into Pose, Outfit, Scene, and Lighting."""
    fields = ['Pose', 'Outfit', 'Scene', 'Lighting']
    system = (
        'Decompose the Chinese anime image brief into concise English visual phrases per line. '
        'For poses, state concrete body orientation, arm/hand positions, held-object contact, and gaze direction. '
        'Keep time of day and lighting strictly consistent (never mix dusk with daylight). '
        'Write none if a field is not mentioned. Never invent unmentioned clothes, props, poses, or backgrounds.\n'
        'Example 1:\n'
        'User: 穿白色连衣裙在海边黄昏跳起来\n'
        'Pose: dynamic mid-air jump, both feet off the ground, knees bent, arms raised\n'
        'Outfit: white dress\n'
        'Scene: seaside beach\n'
        'Lighting: warm golden sunset glow\n'
        'Example 2:\n'
        'User: 穿浅蓝裙子在雨后街道蹲着逗小黑猫，温柔微笑\n'
        'Pose: crouching low with knees bent, reaching one hand gently toward a small black cat, gentle smile\n'
        'Outfit: light blue dress\n'
        'Scene: wet cobblestone street after rain\n'
        'Lighting: none'
    )
    out = run_grammar(folder, size, system, text, fields, max_chars=120, max_tokens=170)
    return sanitize_decomp(text, {
        'pose': out.get('Pose', ''),
        'outfit': out.get('Outfit', ''),
        'scene': out.get('Scene', ''),
        'lighting': out.get('Lighting', ''),
    })


def is_joint_interaction(text):
    return bool(text and JOINT_RE.search(text))


_HAIR_CHUNK_RE = re.compile(
    r'\b(?:hair(?!\s*(?:clips?|pins?|ribbons?|ties?|band|ornaments?))|bob|twin\s*tails?|ponytail|braids?|bun)\b',
    re.I,
)


def _extract_hair_color(features):
    lower = (features or '').lower()
    if not lower:
        return ''
    for chunk in re.split(r'[,;]+', lower):
        part = chunk.strip()
        if not part or not _HAIR_CHUNK_RE.search(part):
            continue
        for color in sorted(HAIR_COLORS, key=len, reverse=True):
            if re.search(r'\b' + re.escape(color) + r'\b', part):
                return HAIR_CANON.get(color, color)
    return ''


def _extract_props(*texts):
    joined = ' '.join(t for t in texts if t).lower()
    found = []
    for name, pattern in PROP_PATTERNS:
        if re.search(pattern, joined):
            found.append(name)
    return found


def _extract_outfit_color(text):
    lower = (text or '').lower()
    for color in OUTFIT_COLORS:
        if re.search(r'\b' + color + r'\s+(?:maid\s+)?(?:dress|skirt|coat|uniform|kimono|sweater|hoodie|outfit|blouse|shirt|gown|cloak|suit|yukata|hakama|cardigan)\b', lower):
            return 'gray' if color == 'grey' else color
    return ''


def _lookup_catalog_fragment(catalog, group, key):
    if not key:
        return ''
    try:
        return catalog.get(group, {}).get(key, '')
    except Exception:
        return ''


def _role_meta(profiles):
    meta = {}
    for row in profiles or ():
        tag, series, _aliases, features = row
        meta[tag] = (series, features)
    return meta


def _escape_char_tag(tag, series):
    import anima_prompt as a
    return a.character_tag(tag, series)


def _count_tags_for(subjects):
    import anima_prompt as a
    tuples = [(s['tag'], s['series'], s['features']) for s in subjects if s.get('tag')]
    return a._count_tags(tuples)


def _join_unique(*parts):
    seen = set()
    out = []
    for part in parts:
        if not part:
            continue
        for item in re.split(r',\s*', str(part)):
            val = item.strip(' .,;')
            if val and val.lower() not in seen:
                seen.add(val.lower())
                out.append(val)
    return ', '.join(out)


# Older chats store free per-character descriptions as a single English
# phrase. Separate replaceable traits without asking the LLM to rewrite
# unchanged people, and keep unclassified details such as a hair clip.
_WEAR = re.compile(r'\b(?:shirt|t-shirt|blouse|sweater|cardigan|coat|hoodie|jacket|dress|gown|skirt|shorts|trousers|pants|uniform|suit|kimono|yukata|outfit|clothes|costume|vest|jeans|hakama|pinafore|sweatshirt|overalls|blazer|windbreaker|scarf)\b',re.I)
_EXPR = re.compile(r'\b(?:smil\w*|laugh\w*|blush\w*|wink\w*|frown\w*|eyes (?:closed|shut|open)|(?:closed|open) eyes|tearful|serious|happy|shy|angry|expression)\b',re.I)
_POSE = re.compile(
    r'\b(?:head bowed|head lowered|bowed head|hands$|(?:left|right) hand (?:on|drawing|strumming)|extending)\b|'
    r'\b(?:read\w*|waving|wave|waves|holds?|holding|carrying|carry|walking|walks?|running|sitting|'
    r'seated|standing|drinking|sipping|eating|singing|playing|leaning|looking|gazing|reaching|giving|'
    r'offering|handing|receiving|passing|posing|raising|pointing|peace sign|hugging|embracing|jumping|'
    r'folded arms|open book|dancing|both hands|clasping|clasped|gripping|lifting|taking|stretching|'
    r'tucking|brushing|kneeling|crouching|squatting|clinking|toasting|bowing|forming|covering|saluting|'
    r'resting|cupping|crossing|other arm relaxed|shoulders relaxed|resting chin|elbow on|arms crossed|'
    r'hands on hips|relaxed posture|hand heart|covering (?:her |his )?mouth)\b',re.I)
_COMPLEX_ACTION_RE = re.compile(
    r'jump|danc|hug|embrac|back to back|clink|toast|head on.*shoulder|high[- ]?five|'
    r'crouch|squat|kneel|violin|cello|flute|guitar|piano|looking back over|stretch|'
    r'selfie|sharing umbrella|running together|mid-air|'
    r'kiss|cheek kiss|forehead kiss|holding waist|princess carry|piggyback|touching foreheads|waltz',
    re.I,
)


def subject_parts(description):
    parts={}
    for chunk in re.split(r'[,;]+|\.\s+|\s+(?:and\s+)?(?=(?:holding|reading|waving|wearing|carrying|smiling|sipping|standing|reaching|sitting|drinking|blushing|looking)\b)',description,flags=re.I):
        chunk=chunk.strip(' .,;')
        if not chunk:
            continue
        key=('动作' if _POSE.search(chunk) else '服装' if _WEAR.search(chunk) else
             '表情' if _EXPR.search(chunk) else '其他')
        parts[key]=_join_unique(parts.get(key,''),chunk)
    return parts


def merge_detail(old, new='', replace=()):
    parts=subject_parts(old)
    for key in replace:
        parts.pop(key,None)
    for key,value in subject_parts(new).items():
        parts[key]=_join_unique(parts.get(key,''),value) if key=='其他' else value
    return _join_unique(*parts.values())


def independent_trio(plan):
    return (len(plan.get('cast',()))==3 and plan.get('interaction')=='各自动作'
            and not (plan.get('layers') or {}).get('互动'))


def shared_portrait(plan):
    """Use overlapping regions for two people posing together for the camera."""
    rows=plan.get('cast') or []
    if (len(rows)!=2 or plan.get('interaction')!='各自动作'
            or (plan.get('layers') or {}).get('互动')):
        return False
    details=plan.get('subjectDetails') or {}
    cues=[details.get(row[0],'') for row in rows]
    return (bool(re.search(r'\b(?:upper body|portrait|waist[- ]up|bust shot)\b',plan.get('framing') or '',re.I))
            and all(re.search(r'\b(?:facing (?:front|forward)|looking at (?:the )?(?:camera|viewer)|front view)\b',cue,re.I)
                    for cue in cues))


def shared_table(plan):
    """An uninterrupted surface helps two independent gestures read as one scene."""
    if len(plan.get('cast',[]))!=2 or plan.get('interaction')!='各自动作':
        return ''
    layers=plan.get('layers',{})
    if layers.get('互动'):
        return ''
    place=' '.join((plan.get('choices',{}).get('场景',''),layers.get('场景','')))
    cues=' '.join([plan.get('text',''),plan.get('framing',''),*plan.get('subjectDetails',{}).values()])
    if not re.search(r'咖啡馆|咖啡厅|图书馆|茶室|教室|餐厅|\bcaf[eé]\b|\bcoffee shop\b|\blibrary\b|\btea room\b|\bclassroom\b',place,re.I):
        return ''
    if re.search(r'\b(?:standing|walking|running|outside|separate|across|counter|full body|apart|facing each other)\b',cues,re.I):
        return ''
    if any(row[1] and not re.search('翻开书页|挥手|托腮|喝茶|咖啡|看书',row[1]) for row in plan['cast']):
        return ''
    if not re.search(r'\b(?:book|coffee|tea|cup|table|desk)\b',cues,re.I):
        return ''
    if re.search(r'咖啡馆|咖啡厅|\bcaf[eé]\b|\bcoffee shop\b',place,re.I):
        return 'sitting side by side at the same cafe table, one continuous tabletop in front of both people'
    return 'sitting side by side at the same wooden table, one continuous tabletop in front of both people'


def build_blueprint(plan, catalog, profiles):
    """Build a unified Scene Blueprint linking Qwen decomposition to Anima conditioning & audit."""
    choices = plan.get('choices') or {}
    layers = plan.get('layers') or {}
    cast = plan.get('cast') or []
    subject_details = plan.get('subjectDetails') or {}
    framing = plan.get('framing') or ''
    aspect = plan.get('aspect') or ''
    interaction = plan.get('interaction') or '各自动作'
    meta = _role_meta(profiles)

    setting = _join_unique(
        _lookup_catalog_fragment(catalog, '场景', choices.get('场景', '')),
        layers.get('场景', ''),
    )
    lighting = layers.get('光线', '').strip(' .,;')
    style = _join_unique(
        _lookup_catalog_fragment(catalog, '画风', choices.get('画风', '')),
        layers.get('画风', ''),
    )
    interaction_text = layers.get('互动', '').strip(' .,;')
    layout=shared_table(plan)
    if interaction and interaction != '各自动作':
        try:
            import anima_prompt as a
            focus = a.DUET_FOCUS.get(interaction) if len(cast) == 2 else None
            if focus:
                interaction_text = _join_unique(focus[0], interaction_text)
            elif a.INTERACTIONS.get(interaction):
                interaction_text = _join_unique(a.INTERACTIONS[interaction], interaction_text)
        except Exception:
            pass

    subjects = []
    if cast:
        positions = POSITIONS.get(len(cast), tuple(f'slot {i+1}' for i in range(len(cast))))
        for idx, row in enumerate(cast):
            role, action, expr, outfit = (list(row) + ['', '', '', ''])[:4]
            tag = _lookup_catalog_fragment(catalog, '角色', role)
            series, features = meta.get(tag, ('', ''))
            traits=subject_parts(subject_details.get(role) or '')
            # Keep the main and spatial prompts in sync. A long single-person
            # preset can overwhelm the second person's props when repeated.
            pose=_lookup_catalog_fragment(catalog,'动作',action)
            free_pose=traits.get('动作','')
            if (pose and free_pose and 'friendly wave' in pose.lower()
                    and not re.search(r'左手|右手', plan.get('source', '') or '')):
                free_pose = re.sub(r',?\s*\bwaving (?:(?:her |his )?(?:left|right) )?hand\b', '', free_pose, flags=re.I).strip(' ,')
            if pose and free_pose and free_pose.lower() in pose.lower():
                pose=free_pose
            else:
                pose=_join_unique(pose,free_pose)
            pose=re.sub(r'\bholding (?:a )?(hot )?coffee\b(?! (?:cup|mug))',r'holding a cup of \1coffee',pose,flags=re.I)
            expression=_join_unique(_lookup_catalog_fragment(catalog,'表情',expr),traits.get('表情'))
            if re.search(r'\b(?:closed eyes|eyes (?:closed|shut))\b',expression,re.I):
                pose=', '.join(v.strip() for v in pose.split(',') if not re.match(
                    r'\s*(?:eyes focused|looking (?!back\b)|gazing )',v,re.I))
            elif pose and re.search(r'\b(?:reading a book|open book)\b', pose, re.I) and not re.search(r'\b(?:looking at viewer|looking away|looking down|eyes focused)\b', pose, re.I):
                pose = _join_unique(pose, 'eyes focused down on the open pages')
            wave=bool(re.search(r'\b(?:friendly wave|waving)\b',pose,re.I))
            double_wave=bool(re.search(r'\b(?:both hands|two hands|double|both arms)\b',pose,re.I))
            if wave and double_wave and 'friendly wave' in pose.lower():
                pose=re.sub(r'raising one open hand in a friendly wave,? ?(?:other arm relaxed at the side)?',
                            '',pose,flags=re.I).strip(' ,')
            if wave and not double_wave and not re.search(r'\b(?:single raised hand|one open hand)\b', pose, re.I):
                pose = _join_unique(pose, 'single raised hand')
            if (len(cast) >= 3 and idx in (0, len(cast) - 1) and pose
                    and re.search(r'\b(?:friendly wave|waving)\b', pose, re.I)
                    and not re.search(r'\b(?:left hand|right hand|inside frame)\b', pose, re.I)):
                if not double_wave:
                    pose=pose.replace('raising one open hand in a friendly wave, other arm relaxed at the side',
                                      'single raised hand beside shoulder in a friendly wave, other arm hanging down')
                pose = _join_unique(pose, 'hand kept inside frame')
            subjects.append({
                'role': role,
                'tag': tag,
                'series': series,
                'features': features,
                'side': positions[idx],
                'outfit': _join_unique(_lookup_catalog_fragment(catalog,'服装',outfit),traits.get('服装')),
                'pose': pose,
                'expression': expression,
                'extra': traits.get('其他',''),
            })
    elif choices.get('角色'):
        role = choices['角色']
        tag = _lookup_catalog_fragment(catalog, '角色', role)
        series, features = meta.get(tag, ('', ''))
        outfit_txt = _join_unique(
            _lookup_catalog_fragment(catalog, '服装', choices.get('服装', '')),
            layers.get('服装', ''),
        )
        pose_txt = _join_unique(
            _lookup_catalog_fragment(catalog, '动作', choices.get('动作', '')),
            layers.get('动作', ''),
        )
        expr_txt = _join_unique(
            _lookup_catalog_fragment(catalog, '表情', choices.get('表情', '')),
            layers.get('表情', ''),
        )
        subjects.append({
            'role': role,
            'tag': tag,
            'series': series,
            'features': features,
            'side': 'main',
            'outfit': outfit_txt,
            'pose': pose_txt,
            'expression': expr_txt,
            'extra': (subject_details.get(role) or '').strip(' .,;'),
        })

    # Weight each action inside its own slot, never a shared interaction.
    # A small writer can describe both ends of a transfer while omitting its
    # Interaction line. Bind a unique giver and receiver to the same prop.
    if len(subjects)==3 and not interaction_text and interaction=='各自动作':
        givers=[s for s in subjects if re.search(r'\b(?:extending|offering|handing|passing|giving)\b',s['pose'],re.I)]
        takers=[s for s in subjects if re.search(r'\b(?:receiving|receive|accepting|accept)\b',s['pose'],re.I)]
        if len(givers)==len(takers)==1 and givers[0] is not takers[0]:
            sender,receiver=givers[0],takers[0]
            if all(re.search(r'\b(?:bouquet|roses?|flowers?)\b',s['pose'],re.I) for s in (sender,receiver)):
                interaction_text=(f"the {sender['side']} person hands a single bouquet to the "
                                  f"{receiver['side']} person, their hands meeting at the stems")
    trio_actions=independent_trio(plan) and not interaction_text and sum(bool(s['pose']) for s in subjects)>=2
    def slot_pose(s):
        pose=s['pose']
        return f'({pose}:1.15)' if trio_actions and pose and '(' not in pose else pose

    # Build enriched per-subject regional prompts for multi-person renders
    region_prompts = []
    if len(subjects) >= 2:
        for s in subjects:
            r_parts = [
                _escape_char_tag(s['tag'], s['series']) if s['tag'] else '',
                s['series'],
                s['features'],
                s['outfit'],
                s['expression'],
                slot_pose(s),
                s['extra'],
            ]
            region_prompts.append(_join_unique(*r_parts))

    has_distinct_details = len(subjects) >= 2 and sum(
        1 for s in subjects if s['extra'] or s['pose'] or s['outfit']
    ) >= 2
    regional = bool(plan.get('regional'))
    region_strength = (0.44 if has_distinct_details else 0.38) if regional else 0.38
    region_end = 0.78 if regional else 1.0
    soft_regions = bool(
        len(subjects) in (2, 3) and not regional and interaction == '各自动作'
        and not interaction_text and has_distinct_details
    )
    soft_region_strength = 0.48 if len(subjects) == 3 else 0.45
    soft_region_end = 0.58 if len(subjects) == 3 else 0.55

    all_subject_text = ' '.join(
        ' '.join((s['outfit'], s['pose'], s['extra'])) for s in subjects
    )
    action_blob = ' '.join((interaction_text, *(s['pose'] for s in subjects), *(s['extra'] for s in subjects), layers.get('other', ''), layers.get('动作', ''), plan.get('text', '')))
    complex_action = bool(_COMPLEX_ACTION_RE.search(action_blob))
    full_body = bool(
        re.search(r'\bfull[- ]body\b|feet in frame|feet visible|head to toe', ' '.join((framing, plan.get('text', ''))), re.I)
        or interaction in ('并肩散步', '一起奔跑', '双人 · 牵手奔跑')
        or re.search(r'\b(?:mid-air jump|crouching|squatting|kneeling)\b', action_blob, re.I)
    )

    # Build concise structural anchor for early denoising steps (0.0 -> anchor_end).
    # Front-load interaction_text right after character tags for Anima's 1D RoPE LLMAdapter,
    # and apply gentle post-adapter t5xxl emphasis (<=1.18) on complex action anchors only.
    anchor_parts = []
    if subjects or framing or interaction_text:
        anchor_parts.extend(['masterpiece, best quality, safe'])
        count_tags = _count_tags_for(subjects)
        if len(subjects) == 1:
            anchor_parts.extend(count_tags)
            anchor_parts.append('solo')
        elif len(subjects) >= 2:
            anchor_parts.extend(count_tags)
        for s in subjects:
            if s['tag']:
                anchor_parts.append(_escape_char_tag(s['tag'], s['series']))
        if full_body:
            anchor_parts.append('(full body, wide shot, head to toe, feet in frame:1.15)')
        if interaction_text:
            anchor_inter = interaction_text
            if (interaction == '双人 · 背靠背' and len(subjects) == 2
                    and all(re.search(r'\blooking back\b|\blooking at (?:the )?viewer\b', s['pose'] or '', re.I) for s in subjects)
                    and 'look directly at the viewer' not in anchor_inter.lower()):
                anchor_inter = _join_unique(anchor_inter, 'both turning heads to look directly at the viewer')
            if complex_action and '(' not in anchor_inter:
                anchor_parts.append(f'({anchor_inter}:1.18)')
            else:
                anchor_parts.append(anchor_inter)
        if framing:
            anchor_parts.append(framing.strip(' .,;'))
        if layers.get('角度'):
            anchor_parts.append(layers['角度'].strip(' .,;'))
        if layout:
            anchor_parts.append(layout)
        for s in subjects:
            pose_part = slot_pose(s)
            if (complex_action and not interaction_text and pose_part
                    and _COMPLEX_ACTION_RE.search(pose_part) and '(' not in pose_part):
                pose_part = f'({pose_part}:1.18)'
            # Keep structural details concise: outfit, pose, extra props (skip long lighting prose)
            struct = _join_unique(s['outfit'], pose_part, s['extra'])
            if struct:
                anchor_parts.append(f"{s['side']}: {struct}" if len(subjects) >= 2 else struct)
        if setting:
            # Keep first two core clauses so window/table/architecture stay stable on pose revisions
            short_setting = ', '.join(s.strip() for s in setting.split(',')[:2] if s.strip())
            if short_setting:
                anchor_parts.append(short_setting)
        if lighting:
            anchor_parts.append(lighting)
    # Repeated actions belong to separate people. Deduplicating comma fragments
    # across slots can remove the closing weight from a later person's pose.
    anchor = ', '.join(anchor_parts) if len(subjects)>1 else _join_unique(*anchor_parts)
    anchor_end = 0.55 if trio_actions or (full_body and interaction == '双人 · 亲吻') or (complex_action and len(subjects) >= 3) else (
        0.52 if complex_action else (0.50 if plan.get('_pose_only_revision') else 0.45)
    )

    # Build structured audit checklist for blind Qwen-VL verification
    props = _extract_props(all_subject_text, layers.get('other', ''), layers.get('道具', ''), interaction_text, layers.get('场景', ''))
    primary_outfit = subjects[0]['outfit'] if len(subjects) == 1 else ''
    if not primary_outfit and len(subjects) == 1:
        primary_outfit = layers.get('other', '')
    checklist_subjects = [
        {
            'side': s['side'],
            'hair_color': _extract_hair_color(s['features']),
            'outfit': s['outfit'],
            'pose': s['pose'],
            'props': _extract_props(s['outfit'], s['pose'], s['extra']),
        }
        for s in subjects
    ]

    return {
        'framing': framing,
        'aspect': aspect,
        'setting': setting,
        'lighting': lighting,
        'style': style,
        'interaction': interaction,
        'interaction_text': interaction_text,
        'layout': layout,
        'subjects': subjects,
        'anchor': anchor,
        'anchor_end': anchor_end,
        'region_prompts': region_prompts,
        'region_strength': region_strength,
        'region_end': region_end,
        'soft_regions': soft_regions,
        'soft_region_strength': soft_region_strength,
        'soft_region_end': soft_region_end,
        'checklist': {
            'people': len(subjects),
            'full_body': full_body,
            'setting': setting,
            'lighting': lighting,
            'outfit': primary_outfit,
            'props': props,
            'subjects': checklist_subjects,
        },
    }


_SEMANTIC_RESCUE_RULES = (
    # (zh_cue, layer_key, en_phrase, check_regex)
    ('透明雨伞', 'other', 'transparent umbrella', r'transparent\s+umbrella|clear\s+umbrella'),
    ('烟花夜空', '光线', 'colorful fireworks bursting in the night sky', r'fireworks?'),
    ('烟花', '光线', 'colorful fireworks in the night sky', r'fireworks?'),
    ('樱花树下', '场景', 'under blooming cherry blossom trees, falling sakura petals', r'cherry\s+blossom|sakura'),
    ('樱花树', '场景', 'blooming cherry blossom trees', r'cherry\s+blossom|sakura'),
    ('樱花飘落', '光线', 'falling cherry blossom petals', r'cherry\s+blossom|petals?'),
    ('樱花', '场景', 'blooming cherry blossoms, sakura petals', r'cherry\s+blossom|sakura'),
    ('星空', '光线', 'clear starry night sky', r'starry|stars?'),
    ('夜空', '光线', 'starry night sky', r'night\s+sky'),
    ('黄昏逆光', '光线', 'golden hour backlighting, warm rim light, sunset glow', r'backligh|rim\s+light|sunset'),
    ('夕阳逆光', '光线', 'golden hour backlighting, warm rim light, sunset glow', r'backligh|rim\s+light|sunset'),
    ('逆光', '光线', 'backlighting, luminous rim light', r'backligh|rim\s+light'),
    ('黄昏', '光线', 'warm golden sunset light', r'sunset|dusk|golden\s+hour'),
    ('夕阳', '光线', 'warm golden sunset light', r'sunset|dusk|golden\s+hour'),
    ('日落', '光线', 'warm golden sunset light', r'sunset|dusk|golden\s+hour'),
    ('清晨', '光线', 'soft morning sunlight', r'morning'),
    ('晨光', '光线', 'soft morning sunlight', r'morning'),
    ('月光', '光线', 'pale silver moonlight', r'moonlight'),
    ('飘雪', '光线', 'softly falling snow', r'snow'),
    ('下雪', '光线', 'softly falling snow', r'snow'),
    ('细雨', '光线', 'gentle falling rain', r'rain'),
    ('下雨', '光线', 'falling rain, wet surfaces', r'rain'),
    ('霓虹灯光', '光线', 'vivid neon lighting, colorful reflections', r'neon'),
    ('烛光', '光线', 'warm flickering candlelight', r'candle'),
    ('暖色灯光', '光线', 'warm golden indoor lighting', r'warm.*light'),
    ('暖黄色灯光', '光线', 'warm yellow indoor lighting', r'warm.*light|yellow.*light'),
    ('冷色调', '光线', 'cool blue color palette, crisp lighting', r'cool.*(?:tone|palette|light)'),
    ('仰视', '角度', 'low angle shot, looking up', r'low\s+angle|looking\s+up'),
    ('低角度', '角度', 'low angle shot', r'low\s+angle'),
    ('俯视', '角度', 'high angle shot, looking down', r'high\s+angle|from\s+above'),
    ('高角度', '角度', 'high angle shot', r'high\s+angle|from\s+above'),
    ('背影', '角度', 'from behind, back view', r'from\s+behind|back\s+view|back\s+to\s+viewer'),
    ('背对镜头', '角度', 'back to viewer, from behind', r'from\s+behind|back\s+view|back\s+to\s+viewer'),
    ('侧脸', '角度', 'profile view', r'profile\s+view|side\s+view'),
    ('不看镜头', '表情', 'looking away from viewer', r'looking\s+away'),
    ('看向窗外', '表情', 'looking out the window', r'out\s+the\s+window'),
    ('折扇', 'other', 'holding a folding fan', r'\bfan\b'),
    ('向日葵', 'other', 'sunflower', r'sunflower'),
    ('花束', 'other', 'bouquet of flowers', r'bouquet'),
    ('咖啡', 'other', 'cup of hot coffee', r'coffee|mug'),
    ('茶杯', 'other', 'teacup', r'teacup|\btea\b'),
    ('吉他', 'other', 'guitar', r'guitar'),
    ('钢琴', 'other', 'grand piano', r'piano'),
    ('相机', 'other', 'camera', r'camera'),
    ('围巾', 'other', 'scarf', r'scarf'),
    ('猫咪', 'other', 'cat', r'\bcat\b|kitten'),
    ('耳机', 'other', 'headphones', r'headphones?'),
    ('眼镜', 'other', 'eyeglasses', r'glasses|eyeglasses'),
    ('气球', 'other', 'balloon', r'balloon'),
)


def _clean_scene_text(text, multi=False):
    val = (text or '').strip(' .,;')
    if multi and val:
        val = re.sub(r'^(?:two|2|three|3|four|4)\s+(?:people|girls|boys|characters|friends)\s+(?:in|at|by|near|inside|outside)\s+', '', val, flags=re.I)
        val = re.sub(r'^(?:two|2|three|3|four|4)\s+(?:people|girls|boys)\s+', '', val, flags=re.I)
    return val.strip(' .,;')


def ground_actions(source, layers, multi):
    """Distinguish descriptions of a hairstyle or held prop from a new action."""
    # A global rewrite can transfer a prop or pose to the other person.
    if multi or re.search('两[人位个]|双人|多人|他们|她们|三[人位个]|左边.{0,60}右边',source):
        return
    hair = re.search(r'扎(?:着|了)?(?:一个)?(高|低)?马尾', source)
    static = hair and not re.search('(?:正在|抬手|双手|用手|把头发)[^，。；]{0,6}扎|扎起|梳理', source)
    bouquet = re.search(r'(?:捧|抱|拿|握|手持)[^，,。；;]{0,10}花束', source)
    holding = bouquet and not re.search('递|赠|送给|接过|献给|交给|交换',source)
    def clean(text):
        if static:
            style = {'高':'high ponytail','低':'low ponytail',None:'ponytail'}[hair[1]]
            text = re.sub(r'\btying (?:up )?(?:(?:her|his|own) )?hair(?: (?:up )?into (?:a )?(?:high |low )?ponytail)?\b',style,text,flags=re.I)
        if holding:
            verb = 'cradling' if bouquet[0].startswith('抱') else 'holding'
            text = re.sub(r'\b(?:giving|offering|handing over)\b(?=[^,.;]{0,32}\bbouquet\b)',verb,text,flags=re.I)
        return text
    for key in ('动作','服装','other','互动'):
        if layers.get(key):
            layers[key]=clean(layers[key])
    if (re.search('奔跑|跑着|跑步',source)
            and not re.search('停下|停止|不跑|不再?奔跑|跑步[机鞋服场道]',source)
            and not re.search(r'\b(?:run|runs|running|sprinting|jogging)\b',' '.join(map(str,layers.values())),re.I)):
        layers['动作']=_join_unique(layers.get('动作',''),'running mid-stride')


def rescue_missing_semantics(source, plan):
    """Ensure high-salience props, lighting, sky, and camera cues from Chinese source survive Qwen decomposition."""
    if not source or not plan:
        return plan
    # Strip negation clauses so excluded items are never resurrected.
    positive_src = re.sub(
        r'(?:不要再?|别再?|避免|去掉|禁止|不戴|不拿|没有|不含)[^，,。；;\n]{1,14}',
        '', source,
    )
    layers = dict(plan.get('layers') or {})
    multi = bool(plan.get('cast'))
    ground_actions(positive_src, layers, multi or bool((plan.get('choices') or {}).get('动作')))
    if layers.get('场景'):
        cleaned_scene = _clean_scene_text(layers['场景'], multi=multi)
        if cleaned_scene:
            layers['场景'] = cleaned_scene

    haystack_parts = [
        ' '.join(str(v) for v in layers.values()),
        ' '.join(str(v) for v in (plan.get('subjectDetails') or {}).values()),
        ' '.join(str(v) for v in (plan.get('choices') or {}).values()),
        plan.get('framing', ''),
    ]
    haystack = ' '.join(haystack_parts).lower()
    # Skip rescuing props that are already assigned via catalog preset fragments.
    if plan.get('cast'):
        haystack += ' ' + ' '.join(' '.join(str(c) for c in row) for row in plan['cast']).lower()

    changed = False
    for zh_cue, key, en_phrase, check_re in _SEMANTIC_RESCUE_RULES:
        if zh_cue not in positive_src:
            continue
        # Only rescue props for solo or when no per-person cast already captured it.
        if key == 'other' and multi and re.search(check_re, haystack, re.I):
            continue
        if re.search(check_re, haystack, re.I):
            continue
        # Guard: if Chinese source mentions umbrella alongside transparent umbrella, only add once.
        if zh_cue == '烟花' and '烟花夜空' in positive_src:
            continue
        if zh_cue == '夜空' and '烟花夜空' in positive_src:
            continue
        if zh_cue in ('樱花树', '樱花') and '樱花树下' in positive_src:
            continue
        if zh_cue == '樱花' and ('樱花树' in positive_src or '樱花飘落' in positive_src):
            continue
        if zh_cue in ('黄昏', '夕阳', '逆光') and ('黄昏逆光' in positive_src or '夕阳逆光' in positive_src):
            continue
        if key == 'other' and zh_cue in ('咖啡', '茶杯', '吉他', '钢琴', '相机', '围巾', '折扇') and multi:
            # Don't leak individual props to whole canvas in multi-person scenes.
            continue
        layers[key] = _join_unique(layers.get(key, ''), en_phrase)
        haystack += ' ' + en_phrase.lower()
        changed = True
    if changed or layers != (plan.get('layers') or {}):
        plan['layers'] = layers
    reconcile_lighting_layers(source, plan)
    return plan


def _observed_hair(line):
    """The first comma-delimited answer is hair. Later colors often describe clothes."""
    first=re.split('[,;]',line.lower(),maxsplit=1)[0].strip()
    if re.fullmatch(r'(?:long |short |pastel |dark |light )?(?:'+'|'.join(HAIR_COLORS)+')',first):
        first+=' hair'
    if _WEAR.search(first) or re.search(r'unknown|unclear|possibly|\bor\b',first):
        return ''
    return _extract_hair_color(first)


_GESTURES = (
    ('抱胸',r'arms? (?:are )?(?:crossed|folded)|(?:crossing|folding|folded) (?:her |his )?arms'),
    ('挥手',r'\bwav(?:e|ing)\b'),
    ('比耶',r'peace sign|v[- ]sign|victory sign'),
    ('比心',r'heart (?:shape|gesture)|hand heart'),
    ('托腮',r'chin (?:lightly )?(?:resting )?(?:on|in)|(?:resting|supporting).*?(?:chin|cheek)|hand (?:under|on).*?(?:chin|cheek)'),
    ('端杯',r'(?:holding|raising|sipping|lifting|gripping).*?\b(?:tea\s*cup|cup|mug|coffee|tea)\b'),
    ('拿书',r'(?:holding|reading).*?\bbook\b'),
)


def observed_gesture(text):
    if re.search(r'\b(?:unknown|unclear|not|no|hidden|obscured|maybe|cannot)\b',text,re.I):
        return ''
    matches=[name for name,pattern in _GESTURES if re.search(pattern,text,re.I)]
    return matches[0] if len(matches)==1 else ''


def audit_observation(blueprint, observation):
    """Compare a blind VLM observation against the structured blueprint checklist."""
    if not blueprint or not observation:
        return {'mismatches': [], 'problems': []}
    checklist = blueprint.get('checklist') or {}
    mismatches = []
    problems = []

    expected_people = int(checklist.get('people') or 0)
    obs_people = observation.get('people')
    if expected_people and obs_people is not None and obs_people != expected_people:
        mismatches.append({
            'kind': 'count',
            'expected': expected_people,
            'observed': obs_people,
            'confirmed': bool(observation.get('count_confirmed')),
        })
        problems.append('人数可能不符')

    if checklist.get('full_body') and observation.get('feet') == 'no':
        mismatches.append({
            'kind': 'crop',
            'expected': 'full_body',
            'observed': 'cropped',
            'confirmed': bool(observation.get('confirmed')),
        })
        problems.append('脚部可能被裁切')

    # Left/right character swap check for 2-person scenes
    subs = checklist.get('subjects') or []
    left_obs = (observation.get('left_obs') or '').lower()
    right_obs = (observation.get('right_obs') or '').lower()
    center_obs = (observation.get('center_obs') or '').lower()
    observed={'left':left_obs,'right':right_obs}
    if len(subs)==3:
        observed['center']=center_obs
    labels={'left':'左侧','center':'中间','right':'右侧'}
    independent=(len(subs) in (2,3) and obs_people==len(subs)
                 and blueprint.get('interaction')=='各自动作' and not blueprint.get('interaction_text'))
    # A small VLM can confuse neighbouring hands. Report explicit contradictions
    # for review without rerolling a whole scene based on a single observation.
    if independent and len(subs)==3 and all(observed.values()):
        for subject in subs:
            side=subject.get('side')
            expected=observed_gesture(subject.get('pose') or '')
            seen=observed_gesture(observed.get(side,''))
            if expected and seen and expected!=seen:
                problems.append(f'请核对{labels[side]}人物的动作，预期{expected}，看起来像{seen}')
        exp_hairs = [s.get('hair_color') or '' for s in subs]
        obs_hairs = [_observed_hair(observed[s.get('side', '')]) for s in subs]
        if (all(exp_hairs) and len(set(exp_hairs)) == 3 and all(obs_hairs)
                and sorted(obs_hairs) == sorted(exp_hairs) and obs_hairs != exp_hairs):
            problems.append('三人左右中站位可能互换，请核对')
    if len(subs) == 2 and left_obs and right_obs:
        lc = subs[0].get('hair_color') or ''
        rc = subs[1].get('hair_color') or ''
        if lc and rc and lc != rc:
            if _observed_hair(left_obs)==rc and _observed_hair(right_obs)==lc:
                mismatches.append({
                    'kind': 'swap',
                    'expected': f'{lc} left, {rc} right',
                    'observed': f'{rc} left, {lc} right',
                    'confirmed': True,
                })
                problems.append('人物左右位置可能互换')

    # Avoid reporting a gesture omission based on an empty or incomplete
    # answer. Only flag visible, conflicting actions for human review.
    if len(subs)==2 and left_obs and right_obs and not blueprint.get('interaction_text'):
        for subject,seen,label in zip(subs,(left_obs,right_obs),('左边','右边')):
            expected=(subject.get('pose') or '').lower()
            if (re.search(r'\bwav(?:e|ing)\b',expected)
                    and not re.search(r'\bwav|hand up|rais',seen)
                    and re.search(r'read|both hands|arms crossed',seen)):
                problems.append(f'请核对{label}人物是否挥手')
            if ('reading' in expected and 'book' in seen and
                    re.search(r'looking (?:away|at (?:the )?(?:viewer|camera))',seen)):
                problems.append(f'请核对{label}人物是否在看书')

    # Outfit color mismatch check (solo primary subject)
    expected_outfit = checklist.get('outfit') or ''
    obs_outfit = (observation.get('outfit') or '').lower()
    exp_color = _extract_outfit_color(expected_outfit)
    if exp_color and obs_outfit and exp_color not in obs_outfit:
        obs_color = next((c for c in OUTFIT_COLORS if re.search(r'\b' + c + r'\b', obs_outfit)), '')
        if obs_color:
            obs_color_canon = 'gray' if obs_color == 'grey' else obs_color
            if obs_color_canon != exp_color and not (exp_color == 'navy' and obs_color_canon == 'blue'):
                mismatches.append({
                    'kind': 'outfit',
                    'expected_color': exp_color,
                    'expected_outfit': f'{exp_color} dress' if 'dress' in expected_outfit.lower() else expected_outfit.split(',')[0].strip(),
                    'observed_color': obs_color_canon,
                    'observed_outfit': obs_outfit,
                    'confirmed': True,
                })
                problems.append(f'服装颜色可能偏差（期望{COLOR_ZH.get(exp_color, exp_color)}）')

    # Salient prop missing check
    expected_props = checklist.get('props') or []
    if expected_props:
        prop_blob = ' '.join((
            observation.get('action') or '',
            observation.get('outfit') or '',
            observation.get('setting') or '',
            left_obs,
            center_obs,
            right_obs,
            observation.get('observed_props') or '',
        )).lower()
        props_seen=str(observation.get('observed_props') or '').strip().lower()
        prop_confirmed=bool(props_seen and not re.search(r'unclear|unknown|not sure|cannot tell',props_seen))
        for prop in expected_props:
            syn=r'\b(?:'+PROP_SYNONYMS.get(prop,re.escape(prop))+r')s?\b'
            owners=[s['side'] for s in subs if prop in s.get('props',[])]
            side=owners[0] if independent and len(owners)==1 else ''
            missing=not re.search(syn,prop_blob)
            wrong_side=False
            if side in observed and all(observed.values()):
                here=observed[side]
                there=' '.join(v for k,v in observed.items() if k!=side)
                wrong_side=bool(re.search(syn,there) and not re.search(syn,here))
            if missing or wrong_side:
                # If the observer just omitted the item on one side, report
                # uncertainty. Do not redraw solely on that weak evidence.
                confirmed=prop_confirmed and (missing or bool(re.search(syn,props_seen)))
                if wrong_side and not any(re.search(PROP_SYNONYMS.get(other,other),here)
                                          for other in expected_props if other!=prop):
                    confirmed=False
                mismatches.append(dict(kind='prop',missed_prop=prop,side=side,confirmed=confirmed))
                who=labels.get(side,'')
                problems.append(f'请核对{who}道具 · {PROP_ZH.get(prop,prop)}')

    return {'mismatches': mismatches, 'problems': list(dict.fromkeys(problems))}


def build_repair_patch(blueprint, audit):
    """Turn confirmed audit mismatches into targeted ComfyUI conditioning & anchor repairs."""
    if not audit:
        return None
    confirmed = [m for m in (audit.get('mismatches') or []) if m.get('confirmed')]
    if not confirmed:
        return None

    anchor_boost = []
    regional_cues = {}
    negative_add = []
    summary_parts = []
    region_strength = (blueprint or {}).get('region_strength', 0.38)
    regional = None
    bump_seed = False

    for m in confirmed:
        kind = m.get('kind')
        if kind == 'count':
            exp = m['expected']
            bump_seed = True
            if exp == 1:
                anchor_boost.append('solo, single character focus')
                negative_add.extend(['2girls', '2boys', 'multiple people', 'extra people', 'crowd', 'bystanders'])
                regional = False
            else:
                anchor_boost.append(f'wide shot clearly showing exactly {exp} distinct people side by side')
                negative_add.extend(['solo', 'single person', 'extra people', 'cropped person'])
                region_strength = max(region_strength, 0.55)
            summary_parts.append('补画修正人数')
        elif kind == 'crop':
            bump_seed = True
            anchor_boost.append('wide shot, full body, feet fully visible, ground below shoes')
            negative_add.extend(['close-up', 'portrait crop', 'upper body', 'cut off feet'])
            regional = False
            summary_parts.append('补画全身构图')
        elif kind == 'swap':
            bump_seed = True
            regional = True
            region_strength = 0.55
            subs = (blueprint or {}).get('subjects') or []
            if len(subs) == 2:
                anchor_boost.append(f"left side: {subs[0].get('tag', '')}, right side: {subs[1].get('tag', '')}")
            summary_parts.append('修正人物左右站位')
        elif kind == 'outfit':
            exp_outfit = m.get('expected_outfit') or f"{m['expected_color']} outfit"
            anchor_boost.append(f'({exp_outfit}:1.25)')
            obs_color = m.get('observed_color')
            if obs_color:
                noun = 'dress' if 'dress' in exp_outfit.lower() else 'outfit'
                negative_add.append(f'{obs_color} {noun}')
            summary_parts.append('修正服装颜色')
        elif kind == 'prop':
            prop = m['missed_prop']
            side=m.get('side')
            if side in ('left','center','right'):
                obj={'coffee':'cup of coffee','book':'open book'}.get(prop,prop)
                cue=f'(holding a {obj}:1.25)'
                anchor_boost.append(f'{side} person {cue}')
                regional_cues[side]=_join_unique(regional_cues.get(side),cue)
                region_strength=max(region_strength,0.5)
            else:
                anchor_boost.append(f'({prop}:1.25)')
            who={'left':'左侧','center':'中间','right':'右侧'}.get(side,'')
            summary_parts.append(f"补齐{who}道具{PROP_ZH.get(prop, prop)}")

    return {
        'anchor_boost': ', '.join(dict.fromkeys(anchor_boost)),
        'anchor_end': 0.58,
        'regional_cues': regional_cues,
        'negative_add': ', '.join(dict.fromkeys(negative_add)),
        'region_strength': region_strength,
        'regional': regional,
        'bump_seed': bump_seed,
        'summary': '、'.join(dict.fromkeys(summary_parts)),
    }
