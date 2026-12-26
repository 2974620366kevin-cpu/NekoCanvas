"""Structured Qwen <-> Anima bridge: GBNF decomposition, scene blueprints, and closed-loop repair."""
from pathlib import Path
import re
import subprocess
import tempfile


NONE_VALUES = frozenset({'none', 'n/a', 'na', 'unspecified', 'empty', 'null', '-', 'nothing'})
JOINT_RE = re.compile(
    r'holding hands|hand in hand|high[- ]?five|hug|embrac|arm in arm|sharing|same book|same umbrella|'
    r'handing|passing|giving|scarf|leaning|facing each other|looking at each other|'
    r'kiss|patting|touching|back to back|together',
    re.I,
)
HAIR_COLORS = (
    'pale blue', 'light blue', 'blue', 'pink', 'light brown', 'brown',
    'black', 'blonde', 'silver', 'white', 'green', 'purple', 'lavender',
    'red', 'orange', 'gray', 'grey', 'indigo', 'auburn', 'violet', 'teal',
)
HAIR_CANON = {
    'pale blue': 'blue', 'light blue': 'blue', 'indigo': 'blue', 'teal': 'blue',
    'light brown': 'brown', 'auburn': 'brown',
    'lavender': 'purple', 'violet': 'purple',
    'grey': 'gray',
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
            '-c', '2048', '-n', str(int(max_tokens)), '-t', '6',
            '--temp', '0', '--seed', '17',
            '--no-conversation', '--no-display-prompt', '--no-warmup',
            '--no-escape', '--simple-io',
        ]
        proc = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW, timeout=100, stdin=subprocess.DEVNULL,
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


def decompose_group(folder, size, text, token_names):
    """Decompose a multi-character Chinese brief into per-subject and scene fields."""
    fields = ['Scene', 'Interaction', *token_names]
    system = (
        'Decompose the Chinese anime image brief into concise English visual phrases per line. '
        'Write none if a field is not mentioned. Never invent unmentioned clothes, props, poses, or backgrounds. '
        'Keep exact colors, left/right hands, props, and character roles.\n'
        'Example:\n'
        'User: Alice穿红裙子挥手，Bella穿白衬衫看书，雨后街道\n'
        'Scene: wet street after rain\n'
        'Interaction: none\n'
        'Alice: red dress, waving hand\n'
        'Bella: white shirt, reading a book'
    )
    out = run_grammar(folder, size, system, text, fields, max_chars=95, max_tokens=160)
    return {
        'scene': out.get('Scene', ''),
        'interaction': out.get('Interaction', ''),
        'subjects': {tok: out.get(tok, '') for tok in token_names},
    }


def decompose_solo(folder, size, text):
    """Decompose a compound solo Chinese brief into Pose, Outfit, and Scene."""
    fields = ['Pose', 'Outfit', 'Scene']
    system = (
        'Decompose the Chinese anime image brief into concise English visual phrases per line. '
        'Write none if a field is not mentioned. Never invent unmentioned clothes, props, poses, or backgrounds. '
        'Keep exact colors, left/right hands, props, and camera framing.\n'
        'Example:\n'
        'User: 穿白色连衣裙在海边微笑挥手，黄昏逆光\n'
        'Pose: smiling, waving hand\n'
        'Outfit: white dress\n'
        'Scene: beach at sunset, golden backlighting'
    )
    out = run_grammar(folder, size, system, text, fields, max_chars=95, max_tokens=120)
    return {
        'pose': out.get('Pose', ''),
        'outfit': out.get('Outfit', ''),
        'scene': out.get('Scene', ''),
    }


def is_joint_interaction(text):
    return bool(text and JOINT_RE.search(text))


