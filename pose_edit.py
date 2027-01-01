"""Local pose guides and bounded compositing for chat revisions."""
import re
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def crop_box(size,box):
    cx,cy,s=box
    x=max(0,min(cx-s//2,size[0]-s))
    y=max(0,min(cy-s//2,size[1]-s))
    return x,y,x+s,y+s


def palm_guide(im):
    """Align two separated upright silhouettes above their contact point."""
    a=np.array(im)
    s=im.width
    r,g,b=a.astype('int16').transpose(2,0,1)
    warm=(r>g+13)&(r>b+10)
    rows=[]
    for y in range(int(.78*s)):
        xs=np.flatnonzero(warm[y])
        if len(xs)<s*.034 or xs[0]<3 or xs[-1]>=s-3:
            continue
        i=int(np.argmax(np.diff(xs)))
        gap=xs[i+1]-xs[i]
        if gap>.055*s and min(i,len(xs)-i)>s*.012 and abs((xs[i+1]+xs[i])/2-s/2)<s*.22:
            rows.append((y,xs[0],xs[i],xs[i+1],xs[-1]))
        elif rows and y>rows[-1][0]+3:
            break
    if len(rows)<s*.09:
        raise ValueError('没能定位两只竖起的手掌，原图未改。')
    ys,left,lmid,rmid,right=np.array(rows).T
    if np.max(np.diff(ys))>s*.04:
        raise ValueError('手指轮廓不连续，原图未改。')
    gaps=rmid-lmid
    jumps=np.where(np.diff(gaps)<-s*.04)[0]
    k=int(jumps[0]) if len(jumps) else len(ys)-1
    if k<.08*s:
        raise ValueError('手掌方向不明确，请保留原图。')
    mid=round(float(np.median((lmid[:k]+rmid[:k])/2)))
    h=ys[k]
    # A compact silhouette prior: blend the fingertip width into the base
    # of the palm. Sample the skin and background from this crop only.
    top=int(ys[0])
    bottom=min(s-1,h+round(.235*s))
    half=int(.16*s)
    pad=max(5,int(.05*s))
    lo=max(0,int(min(left.min(),mid-half))-pad)
    hi=min(s-1,int(max(right.max(),mid+half))+pad)
    if mid-half<=lo or mid+half>=hi or top<pad*.4:
        raise ValueError('手掌被画面边缘截断，无法对齐。')
    mask=Image.new('L',im.size)
    ImageDraw.Draw(mask).rounded_rectangle((lo,max(0,top-pad),hi,bottom),radius=pad//2,fill=255)
    contour=np.array([.82,.59,.56])
    for y in range(max(0,top-pad),bottom):
        t=(y-top)/(bottom-top)
        skin=a[y,lo:hi][warm[y,lo:hi]]
        if t>.65 and len(skin)<half:
            raise ValueError('手掌被遮挡，无法可靠定位。')
        row=a[y].copy()
        width=int(half*np.interp(t,[0,.035,.42,.68,1],[.32,.55,.75,1,1]))
        for sign,edge in ((-1,lo),(1,hi)):
            dst=mid+sign*np.arange(abs(edge-mid))
            src=np.clip(edge-sign*np.arange(len(dst))%max(2,pad//3),0,s-1)
            row[dst]=a[y,src]
            if t<0:continue
            # Sample the interior of a finger, excluding the outline.
            ref=a[y,dst][warm[y,dst]]
            if len(ref)<4:ref=skin
            if not len(ref):continue
            tone=np.median(ref,axis=0)
            strip=np.tile(tone,(width,1))
            strip[:2]*=contour
            strip[-2:]*=contour
            strip[-5:-2]=np.minimum(255,tone*1.11)
            if t<.53:
                for j in (1,2,3):
                    q=int(width*(j/4+.035*np.sin(t*6)))
                    if t<(.39-.035*j):
                        strip[q:q+1]*=.81
            row[dst[:width]]=strip
            # Preserve visible thumbs below the new finger line.
            inner=dst[:int(width*.52)]
            if y>=h and len(inner):
                same=inner[warm[y,inner]]
                row[same]=a[y,same]
        blend=np.clip((t-.65)/.35,0,1)
        a[y]=row*(1-blend)+a[y]*blend
    return Image.fromarray(a),mask.filter(ImageFilter.GaussianBlur(max(1,s*.014)))


def region(image,box,kind,others=(),side=''):
    rect=crop_box(image.size,box)
    tile=image.crop(rect)
    cx,cy,s=box
    mask=Image.new('L',tile.size)
    if kind=='palms':
        tile,mask=palm_guide(tile)
    elif kind=='action':
        # Keep the feathered rounded mask strictly inside the target side so its
        # blur tapers naturally to 0 before reaching the untouched person (no razor seam).
        x,y=cx-rect[0],cy-rect[1]
        blur=max(8,round(.055*s))
        pad=blur*2
        left_lim=max(4,x-int(.44*s))
        right_lim=min(tile.width-4,x+int(.44*s))
        if others and side in ('left','right'):
            mid_x=image.width//2
            if side=='left':
                guard_x=max(0,min(image.width,min(mid_x,round(min(o[0]-o[2]*.35 for o in others)))))
                right_lim=min(right_lim,max(left_lim+16,guard_x-rect[0]-pad))
            else:
                guard_x=max(0,min(image.width,max(mid_x,round(max(o[0]+o[2]*.35 for o in others)))))
                left_lim=max(left_lim,min(right_lim-16,guard_x-rect[0]+pad))
        radius=max(16,int(.12*s))
        bot_lim=(tile.height+radius+pad if rect[3]>=image.height-8
                 else min(tile.height-4,y+int(.46*s)))
        ImageDraw.Draw(mask).rounded_rectangle(
            (left_lim,max(4,y-int(.44*s)),right_lim,bot_lim),
            radius=radius,fill=255)
        mask=mask.filter(ImageFilter.GaussianBlur(blur))
    else:
        x,y=cx-rect[0],cy-rect[1]
        dx,top,bottom={'eyes':(.23,-.19,.105),'smile':(.19,.02,.23),'hand':(.36,-.36,.36)}[kind]
        ImageDraw.Draw(mask).rounded_rectangle((x-dx*s,y+top*s,x+dx*s,y+bottom*s),radius=.07*s,fill=255)
        mask=mask.filter(ImageFilter.GaussianBlur(.022*s))
    draw=ImageDraw.Draw(mask)
    if kind=='action' and others and side in ('left','right'):
        other_xs=[o[0] for o in others]
        if side=='left':
            mid=round((min(other_xs)+cx)/2)
            cut=max(0,min(tile.width,min(mid,image.width//2+round(.02*image.width))-rect[0]))
            draw.rectangle((cut,0,tile.width,tile.height),fill=0)
        else:
            mid=round((max(other_xs)+cx)/2)
            cut=max(0,min(tile.width,max(mid,image.width//2-round(.02*image.width))-rect[0]))
            draw.rectangle((0,0,cut,tile.height),fill=0)
    for ox,oy,oside in others:
        ox-=rect[0];oy-=rect[1]
        margin=(.45 if kind=='action' else .31)*oside
        draw.ellipse((ox-margin,oy-margin,ox+margin,oy+margin),fill=0)
    if not mask.getbbox():
        raise ValueError('没找到能安全修改的范围，原图未改。')
    guide=image.copy()
    guide.paste(tile,rect)
    area=Image.new('L',image.size)
    area.paste(mask,rect)
    if kind=='action' and others and side in ('left','right'):
        # Zero only negligible sub-threshold blur tails beyond the untouched half boundary.
        ad=ImageDraw.Draw(area)
        mid_x=image.width//2
        if side=='left':
            guard_x=max(0,min(image.width,min(mid_x,round(min(o[0]-o[2]*.35 for o in others)))))
            ad.rectangle((guard_x,0,image.width,image.height),fill=0)
        else:
            guard_x=max(0,min(image.width,max(mid_x,round(max(o[0]+o[2]*.35 for o in others)))))
            ad.rectangle((0,0,guard_x,image.height),fill=0)
    return guide,area


# Only route explicit, local changes. Never turn an unsupported "only" into a redraw.
CONTACT=re.compile(r'(?:手掌|掌心|指尖|手指|双手|两只手|击掌).{0,20}(?:碰到|碰在一起|接触|贴|并拢|靠拢|对齐|合拢|相碰|没有碰|没碰|分开了)')
CLOSE=re.compile(r'闭(?:上|着|起)?(?:双眼|眼睛|眼)|(?:双眼|眼睛|眼)(?:都)?闭(?:上|合|起来)?')
LIMIT=re.compile(r'只(?:想|需要|要)?(?:修改|改|动|修|重绘|调整|让|把|给)|其[他余它].{0,6}(?:不变|别动|不动|不要动)|别动其他|局部重绘')
SPECS={
    'palms':('anime illustration, high five, two hands seen from the side pressed flat against one another, fingertips together, anime art',
             'open palms, separated fingers, fingernails',.46),
    'eyes':('solo, anime face, (closed eyes:1.18), both eyes gently shut, two matching closed eyelids, curved eyelashes',
            'wink, one eye closed, one eye open, open eyes, visible iris, pupils, heterochromia, teeth',.74),
    'smile':('anime face, subtle gentle closed mouth smile, upturned corners of mouth, delicate lips',
             'open mouth, teeth, frown',.56),
    'hand':('anime hand, five distinct fingers, natural thumb, clean contours, accurate finger joints',
            'extra digits, fused fingers',.45)
}


EXPLICIT_LOCAL_ACTION=re.compile(r'局部重绘|只(?:想|需要|要)?(?:修改|改|动|重绘|调整)(?:一下)?(?:左边|右边|左侧|右侧|[^\s，,。]{1,8}?)?(?:的)?(?:动作|姿势|手势)|只(?:改|动|重绘)(?:左边|右边|左侧|右侧|爱音|祥子|素世|立希|初华|海铃|睦|灯)(?:的)?(?:动作|姿势|手势)?|保持(?:背景|环境|画面|其他人|另一人|桌子|光线)不变')
ACTION_TARGET=re.compile(r'(挥手|招手|比耶|剪刀手|举手|托腮|端咖啡|拿咖啡|喝咖啡|捧咖啡|端茶|喝茶|看书|拿书|捧书|抱胸|叉腰|拿花|捧花|比心|捂嘴|敬礼|伸懒腰|整理头发|撩头发|看手机|玩手机|拿折扇|摇扇子|举相机|拍照|双手合十|举杯|干杯|指着前方|捂脸|戴耳机)')
ACTION_NON_POSE=re.compile(r'(?<!整理)(?<!撩)头发|发色|发型|裙子|衣服|外套|毛衣|背景换|场景换|换衣')
REMOVE_BOOK=re.compile(
    r'(?:顺便|同时|也|再|请)*(?:把)?(?:桌(?:子)?上(?:的)?|面前的)?(?:那本|这本|摊开的)?书(?:本)?(?:也|给)?(?:拿走|移走|去掉|移除|删掉|收走|去除|不要了)'
    r'|(?:拿走|移走|去掉|移除|删掉|收走|去除|不要)(?:桌(?:子)?上(?:的)?|面前的)?(?:那本|这本|摊开的)?书(?:本)?(?=[，,。！!\s]|$)')
ACTION_EN={
    '挥手':'raising one open hand in a friendly wave, other arm relaxed at the side',
    '招手':'raising one open hand in a friendly wave, other arm relaxed at the side',
    '比耶':'holding up a peace sign beside the face with one hand, shoulders relaxed',
    '剪刀手':'holding up a peace sign beside the face with one hand, shoulders relaxed',
    '举手':'raising one hand cheerfully, other arm relaxed at the side',
    '托腮':'resting chin lightly on one palm, elbow on the table',
    '端咖啡':'holding a cup of hot coffee with one hand',
    '拿咖啡':'holding a cup of hot coffee with one hand',
    '喝咖啡':'lifting a cup of hot coffee toward her lips',
    '捧咖啡':'holding a warm cup of coffee with both hands',
    '端茶':'holding a teacup by its handle with one hand',
    '喝茶':'sipping from a teacup',
    '看书':'reading an open book, looking down at the pages',
    '拿书':'holding an open book at chest height',
    '捧书':'holding an open book gently with both hands',
    '抱胸':'arms crossed over chest',
    '叉腰':'hands on hips, confident relaxed posture',
    '拿花':'holding a small bouquet of flowers',
    '捧花':'holding a bouquet of flowers with both hands',
    '比心':'making a cute hand heart gesture',
    '捂嘴':'lightly covering her mouth with one hand',
    '敬礼':'giving a playful salute with one hand',
    '伸懒腰':'stretching both arms overhead',
    '整理头发':'tucking loose hair behind one ear with one hand',
    '撩头发':'brushing loose hair behind one ear with one hand',
    '看手机':'holding a smartphone and looking down at the screen',
    '玩手机':'holding a smartphone with both hands and looking down at the screen',
    '拿折扇':'holding an open folding fan in one hand',
    '摇扇子':'holding and gently waving an open folding fan in one hand',
    '举相机':'holding a small camera with both hands at eye level',
    '拍照':'holding a small camera with both hands to take a photo',
    '双手合十':'clasping both hands together in front of chest',
    '举杯':'raising a cup cheerfully in one hand',
    '干杯':'raising a cup forward in one hand for a toast',
    '指着前方':'pointing forward with one hand',
    '捂脸':'covering cheeks lightly with both hands',
    '戴耳机':'lifting one hand to adjust headphones',
}

ACTION_SPECS={
    ('挥手','招手'):('waving, one hand up, raised open palm next to head, hand upright, fingers pointing up, open hand, palm facing viewer, five distinct fingers',
                   'both hands raised, waving both hands, cheek resting on hand, hidden fingers, hand covering face, peace sign, missing fingers, four fingers, horizontal hand, face touching hand',.74),
    ('比耶','剪刀手'):('peace sign, v sign beside cheek, palm facing forward, index and middle fingers raised cleanly, thumb folded over curled fingers',
                    'waving, open palm, extra fingers, fused fingers, four fingers, hand covering face',.68),
    ('比心',):('hand heart, two hands forming a clear heart shape at chest height, curved index fingers and thumbs touching symmetrically',
              'waving, open palm, extra fingers, fused fingers, deformed heart, holding book, holding cup',.70),
    ('托腮',):('resting chin lightly on one palm, elbow resting on table, relaxed shoulder',
              'both hands raised, waving, fused fingers, extra arms',.64),
    ('端咖啡','拿咖啡','捧咖啡','喝咖啡'):('holding a warm coffee cup naturally with realistic grip, five distinct fingers around handle or cup',
                                        'spilled drink, floating cup, extra cups, deformed handle, fused fingers',.66),
    ('拿折扇','摇扇子'):('holding an open pleated folding fan cleanly in one hand at chest height, distinct bamboo ribs',
                      'round flat fan, floating fan, extra hands, fused fingers',.68),
    ('看手机','玩手机'):('holding a sleek smartphone naturally, looking down slightly at the screen, accurate finger grip',
                      'multiple phones, floating phone, distorted screen, fused fingers',.66),
    ('举相机','拍照'):('holding a compact camera with both hands at eye level, fingers poised on body and shutter',
                    'multiple cameras, floating camera, distorted lens, fused fingers',.68),
    ('整理头发','撩头发'):('gracefully tucking a loose strand of hair behind one ear with one hand, slender accurate fingers',
                      'both hands raised, hand covering eyes, extra arms, fused fingers',.64),
    ('伸懒腰',):('stretching both arms overhead cheerfully, natural elbows and slender fingers',
                'extra arms, fused hands, cropped hands, distorted shoulders',.70),
    ('双手合十',):('hands pressed gently together in front of chest, fingertips aligned, accurate symmetric thumbs',
                 'fused fingers, extra fingers, crossed wrists',.66),
    ('举杯','干杯'):('raising a cup cheerfully forward in one hand for a toast, natural wrist and fingers',
                  'multiple cups, spilled drink, waving empty hand, fused fingers',.66),
    ('捂嘴','捂脸'):('gently covering mouth or cheeks with natural curved fingers, visible expressive eyes',
                  'extra hands, fused fingers, deformed face',.62),
    ('敬礼',):('playful crisp salute with flat hand beside eyebrow, straight aligned fingers',
              'peace sign, waving, hand covering eyes, fused fingers',.66),
    ('抱胸',):('arms crossed tightly over chest, folded arms, both forearms layered horizontally across upper torso, left hand tucked under right bicep, right hand tucked under left bicep, confident posture',
                  'holding own arm, grabbing bicep, grabbing elbow, hand gripping upper arm, single arm across, arms hanging down, waving, extra arms, extra hands, fused fingers',.85),
    ('叉腰',):('confident relaxed arms posture, accurate sleeves and elbow proportions',
                  'extra arms, waving, holding book, fused fingers',.64),
}


def _role_names(role):
    label=role.split(' · ')[-1]
    yield label
    if role.startswith('邦邦 · ') and len(label)==4:
        yield label[-2:]


def _position_words(text,count):
    def ordinal(match):
        side,number=match.groups()
        rank=(int(number)-1 if number.isdigit() else '一二三'.index(number))
        if count not in (2,3) or rank>=count:
            raise ValueError('这个位置超出了画面人数，请确认要改哪位。')
        order=('左边','中间','右边') if count==3 else ('左边','右边')
        return order[rank if side=='左' else -1-rank]
    text=re.sub(r'从?([左右])(?:边|侧)?(?:起|数)?第?([一二三123])(?!\d|只|手|眼|腿|步|点|下|些)个?',ordinal,text)
    return re.sub(r'最([左右])(?=的|那|这|闭|挥|比|$)',r'\1边',text)


def _resolve_side(text, prior):
    sides=set(re.findall(r'([左右])(?:边|侧|面|方)',text))
    cast=(prior or {}).get('cast') or []
    if re.search('中间|中央|正中',text):
        sides.add('中')
    if len(sides)>1:
        raise ValueError('请一次只指定一侧。')
    hits=[]
    for i,row in enumerate(cast):
        role=row[0] if row else ''
        if any(name and name in text for name in _role_names(role)):
            hits.append(i)
    if len(hits)>=2:
        raise ValueError('请一次只指定一侧。')
    slots=('left','center','right') if len(cast)==3 else ('left','right')
    if sides:
        if '中' in sides and len(cast)!=3:
            raise ValueError('这张图没有唯一的中间位置，请直接说角色名。')
        idx=0 if '左' in sides else 1 if '中' in sides else len(slots)-1
        if hits and hits[0]!=idx:
            raise ValueError('名字和左右位置对不上，请再确认要改哪位。')
        return slots[idx],idx
    if hits:
        idx=hits[0]
        if len(cast)>3:
            raise ValueError('局部修改目前最多支持三个人。')
        return slots[idx],idx
    return '', -1


def _subject_context(prior, side):
    bp=(prior or {}).get('blueprint') or {}
    subs=bp.get('subjects') or []
    idx={'left':0,'center':1,'right':max(0,len(subs)-1)}.get(side,0)
    if idx<len(subs):
        s=subs[idx]
        return dict(tag=s.get('tag',''),features=s.get('features',''),outfit=s.get('outfit',''),
                    old_pose=s.get('pose',''),setting=bp.get('setting',''),lighting=bp.get('lighting',''),
                    layout=bp.get('layout',''),expression=s.get('expression',''),style=bp.get('style',''))
    return {}


def _has_table_context(sub):
    blob=' '.join(str((sub or {}).get(k,'')) for k in ('layout','old_pose','setting')).lower()
    return bool(re.search(r'\b(?:table|desk)\b',blob))


def _target(text,prior,protected):
    side,idx=_resolve_side(text,prior)
    count=len(prior.get('cast',[]))
    if count>1:
        if count>3 or re.search('两人都|两个都|她们都|两个人都|他们都|三人都|三个都|大家都',text):
            raise ValueError('局部重绘一次只改一个人，请指定一个位置。')
        if not side:
            raise ValueError('请说左边、中间还是右边' if count==3 else '请说左边还是右边')
    if {'left':'左','center':'中','right':'右'}.get(side) in protected:
        raise ValueError('要修改和保留的是同一位置，原图未改。')
    return dict(side=side,target_idx=idx,people=count)


def intent(text,prior,*,has_source=False):
    if not prior or re.search('重画整张|重新构图|全图重画',text):
        return None
    from local_writer import resolve_followup
    text=resolve_followup(_position_words(text,len(prior.get('cast',[]))),prior)
    # Preserve clauses describe exclusions, never the person to edit.
    names={re.escape(n) for row in prior.get('cast',[]) if row for n in _role_names(row[0]) if n}
    place=r'(?:[左右](?:边|侧|面|方)|中间|中央|正中)'
    who=place+r'(?:的?那?(?:个)?(?:人|女孩|女生|角色|男生))?'
    if names:
        who+='|(?:'+place+'的?)?(?:'+'|'.join(sorted(names,key=len,reverse=True))+')'
    keep=(r'(?<![^，,。！!；;\s])(?:请)?(?:(?:别动|别改|不要动|不要改|保留)('+who+
          r')|('+who+r')(?:保持不变|不动|别动|不变|不要改|不用改|不要动))(?=[，,。！!；;\s]|$)')
    protected=set()
    def exclude(match):
        side,_=_resolve_side(match[1] or match[2],prior)
        protected.add({'left':'左','right':'右','center':'中'}[side])
        return ''
    text=re.sub(keep,exclude,text)
    whole_book='整本书' in text and not protected and not re.search('别动|不动|不变|不要改',text)
    text=text.replace('整本书','书')
    removal=REMOVE_BOOK.search(text) if has_source else None
    reader=prior.get('previousReader')
    remove_book=bool(removal and not re.search(r'(?:别|不要|不用|不必|不想|保留)[^，,。；;]{0,8}$',text[:removal.start()]))
    complaint=re.fullmatch(r'(?:桌(?:子)?上(?:的)?|那本)?书(?:本)?(?:怎么)?(?:还在|没(?:有)?(?:去掉|拿走|移除))[呢啊，,。？！?!\s]*',text)
    if (has_source and reader in ('left','right') and len(prior.get('cast',[]))==2
            and (remove_book or complaint)
            and not ACTION_TARGET.search(text)
            and not re.search('保留|不要拿|不要把|别拿|别把|别去|不用|换成|改成|换背景|闭眼|微笑|不要移|别移|别删',text)):
        side,_=_resolve_side(text,prior)
        if (side and side!=reader) or ('左' if reader=='left' else '右') in protected:
            raise ValueError('上次看书的人和指定位置不一致，原图未改。')
        return dict(kind='table',people=2,side=reader,subject=_subject_context(prior,reader))
    if remove_book:
        text=REMOVE_BOOK.sub('',text)
    limited=LIMIT.search(text)
    localized=EXPLICIT_LOCAL_ACTION.search(text) or (has_source and (limited or protected or remove_book))
    if localized and not ACTION_NON_POSE.search(text):
        # In "不要看书了，改成挥手" the first verb is obsolete.
        replacement=re.split('改成|换成|变成|改为|换为|而是',text)[-1]
        acts=ACTION_TARGET.findall(replacement)
        if acts:
            if len(set(acts))>1 or re.search('不要|别再|别让|不想|不许|先不|别改|别挥|别看',replacement):
                raise ValueError('请只说想换成的一个动作，原图未改。')
            target=_target(text,prior,protected)
            subject=_subject_context(prior,target['side'])
            if target['people']==3:
                subject['wavers']=[i for i,s in enumerate((prior.get('blueprint') or {}).get('subjects',()))
                                   if re.search(r'\b(?:friendly wave|waving|peace sign|v[- ]?sign|raising.*hand|salute|pointing|bouquet|sunflower|folding fan|raising a cup)\b',s.get('pose',''),re.I)]
            if remove_book:
                if (target['people']!=2 or not _has_table_context(subject)
                        or not re.search(r'\bbook\b',subject.get('old_pose',''),re.I)
                        or 'book' in ACTION_EN[acts[0]]):
                    raise ValueError('没有确认到这位人物原先在桌边看书，原图未改。')
                target['clearBook']=True
                if whole_book:
                    target['wholeBook']=True
            return dict(kind='action',action_zh=acts[0],**target,
                        subject=subject)
    if remove_book:
        raise ValueError('请同时说出要换的动作，例如“让右边比心，拿走桌上的书”。原图未改。')
    kind=None
    if CONTACT.search(text) and prior.get('interaction')=='双人 · 击掌':
        kind='palms'
    elif CLOSE.search(text) and not re.search('(?:别|不要|不想).{0,3}闭',text):
        kind='eyes'
    elif limited and re.search('微笑|笑一下|嘴角上扬|浅笑',text):
        kind='smile'
    elif re.search(r'(?:修复|修一下|修好|修正)(?:一下)?(?:左边|右边|她的|他的|的)?手(?:部|指)?(?:[，,。]|$)',text):
        kind='hand'
    if not kind:
        # A change of action retains the other *instructions*. It is not
        # a request for a masked hand repair just because 挥手 contains 手.
        if (re.search(r'挥手|招手|牵手|举手|摆手|双手托腮|手捧|拍手|击掌',text)
                and not re.search(r'只(?:动|改|修|重绘)(?:一下)?手|像素|局部重绘|不要重画|完全不动',text)):
            return None
        if limited and re.search(r'眼|手|眉|嘴|脸|表情|局部重绘|只(?:想|需要|要)?(?:修改|改|动|修|重绘|调整|让|把|给)|地方.{0,4}(?:不变|不动|别动|不要动)',text):
            raise ValueError('还不能可靠定位这项局部修改，原图未改。')
        return None
    if kind=='eyes' and re.search('改成闭|换成闭',text):
        text=re.sub('改成闭|换成闭','闭',text)
    if re.search(r'(?:改成|换成|换到|穿上|背景换|换衣|镜头拉|全身|半身)',text) and not limited:
        return None
    if re.search('不要改|别改|不想改|先不改|不要动手|不闭眼|不许闭|别让|不要让|不需要|不想闭',text):
        raise ValueError('这次的改动方向不明确，原图未改。')
    if re.search('睁眼|睁开|不要闭|不要贴|不要碰|别贴|分开手|眨眼|只闭一只',text):
        raise ValueError('这次的改动方向不明确，原图未改。')
    if kind=='palms':
        return dict(kind=kind,side='')
    return dict(kind=kind,**_target(text,prior,protected))


def revised_plan(prior,edit,catalog,profiles):
    """Store the requested change for later turns, separately from the one-shot crop."""
    import qwen_bridge as qb
    kind=edit['kind']
    if kind=='table':
        updated=dict(prior)
        updated.pop('previousReader',None)
        return updated
    if kind not in ('action','eyes','smile'):
        return dict(prior)
    field='动作' if kind=='action' else '表情'
    value=(ACTION_EN[edit['action_zh']] if kind=='action' else
           'closed eyes' if kind=='eyes' else 'gentle smile')
    rows=[list(row) for row in prior.get('cast',())]
    layers=dict(prior.get('layers') or {})
    choices=dict(prior.get('choices') or {})
    details=dict(prior.get('subjectDetails') or {})
    plan=dict(prior,cast=rows,choices=choices,layers=layers,subjectDetails=details,
              source='',_pose_only_revision=True)
    if rows:
        row=rows[{'left':0,'center':1,'right':-1}[edit['side']]]
        row.extend(['']*(4-len(row)))
        row[1 if kind=='action' else 2]=''
        role=row[0]
        plan['focusRole']=role
        if kind=='smile' and re.search(r'\b(?:closed eyes|eyes (?:closed|shut))\b',details.get(role,''),re.I):
            value+=', closed eyes'
        details[role]=qb.merge_detail(details.get(role,''),value,replace=(field,))
        if kind=='action':
            if (len(rows)==2 and _has_table_context(edit.get('subject') or {})
                    and re.search(r'\bbook\b',edit['subject'].get('old_pose',''),re.I)
                    and 'book' not in value and not edit.get('clearBook')):
                plan['previousReader']=edit['side']
            elif plan.get('previousReader')==edit['side']:
                plan.pop('previousReader',None)
            plan.update(interaction='各自动作',regional=True)
            for k in ('互动','手部','道具'):
                layers.pop(k,None)
    else:
        choices.pop(field,None)
        layers[field]=value
    detail=', '.join(dict.fromkeys(v.strip(' .,;') for v in layers.values() if v))
    plan.update(detail=detail,text='. '.join(filter(None,[plan.get('framing',''),detail])))
    if qb.shared_table(plan) or qb.independent_trio(plan) or qb.shared_portrait(plan):
        plan['regional']=False
    plan['blueprint']=qb.build_blueprint(plan,catalog,profiles)
    return plan


def protect_table(mask,face,side,hands):
    """Taper a raised-hand edit above the desk only when the old hand is near the face."""
    from PIL import ImageChops
    fx,fy,size=face
    nearby=[b for b in hands if not side or (b[0]<mask.width/2)==(side=='left')]
    if not nearby or any(abs(x-fx)>.85*size or abs(y-fy)>.45*size for x,y,_ in nearby):
        return mask
    start=round(max(fy+.52*size,max(y+.45*s for _,y,s in nearby)))
    end=round(start+.43*size)
    if start>=mask.height or start>=end:
        return mask
    rows=np.arange(mask.height)
    fade=np.clip((end-rows)/(end-start),0,1)
    fade=fade*fade*(3-2*fade)
    alpha=Image.fromarray(np.rint(255*fade[:,None]).astype('uint8')).resize(mask.size)
    return ImageChops.multiply(mask,alpha)


def _keep_expression(mask,face):
    """Protect the original expression while allowing movement around the head."""
    from PIL import ImageChops
    fx,fy,fs=face
    guard=Image.new('L',mask.size,255)
    radius=round(.31*fs)
    ImageDraw.Draw(guard).ellipse((fx-radius,fy-radius,fx+radius,fy+radius),fill=0)
    return ImageChops.multiply(mask,guard.filter(ImageFilter.GaussianBlur(max(2,.025*fs))))


def _trio_region(image,faces,edit,hands=()):
    """Use face order and require agreement with the intended third of the frame."""
    faces=sorted(faces)
    idx=('left','center','right').index(edit['side'])
    edges=[round(image.width*i/3) for i in range(4)]
    if len(faces)!=3 or any(not edges[i]<=f[0]<edges[i+1] for i,f in enumerate(faces)):
        raise ValueError('没有分别定位到左、中、右三张人脸，原图未改。')
    if edit['kind']=='hand':
        raise ValueError('三人图中无法可靠判断手指归属，原图未改。')
    fx,fy,fs=faces[idx]
    others=faces[:idx]+faces[idx+1:]
    lo,hi=edges[idx:idx+2]
    for x,y,span in others:
        if x<fx:
            lo=max(lo,(x+fx)//2,round(x+.4*span))
        else:
            hi=min(hi,(x+fx)//2,round(x-.4*span))
    if min(fx-lo,hi-fx)<fs*.26:
        raise ValueError('人物靠得太近，无法保护相邻角色，原图未改。')
    box=faces[idx]
    if edit['kind']=='action':
        span=min(image.height,image.width,round((hi-lo)*1.55),max(384,round(fs*2.55)))
        box=(fx,min(image.height-span//2,round(fy+fs*.64)),span)
    guide,mask=region(image,box,edit['kind'],others)
    # Taper at both boundaries; never bleed into another slot, even after decoding.
    from PIL import ImageChops
    if edit['kind']=='action':
        # Keep the target's eyes and mouth as well as its neighbours intact.
        mask=_keep_expression(mask,faces[idx])
        if hands:
            # Keep ordinary guards small. A raised palm from a known waving
            # neighbour may have its centre just inside this slot.
            slot_w=max(1,hi-lo)
            max_r=max(24,min(64,round(slot_w*.14)))
            wavers=(edit.get('subject') or {}).get('wavers',())
            for hx,hy,hs in hands:
                near=min(.13*slot_w,.3*hs)
                if (fy-.6*fs<hy<fy+.78*fs and hs>.32*slot_w and
                        ((idx-1 in wavers and abs(hx-lo)<near) or
                         (idx+1 in wavers and abs(hx-hi)<near))):
                    hr=round(min(.25*slot_w,hs*.41))
                    hand_guard=Image.new('L',image.size,255)
                    ImageDraw.Draw(hand_guard).ellipse((hx-hr,hy-hr,hx+hr,hy+hr),fill=0)
                    mask=ImageChops.multiply(mask,hand_guard.filter(ImageFilter.GaussianBlur(max(2,hr*.05))))
                    continue
                outside_left = idx>0 and hx<lo and hx+hs*.55>lo
                outside_right = idx<2 and hx>=hi and hx-hs*.55<hi
                if outside_left or outside_right:
                    hand_guard=Image.new('L',image.size,255)
                    hr=min(max_r,round(hs*.38))
                    # Anchor the guard slightly outside the boundary so it protects the protruding fingertips cleanly.
                    cx=min(hx,lo-hr//4) if outside_left else max(hx,hi+hr//4)
                    ImageDraw.Draw(hand_guard).ellipse((cx-hr,hy-hr,cx+hr,hy+hr),fill=0)
                    mask=ImageChops.multiply(mask,hand_guard.filter(ImageFilter.GaussianBlur(max(2,round(.05*hr)))))
    xs=np.arange(image.width)
    distance=np.minimum(xs-lo,hi-1-xs)
    alpha=np.clip(distance/max(8,(hi-lo)*.09),0,1)
    strip=Image.fromarray(np.rint(255*alpha[None,:]).astype('uint8'))
    mask=ImageChops.multiply(mask,strip.resize(image.size,Image.Resampling.NEAREST))
    if not mask.getbbox():
        raise ValueError('没有找到可安全修改的区域，原图未改。')
    return guide,mask,box


def _segment_desk_prop(image,face,side,hands=()):
    """Segment the largest non-tabletop prop on the reader's half using pure NumPy."""
    fx,fy,fs=face
    w,h=image.size
    mid=w//2
    top=round(fy+.78*fs)
    if top>=h-16:
        raise ValueError('桌面超出可修改区域，原图未改。')
    arr=np.asarray(image.convert('RGB'),dtype=np.float32)
    x_lo,x_hi=(mid,w) if side=='right' else (0,mid)
    full_roi=arr[top:h,x_lo:x_hi]
    rh0,rw=full_roi.shape[:2]
    if rh0<16 or rw<16:
        raise ValueError('桌面区域过小，原图未改。')

    # Narrow midline seam strip directly adjacent to mid (avoids far shadows/props).
    seam_w=max(8,min(14,rw//28))
    seam_full=(arr[top:h,max(0,mid-seam_w):mid] if side=='right'
               else arr[top:h,mid:min(w,mid+seam_w)])
    bot_h=max(12,min(40,rh0//5))
    bot_slice=seam_full[max(0,rh0-bot_h-4):max(bot_h,rh0-4)]
    bot_rgb=np.median(bot_slice.reshape(-1,3),axis=0)

    r_gray0=full_roi.mean(axis=2)
    r_grad0=np.abs(np.diff(r_gray0,axis=0,prepend=r_gray0[:1]))+np.abs(np.diff(r_gray0,axis=1,prepend=r_gray0[:,:1]))
    r_smooth0=r_grad0<12.0
    med_roi0=np.median(full_roi[r_smooth0],axis=0) if r_smooth0.sum()>=40 else bot_rgb
    dom_frac0=float((np.linalg.norm(full_roi-med_roi0[None,None,:],axis=2)<30.0).mean())

    used_med_roi=False
    table_top=top
    if dom_frac0>=0.45 and np.linalg.norm(med_roi0-bot_rgb)>60.0:
        table_rgb=med_roi0
        used_med_roi=True
    else:
        row_meds=np.median(seam_full,axis=1)
        row_dists=np.linalg.norm(row_meds-bot_rgb[None,:],axis=1)
        y_rel=rh0-bot_h
        while y_rel>0 and row_dists[y_rel-1]<65.0:
            y_rel-=1
        if y_rel>=16 and float((row_dists[:y_rel]>=65.0).mean())>=0.7:
            table_top=top+y_rel
        if h-table_top<16:
            raise ValueError('桌面区域过小，原图未改。')
        seam=(arr[table_top:h,max(0,mid-seam_w):mid] if side=='right'
              else arr[table_top:h,mid:min(w,mid+seam_w)])
        s_gy=np.abs(np.diff(seam,axis=0,prepend=seam[:1])).mean(axis=2)
        s_gx=np.abs(np.diff(seam,axis=1,prepend=seam[:,:1])).mean(axis=2)
        s_smooth=(s_gx+s_gy)<12.0
        s_pts=seam[s_smooth] if s_smooth.sum()>=10 else seam.reshape(-1,3)
        table_rgb=np.median(s_pts,axis=0)

    roi=arr[table_top:h,x_lo:x_hi]
    rh,rw=roi.shape[:2]
    r_gray=roi.mean(axis=2)
    r_grad=np.abs(np.diff(r_gray,axis=0,prepend=r_gray[:1]))+np.abs(np.diff(r_gray,axis=1,prepend=r_gray[:,:1]))
    dist_table=np.linalg.norm(roi-table_rgb[None,None,:],axis=2)
    step=max(2,min(4,min(rh,rw)//24))
    ds_roi=roi[::step,::step]
    ds_dist=dist_table[::step,::step]
    ds_grad=r_grad[::step,::step]
    dh,dw=ds_dist.shape
    non_table=(ds_dist>28.0)|(ds_grad>22.0)

    # Exclude character torso/sleeves connected to top edge (y=table_top) with smooth color continuity.
    visited_top=np.zeros((dh,dw),dtype=bool)
    q=[]
    for c in range(dw):
        if non_table[0,c]:
            visited_top[0,c]=True
            q.append((0,c))
    head=0
    while head<len(q):
        r,c=q[head]; head+=1
        col0=ds_roi[r,c]
        for dr,dc in ((-1,0),(1,0),(0,-1),(0,1)):
            nr,nc=r+dr,c+dc
            if 0<=nr<dh and 0<=nc<dw and not visited_top[nr,nc] and non_table[nr,nc]:
                if np.linalg.norm(ds_roi[nr,nc]-col0)<26.0:
                    visited_top[nr,nc]=True
                    q.append((nr,nc))

    # Exclude chair/wall strips connected to the outer vertical edge.
    edge_col=dw-1 if side=='right' else 0
    visited_edge=np.zeros((dh,dw),dtype=bool)
    q2=[]
    for r in range(dh):
        if non_table[r,edge_col] and not visited_top[r,edge_col]:
            visited_edge[r,edge_col]=True
            q2.append((r,edge_col))
    head=0
    while head<len(q2):
        r,c=q2[head]; head+=1
        col0=ds_roi[r,c]
        for dr,dc in ((-1,0),(1,0),(0,-1),(0,1)):
            nr,nc=r+dr,c+dc
            if 0<=nr<dh and 0<=nc<dw and not visited_edge[nr,nc] and non_table[nr,nc] and not visited_top[nr,nc]:
                if np.linalg.norm(ds_roi[nr,nc]-col0)<24.0:
                    visited_edge[nr,nc]=True
                    q2.append((nr,nc))

    prop_cand=non_table&(~visited_top)&(~visited_edge)
    labels=np.zeros((dh,dw),dtype=np.int32)
    best=None
    cur=0
    min_w_px=max(24,int(0.16*rw))
    for r in range(dh):
        for c in range(dw):
            if prop_cand[r,c] and labels[r,c]==0:
                cur+=1
                comp=[(r,c)]
                labels[r,c]=cur
                hi_idx=0
                while hi_idx<len(comp):
                    cr,cc=comp[hi_idx]; hi_idx+=1
                    for dr,dc in ((-1,0),(1,0),(0,-1),(0,1)):
                        nr,nc=cr+dr,cc+dc
                        if 0<=nr<dh and 0<=nc<dw and prop_cand[nr,nc] and labels[nr,nc]==0:
                            labels[nr,nc]=cur
                            comp.append((nr,nc))
                area_pct=len(comp)/(dh*dw)
                rs=[p[0] for p in comp]; cs=[p[1] for p in comp]
                comp_w=(max(cs)-min(cs)+1)*step
                mean_dist=float(ds_dist[rs,cs].mean())
                cy_frac=float(np.mean(rs))/max(1,dh)
                if ((area_pct>=0.08 or (area_pct>=0.045 and mean_dist>90.0 and cy_frac>=0.42))
                        and cy_frac>=0.38 and comp_w>=min_w_px and mean_dist>=32.0):
                    if best is None or len(comp)>best[0]:
                        best=(len(comp),cur,(x_lo+min(cs)*step,table_top+min(rs)*step,
                                             min(x_hi,x_lo+(max(cs)+1)*step),min(h,table_top+(max(rs)+1)*step)))
    if best is None:
        raise ValueError('没有在桌面上可靠定位到书本，原图未改。')

    _,best_id,bbox=best
    raw_prop=(labels==best_id)
    if hands:
        total_pts=int(raw_prop.sum())
        max_ov=0.0
        for hx,hy,hs in hands:
            rx0=max(0,int((hx-hs*.45-x_lo)/step))
            rx1=min(dw,int((hx+hs*.45-x_lo)/step))
            ry0=max(0,int((hy-hs*.45-table_top)/step))
            ry1=min(dh,int((hy+hs*.45-table_top)/step))
            if rx1>rx0 and ry1>ry0:
                ov=int(raw_prop[ry0:ry1,rx0:rx1].sum())/max(1,total_pts)
                if ov>max_ov:
                    max_ov=ov
        if max_ov>0.40:
            raise ValueError('桌面书本被手部遮挡，无法安全清理，原图未改。')

    # Once the prop is confirmed (and not empty/occluded), expand to a smooth feathered
    # tabletop band covering the prop's footprint so diffusion continues the wood plane
    # seamlessly instead of hallucinating a plate/mat inside a book-shaped hole.
    band=Image.new('L',(rw,rh),0)
    bx0,by0,bx1,by1=bbox
    pad_x=max(24,round(fs*.12))
    pad_y=max(16,round(fs*.06))
    lx0=max(0,bx0-x_lo-pad_x)
    lx1=min(rw,bx1-x_lo+pad_x)
    ly0=max(0,by0-table_top-pad_y)
    ly1=rh+pad_y
    ImageDraw.Draw(band).rounded_rectangle((lx0,ly0,lx1,ly1),radius=max(16,round(fs*.06)),fill=255)
    prop_roi=band.filter(ImageFilter.GaussianBlur(max(10,round(fs*.04))))

    small_sleeve=Image.fromarray((visited_top*255).astype('uint8'))
    sleeve_roi=small_sleeve.resize((rw,rh),Image.Resampling.NEAREST).filter(ImageFilter.GaussianBlur(max(2,round(fs*.012))))
    prop_arr=np.asarray(prop_roi,dtype=np.float32)*(1.0-np.asarray(sleeve_roi,dtype=np.float32)/255.0)
    # Narrow linear feather along the midline prevents a 1px brightness step at x=mid.
    mid_fade=min(14,max(6,rw//48))
    if side=='right':
        prop_arr[:,:mid_fade]*=np.linspace(0.0,1.0,mid_fade,endpoint=False)[None,:]
    else:
        prop_arr[:,rw-mid_fade:]*=np.linspace(1.0,0.0,mid_fade,endpoint=False)[None,:]
    prop_mask=Image.new('L',(w,h),0)
    prop_mask.paste(Image.fromarray(np.clip(np.rint(prop_arr),0,255).astype('uint8')),(x_lo,table_top))
    # Hard-zero above table_top and on the opposite half.
    md=ImageDraw.Draw(prop_mask)
    md.rectangle((0,0,w,table_top),fill=0)
    if side=='right':
        md.rectangle((0,0,mid,h),fill=0)
    else:
        md.rectangle((mid,0,w,h),fill=0)
    if not prop_mask.getbbox():
        raise ValueError('没有在桌面上可靠定位到书本，原图未改。')
    return prop_mask,table_rgb,bbox,table_top,used_med_roi


def _clear_book_guide(guide,mask,face,side,box,hands=()):
    """Suppress segmented tabletop prop contours in the diffusion input, never paint the final image."""
    from PIL import ImageChops
    fx,fy,fs=face
    w,h=guide.size
    mid=w//2
    x0,y0,x1,y1=crop_box(guide.size,box)
    top=round(fy+.78*fs)
    if top>=h-16 or y1<h or not x0<=mid<x1:
        raise ValueError('桌面超出可修改区域，原图未改。')
    prop_mask,table_rgb,_,table_top,used_med_roi=_segment_desk_prop(guide,face,side,hands=hands)
    x_lo,x_hi=(mid,w) if side=='right' else (0,mid)
    arr=np.asarray(guide.convert('RGB'),dtype=np.float32)
    roi=arr[table_top:h,x_lo:x_hi]
    fill=np.empty_like(roi)
    if not used_med_roi:
        seam_w=max(8,min(14,roi.shape[1]//28))
        seam=(arr[table_top:h,max(0,mid-seam_w):mid] if side=='right'
              else arr[table_top:h,mid:min(w,mid+seam_w)])
        clean_seam=np.linalg.norm(seam-table_rgb[None,None,:],axis=2)<48.0
        last_rgb=table_rgb
        for ry in range(roi.shape[0]):
            pts=seam[ry][clean_seam[ry]]
            if len(pts)>=3:
                last_rgb=np.median(pts,axis=0)
            fill[ry]=last_rgb
    else:
        pm_roi=np.asarray(prop_mask)[table_top:h,x_lo:x_hi]
        clean_tbl=(np.linalg.norm(roi-table_rgb[None,None,:],axis=2)<35.0)&(pm_roi<16)
        for ry in range(roi.shape[0]):
            pts=roi[ry][clean_tbl[ry]]
            fill[ry]=np.median(pts,axis=0) if len(pts)>=4 else table_rgb
    strip=Image.fromarray(np.clip(np.rint(fill),0,255).astype('uint8')).filter(ImageFilter.GaussianBlur(max(2,round(fs*.025))))
    guide.paste(strip,(x_lo,table_top),prop_mask.crop((x_lo,table_top,x_hi,h)))
    return guide,ImageChops.lighter(mask,prop_mask),box


def _raised_desk(image,side,face,anchor,whole=False):
    """Recover a narrow sunlit tabletop when the bottom sample is under the desk."""
    _,mask,box=anchor
    w,h=image.size
    fx,fy,fs=face
    mid=w//2
    left=side=='left'
    lo,_,hi,_=mask.getbbox()
    if (hi<mid-2 if left else lo>mid+2) or fy<h*.4:
        return None
    rgb=np.asarray(image.convert('RGB'))
    # Orient the strip from the midline towards the reader's elbow.
    strip=rgb[:,mid-round(.65*fs):mid][:,::-1] if left else rgb[:,mid:mid+round(.65*fs)]
    gray=strip.mean(axis=2)
    if np.median(gray[-h//10:])>80:
        return None
    ys=np.arange(h)
    bright=((gray>175).mean(axis=1)>.36)&(ys>fy+.42*fs)&(ys<h*.86)
    rows=np.flatnonzero(bright)
    if not len(rows):
        return None
    pages=max(np.split(rows,np.where(np.diff(rows)>3)[0]+1),key=len)
    if len(pages)<.09*fs:
        return None
    start,end=int(pages[0]),int(pages[-1])
    top=max(1,start-round(.09*fs))
    wood=strip[top:start,:max(6,round(.15*fs))]
    color=np.median(wood.reshape(-1,3),axis=0)
    if top<20 or not 60<color.mean()<170 or np.median(gray[top-20:top])>color.mean()*.8:
        return None
    bottom=min(h,end+round(.19*fs))
    width=min(mid,round(fs*1.05))
    x0,x1=(mid-width,mid) if left else (mid,mid+width)
    band=Image.new('L',image.size)
    ImageDraw.Draw(band).rectangle((x0,top,x1-1,bottom),fill=255)
    band=band.filter(ImageFilter.GaussianBlur(max(3,round(.022*fs))))
    ImageDraw.Draw(band).rectangle((mid if left else 0,0,w if left else mid-1,h),fill=0)
    if whole:
        # Explicit whole-book request only. Follow a continuous run of light
        # pages across the seam, never extend the full-height action mask.
        limit=min(mid,round(fs*.3))
        spill=rgb[start:end,mid:mid+limit] if left else rgb[start:end,mid-limit:mid][:,::-1]
        cols=(spill.mean(axis=2)>175).sum(axis=0)
        extent=next((i for i,n in enumerate(cols) if n<3),limit)
        if extent>fs*.035:
            r=min(limit,extent+round(.05*fs))
            bounds=(mid-6,start,mid+r,end+round(.075*fs)) if left else (mid-r,start,mid+6,end+round(.075*fs))
            ImageDraw.Draw(band).rectangle(bounds,fill=255)
            band=band.filter(ImageFilter.GaussianBlur(max(2,round(fs*.012))))
    fill=Image.new('RGB',image.size,tuple(int(c) for c in color))
    return fill,band,box


def _anchored_table(image,anchor,hands,face):
    """Keep the source desk location, but respect the new pose's occlusions."""
    from PIL import ImageChops
    fill,mask,box=anchor
    if image.size!=mask.size or image.size!=fill.size:
        raise ValueError('两次重绘的尺寸不一致，原图未改。')
    occupied=Image.new('L',image.size)
    draw=ImageDraw.Draw(occupied)
    for x,y,span in hands:
        # detailer.detect expands a detection to a 1.55x refinement crop.
        # Count actual hand overlap, not the surrounding crop padding.
        r=round(span/(2*1.55))
        draw.rectangle((x-r,y-r,x+r,y+r),fill=255)
    x,y,span=face
    r=round(span*.4)
    draw.ellipse((x-r,y-r,x+r,y+r),fill=255)
    alpha=np.asarray(mask,dtype=np.float32)
    if alpha[np.asarray(occupied)>0].sum()>.40*alpha.sum():
        raise ValueError('新的手势或面部遮挡了书本，无法安全清理，原图未改。')
    occupied=occupied.filter(ImageFilter.MaxFilter(11)).filter(ImageFilter.GaussianBlur(2))
    safe=ImageChops.subtract(mask,occupied)
    if not safe.getbbox():
        raise ValueError('没有可安全清理的桌面，原图未改。')
    return Image.composite(fill,image,safe),safe,box


def locate(image,edit):
    from detailer import detect
    kind=edit['kind']
    side=edit['side']
    for detector in (['face','hand'] if kind in ('palms','hand') else ['face']):
        if not (Path(__file__).parent/'detectors'/f'{detector}.onnx').is_file():
            raise ValueError('请先在高级模式安装对应的检测模型，原图未改。')
    try:
        faces=detect(image,'face',6)
        boxes=detect(image,'hand',8) if kind in ('palms','hand') else faces
    except (ImportError,RuntimeError, OSError) as exc:
        raise ValueError('本地需要安装面部和手部检测模型，原图未改。') from exc
    if edit.get('people')==3:
        trio_hands=()
        if kind=='action' and (Path(__file__).parent/'detectors'/'hand.onnx').is_file():
            try:
                trio_hands=detect(image,'hand',8)
            except (ImportError,RuntimeError,OSError):
                trio_hands=()
        return _trio_region(image,faces,edit,hands=trio_hands)
    if kind=='palms':
        if len(faces)!=2:
            raise ValueError('没有定位到两个清晰的人脸，无法确认击掌位置。')
        boxes=[b for b in boxes if faces[0][0]<b[0]<faces[1][0] and b[1]<min(f[1] for f in faces)]
    if not boxes or len(boxes)>2 or (len(boxes)==2 and (not side or kind=='palms')):
        raise ValueError('未能唯一定位修改区域，原图未改。')
    if (side and edit.get('people')==2 and len(faces)==2
            and faces[1][0]-faces[0][0]<.35*min(f[2] for f in faces)):
        raise ValueError('两张脸上下重叠，无法可靠判断左右，原图未改。')
    if side and len(boxes)==1 and (kind!='hand' or (boxes[0][0]<image.width/2)!=(side=='left')):
        raise ValueError('无法确认指定的左右位置，原图未改。')
    if kind=='hand' and side and edit.get('people')==2:
        if len(faces)!=2:
            raise ValueError('未能确认两人的手部归属，原图未改。')
        split=(faces[0][0]+faces[1][0])/2
        boxes=[b for b in boxes if abs(b[0]-split)>.35*b[2] and (b[0]<split)==(side=='left')]
        if len(boxes)!=1:
            raise ValueError('指定一侧没有唯一清晰的手，原图未改。')
    face_box=boxes[-1 if side=='right' else 0]
    others=[f for f in faces if f!=face_box]
    if kind=='table':
        if len(faces)!=2 or not faces[0][0]<image.width//2<faces[1][0]:
            raise ValueError('没有定位到桌边的两个人，原图未改。')
        fx,fy,fs=face_box
        span=min(image.width,image.height)
        box=(fx,image.height-span//2,span)
        table_hands=()
        if (not edit.get('preflight') or edit.get('wholeBook')) and (Path(__file__).parent/'detectors'/'hand.onnx').is_file():
            try:
                table_hands=detect(image,'hand',8)
            except (ImportError,RuntimeError,OSError):
                table_hands=()
        if edit.get('_anchor') is not None:
            anchor=edit['_anchor']
            if anchor[1].getbbox()[3]==image.height:
                # A flat book can move sideways during pass one. Accept a
                # second detection only if the original top edge is covered.
                try:
                    candidate=_clear_book_guide(image.copy(),Image.new('L',image.size),face_box,side,box)
                except ValueError:
                    candidate=None
                if candidate:
                    x,y,r,b=anchor[1].getbbox()
                    xx,yy,rr,bb=candidate[1].getbbox()
                    if abs(yy-y)<face_box[2]*.12 and min(r,rr)-max(x,xx)>.5*(r-x):
                        anchor=candidate
            return _anchored_table(image,anchor,table_hands,face_box)
        anchor=_clear_book_guide(image.copy(),Image.new('L',image.size),face_box,side,box,
                                 hands=() if edit.get('preflight') else table_hands)
        if edit.get('preflight'):
            opposite=[b for b in table_hands if (b[0]<image.width//2)!=(side=='left')]
            raised=_raised_desk(image,side,face_box,anchor,edit.get('wholeBook') and opposite)
            if raised and opposite:
                return _anchored_table(image,raised,opposite,others[0])
            return raised or anchor
        return anchor
    if kind=='action':
        # Tightly frame the target character's head, torso, and waving hand space
        # without spanning unnecessary full-height background columns.
        fx,fy,fs=face_box
        span=min(image.width,image.height,max(round(fs*2.55),round(min(image.width,image.height)*.55)))
        if edit.get('liftHead'):
            span=min(image.width,image.height)
        cy=min(image.height-span//2,max(span//2,round(fy+fs*.75)))
        cx=fx
        if side=='left' and others:
            cx=min(fx,max(span//2,image.width//4))
        elif side=='right' and others:
            cx=max(fx,min(image.width-span//2,image.width*3//4))
        box=(cx,cy,span)
    else:
        box=face_box
    guide,mask=region(image,box,kind,others,side=side)
    if (kind=='action' and len(faces)==2 and not edit.get('liftHead')
            and edit.get('action_zh') in ('挥手','招手','比耶','剪刀手','举手','敬礼')):
        mask=_keep_expression(mask,face_box)
    if (kind=='action' and edit.get('action_zh') in ('挥手','招手','比耶','剪刀手','举手','敬礼')
            and _has_table_context(edit.get('subject') or {})
            and (Path(__file__).parent/'detectors'/'hand.onnx').is_file()):
        try:
            mask=protect_table(mask,face_box,side,detect(image,'hand',8))
        except (ImportError,RuntimeError,OSError):
            pass  # Hand detection is optional for changes located by face.
    return guide,mask,box


def protect_previous(mask,source,edit):
    # Face detections can move a few pixels on a subsequent pass. Reserve
    # the opposite side's entire previous edit, including its feathered edge.
    import studio
    data=studio.read_json(studio.recipe_path(source),{})
    last=data.get('localEdit') or {}
    if (edit['kind'] in ('eyes','smile','action') and last.get('kind') in ('eyes','smile','action')
            and edit['side'] and last.get('side') and last['side']!=edit['side']
            and data.get('image_stamp')==source.stat().st_mtime_ns):
        x,y,r,b=last['bounds']
        mask.paste(0,(x,y,r,b))
        if not mask.getbbox():
            raise ValueError('人物重叠，无法保留上一处修改。')


def _action_prompt(edit):
    zh=edit.get('action_zh','')
    pose_en=ACTION_EN.get(zh,'') or zh
    sub=edit.get('subject') or {}
    wave=zh in ('挥手','招手')
    spec=next((v for keys,v in ACTION_SPECS.items() if zh in keys),None)
    extra_pos,extra_neg,strength=(spec if spec else ('','',.56))
    parts=[
        'masterpiece, best quality, highres, absurdres, safe, solo, upper body',
        sub.get('tag',''),sub.get('features',''),sub.get('outfit',''),
        'front view, smiling, looking at viewer, (hand heart:1.18)' if edit.get('liftHead') and zh=='比心' else
        'sitting upright, facing viewer, head lifted' if edit.get('liftHead') else '',
        'waving, one hand up, raised open palm next to head, hand upright, fingers pointing up' if wave else pose_en,
        sub.get('expression') or ('smiling, looking at viewer' if wave else ''),
        'open hand, palm facing viewer, five distinct fingers' if wave else extra_pos,
        'sitting at a table' if _has_table_context(sub) and not edit.get('liftHead') else '',
        'same background lighting' if edit.get('liftHead') else 'same camera angle, same background lighting',sub.get('style',''),
    ]
    if sub.get('setting'):
        parts.append(re.sub(r'\b(?:two|2) (?:people|girls|boys) (?:in|at|by) ','',sub['setting'].split(',')[0].strip(),flags=re.I))
    if sub.get('lighting'):
        parts.append(sub['lighting'])
    parts.append('anime illustration, clean linework, natural seamless blend')
    positive=', '.join(p.strip(' .,;') for p in parts if p and p.strip(' .,;'))
    neg_parts=[
        'worst quality, low quality, blurry, bad hands, extra fingers, extra arms, fused fingers',
        'cropped hand, split screen, seam, vertical divider, backpack, extra person',
    ]
    old_pose=str(sub.get('old_pose','')).lower()
    if edit.get('liftHead'):
        strength=max(.90,strength)
        positive=positive.replace('upper body','medium shot, seated, waist up, hands near collarbone')
        if 'long sleeve' not in positive:
            positive=positive.replace('white shirt','white long sleeved blouse')
        neg_parts.append('looking down, bent forward, side profile, hunched shoulders, hands on desk, touching face, chin rest, hand on cheek, one hand, half heart, head tilted')
    if 'book' in old_pose and 'book' not in pose_en:
        neg_parts.append('book, open book, holding book, reading')
    if ('coffee' in old_pose or 'cup' in old_pose or 'tea' in old_pose) and not any(k in pose_en for k in ('coffee','cup','tea')):
        neg_parts.append('cup, mug, coffee, teacup')
    if 'fan' in old_pose and 'fan' not in pose_en:
        neg_parts.append('fan, folding fan')
    if ('phone' in old_pose or 'smartphone' in old_pose) and 'phone' not in pose_en:
        neg_parts.append('phone, smartphone')
    if 'camera' in old_pose and 'camera' not in pose_en:
        neg_parts.append('camera')
    if ('flower' in old_pose or 'bouquet' in old_pose) and not any(k in pose_en for k in ('flower','bouquet')):
        neg_parts.append('bouquet, flowers')
    if extra_neg:
        neg_parts.append(extra_neg)
    return positive, ', '.join(neg_parts), strength


def _reader_patch(image,side,anchor,box):
    """Center the reader in the sampler crop, leaving space for both elbows."""
    from PIL import ImageChops
    w,h=image.size
    mid=w//2
    left=side=='left'
    dist=mid-1-np.arange(w) if left else np.arange(w)-mid
    coeff=np.clip((dist-h*.01)/(h*.015),0,1)
    half=Image.fromarray(np.rint(255*coeff[None,:]).astype('uint8')).resize(image.size,Image.Resampling.NEAREST)
    fill,book,_=anchor
    mask=ImageChops.lighter(half,book)
    guide=Image.composite(fill,image,book)
    # Leave the entire marked page strip inside the square sampling window.
    x,_,r,_=mask.getbbox()
    limit=box[2]-(r if left else w-x)
    shift=max(0,min(round((h-mid)*.525),limit))
    return guide,mask,shift if left else -shift


def run(source,edit,mode,seed,report,recipe,generate,*,_intermediate=None,_anchor=None):
    from tempfile import TemporaryDirectory
    from uuid import uuid4
    from PIL import PngImagePlugin
    import json
    if edit.get('clearBook') and edit['kind']=='action':
        # Pre-flight tabletop prop check before Pass 1 saves GPU time when no book lies on the desk.
        with Image.open(source) as im:
            preflight_im=im.convert('RGB')
        report('正在检查桌面书本区域…')
        anchor=locate(preflight_im,dict(kind='table',people=2,side=edit['side'],preflight=True,
                                       wholeBook=edit.get('wholeBook',False)))
        sub=edit.get('subject') or {}
        lift=bool(edit.get('action_zh') in ('比心','挥手','招手','比耶','剪刀手')
                  and re.search(r'looking (?:down|at .*book)|eyes focused down|leaning forward',sub.get('old_pose',''),re.I)
                  and preflight_im.height<=preflight_im.width<=preflight_im.height*1.7
                  and anchor[1].getbbox()[3] < preflight_im.height*.96)
        if lift:
            # The new torso can cover the old desk. Inpaint them together so a
            # second pass cannot paste table texture over a sleeve.
            result=run(source,dict(edit,clearBook=False,liftHead=True),mode,seed,report,recipe,generate,
                       _anchor=anchor)
            recipe['localEdit'].update(clearBook=True,bookBounds=anchor[1].getbbox())
            return result
        # Two independent passes prevent the desk prompt from fighting the
        # hand pose. Keep the intermediate result private to this job.
        with TemporaryDirectory(prefix='gesture-',dir=source.parent) as tmp:
            first=run(source,dict(edit,clearBook=False),mode,seed,report,recipe,generate,
                      _intermediate=Path(tmp)/'gesture.png')
            report('正在清理桌上的书，保留刚改好的动作…')
            desk=dict(kind='table',people=2,side=edit['side'])
            table_recipe={'settings':recipe.get('settings',{})}
            result=run(first,desk,mode,seed,report,table_recipe,generate,
                       _intermediate=Path(tmp)/'finished.png',_anchor=anchor)
            table_recipe['sourceBounds']=anchor[1].getbbox()
            recipe['tablePass']=table_recipe
            first_edit=recipe['localEdit']
            a,b,c,d=first_edit['bounds']
            x,y,r,t=table_recipe['localEdit']['bounds']
            first_edit.update(clearBook=True,bounds=(min(a,x),min(b,y),max(c,r),max(d,t)))
            output=source.parent/('NekoCanvas_Local_'+uuid4().hex[:12]+'.png')
            result.replace(output)
            return output
    with Image.open(source) as im:
        original=im.convert('RGB')
    report('正在定位需要修改的区域…')
    guide,mask,box=locate(original,dict(edit,_anchor=_anchor) if _anchor else edit)
    shift=0
    if _anchor and edit['kind']=='action' and edit.get('liftHead'):
        box=(original.height//2 if edit['side']=='left' else original.width-original.height//2,
             original.height//2,original.height)
        guide,mask,shift=_reader_patch(original,edit['side'],_anchor,box)
    protect_previous(mask,source,edit)
    if edit['kind']=='table':
        positive='masterpiece, best quality, clean empty cafe tabletop surface, matching surrounding table texture and color, smooth natural light and shadows, anime illustration'
        negative='book, pages, paper, text, mat, pad, coaster, plate, saucer, extra hands, objects on the table'
        strength=.56
    elif edit['kind']=='action':
        positive,negative,strength=_action_prompt(edit)
    else:
        positive,negative,strength=SPECS[edit['kind']]
    gallery=_intermediate.parent.parent if _intermediate else source.parent
    with TemporaryDirectory(prefix='pose-',dir=gallery) as tmp:
        folder=Path(tmp)
        path=folder/'guide.png'
        sample_mask=mask
        if shift:
            from PIL import ImageChops
            guide=ImageChops.offset(guide,shift,0)
            sample_mask=ImageChops.offset(mask,shift,0)
            edge=shift if shift>0 else original.width+shift
            mirror=guide.crop((min(edge,edge+shift),0,max(edge,edge+shift),original.height))
            guide.paste(mirror.transpose(Image.Transpose.FLIP_LEFT_RIGHT),(0 if shift>0 else edge,0))
        guide.save(path)
        mask_path=folder/'mask.png'
        sample_mask.crop(crop_box(original.size,box)).convert('RGB').save(mask_path)
        settings=recipe.get('settings') or {}
        result=generate(positive,report,mode,seed=seed,patch=(path,box,strength,mask_path),
                        loras=settings.get('loras') or (),
                        extra_negative=', '.join(filter(None,[negative,recipe.get('negativeExtra')])),patch_folder=folder.name,
                        on_prompt=lambda pos,neg:recipe.update(positive=pos,negative=neg))
        with Image.open(result) as generated:
            patch=generated.convert('RGB')
            if shift:
                patch=ImageChops.offset(patch,-shift,0)
            merged=Image.composite(patch,original,mask)
        meta=PngImagePlugin.PngInfo()
        meta.add_text('NekoCanvas','local revision')
        meta.add_text('prompt',json.dumps({'4':{'inputs':{'text':positive}},'7':{'inputs':{'seed':seed}}}))
        recipe['localEdit']=dict(edit,bounds=mask.getbbox(),strength=strength)
        output=_intermediate or source.parent/('NekoCanvas_Local_'+uuid4().hex[:12]+'.png')
        merged.save(path,pnginfo=meta)
        path.replace(output)
    return output
