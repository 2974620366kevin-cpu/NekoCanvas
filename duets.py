"""Self-contained everyday duo scenes. Carry forward identities, never unrelated captions."""
import re

SCENES = {
    '牵手': (
        'holding hands, walking, two friends strolling together on a sunny park path. Their inside hands are clasped between them at hip height.',
        'holding hands, interlocked fingers. Two friends stand shoulder to shoulder in a park, one pair of joined hands clearly visible at the center of the picture.'),
    '击掌': (
        'high five, facing each other, smiling. Two teammates touch their raised open palms together above shoulder height in the middle of a gym.',
        'high five, side view of two teammates celebrating in a gym. Their raised palms meet flat against each other at eye level between their faces.'),
    '递花': (
        'giving flowers, facing each other. The friend on the left offers one small wrapped bouquet to the friend on the right. Both are holding the same bouquet in front of a flower shop.',
        'one shared bouquet, two friends in profile outside a flower shop. The giver on the left and the recipient on the right both grasp the stems of the same flowers at the center.'),
}
ACTIONS = {
    '牵手':r'牵(?:着)?手(?:散步|走路)?|手牵(?:着)?手|拉着手|手拉手|holdinghands',
    '击掌':r'击掌(?:庆祝)?|拍掌庆祝|highfive',
    '递花':r'递(?:给对方)?(?:一束)?花|送(?:给对方)?(?:一束)?花|givingflowers',
}
REMINDERS = {
    '牵手':'手没牵上', '击掌':'手掌没碰到', '递花':'没有接到花'
}
COMMON = r'请|画一张|帮我画|给|向|和|与|跟|还有|两个人|两人|她们|他们|双人|一起|互相|相互|面对面|并肩|让|改成|换成|正在|在|的|图|要|微笑|开心地|一个|画面|好朋友|朋友|and'


def plan(brief, prior, profiles, catalog):
    phrase = re.sub(r'[\s，。、,/！!：:]+','',brief).lower()
    previous = (prior or {}).get('duet')
    action = next((k for k,p in ACTIONS.items() if re.search(p,phrase)),None)
    reverse = phrase in ('送反了','递反了','送花的人反了','交换送花人')
    retry = previous in SCENES and (phrase in ('动作不对','互动不对','两个人各干各的','没互动','没有互动','还是不对',
                                               '再试一次','没碰到','没牵上','手没碰到','没有牵手',REMINDERS[previous])
                                     or (reverse and previous=='递花'))
    if len(phrase)>600 or (not retry and not action):
        return
    builtins={tag:words for tag,_,words,_ in profiles}
    names={}
    for name,tag in catalog['角色'].items():
        if tag not in builtins:
            continue
        label=name.split(' · ')[-1]
        keys=[label,tag,*builtins[tag]]
        if name.startswith('邦邦 · ') and len(label)==4:
            keys.append(label[-2:])
        for k in keys:
            if len(k)>1:
                names[k.lower().replace(' ','')]=name
    if retry:
        action=previous
        roles=[r[0] for r in prior['cast']]
        if reverse:
            roles.reverse()
    else:
        roles=[]
        def take(m):
            name=names[m[0]]
            if name not in roles:
                roles.append(name)
            return ''
        rest=re.sub('|'.join(map(re.escape,sorted(names,key=len,reverse=True))),take,phrase)
        rest=re.sub(ACTIONS[action],'',rest)
        if re.sub(COMMON,'',rest):
            return
        if not roles and prior:
            roles=[r[0] for r in prior['cast']]
    if len(roles)!=2 or any(catalog['角色'].get(k) not in builtins for k in roles):
        return
    variant=1-int(prior.get('variant',0)) if retry and not reverse else 0
    text=SCENES[action][variant]+' Both are fully dressed in casual jackets, both faces and arms visible in the same shot.'
    return dict(duet=action,variant=variant,feedback=bool(retry),choices={},
                cast=[[k,'','',''] for k in roles],interaction='双人 · '+('牵手散步' if action=='牵手' else action),
                text=text,regional=False,negativeExtra='split panel, divider, duplicated props, hands out of frame',
                excluded=[],source='',location='',engine='duet')
