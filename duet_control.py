"""Optional two-person chat guidance. Only built-in ComfyUI nodes are used."""
import re
from pathlib import Path
from tempfile import TemporaryDirectory

PATCH = 'anima_3dpose_outline_7000.safetensors'
SIDES = ('left', 'right')
COLORS = dict(zip('金红粉黑蓝银棕白紫绿', 'blonde red pink black blue silver brown white purple green'.split()))

# Disjoint two-person prop ownership rules (V22 M3b verified; NO headwear cross-suppression).
PROP_SPECS = {
    'bouquet': (
        r'花束|鲜花|捧花|玫瑰|向日葵|郁金香|薰衣草',
        'cradling a bouquet of flowers firmly in hands against her chest',
        'bouquet, flowers, roses, sunflowers, tulips, lavender, holding flowers, petals',
        'vase, flower vase, flowers in vase, potted flowers, flower pot, centerpiece, flowers on table',
    ),
    'cup': (
        r'茶杯|咖啡|红茶|绿茶|热茶|热可可|热牛奶|马克杯|奶茶|抹茶|杯',
        'holding a steaming cup with both hands lifted off the table',
        'cup, teacup, mug, coffee, tea, cocoa, saucer, drinking, holding cup',
        'cup on table, mug on table, resting on table',
    ),
    'book': (
        r'画册|素描本|笔记本|打开的书|杂志|小说|书',
        'holding an open book firmly with both hands against her chest',
        'book, open book, sketchbook, notebook, magazine, holding book, reading',
        'book on table, closed book on table',
    ),
    'cat': (
        r'白猫|黑猫|橘猫|三花猫|小猫|猫',
        'holding a fluffy cat gently in her arms against her chest',
        'cat, kitten, holding cat, animal, pet',
        'cat on table, cat on floor',
    ),
    'camera': (
        r'相机|照相机|胶片机',
        'holding a black camera up with both hands to take a photo',
        'camera, holding camera, taking photo',
        'camera on table',
    ),
    'guitar': (
        r'吉他',
        'playing one acoustic guitar against her torso, hands on strings',
        'guitar, acoustic guitar, electric guitar, playing guitar, instrument',
        'two guitars, guitar on floor, floating guitar',
    ),
    'violin': (
        r'小提琴|拉琴',
        'playing one violin with a bow resting on her shoulder',
        'violin, playing violin, violin bow, instrument',
        'two violins, floating violin, extra bow',
    ),
    'lantern': (
        r'(?:捧|提|拿|举).{0,12}灯笼',
        'holding a glowing paper lantern in front of her',
        'holding lantern, hand lantern',
        '',
    ),
    'fan': (
        r'折扇|扇子',
        'holding an open folding fan in front of her',
        'folding fan, hand fan, holding fan, fan',
        'fan on table',
    ),
    'letter': (
        r'信纸|信件|手写信|信封',
        'holding a paper letter/envelope with both hands',
        'letter, envelope, paper letter, holding letter',
        'letter on table',
    ),
    'teddy': (
        r'泰迪熊|玩偶|毛绒熊',
        'hugging a plush teddy bear against her chest with both hands',
        'teddy bear, plushie, stuffed toy, stuffed animal',
        'toy on table',
    ),
}


def _detect_wave_hand(clause):
    """Return anatomical arm ('right'/'left') explicitly tied to a waving verb."""
    wm = re.search(
        r'(?:举起|抬起|举着|挥动|挥着)(?:自己[的]?)?([左右])手|([左右])手[^，；。]{0,10}(?:挥手|挥舞|招手|举起|举手)',
        clause,
    )
    if not wm:
        return None
    return 'right' if (wm.group(1) or wm.group(2)) == '右' else 'left'


_NON_HELD = re.compile(
    r'咖啡[馆店厅色豆机壶桌]|咖啡屋|奶茶店|猫[耳眼爪尾咪]?发[箍夹饰]|猫[耳眼爪尾]|熊猫|猫咖|'
    r'图书馆|书[架柜店房包桌法签]|书写|读书室|笔记本电脑|相机包|吉他包|琴盒|'
    r'玫瑰(?:色|园|花?茶)|花束图案|花[园店田海墙]|杯[垫架]|奖杯|世界杯')
