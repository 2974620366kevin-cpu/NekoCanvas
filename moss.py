"""Optional ComfyUI MOSS-Image SFT quantized text-to-image backend."""
import threading
from installer import fetch

FILES = (
    ('diffusion_models/moss_image_sft_int8_convrot.safetensors',5413698958,'b4d1475bc7eeffd7b809e82ea13a1fba1fb85c4e18365af3813722faa5c0fe4f'),
    ('text_encoders/qwen3.5_9b_w4a8_gptq.safetensors',7343591088,'4cc6a1543ad2061806da46f35f90cadb4801dcba246c44782cf42ec0feb6407c'),
    ('vae/flux2-vae_small.safetensors',249521340,'d8d52ba036475f5fb07c8b435e176d3d97ebfa82f0d1a1c317f9cc1e25bd013b'),
)
EDIT_LORA = (
    'loras/moss_image_edit_lora_rank_64_bf16.safetensors',
    297382216,
    '17a48b8c605dcffdedb92a2b887d18cf316505be90802717669fb6556098dcdf',
)
EDIT_NEGATIVE='nsfw, worst quality, bad anatomy, watermark, jpeg artifact'
URL='https://huggingface.co/Comfy-Org/MOSS-Image/resolve/main/'
MIRROR='https://modelscope.cn/models/Comfy-Org/MOSS-Image/resolve/master/'
LOCK=threading.Lock()
progress=0

def ready(root):
    return all((root/path).is_file() and (root/path).stat().st_size==size for path,size,_ in FILES)

def edit_ready(root):
    path,size,_=EDIT_LORA
    return ready(root) and (root/path).is_file() and (root/path).stat().st_size==size

def _install_items(root,items):
    global progress
    if not LOCK.acquire(False):
        raise ValueError('MOSS 正在安装')
    try:
        pending=[(p,s,h) for p,s,h in items if not ((root/p).is_file() and (root/p).stat().st_size==s)]
        total=sum(s for _,s,_ in pending) or 1
        done=progress=0
        for path,size,sha in pending:
            def report(fraction):
                global progress
                progress=int(100*(done+fraction*size)/total)
            try:
                fetch(MIRROR+path,root/path,size,sha,report)
            except (OSError,ValueError):
                fetch(URL+path,root/path,size,sha,report)
            done+=size
        progress=100
    finally:
        LOCK.release()

def install(root):
    _install_items(root,FILES)

def install_edit(root):
    _install_items(root,(*FILES,EDIT_LORA))


SIZES={'square':(1024,1024),'landscape':(1152,768),'portrait':(768,1152),
       'wide':(1280,720),'tall':(720,1280)}
NEGATIVE='worst quality, bad anatomy, watermark, jpeg artifact'

def graph(prompt,seed,aspect='',fast=False,negative=''):
    width,height=SIZES.get(aspect,SIZES['square'])
    if fast:
        width,height=(round(v*.75/16)*16 for v in (width,height))
    def node(kind,**inputs):
        return dict(class_type=kind,inputs=inputs)
    model,encoder,vae=[path.split('/')[1] for path,_,_ in FILES]
    return {
        '1':node('UNETLoader',unet_name=model,weight_dtype='default'),
        '2':node('CLIPLoader',clip_name=encoder,type='moss_image',device='default'),
        '3':node('VAELoader',vae_name=vae),
        '4':node('CLIPTextEncode',text=prompt,clip=['2',0]),
        '5':node('CLIPTextEncode',text=negative or NEGATIVE,clip=['2',0]),
        '6':node('EmptyFlux2LatentImage',width=width,height=height,batch_size=1),
        '7':node('KSampler',model=['1',0],positive=['4',0],negative=['5',0],
                 latent_image=['6',0],seed=seed,steps=16 if fast else 25,
                 cfg=2.5,sampler_name='er_sde',scheduler='simple',denoise=1.0),
        '8':node('VAEDecode',samples=['7',0],vae=['3',0]),
        '9':node('SaveImage',images=['8',0],filename_prefix='NekoCanvas_MOSS'),
    }


def generate(app,prompt,report,seed,settings,negative):
    import local_writer
    # On 16 GB hosts overlapping the multimodal helper with the 9B
    # text encoder can cause sustained paging. Do not block the UI.
    if local_writer.LOCK.locked():
        report('正在等待本地助手释放内存…')
    if not local_writer.LOCK.acquire(timeout=120):
        raise ValueError('本地助手仍在忙，请稍后重试')
    try:
        return _render(app,prompt,report,seed,settings,negative)
    finally:
        local_writer.LOCK.release()


