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
        ImageDraw.Draw(mask).rounded_rectangle(
            (left_lim,max(4,y-int(.44*s)),right_lim,min(tile.height-4,y+int(.46*s))),
            radius=max(16,int(.12*s)),fill=255)
        mask=mask.filter(ImageFilter.GaussianBlur(blur))
    else:
        x,y=cx-rect[0],cy-rect[1]
        dx,top,bottom={'eyes':(.23,-.19,.043),'smile':(.19,.02,.23),'hand':(.36,-.36,.36)}[kind]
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
    'eyes':('eyes closed, closed eyes, both eyes shut, serene anime face, closed eyelids, thin curved eyelashes',
            'open eyes, iris, pupil, teeth',.675),
    'smile':('anime face, subtle gentle closed mouth smile, upturned corners of mouth, delicate lips',
             'open mouth, teeth, frown',.56),
    'hand':('anime hand, five distinct fingers, natural thumb, clean contours, accurate finger joints',
            'extra digits, fused fingers',.45)
}


EXPLICIT_LOCAL_ACTION=re.compile(r'局部重绘|只(?:想|需要|要)?(?:修改|改|动|重绘|调整)(?:一下)?(?:左边|右边|左侧|右侧|[^\s，,。]{1,8}?)?(?:的)?(?:动作|姿势|手势)|只(?:改|动|重绘)(?:左边|右边|左侧|右侧|爱音|祥子|素世|立希|初华|海铃|睦|灯)(?:的)?(?:动作|姿势|手势)?|保持(?:背景|环境|画面|其他人|另一人|桌子|光线)不变')
ACTION_TARGET=re.compile(r'(挥手|招手|比耶|剪刀手|举手|托腮|端咖啡|拿咖啡|喝咖啡|捧咖啡|端茶|喝茶|看书|拿书|捧书|抱胸|叉腰|拿花|捧花|比心|捂嘴|敬礼)')
ACTION_NON_POSE=re.compile(r'头发|发色|发型|裙子|衣服|外套|毛衣|背景换|场景换|换衣')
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
}


def _resolve_side(text, prior):
    sides=set(re.findall(r'([左右])(?:边|侧|面|方)',text))
    if len(sides)>1:
        raise ValueError('请一次只指定一侧。')
    cast=(prior or {}).get('cast') or []
    hits=[]
    for i,row in enumerate(cast):
        role=row[0] if row else ''
        label=role.split(' · ')[-1]
        short_name=label[-2:] if role.startswith('邦邦 · ') and len(label)==4 else ''
        if (label and label in text) or (len(short_name)>=2 and short_name in text):
            hits.append(i)
    if len(hits)>=2:
        raise ValueError('请一次只指定一侧。')
    if sides:
        idx=0 if '左' in sides else 1
        if hits and hits[0]!=idx:
            raise ValueError('名字和左右位置对不上，请再确认要改哪位。')
        return ('left' if idx==0 else 'right'),idx
    if hits:
        idx=hits[0]
        return ('left' if idx==0 else 'right'), idx
    return '', -1


def _subject_context(prior, side):
    bp=(prior or {}).get('blueprint') or {}
    subs=bp.get('subjects') or []
    idx=0 if side=='left' else (1 if len(subs)>=2 else 0)
    if idx<len(subs):
        s=subs[idx]
        return dict(tag=s.get('tag',''),features=s.get('features',''),outfit=s.get('outfit',''),
                    old_pose=s.get('pose',''),setting=bp.get('setting',''),lighting=bp.get('lighting',''),
                    layout=bp.get('layout',''),expression=s.get('expression',''),style=bp.get('style',''))
    return {}


def intent(text,prior,*,has_source=False):
    if not prior or re.search('重画整张|重新构图|全图重画',text):
        return None
    # Preserve clauses describe exclusions, never the person to edit.
    keep=r'([左右])(?:边|侧)(?:的人|那个人)?(?:保持不变|不动|别动|不变|不要改|不用改)(?=[，,。！!\s]|$)'
    protected=set(re.findall(keep,text))
    text=re.sub(keep,'',text)
    limited=LIMIT.search(text)
    localized=EXPLICIT_LOCAL_ACTION.search(text) or (has_source and (limited or protected))
    if localized and not ACTION_NON_POSE.search(text):
        # In "不要看书了，改成挥手" the first verb is obsolete.
        replacement=re.split('改成|换成|变成|改为|换为|而是',text)[-1]
        acts=ACTION_TARGET.findall(replacement)
        if acts:
            if len(set(acts))>1 or re.search('不要|别再|别让|不想|不许|先不|别改|别挥|别看',replacement):
                raise ValueError('请只说想换成的一个动作，原图未改。')
            cast=prior.get('cast',[])
            side,idx=_resolve_side(text,prior)
            if len(cast)>1:
                if len(cast)!=2 or re.search('两人都|两个都|她们都|两个人都|他们都',text):
                    raise ValueError('局部重绘一次只改一个人，请先指定一侧。')
                if not side:
                    raise ValueError('请说左边还是右边')
            if ('左' if side=='left' else '右') in protected:
                raise ValueError('要修改和保留的是同一侧，原图未改。')
            return dict(kind='action',side=side,target_idx=idx,action_zh=acts[0],
                        subject=_subject_context(prior,side))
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
    side,_=_resolve_side(text,prior)
    if side and ('左' if side=='left' else '右') in protected:
        raise ValueError('要修改和保留的是同一侧，原图未改。')
    cast=prior.get('cast',[])
    if kind!='palms' and len(cast)>1:
        if len(cast)!=2 or re.search('两人都|两个都|她们都|两个人都|他们都',text):
            raise ValueError('局部重绘一次只改一个人，请先指定一侧。')
        if not side:
            raise ValueError('请说左边还是右边')
    return dict(kind=kind,side=side)


