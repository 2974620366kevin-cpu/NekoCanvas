import base64
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PIL import Image, PngImagePlugin
import image_reader as reader
import moss
import workbench as w


class ImageReaderTests(unittest.TestCase):
    def test_arbitrary_node_ids_and_seed_precision(self):
        data={'36':{'inputs':{'positive':['13',0],'negative':['12',0],'seed':2**64-1}},
              '13':{'inputs':{'conditioning':['21',0]}},
              '21':{'inputs':{'text':'pink hair'}},'12':{'inputs':{'text':'noise'}}}
        r=reader.metadata({'prompt':json.dumps(data)})
        self.assertEqual((r['text'],r['negative'],r['seed']),('pink hair','noise',str(2**64-1)))
        data['13']['inputs']['conditioning']=['13',0]
        self.assertFalse(reader.metadata({'prompt':json.dumps(data)}))

    def test_a1111(self):
        r=reader.metadata({'parameters':'dog\nNegative prompt: blurry\nSteps: 20, Seed: 0, Size: 512x512'})
        self.assertEqual(r,dict(text='dog',negative='blurry',source='A1111',seed='0'))

    def test_bad_graph(self):
        for value in ('{','[]','null','{"7":null}','{"7":{"inputs":{"positive":1}}}'):
            self.assertFalse(reader.metadata({'prompt':value}))

    def test_bilingual(self):
        r=reader.parse('English: blue kimono\n\n中文：蓝色和服')
        self.assertEqual((r['text'],r['zh']),('blue kimono','蓝色和服'))

    def test_summary_is_based_on_english_only(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'sample.png'
            Image.new('RGB',(32,32)).save(path)
            with patch.object(reader.vision,'ready',return_value=True), \
                 patch.object(reader.vision,'observe_raw',return_value='Left waving. Right holding a cup.') as see, \
                 patch.object(reader,'summarize',return_value='左侧挥手，右侧捧杯。') as translate:
                result=reader.read(path,Path(tmp),'both')
                self.assertEqual(result['zh'],'左侧挥手，右侧捧杯。')
                translate.assert_called_once_with(Path(tmp),result['text'])
                see.assert_called_once()
                translate.side_effect=OSError('offline')
                fallback=reader.read(path,Path(tmp),'both')
                self.assertEqual(fallback['text'],result['text'])
                self.assertEqual(fallback['warning'],'translation')
                self.assertFalse(reader.vision.writer.LOCK.locked())

    def test_single_subject_conflicting_colors_are_rechecked(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'sample.png'
            Image.new('RGB',(32,32)).save(path)
            with patch.object(reader.vision,'ready',return_value=True), \
                 patch.object(reader.vision,'observe_raw',side_effect=[
                    '1 person, pink hair on left, blue hair on right','One girl with pink hair.']):
                self.assertEqual(reader.read(path,Path(tmp))['text'],'One girl with pink hair.')

    def test_moss_edit_prompt_is_read_from_encoder(self):
        data=moss.edit_graph('Change the dress','source.png',19,negative='blur')
        self.assertEqual(reader.metadata({'prompt':json.dumps(data)}),
                         dict(text='Change the dress',negative='blur',seed='19',source='ComfyUI'))

    def test_queued_and_active_inputs_survive_drop_rotation(self):
        ui=w.Desktop()
        with TemporaryDirectory() as tmp,patch.object(w.a,'REFERENCE_INPUT',Path(tmp)):
            sample=Path(tmp)/'sample.png'
            Image.new('RGB',(32,32)).save(sample)
            payload=base64.b64encode(sample.read_bytes()).decode()
            active=Path(ui.stage_drop(payload)['path'])
            waiting=Path(ui.stage_drop(payload)['path'])
            ui._active_ref=active
            ui._pending.append(({}, {}, '', {}, [], waiting))
            for _ in range(11):
                self.assertIn('path',ui.stage_drop(payload))
            self.assertTrue(active.exists() and waiting.exists())
            ui._active_ref=None
            ui._pending.clear()
            ui.stage_drop(payload)
            self.assertEqual(len(list(active.parent.glob('*.png'))),8)

    def test_followup(self):
        ui=w.Desktop()
        first='Anime, two girls in a cozy cafe. Left girl: heart hands. Right girl: holding coffee cup.'
        result=ui.revise_caption(first,'把背景换成图书馆，其他不变')['text']
        self.assertNotIn('cafe',result)
        self.assertIn('library',result)
        self.assertIn('heart hands',result)
        self.assertIn('holding coffee cup',result)
        self.assertIn('error',ui.revise_caption(first,'把人物换成丰川祥子'))
        after=ui.revise_caption('Anime girl with pink hair, blue eyes. Blue kimono.','保持画风，把人物换成丰川祥子')['text']
        self.assertIn('togawa sakiko',after)
        self.assertNotIn('pink hair',after)
        self.assertIn('Blue kimono',after)

    def test_no_change_is_reported(self):
        with patch('local_writer.installed',return_value=True),patch('local_writer.infer',return_value='A quiet cafe'):
            self.assertIn('error',w.Desktop().revise_caption('A quiet cafe.','桌上放一盆花'))

    def test_drop_and_approved_path_only(self):
        ui=w.Desktop()
        with TemporaryDirectory() as tmp:
            image=Path(tmp)/'example.png'
            info=PngImagePlugin.PngInfo()
            info.add_text('prompt',json.dumps({'4':{'inputs':{'text':'rose'}},'7':{'inputs':{'seed':12}}}))
            Image.new('RGB',(25,20)).save(image,pnginfo=info)
            self.assertIn('error',ui.read_picture(str(image)))
            self.assertTrue(ui._allow(image))
            with patch.object(reader.vision,'ready',return_value=False):
                self.assertEqual(ui.read_picture(str(image))['text'],'rose')
                self.assertEqual(ui.read_drop(base64.b64encode(image.read_bytes()).decode())['seed'],'12')
                self.assertTrue(ui.read_picture(str(image),'visual')['install'])
            self.assertIn('error',ui.read_drop('invalid'))
            self.assertIn('error',ui.read_picture(str(image),'unknown'))
            def observe(folder,path,prompt,max_tokens):
                with Image.open(path) as source:
                    self.assertNotIn('prompt',source.info)
                return 'blue sky'
            with patch.object(reader.vision,'ready',return_value=True),patch.object(reader.vision,'observe_raw',side_effect=observe):
                self.assertEqual(ui.read_picture(str(image),'scene')['text'],'blue sky')


class MossTests(unittest.TestCase):
    def test_inference_is_serialized_and_released_on_failure(self):
        import local_writer
        def check(*args):
            self.assertTrue(local_writer.LOCK.locked())
            raise RuntimeError('failed')
        with patch.object(moss,'_render',side_effect=check),self.assertRaisesRegex(RuntimeError,'failed'):
            moss.generate(None,'garden',print,123,{},'')
        self.assertFalse(local_writer.LOCK.locked())
    def test_official_graph(self):
        for key in moss.SIZES:
            for fast in (True,False):
                graph=moss.graph('花园',123,key,fast)
                self.assertEqual(graph['2']['inputs']['type'],'moss_image')
                self.assertEqual(graph['6']['class_type'],'EmptyFlux2LatentImage')
                self.assertEqual(graph['4']['inputs']['text'],'花园')
                for dim in ('width','height'):
                    self.assertEqual(graph['6']['inputs'][dim]%16,0)
                self.assertEqual(graph['7']['inputs']['steps'],16 if fast else 25)
                self.assertEqual(graph['9']['inputs']['images'],['8',0])
                self.assertNotIn('18',graph)
                self.assertNotIn('40',graph)

    def test_guard(self):
        ui=w.Desktop()
        with patch.object(moss,'ready',return_value=True):
            for key in ('localEdit','loras','face','reference','multi','enhance'):
                self.assertIn('error',ui.submit(dict(engine='moss',export='原尺寸',**{key:True})))
        with patch.object(moss,'ready',return_value=False):
            self.assertIn('error',ui.submit(dict(engine='moss')))

    def test_download_retry(self):
        with TemporaryDirectory() as tmp,patch.object(moss,'fetch',side_effect=[OSError(),None,None,None]) as f:
            moss.install(Path(tmp))
            self.assertEqual(f.call_count,4)
            self.assertEqual(f.call_args_list[0].args[1:4],f.call_args_list[1].args[1:4])
            self.assertFalse(moss.LOCK.locked())

    def test_reader_facing_shot_and_eye_rules(self):
        self.assertIn('facing',reader.QUESTION.lower())
        self.assertIn('eye state',reader.QUESTION.lower())
        self.assertIn('never guess',reader.QUESTIONS['action'].lower())
        self.assertIn('over shoulder',reader.QUESTIONS['framing'].lower())
        self.assertEqual(reader.parse('full body, close-up, front view','framing')['text'],'close-up, front view')
        self.assertEqual(reader.parse('wide shot, upper body, side profile','framing')['text'],'upper body, side profile')

    def test_moss_edit_graph_and_serialization(self):
        import local_writer
        for fast,steps,mp in ((True,18,0.75),(False,30,1.0)):
            g=moss.edit_graph('Change dress to black','moss-edit/source.png',42,fast=fast)
            self.assertEqual(len(g),14)
            self.assertEqual(g['10']['class_type'],'LoraLoaderModelOnly')
            self.assertEqual(g['10']['inputs']['lora_name'],'moss_image_edit_lora_rank_64_bf16.safetensors')
            self.assertEqual(g['11']['class_type'],'SkipLayerGuidanceDiTSimple')
            self.assertEqual(g['11']['inputs']['single_layers'],'22')
            self.assertEqual(g['13']['inputs']['megapixels'],mp)
            for nid in ('4','5'):
                self.assertEqual(g[nid]['class_type'],'TextEncodeMOSSImageEdit')
                self.assertEqual(g[nid]['inputs']['edit_format'],'Moss-Image-Edit')
                self.assertEqual(g[nid]['inputs']['images.image_0'],['13',0])
            self.assertEqual(g['7']['inputs']['steps'],steps)
            self.assertEqual(g['7']['inputs']['cfg'],4.0)
            self.assertNotIn('18',g)
            self.assertNotIn('40',g)

        def check(*args):
            self.assertTrue(local_writer.LOCK.locked())
            raise RuntimeError('edit_boom')
        with patch.object(moss,'_render_edit',side_effect=check),self.assertRaisesRegex(RuntimeError,'edit_boom'):
            moss.edit(None,'src.png','change',print,123,{},'')
        self.assertFalse(local_writer.LOCK.locked())

    def test_moss_edit_guards_stage_drop_and_revise_pick_installed(self):
        import local_writer
        ui=w.Desktop()
        with TemporaryDirectory() as tmp:
            img_path=Path(tmp)/'src.png'
            Image.new('RGB',(32,24),'white').save(img_path)
            b64=base64.b64encode(img_path.read_bytes()).decode()
            with patch.object(w.a,'REFERENCE_INPUT',Path(tmp)/'ref'):
                staged=ui.stage_drop(b64)
                self.assertIn('path',staged)
                self.assertTrue(Path(staged['path']).is_file())
                self.assertIn('error',ui.stage_drop('not-valid-base64'))
                with patch.object(moss,'edit_ready',return_value=False):
                    self.assertIn('error',ui.submit(dict(engine='moss',mossEdit=True,text='change',reference=staged['path'],export='原尺寸',vision='off')))
                with patch.object(moss,'edit_ready',return_value=True):
                    self.assertIn('error',ui.submit(dict(engine='moss',mossEdit=True,text='change',reference='',export='原尺寸',vision='off')))
                    self.assertIn('error',ui.submit(dict(engine='moss',mossEdit=True,text='change',reference=staged['path'],face=True,export='原尺寸',vision='off')))
                    with patch.object(ui,'_next'):
                        ok=ui.submit(dict(engine='moss',mossEdit=True,text='Change coat to black',reference=staged['path'],
                                          export='原尺寸',vision='off',pack='',strength=0.65,trigger='',refMode='角色',
                                          fidelity='均衡',count=1,mode=w.a.FAST,choices={},cast=[],interaction='各自动作',
                                          regional=False,multi=False,face=False,hand=False,enhance=False,preset=w.a.CUSTOM))
                        self.assertIn('id',ok)
        # revise_caption respects pick_installed() (e.g. 4B when installed)
        with patch.object(local_writer,'installed',side_effect=lambda folder,s:s=='4'), \
             patch.object(local_writer,'infer',return_value='A cozy library') as mock_infer:
            res=ui.revise_caption('A quiet cafe.','add flowers')
            self.assertEqual(res['text'],'A cozy library')
            self.assertEqual(mock_infer.call_args.args[1],'4')