_HOLD = re.compile(r'抱|搂|捧|举|拿|持|握|提(?!琴)|端|擎|拎|翻阅|翻开|打开|阅读|看(?=书|小说|杂志)|读|喝|饮|品尝|弹|演奏|拉|用(?=.{0,6}相机)')


def _extract_props(clause):
    """Bind a prop only to an explicit action in its own clause."""
    found = set()
    for part in re.split(r'[，,。；;！？\n]', clause):
        if re.search('没有|没拿|并未|不抱|不拿|不喝|不捧|放下|放在|放到|桌上放|印着|图案|背景[是为]|背后有', part):
            continue
        part = _NON_HELD.sub(' ', part)
        for match in _HOLD.finditer(part):
            span = part[match.start():match.end()+16]
            for name, (pattern, *_) in PROP_SPECS.items():
                if re.search(pattern, span):
                    found.add(name)
        if re.search(r'(?:抱|捧|拿|手持)(?:着)?(?:一束)?花(?:朵)?(?:$|[，。]|在|并|微笑|看)',part):
            found.add('bouquet')
        if re.search(r'(?:喝|饮|品|捧|端)(?:着)?(?:一杯)?茶(?!壶|叶|几|馆)', part):
            found.add('cup')
    return found


def _dedup_terms(chunks):
    seen, out = set(), []
    for chunk in chunks:
        for tok in str(chunk or '').split(','):
            t = tok.strip()
            if t and t.lower() not in seen:
                seen.add(t.lower())
                out.append(t)
    return ', '.join(out)


class ControlRejected(RuntimeError):
    """The server rejected an optional control before enqueuing the image."""


def split_roles(text):
    # A person's anatomical right hand must never start a new screen region.
    marks = list(re.finditer(r'(?:画面)?([左右])(?:边|侧)(?:的)?', text))
    if len(marks) != 2 or marks[0][1] == marks[1][1]:
        return None
    roles = {}
    for i, m in enumerate(marks):
        end = marks[1].start() if i == 0 else None
        roles[m[1]] = text[m.end():end].strip('，。；; ')
    return roles['左'], roles['右']


def identify(text, count):
    if count not in (0, 2) or re.search('分屏|分镜|三人|三位|不要|不再|取消|背对|特写|躺|跪|蹲|背靠背|背影', text):
        return
    full = bool(re.search('全身|鞋子|靴子', text))
    is_seated = bool(re.search('坐着|坐在', text))
    if re.search('拥抱|相拥|环抱|抱在一起', text):
        if not is_seated and count == 2 and not re.search('伞|吉他|小提琴|接吻|亲吻|从背后|从身后', text):
            return dict(kind='hug', full=full)
        return
    roles = split_roles(text)
    if not roles:
        return
    if not is_seated:
        players = [i for i, s in enumerate(roles) if re.search('弹.{0,6}吉他|拉.{0,6}小提琴|演奏.{0,6}(?:吉他|小提琴)', s)]
        if len(players) == 1:
            player = players[0]
            other = roles[1-player]
            hand = _detect_wave_hand(other)
            if hand and not re.search('吉他|小提琴|双手', other):
                return dict(kind='guitar' if '吉他' in roles[player] else 'violin',
                            hand=hand, player=player, full=full)
    if re.search('亲吻|接吻|击掌|牵手|共撑|递给|递花|送给|送礼物|接过|交换|挥手|招手|单手|一只手|[左右]手', text):
        return
    left_props = _extract_props(roles[0])
    right_props = _extract_props(roles[1])
    # The current 3D template has one two-handed pose per side.
    if len(left_props)==len(right_props)==1 and left_props != right_props:
        return dict(
            kind='props',
            left_props=sorted(left_props),
            right_props=sorted(right_props),
            seated=bool(re.search('坐|桌旁|桌前|吧台|工作台', text)),
            full=full,
        )


def attributes(role):
    parts = []
    for color, english in COLORS.items():
        if re.search(color+'色?(?:长|短)?发(?!箍|带)', role):
            parts.append(english+' hair')
        if re.search(color+'色?发[箍带]', role):
            parts.append(english+' headband')
    for pattern, tag in [('眼镜','glasses'),('闭眼|闭着眼','closed eyes'),('睁眼','open eyes'),('微笑','smiling')]:
        if re.search(pattern, role):
            parts.append(tag)
    return ', '.join(parts)


