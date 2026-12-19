"""Independent, local observations of a generated picture. Never pass the brief to the observer."""
import re
import subprocess
import zipfile

import local_writer as writer
from installer import fetch

URL = 'https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/resolve/main/mmproj-F16.gguf?download=true'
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
    fetch(URL,folder/'vision.gguf',SIZE,SHA,progress)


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


def assess(fields, d):
    count = len(d['cast']) if d['multi'] else int(bool(d['choices'].get('角色')))
    full = bool(re.search(r'\bfull[- ]body\b|feet in frame',d['text'],re.I)
                or d['interaction'] in ('并肩散步','一起奔跑'))
    problems = []
    if count and count!=fields['people']:
        problems.append('人数可能不符')
    if full and fields['feet']=='no':
        problems.append('脚部可能被裁切')
    scenes = [('library','图书馆',r'library|bookshel|books?'),
              ('beach|seaside|seashore','海边',r'beach|sea|coast|ocean|shore'),
              ('classroom','教室',r'class|school')]
    for word, name, expected in scenes:
        if re.search(r'\b(?:'+word+r')\b',d['text'],re.I) and not re.search(expected,fields['setting']):
            problems.append('请核对场景 · '+name)
    if 'waving' in d['text'].lower() and not re.search('wav|greet|rais',fields['action']):
        problems.append('请核对挥手动作')
    if 'blue dress' in d['text'].lower() and 'blue' not in fields['outfit']:
        problems.append('请核对蓝色裙装')
    return dict(fields,problems=problems,expected=count,full=full)


def correction(report):
    if report.get('confirmed') and report['full'] and report['feet']=='no' and report['people']>0:
        return ('wide shot, full body, eye level, balanced composition, space around the subjects. ',
                'close-up, portrait crop')
    return None

BOTTOM = "Look only at the bottom of this picture. Which part of the main people is visible there? Output only one of these labels: SHOES (feet or shoes visible), CROPPED (the picture cuts through their torso or legs and no feet are visible), UNKNOWN (cannot tell)."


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
        return result
    finally:
        writer.LOCK.release()
