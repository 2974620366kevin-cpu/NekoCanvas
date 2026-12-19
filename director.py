"""Local, reversible mapping of caption fragments to existing preset keys."""
import re

PERSON = ('角色', '动作', '表情', '服装')
SHORT = {
    '挥手':'挥手打招呼', '招手':'挥手打招呼', '比耶':'比剪刀手', '回眸':'转身回眸',
    '转圈':'轻快转圈', '弹吉他':'拨吉他弦', '唱歌':'手持话筒唱歌', '看书':'翻开书页',
    '微笑':'轻轻微笑', '眨眼':'俏皮眨眼', '害羞地笑':'腼腆浅笑', '托腮':'抬手托腮',
    '女仆装':'经典黑白', '巫女服':'白衣红袴巫女服', '牵手':'牵手散步', '一起撑伞':'共撑一把伞',
}
FRAME = {'正面全身':'front view, full body, feet visible', '全身照':'full body, feet visible',
         '半身照':'upper body', '脚下留空':'space below the feet', '看向镜头':'looking at viewer'}


def parse(text, catalog, profiles, pairs):
    lookup = {}
    def add(word, kind, value):
        if len(word) >= 2:
            lookup.setdefault(word.lower(), set()).add((kind, value))

    names = {tag: aliases for tag, _, aliases, _ in profiles}
    for kind in (*PERSON, '场景', '画风', '互动'):
        for value in (pairs if kind == '互动' else catalog[kind]):
            label = value.split(' · ')[-1]
            add(value, kind, value)
            add(label, kind, value)
            if kind == '角色':
                if value.startswith('邦邦 · ') and label in (
                    '丰川祥子','千早爱音','长崎素世','椎名立希','八幡海铃','三角初华','千早愛音'):
                    add(label[-2:], kind, value)
                tag = catalog[kind][value]
                for word in (tag, *names.get(tag, ())):
                    add(word, kind, value)
            else:
                for word, target in SHORT.items():
                    if target == label:
                        add(word, kind, value)
    for key, val in FRAME.items():
        add(key, '构图', val)

    def pattern(key):
        return (r'(?<![a-z0-9_])' if key[0].isascii() else '') + re.escape(key) + (
            r'(?![a-z0-9_])' if key[-1].isascii() else '')
    regex = re.compile('|'.join(map(pattern, sorted(lookup, key=len, reverse=True))), re.I)
    people, shared, sides, rest = {}, {}, {}, []
    current = None
    for clause in re.split(r'[,，。；;\n、]+', text):
        clause = clause.strip()
        if not clause:
            continue
        if re.search(r'不|别让|避免|排除|没有|禁止|\b(no|without|not)\b', clause, re.I):
            rest.append(clause)
            continue
        everyone = False
        last = 0
        for match in regex.finditer(clause):
            options = lookup[match.group().lower()]
            if len(options) != 1:
                return {'error':'名称有多种匹配，请用完整名称 / Ambiguous preset: '+match.group()}
            kind, value = next(iter(options))
            prefix = clause[last:match.start()].strip()
            last = match.end()
            if kind == '角色':
                everyone = False
                current = people.setdefault(value, {'角色':value})
                side = re.search(r'([左右])(?:边|侧|方)(?:是|的)?\s*[:：]?$', prefix)
                if side:
                    if value in sides and sides[value] != side[1]:
                        return {'error':'同一角色指定了两个位置 / Conflicting positions'}
                    sides[value] = side[1]
                    prefix = prefix[:side.start()]
            elif kind == '构图':
                rest.append(value)
            else:
                if len(people)>1 and re.search('两人|二人|一起|都|大家|三人|四人', prefix):
                    everyone = True
                    prefix = re.sub('两人|二人|一起|都|大家|三人|四人', '', prefix)
                if kind == '动作' and prefix.endswith(('左手','右手','双手')):
                    rest.append(prefix+match.group())
                    continue
                target = current if current and kind in PERSON else shared
                targets = people.values() if everyone and kind in PERSON else [target]
                for item in targets:
                    if item.get(kind, value) != value:
                        return {'error':'同一项有多个选择，请只保留一个 / Multiple choices: '+item[kind]+' · '+value}
                    item[kind] = value
            if prefix and not re.fullmatch(r'(?:和|与|还有|在|穿着?|身穿|正在|两人|一起|两个人|的|并|是|背景是|背景为|[:：])+', prefix):
                rest.append(prefix)
        if clause[last:].strip():
            rest.append(clause[last:].strip())
    if len(people)>4 or len(set(sides.values()))!=len(sides):
        return {'error':'最多四人，同一侧只能指定一人 / Check positions and group size'}
    interaction = shared.pop('互动', '')
    if interaction and len(people)!=2:
        return {'error':'双人互动需要写出两位角色 / Name both characters for a duet'}
    rows = []
    if len(people)>1:
        if any(k in shared for k in PERSON):
            return {'error':'请把服装、动作和表情写在对应人名后 / Write details after each name'}
        for name in sorted(people, key=lambda n: {'左':-1,'右':1}.get(sides.get(n),0)):
            rows.append([people[name].get(k,'') for k in PERSON])
    elif people:
        if any(k in shared and shared[k]!=v for k,v in current.items()):
            return {'error':'同一项有多个选择 / Multiple choices for one person'}
        shared.update(current)
    return dict(cast=rows, choices=shared, interaction=interaction, text=', '.join(rest))