def valid(spec, count):
    """Old or manually edited recipes may not have complete control data."""
    if not isinstance(spec, dict) or count not in (0,2):
        return False
    if spec.get('kind') == 'hug':
        return count == 2
    if spec.get('kind') == 'props':
        lp, rp = spec.get('left_props'), spec.get('right_props')
        cues, negs = spec.get('cues'), spec.get('neg_cues')
        return (
            isinstance(lp, list) and isinstance(rp, list) and len(lp)==len(rp)==1
            and all(isinstance(k, str) and k in PROP_SPECS for k in lp + rp)
            and not (set(lp) & set(rp))
            and isinstance(cues, list) and len(cues) == 2
            and all(isinstance(c, str) and 0 < len(c) <= 2048 for c in cues)
            and isinstance(negs, list) and len(negs) == 2
            and all(isinstance(n, str) and len(n) <= 2048 for n in negs)
        )
    cues = spec.get('cues')
    return (spec.get('kind') in ('violin','guitar') and spec.get('hand') in SIDES
            and type(spec.get('player')) is int and spec['player'] in (0,1)
            and isinstance(cues,list) and len(cues)==2
            and all(isinstance(c,str) and 0<len(c)<=2048 for c in cues))


def solo_pose(text):
    """Require explicit, different anatomical hands for a single frontal subject."""
    if re.search(r'不|别再|取消|去掉|禁止|没有|两人|两位|两个|双人|双手|多人|另一[人位]|她们|他们|[左右][边侧]|背影|背对|侧身|坐|蹲|跪|躺|特写|半身|跑|跳|分屏',text):
        return
    hands = list(re.finditer(r'([左右])手',text))
    if len(hands)!=2 or hands[0][1]==hands[1][1]:
        return
    actions = {}
    for m in hands:
        part = re.split(r'[，,。；;、]|[左右]手',text[m.end():],maxsplit=1)[0][:18]
        side = 'left' if m[1]=='左' else 'right'
        if re.search('挥手|招手|挥动|挥舞|打招呼',part) or text[:m.start()].endswith(('挥动','挥着')):
            actions[side]='wave'
        elif re.match(r'(?:轻轻|紧紧|小心地)?(?:抱|捧|拿|搂|持)',part):
            props = _extract_props(part)
            if props in ({'bouquet'},{'cat'}):
                actions[side]=next(iter(props))
    if len(actions)==2 and set(actions.values()) in ({'wave','cat'},{'wave','bouquet'}):
        hand = next(k for k,v in actions.items() if v=='wave')
        return dict(kind='solo',hand=hand,prop=next(v for v in actions.values() if v!='wave'),
                    detail=next((n for n in ('橘猫','白猫','黑猫','三花猫','郁金香','玫瑰','向日葵') if n in text),''),
                    eyes='睁眼' in text,hair=next((c for c in COLORS if re.search(c+'色?(?:长|短)?发(?!箍|带)',text)),''),
                    color=next((c for c in (*COLORS,'黄') if re.search(c+'色(?:的)?(?:郁金香|玫瑰|向日葵|花束)',text)),''),
                    full=bool(re.search('全身|鞋子|靴子|从头到脚',text)))


def solo_condition(spec, positive):
    hold = 'left' if spec['hand']=='right' else 'right'
    detail = str(spec.get('detail',''))
    if spec['prop']=='cat':
        obj = {'橘猫':'orange tabby cat','白猫':'white cat','黑猫':'black cat','三花猫':'calico cat'}.get(detail,'cat')
    else:
        flower = {'郁金香':'tulips','玫瑰':'roses','向日葵':'sunflowers'}.get(detail,'flowers')
        color = dict(COLORS,黄='yellow',金='golden').get(str(spec.get('color','')),'')
        obj = 'bouquet of '+(color+' '+flower).strip()
    hair = COLORS.get(str(spec.get('hair','')))
    article = 'an' if obj.startswith('orange') else 'a'
    parts = ['(front view, facing viewer, face clearly visible:1.25)',
             hair+' hair' if hair else '', 'open eyes' if spec.get('eyes') else '',
             f"cradling {article} {obj} against her chest with her {hold} arm, waving her open {spec['hand']} hand"]
    positive = re.sub(r'raising one open hand in a friendly wave, other arm relaxed at the side', '',positive,flags=re.I)
    return ', '.join(filter(None,parts))+'. '+positive.strip(' ,\n')


