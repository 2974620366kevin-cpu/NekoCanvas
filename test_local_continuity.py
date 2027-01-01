"""A crop is a one-shot operation. Its meaning should survive later turns."""
import copy
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image

import catalog
import local_writer
import pose_edit
import qwen_bridge
import setup_detailer
import workbench as w
from test_workbench import draft


class LocalContinuity(unittest.TestCase):
    def setUp(self):
        self.app=w.Desktop()
        self.left='邦邦 · 丰川祥子'
        self.right='邦邦 · 千早爱音'
        self.prior=dict(
            cast=[[self.left,'','',''],[self.right,'日常 · 翻开书页','','']],
            subjectDetails={self.left:'white sweater, holding coffee',self.right:'green jacket, reading a book'},
            choices={},interaction='各自动作',regional=False,source='爱音看书',
            layers={'场景':'cafe by the window'},framing='upper body',text='upper body. cafe by the window')
        self.prior['blueprint']=qwen_bridge.build_blueprint(self.prior,w.CAT,w.a.CHARACTERS)

    def local(self,line,prior):
        with patch.object(w,'gallery_file',return_value=Path('source.png')):
            result=self.app.imagine(line,prior,'source.png')
        self.assertNotIn('error',result)
        edit=result.pop('localEdit')
        return result,edit

    def test_wave_then_scene(self):
        snapshot=copy.deepcopy(self.prior)
        plan,edit=self.local('右边改成挥手，其他不变',self.prior)
        self.assertEqual((edit['kind'],edit['side']),('action','right'))
        self.assertIn('book',edit['subject']['old_pose'])
        self.assertEqual(snapshot,self.prior)
        self.assertNotIn('book',str(plan['blueprint']))
        self.assertEqual(plan['source'],'')
        with patch.object(local_writer,'installed',return_value=False):
            next_plan=local_writer.compose('.', '2', '把背景换成图书馆',self.app.direct,w.CAT,w.a.CHARACTERS,plan)
        self.assertEqual(next_plan['choices']['场景'],'图书馆')
        left,right=next_plan['blueprint']['region_prompts']
        self.assertIn('coffee',left)
        self.assertIn('green jacket',right)
        self.assertIn('wave',right)
        self.assertNotIn('book',right)

    def test_second_person_and_replacement(self):
        wave,_=self.local('只改爱音的动作，不要看书了，换成挥手',self.prior)
        eyes,_=self.local('让左边闭眼，右边不变',wave)
        self.assertIn('closed eyes',eyes['blueprint']['subjects'][0]['expression'])
        change,_=self.local('左边不动，右边改成托腮',eyes)
        self.assertEqual(change['blueprint']['subjects'][0],eyes['blueprint']['subjects'][0])
        self.assertIn('resting chin',change['blueprint']['subjects'][1]['pose'])
        self.assertNotIn('wave',str(change))
        self.assertNotIn('other arm',str(change))
        for pose in pose_edit.ACTION_EN.values():
            with self.subTest(pose=pose):
                self.assertEqual(set(qwen_bridge.subject_parts(pose)),{'动作'})

    def test_confirm_side_and_prevent_rejected_action(self):
        for phrase in ['只让她挥手','只改左边爱音的动作，换成挥手','右边不动，右边改成挥手',
                       '只让右边不要挥手','局部重绘右边比耶和挥手']:
            with self.subTest(phrase=phrase):
                self.assertTrue(self.app.imagine(phrase,self.prior,'source.png')['localOnly'])
        self.assertIsNone(pose_edit.intent('重画整张，右边改成挥手，其他不变',self.prior,has_source=True))

    def test_protected_names_and_positions(self):
        for line in ('别动左边的女孩，只让右边闭眼','祥子保持不变，右一闭眼',
                     '只让爱音闭眼，保留左边的丰川祥子','别动祥子，右边改成挥手'):
            with self.subTest(line=line):
                plan,edit=self.local(line,self.prior)
                self.assertEqual(edit['side'],'right')
                self.assertEqual(plan['focusRole'],self.right)
        for line in ('不要动爱音，只让右边闭眼','左三闭眼','左一和右一闭眼',
                     '别动左边的爱音，只让右边闭眼','只让右边的祥子闭眼'):
            with self.subTest(line=line),self.assertRaises(ValueError):
                pose_edit.intent(line,self.prior,has_source=True)

    def test_ordinal_positions(self):
        trio=dict(cast=[[self.left],['邦邦 · 若叶睦'],[self.right]])
        for line,idx in [('从右数第二个闭眼',1),('左2闭眼',1),('最左的女孩闭眼',0),
                         ('从左起第三个闭眼',2),('右一闭眼',2)]:
            self.assertEqual(pose_edit.intent(line,trio,has_source=True)['target_idx'],idx)
        self.assertEqual(pose_edit._resolve_side('左手挥手，右手比耶',trio),('',-1))

    def test_close_then_smile_keeps_one_eye_state(self):
        prior=dict(self.prior,subjectDetails={self.left:'open eyes',self.right:'eyes open smiling, looking at camera'})
        plan,_=self.local('左一不动，只让右一闭眼',prior)
        self.assertNotIn('eyes open',plan['subjectDetails'][self.right])
        plan,_=self.local('再只让她微笑',plan)
        self.assertEqual(plan['subjectDetails'][self.left],'open eyes')
        right=plan['blueprint']['subjects'][1]
        self.assertIn('closed eyes',right['expression'])
        self.assertIn('smile',right['expression'])
        self.assertNotIn('looking at camera',right['pose'])

    def test_portrait_overlap_excludes_contact(self):
        prior=dict(self.prior,framing='upper body',regional=True,layers={},
                   subjectDetails={self.left:'facing front, looking at camera',
                                   self.right:'facing forward, looking at camera'})
        plan,_=self.local('只让右边闭眼',prior)
        self.assertFalse(plan['regional'])
        self.assertTrue(plan['blueprint']['soft_regions'])
        for changes in (dict(interaction='双人 · 击掌'),dict(layers={'互动':'holding hands'}),
                        dict(framing='full body'),dict(subjectDetails={self.left:'facing front'})):
            self.assertFalse(qwen_bridge.shared_portrait(dict(prior,**changes)))

    def test_solo_keeps_layers(self):
        solo=dict(cast=[],choices={'角色':self.left,'动作':'日常 · 翻开书页'},layers={'服装':'green jacket','动作':'reading'},
                  interaction='各自动作',regional=False,text='reading',framing='upper body')
        new,_=self.local('只改动作，改成挥手',solo)
        self.assertIn('wave',new['text'])
        self.assertNotIn('reading',new['text'])
        self.assertEqual(new['layers']['服装'],'green jacket')
        self.assertNotIn('动作',new['choices'])

    def test_table_guard_is_conditional(self):
        mask=Image.new('L',(800,600),255)
        face=600,230,210
        first=pose_edit.protect_table(mask,face,'right',[(150,420,130),(565,280,95)])
        self.assertEqual(first.getpixel((565,280)),255)
        self.assertEqual(first.getpixel((565,500)),0)
        for hands in [[],[(565,488,100)],[(185,150,100)]]:
            self.assertIs(pose_edit.protect_table(mask,face,'right',hands),mask)

    def test_clear_book_is_explicit_and_scoped(self):
        for text in ('只让右边比心','只让爱音比心，保留桌上的书','只让爱音比心，别拿走桌上的书'):
            _,edit=self.local(text,self.prior)
            self.assertFalse(edit.get('clearBook'))
        for text in ('让爱音比心，拿走桌上的书','把右边改成比心，桌上的书也拿走，其他别动',
                     '只改爱音的动作，改成比心，去掉书','让爱音比心，桌上的书不要了'):
            plan,edit=self.local(text,self.prior)
            self.assertTrue(edit['clearBook'])
            self.assertEqual(edit['side'],'right')
            self.assertIn('heart',plan['blueprint']['subjects'][1]['pose'])
            self.assertNotIn('book',str(plan['blueprint']))
            self.assertNotIn('clearBook',plan)
        for text in ('只改左边比心，拿走桌上的书','只让右边看书，去掉书','拿走桌上的书'):
            with self.assertRaises(ValueError):
                pose_edit.intent(text,self.prior,has_source=True)

    def test_clear_guide_never_crosses_midline(self):
        from PIL import ImageChops
        for side,fx,other in [('left',200,(400,0,800,600)),('right',600,(0,0,400,600))]:
            image=Image.new('RGB',(800,600),'black')
            image.paste('white',(300,450,500,600))
            box=(fx,300,600)
            guide,mask,crop=pose_edit._clear_book_guide(image.copy(),Image.new('L',image.size),
                                                       (fx,200,200),side,box)
            self.assertEqual(crop,box)
            self.assertTrue(mask.getbbox())
            self.assertIsNone(mask.crop(other).getbbox())
            self.assertIsNone(ImageChops.difference(guide,image).crop(other).getbbox())
            self.assertIsNone(mask.crop((0,0,800,350)).getbbox())

    def test_followup_uses_previous_reader_once(self):
        plan,_=self.local('只让爱音比心',self.prior)
        follow,edit=self.local('桌上的书还在，把书拿走',plan)
        self.assertEqual((edit['kind'],edit['side']),('table','right'))
        self.assertEqual(plan['blueprint'],follow['blueprint'])
        self.assertNotIn('previousReader',follow)
        self.assertEqual(pose_edit.intent('桌上的书怎么还在？',plan,has_source=True)['kind'],'table')
        self.assertIsNone(pose_edit.intent('我希望书还在',plan,has_source=True))
        with self.assertRaises(ValueError):
            pose_edit.intent('左边，拿走桌上的书',plan,has_source=True)

    def test_table_second_pass_failure_leaves_original_only(self):
        _,edit=self.local('只让爱音比心，拿走桌上的书',self.prior)
        def locate(im,change):
            return im.copy(),Image.new('L',im.size,255),(32,32,64)
        def render(prompt,report,mode,**kwargs):
            if 'tabletop' in prompt:
                raise RuntimeError('cancelled')
            return kwargs['patch'][0]
        with TemporaryDirectory() as folder,patch.object(pose_edit,'locate',side_effect=locate):
            src=Path(folder)/'source.png'
            Image.new('RGB',(64,64)).save(src)
            original=src.read_bytes()
            with self.assertRaisesRegex(RuntimeError,'cancelled'):
                pose_edit.run(src,edit,'fine',42,lambda _:None,{},render)
            self.assertEqual(list(src.parent.iterdir()),[src])
            self.assertEqual(src.read_bytes(),original)

    def test_whole_book_can_follow_pages_but_not_a_protected_side(self):
        for suffix,whole in (('',True),('，左边别动',False),('，其他保持不变',False)):
            _,edit=self.local('只让爱音比心，拿走桌上的整本书'+suffix,self.prior)
            self.assertEqual(bool(edit.get('wholeBook')),whole)
        src=Image.new('RGB',(1440,960),(35,35,35))
        src.paste((130,100,70),(390,603,840,768))
        src.paste((245,240,230),(500,635,790,705))
        mask=Image.new('L',src.size)
        mask.paste(255,(310,676,720,960))
        for side,x in [('left',467),('right',973)]:
            if side=='right':
                src=src.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                mask=mask.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            args=(src,side,(x,437,302),(src,mask,(720,480,960)))
            strict=pose_edit._raised_desk(*args)[1]
            wide=pose_edit._raised_desk(*args,whole=True)[1]
            self.assertIsNone(strict.crop((720,0,1440,960) if side=='left' else (0,0,720,960)).getbbox())
            self.assertEqual(wide.getpixel((760 if side=='left' else 680,660)),255)
            self.assertEqual(wide.getpixel((840 if side=='left' else 600,660)),0)
            self.assertEqual(wide.getpixel((720,820)),0)
            for book in (strict,wide):
                guide,area,shift=pose_edit._reader_patch(src,side,(src,book,None),args[-1][-1])
                self.assertEqual(shift>0,side=='left')
                self.assertEqual(area.getpixel((760 if side=='left' else 680,660)),
                                 255 if book is wide else 0)
                lo,_,hi,_=area.getbbox()
                start=0 if side=='left' else src.width-src.height
                self.assertGreaterEqual(lo+shift,start)
                self.assertLessEqual(hi+shift,start+src.height)

    def test_anchor_uses_original_book_bounds_and_new_occlusions(self):
        from PIL import ImageChops
        src=Image.new('RGB',(800,600),'brown')
        anchor_mask=Image.new('L',src.size)
        anchor_mask.paste(255,(160,360,395,530))
        anchor=(src,anchor_mask,(200,300,600))
        changed=Image.new('RGB',src.size,'white')
        guide,mask,box=pose_edit._anchored_table(changed,anchor,[(300,410,50)],(180,265,180))
        self.assertEqual(mask.getbbox(),anchor_mask.getbbox())
        self.assertEqual(mask.getpixel((300,410)),0)
        self.assertEqual(mask.getpixel((210,370)),255)
        self.assertIsNone(ImageChops.difference(changed,guide).crop((400,0,800,600)).getbbox())
        with self.assertRaisesRegex(ValueError,'遮挡'):
            pose_edit._anchored_table(changed,anchor,[(270,450,245)],(180,265,180))

    def test_incompatible_saved_stack_stops_before_queue(self):
        bad='old.safetensors'
        with patch.object(w,'local_packs',return_value=[bad]), \
             patch.object(catalog,'inspect_lora',return_value={'compatible':False,'reason':'SDXL'}):
            for d in (dict(draft(),pack=bad),dict(draft(),loras=[{'name':bad}])):
                self.assertIn('SDXL',self.app.submit(d)['error'])
            self.assertFalse(self.app._pending)

    def test_component_hash_and_mirror_fallback(self):
        import hashlib
        from io import BytesIO
        good=b'placeholder for verified weights'
        models={'hand':('1','revision',hashlib.sha256(good).hexdigest())}
        with TemporaryDirectory() as tmp, patch.object(setup_detailer,'__file__',str(Path(tmp)/'setup.py')), \
             patch.object(setup_detailer,'MODELS',models), \
             patch.object(setup_detailer,'urlopen',side_effect=[BytesIO(b'bad'),BytesIO(good)]) as http:
            setup_detailer.install()
            setup_detailer.install()
            self.assertEqual(http.call_count,2)
            self.assertEqual((Path(tmp)/'detectors'/'hand.onnx').read_bytes(),good)

    @unittest.skipUnless(shutil.which('node'),'Node required')
    def test_opt_in_and_quick_quality(self):
        room=Path(__file__).with_name('room.js').read_text('utf8')
        self.assertNotIn('quickPrompts',room)
        logic=(room[room.index('async function initRoom'):room.index('function newRoom')]+
               room[room.index('function readTurn'):room.index('async function sendWish')])
        subprocess.run(['node','-'],check=True,encoding='utf8',input=logic+r"""
const assert=require('node:assert/strict'), L=s=>s, newRoom=()=>{}, roomLanguage=()=>{}, showRoom=()=>{};
const db={chatPrefs:{quality:'快速预览'},fine:true},prefs={lang:'zh'},roomActive={},canUsePack=()=>true;
let installed=0,accept=false,ready=false;
const $=()=>({open:false,addEventListener:(_,f)=>f()});
const ask=(_,__,fn)=>{if(accept)fn()};
const call=async key=>{
 if(key==='chat_history')return [];
 if(key==='setup')return {checks:{'面部细化':ready}};
 if(key==='install_detectors'){installed++;return {ready:true}}
};
(async()=>{
 const history={turns:[{plan:{cast:[['邦邦 · 长崎素世'],['邦邦 · 千早爱音'],['邦邦 · 椎名立希']]},
                        image:'x.png',job:{}},{reply:'哪位？',pending:'再让她闭眼',base:0}]};
 assert.equal(readTurn(history,'中间').text,'中间闭眼');
 assert.equal(readTurn(history,'爱音').text,'千早爱音闭眼');
 history.turns[1].pending='只让她比心';
 assert.equal(readTurn(history,'右边').text,'只让右边比心');
 await initRoom();
 assert.equal(roomQuality,'快速预览');
 const run=()=>ensureEditTools({kind:'action'},null,roomActive,{});
 assert.equal(await run(),false);
 assert.equal(installed,0);
 accept=true;
 assert.equal(await run(),true);
 ready=true;
 assert.equal(await run(),true);
 assert.equal(installed,1);
})().catch(err=>{console.error(err);process.exitCode=1});
""")
