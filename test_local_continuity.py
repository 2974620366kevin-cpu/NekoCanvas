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
               room[room.index('async function ensureEditTools'):room.index('async function sendWish')])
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