def valid_solo(spec):
    return (isinstance(spec,dict) and spec.get('kind')=='solo' and spec.get('hand') in SIDES
            and spec.get('prop') in ('cat','bouquet') and type(spec.get('full')) is bool)


def annotate(plan, text, prior=None, edit=''):
    bp = plan.get('blueprint')
    if not isinstance(bp, dict):
        return
    bp.pop('duet_control', None)
    bp.pop('solo_pose', None)
    cast = plan.get('cast') or []
    if not cast and len(bp.get('subjects') or [])<=1:
        single = solo_pose(text or edit)
        if not single and prior and not text and re.search('背景|场景|地点|光线|色调|画风',edit):
            saved = (prior.get('blueprint') or {}).get('solo_pose')
            if (valid_solo(saved) and not re.search('手|动作|抱|捧|拿|站|坐|跑|跳|躺|背对|换人|两人|双人|半身|特写',edit)
                    and plan.get('choices',{}).get('角色')==prior.get('choices',{}).get('角色')):
                single = dict(saved)
        if single:
            bp['solo_pose']=single
            return
    if not text and prior:
        saved = (prior.get('blueprint') or {}).get('duet_control')
        if (valid(saved,len(cast)) and prior.get('cast') == cast
                and prior.get('interaction') == plan.get('interaction')
                and prior.get('subjectDetails') == plan.get('subjectDetails')
                and re.search('背景|场景|地点|画风|光线|色调',edit)
                and not re.search('手|伞|动作|换位|拥抱|琴|吉他|花|杯|书|猫|相机|灯笼|扇|信|熊|闭眼|睁眼|坐|躺|回头',
                                  re.sub('樱花|花园|花海|花房|图书馆|书店|书房|咖啡馆|猫咖','',edit))
                and not _extract_props(edit)):
            bp['duet_control'] = dict(saved)
        return
    spec = identify(text, len(cast))
    if not spec:
        return
    if spec['kind'] == 'props':
        roles = split_roles(text)
        if cast and any(row[0].split(' · ')[-1] in roles[1-i] for i,row in enumerate(cast)):
            return
        prompts = bp.get('region_prompts') or []
        cues, neg_cues = [], []
        sides_props = (spec['left_props'], spec['right_props'])
        for i, role in enumerate(roles):
            own_p, other_p = sides_props[i], sides_props[1-i]
            detail = prompts[i] if len(prompts) == 2 else ''
            pos_list = [PROP_SPECS[k][1] for k in own_p]
            emph = f"({', '.join(pos_list)}:1.30)" if pos_list else ''
            cues.append(', '.join(filter(None, [detail, attributes(role), emph])))
            neg_parts = [PROP_SPECS[k][2] for k in other_p]
            for k in own_p:
                anti = PROP_SPECS[k][3]
                if anti and (k != 'cup' or re.search('离开桌面|双手捧', role)):
                    neg_parts.append(anti)
            neg_cues.append(_dedup_terms(neg_parts))
        spec['cues'] = cues
        spec['neg_cues'] = neg_cues
    elif spec['kind'] != 'hug':
        roles = split_roles(text)
        if cast and any(row[0].split(' · ')[-1] in roles[1-i] for i,row in enumerate(cast)):
            return
        prompts = bp.get('region_prompts') or []
        cues = []
        for i, role in enumerate(roles):
            detail = prompts[i] if len(prompts)==2 else ''
            if i == spec['player']:
                action = ('playing one acoustic guitar, hands on strings' if spec['kind']=='guitar'
                          else 'playing one violin with a bow, violin resting on shoulder')
            else:
                action = f"waving with her own {spec['hand']} hand, open palm"
            cues.append(', '.join(filter(None, [detail, attributes(role), action])))
        spec['cues'] = cues
    bp['duet_control'] = spec


