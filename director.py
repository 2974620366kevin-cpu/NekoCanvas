"""Local, reversible mapping of caption fragments to existing preset keys."""
import re

PERSON = ('角色', '动作', '表情', '服装')
SHORT = {
    '挥手':'挥手打招呼', '招手':'挥手打招呼', '比耶':'比剪刀手', '回眸':'转身回眸',
    '转圈':'轻快转圈', '弹吉他':'拨吉他弦', '唱歌':'手持话筒唱歌', '看书':'翻开书页',
    '弹琴':'弹钢琴', '喝茶':'端起茶杯', '鞠躬':'轻轻鞠躬', '拿花':'提着花束',
    '微笑':'轻轻微笑', '眨眼':'俏皮眨眼', '害羞地笑':'腼腆浅笑', '托腮':'抬手托腮',
    '大笑':'露齿笑', '开心笑':'笑弯了眼', '眯眼笑':'笑弯了眼', '抿嘴笑':'忍住笑意',
    '害羞微笑':'腼腆浅笑', '鼓腮':'鼓起脸颊', '流泪':'忍不住哭', '含泪':'泪光闪烁',
    '发呆':'若有所思', '皱眉':'不满',
    '女仆装':'经典黑白', '巫女服':'白衣红袴巫女服', '牵手':'牵手散步', '一起撑伞':'共撑一把伞',
    '水手服':'冬季水手服', '和服':'浅蓝紫藤振袖', '浴衣':'夏祭浴衣', '哥特礼服':'黑红哥特礼服',
    '洛丽塔':'甜系洛丽塔', '哥特洛丽塔':'哥特洛丽塔', '马面裙':'国风马面裙', '汉服':'深蓝袄裙',
    '演奏礼服':'蓝白演奏礼服', '侦探装':'复古侦探装', '打歌服':'偶像打歌服', '骑士装':'银甲骑士',
    '赛璐珞':'清爽动画赛璐珞', '水彩':'淡彩水彩', '水彩风':'淡彩水彩', '厚涂':'清新厚涂',
    '日系厚涂':'清新厚涂', '剧场版':'剧场版动画风', '电影感':'剧场版动画风', '胶片风':'复古胶片动画',
    '复古动画':'复古胶片动画', '绘本风':'童话绘本', '立绘风':'细线条角色立绘', '粉彩风':'梦幻粉彩',
    '漫画风':'黑白漫画', '柔光插画':'柔光日系插画',
    '甜美柔彩':'轻画风 · 甜美柔彩 (@mimoza)', '温馨萌系':'轻画风 · 温馨萌系 (@rimukoro)',
    '高级线条':'轻画风 · 高级线条 (@cogecha)', '清透光影':'轻画风 · 清透光影 (@ogipote)',
    '精致日系':'轻画风 · 精致日系 (@nayt_layt)', '通透赛璐珞':'轻画风 · 通透赛璐珞 (@na_tarapisu153)',
    '氛围厚涂':'轻画风 · 氛围厚涂 (@pottsness)', '华丽细节':'轻画风 · 华丽细节 (@ask)',
    '复古赛璐珞':'轻画风 · 复古赛璐珞 (@mitsumi)', '清透日系精修':'轻增强 · 清透日系精修',
}
NICKNAMES = {
    '波奇':'孤独摇滚 · 后藤一里', '一里':'孤独摇滚 · 后藤一里', '虹夏':'孤独摇滚 · 伊地知虹夏',
    '喜多':'孤独摇滚 · 喜多郁代', '初音':'动漫 · 初音未来', '千束':'莉可丽丝 · 锦木千束',
    '泷奈':'莉可丽丝 · 井之上泷奈', '海梦':'更衣人偶 · 喜多川海梦', '辉夜':'辉夜大小姐 · 四宫辉夜',
    '千花':'辉夜大小姐 · 藤原千花', '麻衣':'青春猪头少年 · 樱岛麻衣', '美琴':'超炮 · 御坂美琴',
    '雪乃':'春物 · 雪之下雪乃', '乐奈':'邦邦 · 要乐奈', '若麦':'邦邦 · 祐天寺若麦',
    '千反田':'京阿尼/冰菓 · 千反田爱瑠', '折木':'京阿尼/冰菓 · 折木奉太郎',
    '六花':'京阿尼/中二病 · 小鸟游六花', '久美子':'京阿尼/上低音号 · 黄前久美子',
    '丽奈':'京阿尼/上低音号 · 高坂丽奈',
}
OUTFIT_MODIFIER = re.compile(r'(?:浅|深|淡|暗|亮|纯|米|奶|银|金|粉|红|橙|黄|绿|青|蓝|紫|黑|白|灰|棕|咖|酒红|藏蓝|天蓝|墨绿|碎花|格纹|格子|条纹|蕾丝|丝绒|针织|牛仔|皮质|短款|长款|露肩|无袖|长袖|短袖)色?(?:的)?$')
CONNECTOR = re.compile(r'(?:和|与|还有|在|穿着?|身穿|正在|两人|一起|两个人|的|并|是|用|使用|采用|换用|套用|背景是|背景为|画风是|画风为|风格是|风格为|(?:请)?(?:把|将)?(?:背景|场景|地点|画风|风格)?(?:改成|换成|换到|切换到|换为|改为|变成|改到)|[:：])+')
REL_CONNECTOR = re.compile(r'(?:和|与|还有|跟|以及|两人|二人|一起|共同|正在|在|的|地|着|了|都|[:：\s])+')
INDEPENDENT_CLAUSE = re.compile(r'各自|各看各|各干各|分开|分别|单独|独自')
PARTICLE_TAIL = re.compile(r'(?:(?:的)?(?:画风|风格)|着|了|的|地|得|呢|吧|啊|呀|哦|吗)+')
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
                    if target == label or target == value:
                        add(word, kind, value)
    for nick, target in NICKNAMES.items():
        if target in catalog['角色'] and nick.lower() not in lookup:
            add(nick, '角色', target)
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
        matches = list(regex.finditer(clause))
        if matches:
            role_matches = []
            has_interaction = False
            has_side = False
            has_person_preset = False
            ambiguous = None
            for m in matches:
                opts = lookup[m.group().lower()]
                if len(opts) != 1:
                    ambiguous = m.group()
                    break
                k, v = next(iter(opts))
                if k == '角色':
                    role_matches.append((m, v))
                    prefix_check = clause[:m.start()].strip()
                    if re.search(r'(?:([左右])(?:边|侧|方)|(中间|中央|正中))(?:是|的)?\s*[:：]?$', prefix_check):
                        has_side = True
                elif k == '互动':
                    has_interaction = True
                elif k in ('服装', '动作', '表情'):
                    has_person_preset = True
            if (not ambiguous and len({v for _, v in role_matches}) >= 2
                    and not has_interaction and not has_side and not has_person_preset
                    and not INDEPENDENT_CLAUSE.search(clause)
                    and not re.search(r'(?:一起|共同|共用|合)(?:看|读|阅读|撑|拿|戴)', clause)):
                # Check whether meaningful relational text remains outside character names, scenes, styles, and connectors
                stripped_parts = []
                pos = 0
                for m in matches:
                    k, _ = next(iter(lookup[m.group().lower()]))
                    if k in ('角色', '场景', '画风'):
                        stripped_parts.append(clause[pos:m.start()])
                        pos = m.end()
                stripped_parts.append(clause[pos:])
                outside = REL_CONNECTOR.sub('', ''.join(stripped_parts)).strip()
                if outside:
                    for _, v in role_matches:
                        current = people.setdefault(v, {'角色': v})
                    for m in matches:
                        k, v = next(iter(lookup[m.group().lower()]))
                        if k in ('场景', '画风'):
                            if shared.get(k, v) != v:
                                return {'error':'同一项有多个选择，请只保留一个 / Multiple choices: '+shared[k]+' · '+v}
                            shared[k] = v
                    rest.append(clause)
                    continue
        everyone = False
        last = 0
        for match in matches:
            options = lookup[match.group().lower()]
            if len(options) != 1:
                return {'error':'名称有多种匹配，请用完整名称 / Ambiguous preset: '+match.group()}
            kind, value = next(iter(options))
            prefix = clause[last:match.start()].strip()
            last = match.end()
            if kind == '角色':
                everyone = False
                current = people.setdefault(value, {'角色':value})
                side = re.search(r'(?:([左右])(?:边|侧|方)|(中间|中央|正中))(?:是|的)?\s*[:：]?$', prefix)
                if side:
                    pos_key = side[1] or '中'
                    if value in sides and sides[value] != pos_key:
                        return {'error':'同一角色指定了两个位置 / Conflicting positions'}
                    sides[value] = pos_key
                    prefix = prefix[:side.start()]
            elif kind == '构图':
                rest.append(value)
            elif kind == '服装' and OUTFIT_MODIFIER.search(prefix):
                rest.append(prefix + match.group())
                continue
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
            if prefix and not CONNECTOR.fullmatch(prefix):
                rest.append(prefix)
        tail = clause[last:].strip()
        if tail and not PARTICLE_TAIL.fullmatch(tail):
            rest.append(tail)
    if len(people)>4 or len(set(sides.values()))!=len(sides):
        return {'error':'最多四人，同一侧只能指定一人 / Check positions and group size'}
    interaction = shared.pop('互动', '')
    if interaction and len(people)!=2:
        return {'error':'双人互动需要写出两位角色 / Name both characters for a duet'}
    rows = []
    if len(people)>1:
        if any(k in shared for k in PERSON):
            return {'error':'请把服装、动作和表情写在对应人名后 / Write details after each name'}
        for name in sorted(people, key=lambda n: {'左':-1,'中':0,'右':1}.get(sides.get(n),0)):
            rows.append([people[name].get(k,'') for k in PERSON])
    elif people:
        if any(k in shared and shared[k]!=v for k,v in current.items()):
            return {'error':'同一项有多个选择 / Multiple choices for one person'}
        shared.update(current)
    return dict(cast=rows, choices=shared, interaction=interaction, text=', '.join(rest))