def _extract_hair_color(features):
    lower = (features or '').lower()
    for color in HAIR_COLORS:
        if re.search(r'\b' + re.escape(color) + r'\b.*\bhair\b', lower):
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
_EXPR = re.compile(r'\b(?:smil\w*|laugh\w*|blush\w*|wink\w*|frown\w*|eyes (?:closed|shut)|closed eyes|tearful|serious|happy|shy|angry|expression)\b',re.I)
_POSE = re.compile(
    r'\b(?:read\w*|waving|wave|waves|holds?|holding|carrying|carry|walking|walks?|running|sitting|'
    r'seated|standing|drinking|sipping|eating|singing|playing|leaning|looking|gazing|reaching|giving|'
    r'offering|handing|receiving|passing|posing|raising|pointing|peace sign|hugging|jumping|folded arms|'
    r'open book|dancing|both hands|clasping|gripping|lifting|taking|stretching|other arm relaxed|'
    r'shoulders relaxed|resting chin|elbow on|arms crossed|hands on hips|relaxed posture|hand heart|'
    r'covering (?:her |his )?mouth)\b',re.I)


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
            if pose and free_pose and free_pose.lower() in pose.lower():
                pose=free_pose
            else:
                pose=_join_unique(pose,free_pose)
            pose=re.sub(r'\bholding (?:a )?(hot )?coffee\b(?! (?:cup|mug))',r'holding a cup of \1coffee',pose,flags=re.I)
            if pose and re.search(r'\b(?:reading a book|open book)\b', pose, re.I) and not re.search(r'\b(?:looking at viewer|looking away|looking down|eyes focused)\b', pose, re.I):
                pose = _join_unique(pose, 'eyes focused down on the open pages')
            if pose and re.search(r'\b(?:friendly wave|waving)\b', pose, re.I) and not re.search(r'\b(?:both hands|double|single raised hand|one open hand)\b', pose, re.I):
                pose = _join_unique(pose, 'single raised hand')
            subjects.append({
                'role': role,
                'tag': tag,
                'series': series,
                'features': features,
                'side': positions[idx],
                'outfit': _join_unique(_lookup_catalog_fragment(catalog,'服装',outfit),traits.get('服装')),
                'pose': pose,
                'expression': _join_unique(_lookup_catalog_fragment(catalog,'表情',expr),traits.get('表情')),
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
                s['pose'],
                s['extra'],
            ]
            region_prompts.append(_join_unique(*r_parts))

    has_distinct_details = len(subjects) >= 2 and sum(
        1 for s in subjects if s['extra'] or s['pose'] or s['outfit']
    ) >= 2
    regional = bool(plan.get('regional'))
    region_strength = (0.44 if has_distinct_details else 0.38) if regional else 0.38
    region_end = 0.78 if regional else 1.0

    # Build concise structural anchor for early denoising steps (0.0 -> anchor_end)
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
        if framing:
            anchor_parts.append(framing.strip(' .,;'))
        if layers.get('角度'):
            anchor_parts.append(layers['角度'].strip(' .,;'))
        if layout:
            anchor_parts.append(layout)
        if interaction_text:
            anchor_parts.append(interaction_text)
        for s in subjects:
            # Keep structural details concise: outfit, pose, extra props (skip long lighting prose)
            struct = _join_unique(s['outfit'], s['pose'], s['extra'])
            if struct:
                anchor_parts.append(f"{s['side']}: {struct}" if len(subjects) >= 2 else struct)
        if setting:
            # Keep first two core clauses so window/table/architecture stay stable on pose revisions
            short_setting = ', '.join(s.strip() for s in setting.split(',')[:2] if s.strip())
            if short_setting:
                anchor_parts.append(short_setting)
        if lighting:
            anchor_parts.append(lighting)
    anchor = _join_unique(*anchor_parts) if anchor_parts else ''
    anchor_end = 0.50 if plan.get('_pose_only_revision') else 0.45

    # Build structured audit checklist for blind Qwen-VL verification
    full_body = bool(
        re.search(r'\bfull[- ]body\b|feet in frame|feet visible', ' '.join((framing, plan.get('text', ''))), re.I)
        or interaction in ('并肩散步', '一起奔跑')
    )
    all_subject_text = ' '.join(
        ' '.join((s['outfit'], s['pose'], s['extra'])) for s in subjects
    )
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


def _observed_hair(line):
    """The first comma-delimited answer is hair. Later colors often describe clothes."""
    first=re.split('[,;]',line.lower(),maxsplit=1)[0].strip()
    if re.fullmatch(r'(?:long |short |pastel |dark |light )?(?:'+'|'.join(HAIR_COLORS)+')',first):
        first+=' hair'
    if _WEAR.search(first) or re.search(r'unknown|unclear|possibly|\bor\b',first):
        return ''
    return _extract_hair_color(first)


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
            right_obs,
            observation.get('observed_props') or '',
        )).lower()
        props_seen=str(observation.get('observed_props') or '').strip().lower()
        prop_confirmed=bool(props_seen and not re.search(r'unclear|unknown|not sure|cannot tell',props_seen))
        independent=(len(subs)==2 and blueprint.get('interaction')=='各自动作'
                     and not blueprint.get('interaction_text') and obs_people==2)
        for prop in expected_props:
            syn=r'\b(?:'+PROP_SYNONYMS.get(prop,re.escape(prop))+r')s?\b'
            owners=[s['side'] for s in subs if prop in s.get('props',[])]
            side=owners[0] if independent and len(owners)==1 else ''
            missing=not re.search(syn,prop_blob)
            wrong_side=False
            if side and left_obs and right_obs:
                here,there=(left_obs,right_obs) if side=='left' else (right_obs,left_obs)
                wrong_side=bool(re.search(syn,there) and not re.search(syn,here))
            if missing or wrong_side:
                # If the observer just omitted the item on one side, report
                # uncertainty. Do not redraw solely on that weak evidence.
                confirmed=prop_confirmed and (missing or bool(re.search(syn,props_seen)))
                if wrong_side and not any(re.search(PROP_SYNONYMS.get(other,other),here)
                                          for other in expected_props if other!=prop):
                    confirmed=False
                mismatches.append(dict(kind='prop',missed_prop=prop,side=side,confirmed=confirmed))
                who={'left':'左侧','right':'右侧'}.get(side,'')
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
            if side in ('left','right'):
                obj={'coffee':'cup of coffee','book':'open book'}.get(prop,prop)
                cue=f'(holding a {obj}:1.25)'
                anchor_boost.append(f'{side} person {cue}')
                regional_cues[side]=_join_unique(regional_cues.get(side),cue)
                region_strength=max(region_strength,0.5)
            else:
                anchor_boost.append(f'({prop}:1.25)')
            who={'left':'左侧','right':'右侧'}.get(side,'')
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