def replace_pair(brief, prior, catalog, profiles):
    """Handle two explicit short replacement actions without appending stale props."""
    from copy import deepcopy
    import qwen_bridge
    old = (prior.get('blueprint') or {}).get('duet_control')
    cast = prior.get('cast') or []
    if not valid(old,len(cast)) or old['kind'] != 'props' or prior.get('interaction') != '各自动作':
        return
    if (prior.get('customExcluded') or prior.get('excluded') or prior.get('negativeExtra')
            or any(not isinstance(row,list) or len(row)!=4 for row in cast)):
        return
    text = re.sub(r'^请?(?:改成|换成|改为|换为)?', '', brief.strip())
    roles = split_roles(text)
    if not roles or not re.match('^(?:画面)?[左右][边侧]',text):
        return
    # Longer descriptions, transfers and mixed edits still use the general writer.
    actions = {
        '抱猫':'holding a cat', '抱着猫':'holding a cat', '抱花':'holding a bouquet',
        '抱花束':'holding a bouquet', '捧花':'holding a bouquet', '喝茶':'drinking tea',
        '捧茶':'holding a cup of tea', '喝咖啡':'drinking coffee', '拿相机':'holding a camera',
        '举相机':'holding a camera', '捧书':'holding an open book', '看书':'reading a book',
    }
    if not all(r in actions for r in roles) or not identify(text,len(cast)):
        return
    plan = deepcopy(prior)
    plan.get('choices',{}).pop('动作',None)
    layers = plan.setdefault('layers',{})
    for key in ('动作','互动','other'):
        if key in layers:
            layers[key] = qwen_bridge.merge_detail(layers[key],replace=('动作',))
    details = plan.setdefault('subjectDetails',{})
    for i,row in enumerate(plan.get('cast') or []):
        row[1] = ''
        details[row[0]] = qwen_bridge.merge_detail(details.get(row[0],''),actions[roles[i]],replace=('动作',))
    layers['动作'] = f'on the left {actions[roles[0]]}, on the right {actions[roles[1]]}'
    detail = ', '.join(dict.fromkeys(v.strip(' .,;') for v in layers.values() if v and v.strip(' .,;')))
    plan.update(source='',detail=detail,text='. '.join(filter(None,[(plan.get('framing') or '').strip(' .'),detail])))
    plan.pop('focusRole',None)
    plan.pop('_pose_only_revision',None)
    plan['blueprint'] = qwen_bridge.build_blueprint(plan,catalog,profiles)
    annotate(plan,text)
    new = plan['blueprint'].get('duet_control')
    if new:
        new.update(seated=old.get('seated',False),full=old.get('full',False))
        return plan


def condition(spec, positive, negative):
    negative += ', split screen, diptych, vertical dividing line, panel border, separate frames, collage'
    if spec['kind'] == 'hug':
        return positive, negative, None
    regions = [re.sub(r'\bsolo,?\s*', '', t, flags=re.I) for t in spec['cues']]
    positive = re.sub(r'\b(?:solo|1girl),?\s*', '', positive, flags=re.I)
    if spec['kind'] == 'props':
        positive = '2girls, two people side by side in one continuous scene, shared background. ' + positive.rstrip(' .') + '.'
        all_props = set(spec['left_props']) | set(spec['right_props'])
        if 'guitar' in all_props:
            negative += ', two guitars, double neck guitar, fused instruments'
        if 'violin' in all_props:
            negative += ', two violins, fused violin, extra bow'
        return positive, negative, regions
    order = (1-spec['player'], spec['player'])
    binding = '. '.join(f'On the {SIDES[i]}, {regions[i]}' for i in order)
    positive = '2girls, two people side by side in one continuous scene, shared background. '+positive.rstrip(' .')+'. '+binding+'.'
    negative += ', two guitars, two violins, fused instruments, extra bow'
    return positive, negative, regions