def _render(app,prompt,report,seed,settings,negative):
    app.start_comfy(report)
    clip=app.request('/object_info/CLIPLoader').get('CLIPLoader',{})
    if 'moss_image' not in str(clip.get('input',{})):
        raise ValueError('请更新 ComfyUI 以支持 MOSS-Image / Update ComfyUI for MOSS-Image')
    report('MOSS · 正在加载编码器和绘图模型…')
    workflow=graph(prompt,seed,settings['aspect'],settings['mode']==app.FAST,negative)
    return app.run_workflow(workflow,report)


def edit_graph(prompt,image_name,seed,fast=False,negative=''):
    def node(kind,**inputs):
        return dict(class_type=kind,inputs=inputs)
    model,encoder,vae=[path.split('/')[1] for path,_,_ in FILES]
    lora=EDIT_LORA[0].split('/')[1]
    return {
        '1':node('UNETLoader',unet_name=model,weight_dtype='default'),
        '2':node('CLIPLoader',clip_name=encoder,type='moss_image',device='default'),
        '3':node('VAELoader',vae_name=vae),
        '10':node('LoraLoaderModelOnly',model=['1',0],lora_name=lora,strength_model=1.0),
        '11':node('SkipLayerGuidanceDiTSimple',model=['10',0],double_layers='',single_layers='22',
                  start_percent=0.0,end_percent=1.0),
        '12':node('LoadImage',image=image_name),
        '13':node('ImageScaleToTotalPixels',image=['12',0],upscale_method='lanczos',
                  megapixels=0.75 if fast else 1.0,resolution_steps=16),
        '14':node('GetImageSize',image=['13',0]),
        '4':{
            'class_type':'TextEncodeMOSSImageEdit',
            'inputs':{'clip':['2',0],'vae':['3',0],'prompt':prompt,
                      'edit_format':'Moss-Image-Edit','image_strength':1.0,'images.image_0':['13',0]},
        },
        '5':{
            'class_type':'TextEncodeMOSSImageEdit',
            'inputs':{'clip':['2',0],'vae':['3',0],'prompt':negative or EDIT_NEGATIVE,
                      'edit_format':'Moss-Image-Edit','image_strength':1.0,'images.image_0':['13',0]},
        },
        '6':node('EmptyFlux2LatentImage',width=['14',0],height=['14',1],batch_size=1),
        '7':node('KSampler',model=['11',0],positive=['4',0],negative=['5',0],
                 latent_image=['6',0],seed=seed,steps=18 if fast else 30,
                 cfg=4.0,sampler_name='euler',scheduler='normal',denoise=1.0),
        '8':node('VAEDecode',samples=['7',0],vae=['3',0]),
        '9':node('SaveImage',images=['8',0],filename_prefix='NekoCanvas_MOSS_Edit'),
    }


def edit(app,source_path,prompt,report,seed,settings,negative):
    import local_writer
    if local_writer.LOCK.locked():
        report('正在等待本地助手释放内存…')
    if not local_writer.LOCK.acquire(timeout=120):
        raise ValueError('本地助手仍在忙，请稍后重试')
    try:
        return _render_edit(app,source_path,prompt,report,seed,settings,negative)
    finally:
        local_writer.LOCK.release()


def _render_edit(app,source_path,prompt,report,seed,settings,negative):
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from PIL import Image, ImageOps
    app.start_comfy(report)
    clip=app.request('/object_info/CLIPLoader').get('CLIPLoader',{})
    if 'moss_image' not in str(clip.get('input',{})):
        raise ValueError('请更新 ComfyUI 以支持 MOSS-Image / Update ComfyUI for MOSS-Image')
    if 'TextEncodeMOSSImageEdit' not in app.request('/object_info/TextEncodeMOSSImageEdit'):
        raise ValueError('请更新 ComfyUI 以支持 MOSS 原图编辑 / Update ComfyUI for MOSS Image Edit')
    app.REFERENCE_INPUT.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix='moss-edit-',dir=app.REFERENCE_INPUT) as folder:
        target=Path(folder)/'source.png'
        with Image.open(source_path) as im:
            ImageOps.exif_transpose(im).convert('RGB').save(target)
        rel_path=target.relative_to(app.REFERENCE_INPUT).as_posix()
        report('MOSS · 正在编码原图与修改指令…')
        workflow=edit_graph(prompt,rel_path,seed,settings['mode']==app.FAST,negative)
        return app.run_workflow(workflow,report)