def revised_plan(prior,edit,catalog,profiles):
    """Store the requested change for later turns, separately from the one-shot crop."""
    import qwen_bridge as qb
    kind=edit['kind']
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
        row=rows[1 if edit['side']=='right' else 0]
        row.extend(['']*(4-len(row)))
        row[1 if kind=='action' else 2]=''
        role=row[0]
        details[role]=qb.merge_detail(details.get(role,''),value,replace=(field,))
        if kind=='action':
            plan.update(interaction='各自动作',regional=True)
            for k in ('互动','手部','道具'):
                layers.pop(k,None)
    else:
        choices.pop(field,None)
        layers[field]=value
    detail=', '.join(dict.fromkeys(v.strip(' .,;') for v in layers.values() if v))
    plan.update(detail=detail,text='. '.join(filter(None,[plan.get('framing',''),detail])))
    if qb.shared_table(plan):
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
    if kind=='palms':
        if len(faces)!=2:
            raise ValueError('没有定位到两个清晰的人脸，无法确认击掌位置。')
        boxes=[b for b in boxes if faces[0][0]<b[0]<faces[1][0] and b[1]<min(f[1] for f in faces)]
    if not boxes or len(boxes)>2 or (len(boxes)==2 and (not side or kind=='palms')):
        raise ValueError('未能唯一定位修改区域，原图未改。')
    if side and len(boxes)==1 and (kind!='hand' or (boxes[0][0]<image.width/2)!=(side=='left')):
        raise ValueError('无法确认指定的左右位置，原图未改。')
    face_box=boxes[-1 if side=='right' else 0]
    others=[f for f in faces if f!=face_box]
    if kind=='action':
        # Tightly frame the target character's head, torso, and waving hand space
        # without spanning unnecessary full-height background columns.
        fx,fy,fs=face_box
        span=min(image.width,image.height,max(round(fs*2.55),round(min(image.width,image.height)*.55)))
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
    if (kind=='action' and edit.get('action_zh') in ('挥手','招手','比耶','剪刀手','举手','敬礼')
            and 'table' in (edit.get('subject') or {}).get('layout','')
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
    parts=[
        'masterpiece, best quality, highres, absurdres, safe, solo, upper body',
        sub.get('tag',''),sub.get('features',''),sub.get('outfit',''),
        'waving, one hand up, raised open palm next to head, hand upright, fingers pointing up' if wave else pose_en,
        sub.get('expression') or ('smiling, looking at viewer' if wave else ''),
        'open hand, palm facing viewer, five distinct fingers' if wave else '',
        'sitting at a table' if 'table' in sub.get('layout','') else '',
        'same camera angle, same background lighting',sub.get('style',''),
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
    if 'book' in old_pose and 'book' not in pose_en:
        neg_parts.append('book, open book, holding book, reading')
    if ('coffee' in old_pose or 'cup' in old_pose or 'tea' in old_pose) and not any(k in pose_en for k in ('coffee','cup','tea')):
        neg_parts.append('cup, mug, coffee, teacup')
    if wave:
        neg_parts.append('both hands raised, waving both hands, cheek resting on hand, hidden fingers, hand covering face, peace sign')
        neg_parts.append('missing fingers, four fingers, horizontal hand, face touching hand')
    return positive, ', '.join(neg_parts), .74 if wave else .56


def run(source,edit,mode,seed,report,recipe,generate):
    from tempfile import TemporaryDirectory
    from uuid import uuid4
    from PIL import PngImagePlugin
    import json
    with Image.open(source) as im:
        original=im.convert('RGB')
    report('正在定位需要修改的区域…')
    guide,mask,box=locate(original,edit)
    protect_previous(mask,source,edit)
    if edit['kind']=='action':
        positive,negative,strength=_action_prompt(edit)
    else:
        positive,negative,strength=SPECS[edit['kind']]
    if edit['kind']=='eyes' and edit['side']:
        positive+=', face in profile facing '+('left' if edit['side']=='right' else 'right')
    with TemporaryDirectory(prefix='pose-',dir=source.parent) as tmp:
        folder=Path(tmp)
        path=folder/'guide.png'
        guide.save(path)
        settings=recipe.get('settings') or {}
        result=generate(positive,report,mode,seed=seed,patch=(path,box,strength),
                        loras=settings.get('loras') or (),
                        extra_negative=', '.join(filter(None,[negative,recipe.get('negativeExtra')])),patch_folder=folder.name,
                        on_prompt=lambda pos,neg:recipe.update(positive=pos,negative=neg))
        with Image.open(result) as generated:
            merged=Image.composite(generated.convert('RGB'),original,mask)
        meta=PngImagePlugin.PngInfo()
        meta.add_text('NekoCanvas','local revision')
        meta.add_text('prompt',json.dumps({'4':{'inputs':{'text':positive}},'7':{'inputs':{'seed':seed}}}))
        recipe['localEdit']=dict(edit,bounds=mask.getbbox(),strength=strength)
        output=source.parent/('NekoCanvas_Local_'+uuid4().hex[:12]+'.png')
        merged.save(path,pnginfo=meta)
        path.replace(output)
    return output