def available(request):
    try:
        info = request('/object_info/ModelPatchLoader')
        names = info['ModelPatchLoader']['input']['required']['name'][0]
        if PATCH not in names:
            return False
        node = request('/object_info/AnimaLLLiteApply')['AnimaLLLiteApply']
        return {'model','model_patch','image','strength','start_percent','end_percent'} <= set(node['input']['required']) | set(node['input'].get('optional', {}))
    except (OSError, KeyError, ValueError, TypeError, IndexError, RuntimeError):
        return False


def attach(graph, spec, directory, root, uploader=None):
    from duet_mesh import render_scene_controls
    from duet_pose import control_plan
    images = render_scene_controls(control_plan(spec))
    def save(key):
        path = Path(directory)/(key+'.png')
        images[key].save(path)
        return uploader(path) if uploader else path.relative_to(root).as_posix()
    is_props = spec['kind'] == 'props'
    target = next(k for k in ('18','40','7') if k in graph)
    model = graph[target]['inputs']
    graph['620'] = dict(class_type='ModelPatchLoader', inputs=dict(name=PATCH))
    graph['621'] = dict(class_type='LoadImage', inputs=dict(image=save('mesh3d_outline')))
    graph['622'] = dict(class_type='AnimaLLLiteApply', inputs=dict(
        model=model['model'], model_patch=['620',0], image=['621',0],
        strength=.50 if is_props else .65, start_percent=0., end_percent=.45 if is_props else .60))
    model['model'] = ['622',0]
    if spec['kind'] in ('hug','solo'):
        return
    for i,side in enumerate(SIDES):
        load,mask = str(623+i*2), str(624+i*2)
        mask_key = ('mask_'+side+'_half') if is_props else ('mask_'+side)
        graph[load] = dict(class_type='LoadImage', inputs=dict(image=save(mask_key)))
        graph[mask] = dict(class_type='ImageToMask', inputs=dict(image=[load,0], channel='red'))
        graph[str(91+4*i)] = dict(class_type='ConditioningSetMask', inputs=dict(
            conditioning=[str(90+4*i),0], mask=[mask,0], strength=.55 if is_props else .45, set_cond_area='default'))
    if is_props:
        clip_src = graph.get('4', {}).get('inputs', {}).get('clip', ['2', 0])
        base_neg = graph.get('5', {}).get('inputs', {}).get('text', '')
        neg_ref = graph['7']['inputs']['negative']
        neg_cues = spec.get('neg_cues') or ['', '']
        for i in (0, 1):
            cue = (neg_cues[i] or '').strip()
            if not cue:
                continue
            enc, msk, tim, comb = (str(630 + i*4 + off) for off in range(4))
            mask_node = str(624 + i*2)
            txt = f'{cue}, {base_neg}' if base_neg else cue
            graph[enc] = dict(class_type='CLIPTextEncode', inputs=dict(clip=clip_src, text=txt))
            graph[msk] = dict(class_type='ConditioningSetMask', inputs=dict(
                conditioning=[enc, 0], mask=[mask_node, 0], strength=.55, set_cond_area='default'))
            graph[tim] = dict(class_type='ConditioningSetTimestepRange', inputs=dict(
                conditioning=[msk, 0], start=0., end=.42))
            graph[comb] = dict(class_type='ConditioningCombine', inputs=dict(
                conditioning_1=neg_ref, conditioning_2=[tim, 0]))
            neg_ref = [comb, 0]
        graph['7']['inputs']['negative'] = neg_ref


def render_optional(graph, spec, root, request, report, draw, uploader=None):
    from copy import deepcopy
    if not available(request):
        report('姿态组件不可用，继续使用文字构图。')
        return draw(graph)
    with TemporaryDirectory(prefix='duet-',dir=root) as folder:
        controlled = deepcopy(graph)
        try:
            attach(controlled, spec, folder, root, uploader=uploader)
        except (OSError, ImportError, ValueError, RuntimeError) as exc:
            report('姿态图准备失败，继续使用文字构图。'+str(exc))
        else:
            report('正在安排抱物和挥手姿态…' if spec['kind']=='solo' else '正在按两人的动作安排姿态…')
            try:
                return draw(controlled)
            except ControlRejected:
                # Never retry timeouts, errors after submission, or user cancellation.
                report('当前 ComfyUI 拒绝了姿态节点，改用文字构图。')
    return draw(graph)
