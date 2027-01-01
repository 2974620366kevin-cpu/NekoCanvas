"""Independent, local observations of a generated picture. Never pass the brief to the observer."""
import re
import subprocess
import zipfile

import local_writer as writer
from installer import fetch

URL = 'https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/resolve/main/mmproj-F16.gguf?download=true'
MIRROR_URL = 'https://hf-mirror.com/unsloth/Qwen3.5-2B-GGUF/resolve/main/mmproj-F16.gguf?download=true'
SIZE = 668227264
SHA = '7035e9cb8d7c6a9681d07eef9a364783e86ea4cd73faab2eabb4f43a101830c7'
CLI = 'llama-mtmd-cli.exe'
QUESTION = """Inspect this illustration. Return exactly five short lines. Count only main people. Feet means all shoes or feet fully inside the frame. Use this format:
People: number
Feet: yes/no/unclear
Setting: one noun
Outfit: color and clothing
Action: visible gesture"""
TEMPLATE = "{% for m in messages %}{{'<|im_start|>' + m['role'] + '\\n' + m['content'] + '<|im_end|>\\n'}}{% endfor %}{{'<|im_start|>assistant\\n<think>\\n\\n</think>\\n\\n'}}"


def ready(folder):
    return (writer.installed(folder,'2') and (folder/CLI).is_file()
            and (folder/'vision.gguf').is_file() and (folder/'vision.gguf').stat().st_size==SIZE)


def install(folder):
    writer.install(folder,'2')
    with zipfile.ZipFile(folder/'llama.zip') as z:
        z.extract(CLI,folder)
    def progress(value):
        writer.progress = int(value*100)
    last_error = None
    for candidate in (MIRROR_URL, URL):
        try:
            fetch(candidate, folder/'vision.gguf', SIZE, SHA, progress)
            return
        except Exception as exc:
            last_error = exc
    raise last_error


def parse(output):
    fields = {}
    for line in output.splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition(':')
        key = key.lower().strip()
        if not sep or key not in ('people','feet','setting','outfit','action') or key in fields:
            raise ValueError('Unrecognized observation')
        fields[key] = value.strip().lower()[:100]
    if len(fields)!=5 or fields['feet'] not in ('yes','no','unclear') or not re.fullmatch('[0-9]',fields['people']):
        raise ValueError('Incomplete observation')
    fields['people'] = int(fields['people'])
    return fields


def observe(folder, path, question=QUESTION):
    cmd = [folder/CLI, '-m',folder/'2.gguf','--mmproj',folder/'vision.gguf','--image',path,
           '-p',question,'--temp','0','--no-warmup','-t','6','-n','70','-c','2048',
           '--image-max-tokens','256','--jinja','--chat-template',TEMPLATE]
    response = subprocess.run(cmd,capture_output=True,timeout=100,stdin=subprocess.DEVNULL,
                              creationflags=subprocess.CREATE_NO_WINDOW,check=True)
    raw = response.stdout.decode('utf8').strip()
    return parse(raw) if question==QUESTION else raw.split(' ',1)[0]


SCENE_CHECKS = (
    (r'library', '图书馆', r'library|bookshel|books?|reading'),
    (r'beach|seaside|seashore', '海边', r'beach|sea|coast|ocean|shore|water'),
    (r'classroom', '教室', r'class|school|desk'),
    (r'cafe|coffee shop', '咖啡馆', r'cafe|coffee|table|window|shop'),
    (r'street|lane', '街道', r'street|road|lane|city|town|alley|sidewalk|outdoor'),
    (r'shrine|torii', '神社', r'shrine|torii|temple|gate|forest'),
    (r'park|garden|courtyard', '公园/庭院', r'park|garden|courtyard|tree|flower|grass|outdoor'),
    (r'rooftop', '天台', r'roof|sky|city|fence'),
    (r'forest|woodland', '森林', r'forest|wood|tree|nature'),
    (r'train|station|subway', '车站', r'train|station|subway|platform|rail'),
    (r'aquarium', '水族馆', r'aquarium|water|fish|blue|tunnel'),
    (r'snow|snowy', '雪景', r'snow|winter|lane|street|white'),
    (r'music room', '音乐教室', r'music|piano|room|classroom'),
    (r'bookstore|bookshop', '书店', r'book|shop|store|library|shel'),
)
ACTION_CHECKS = (
    (r'waving', '请核对挥手动作', r'wav|greet|rais'),
    (r'playing.*piano', '请核对弹钢琴动作', r'piano|play|key|sit|seat'),
    (r'playing.*guitar', '请核对弹吉他动作', r'guitar|play|strum|hold'),
    (r'reading.*book|open book', '请核对看书动作', r'read|book|hold|look|page'),
    (r'umbrella', '请核对撑伞动作', r'umbrella|hold|walk|stand'),
    (r'peace sign', '请核对剪刀手', r'peace|sign|v|finger|hand|pose'),
    (r'high[- ]?five', '请核对击掌动作', r'high|five|palm|hand|rais|clap|touch'),
    (r'holding hands', '请核对牵手动作', r'hold|hand|walk|stand|clasp'),
    (r'running', '请核对奔跑动作', r'run|jog|stride'),
    (r'sitting|seated', '请核对坐姿', r'sit|seat|chair|bench|table|desk'),
    (r'singing|microphone', '请核对唱歌动作', r'sing|mic|hold'),
    (r'mid-air jump|jumping', '请核对跳跃动作', r'jump|leap|air|mid[- ]?air|float'),
    (r'hugging|embrace', '请核对拥抱动作', r'hug|embrac|hold|close'),
    (r'kiss', '请核对亲吻动作', r'kiss|lips|embrac|close|cheek|forehead'),
    (r'back to back', '请核对背靠背姿势', r'back|turn|stand|lean'),
    (r'clinking cups|toasting', '请核对碰杯动作', r'clink|toast|cup|mug|glass|rais|drink'),
    (r'head on.*shoulder', '请核对靠肩动作', r'shoulder|lean|rest|head|sleep'),
    (r'playing.*violin', '请核对拉小提琴动作', r'violin|bow|play|hold|instrument'),
    (r'crouching|squatting|kneeling', '请核对蹲姿或跪姿', r'crouch|squat|kneel|bend|low'),
    (r'dancing', '请核对舞蹈动作', r'danc|spin|twirl|arm|step'),
    (r'looking back over.*shoulder', '请核对回眸姿势', r'look.*back|turn|shoulder|behind'),
    (r'selfie|smartphone', '请核对自拍或手机动作', r'selfie|phone|camera|hold|smile'),
    (r'stretching', '请核对伸懒腰动作', r'stretch|rais|arm|overhead'),
    (r'folding fan', '请核对折扇道具', r'fan|hold'),
    (r'camera', '请核对相机动作', r'camera|photo|hold'),
)
OUTFIT_COLORS = ('blue', 'red', 'white', 'black', 'pink', 'green', 'purple', 'yellow', 'gray')
OUTFIT_ITEMS = r'(?:dress|skirt|coat|uniform|kimono|sweater|hoodie|maid)'
COUNT_Q = "Count ONLY the main anime characters (people) clearly drawn in this picture. Ignore background silhouettes. Output only a single digit (0-9)."


def assess(fields, d):
    count = len(d['cast']) if d['multi'] else int(bool(d['choices'].get('角色')))
    bp=d.get('blueprint') or {}
    if not count and bp.get('duet_control'):
        count = 2
    checklist=bp.get('checklist') or {}
    count=count or int(checklist.get('people') or 0)
    full = bool(checklist.get('full_body') or re.search(r'\bfull[- ]body\b|feet in frame',d['text'],re.I)
                or d['interaction'] in ('并肩散步','一起奔跑'))
    problems = []
    if count and count!=fields['people']:
        problems.append('人数可能不符')
    if full and fields['feet']=='no':
        problems.append('脚部可能被裁切')
    lower_text = ' '.join(filter(None, (d['text'],bp.get('setting'),bp.get('interaction_text')))).lower()
    for word, name, expected in SCENE_CHECKS:
        if re.search(r'\b(?:'+word+r')\b', lower_text) and not re.search(expected, fields['setting']):
            problems.append('请核对场景 · '+name)
            break
    for word, label, expected in ACTION_CHECKS:
        if re.search(word, lower_text) and not re.search(expected, fields['action']):
            problems.append(label)
            break
    for color in OUTFIT_COLORS:
        if re.search(r'\b'+color+r'\s+'+OUTFIT_ITEMS+r'\b', lower_text) and color not in fields['outfit']:
            problems.append('请核对蓝色裙装' if color=='blue' and 'blue dress' in lower_text else '请核对服装颜色')
            break
    return dict(fields,problems=problems,expected=count,full=full)


def retry_improved(before, after):
    """Only promote a checked retry when a defect cleared without new warnings."""
    expected = before.get('expected') or after.get('expected')
    if expected and after.get('people') != expected:
        return False
    if before.get('full') and after.get('feet') != 'yes':
        return False
    if 'problems' not in after or not set(after['problems']) < set(before.get('problems', [])):
        return False
    for old in (before.get('audit') or {}).get('mismatches', []):
        if not old.get('confirmed'):
            continue
        if old['kind']=='swap':
            from qwen_bridge import _observed_hair
            left, right = (_observed_hair(after.get(side+'_obs') or '') for side in ('left','right'))
            if not left or not right or f'{left} left, {right} right' != old.get('expected'):
                return False
        if old['kind']=='outfit':
            color = old.get('expected_color')
            if not color or not re.search(r'\b'+re.escape(color)+r'\b',after.get('outfit') or '',re.I):
                return False
    for mismatch in (after.get('audit') or {}).get('mismatches', []):
        if mismatch.get('confirmed'):
            return False
    return True


def correction(report):
    if report.get('confirmed') and report['full'] and report['feet']=='no' and report['people']>0:
        return ('wide shot, full body, eye level, balanced composition, space around the subjects. ',
                'close-up, portrait crop')
    if report.get('count_confirmed') and report.get('expected', 0) > 0 and report['people'] != report['expected']:
        if report['expected'] == 1:
            return ('solo, single character focus, ',
                    '2girls, 2boys, multiple people, extra people, crowd, bystanders')
        return (f"wide shot clearly showing exactly {report['expected']} distinct people side by side, ",
                'solo, single person, extra people, cropped person')
    return None

BOTTOM = "Look only at the bottom of this picture. Which part of the main people is visible there? Output only one of these labels: SHOES (feet or shoes visible), CROPPED (the picture cuts through their torso or legs and no feet are visible), UNKNOWN (cannot tell)."
LEFT_RIGHT_Q = (
    "Look at the two main people from left to right. Return exactly two short lines:\n"
    "Left: hair color, outfit color and type, pose, held item\n"
    "Right: hair color, outfit color and type, pose, held item"
)
TRIO_Q = (
    "Inspect three anime characters from the viewer's left to right. For each, describe "
    "what their hands are doing and what they are holding, not items on the table. "
    "If unsure write unclear. Use exactly three lines:\n"
    "Left: hair color, clothing, hand action, held item\n"
    "Center: hair color, clothing, hand action, held item\n"
    "Right: hair color, clothing, hand action, held item"
)
PROP_Q = (
    "List only physical objects held by the people or placed right next to them "
    "(e.g. umbrella, book, cup, flowers, guitar, piano, scarf, phone). "
    "Output comma-separated nouns or none."
)


def parse_left_right(raw):
    """Parse blind left/right observation lines safely."""
    out = {}
    for line in (raw or '').splitlines():
        key, sep, val = line.partition(':')
        k = key.strip().lower()
        if k=='middle':
            k='center'
        if sep and k in ('left', 'center', 'right'):
            out[k + '_obs'] = val.strip().lower()[:140]
    return out


def observe_raw(folder, path, question, max_tokens=90):
    """Run llama-mtmd-cli and return the full decoded answer text."""
    cmd = [folder/CLI, '-m', folder/'2.gguf', '--mmproj', folder/'vision.gguf', '--image', path,
           '-p', question, '--temp', '0', '--no-warmup', '-t', '6', '-n', str(max_tokens), '-c', '2048',
           '--image-max-tokens', '256', '--jinja', '--chat-template', TEMPLATE]
    response = subprocess.run(cmd, capture_output=True, timeout=100, stdin=subprocess.DEVNULL,
                              creationflags=subprocess.CREATE_NO_WINDOW, check=True)
    return response.stdout.decode('utf8').strip()


def inspect(folder, path, data):
    if not writer.LOCK.acquire(timeout=12):
        raise RuntimeError('Busy')
    try:
        result = assess(observe(folder,path),data)
        if result['full'] and result['people']>0:
            answer = observe(folder,path,BOTTOM)
            if answer=='CROPPED' and result['feet']!='yes':
                result['feet']='no'
                result['confirmed']=True
            elif answer!='SHOES' or result['feet']!='yes':
                result['feet']='unclear'
            result = assess(result,data)
            if result['feet']=='unclear':
                result['problems'].append('全身构图待确认')
        if result['expected'] > 0 and result['people'] != result['expected']:
            second = observe(folder, path, COUNT_Q).strip()
            if re.fullmatch(r'[0-9]', second) and int(second) == result['people']:
                result['count_confirmed'] = True
        bp = data.get('blueprint')
        if bp:
            import qwen_bridge
            count=len(bp.get('subjects') or ())
            if count in (2,3) and result['people']==count:
                try:
                    raw_lr = observe_raw(folder, path, TRIO_Q if count==3 else LEFT_RIGHT_Q,
                                         max_tokens=150 if count==3 else 100)
                    result.update(parse_left_right(raw_lr))
                except Exception:
                    pass
            if (bp.get('checklist') or {}).get('props'):
                try:
                    raw_props = observe_raw(folder, path, PROP_Q, max_tokens=60)
                    result['observed_props'] = raw_props.strip().lower()[:140]
                except Exception:
                    pass
            audit = qwen_bridge.audit_observation(bp, result)
            result['audit'] = audit
            result['problems'] = list(dict.fromkeys([*result['problems'], *audit['problems']]))
            # An omitted object in the caption alone cannot establish a broken grasp.
            actionable = [m for m in audit['mismatches'] if m.get('kind') != 'prop']
            patch = qwen_bridge.build_repair_patch(bp, dict(audit, mismatches=actionable))
            if patch:
                result['repair_patch'] = patch
        return result
    finally:
        writer.LOCK.release()
