"""Seeds must follow the displayed image across automatic review and chat edits."""
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import workbench as w
from test_workbench import draft


class ReviewSeedTests(unittest.TestCase):
    def test_swap_needs_positive_evidence(self):
        import vision
        old=dict(expected=2,problems=['swap'],audit=dict(mismatches=[
            dict(kind='swap',confirmed=True,expected='blue left, pink right')]))
        new=dict(people=2,problems=[],left_obs='blue hair')
        self.assertFalse(vision.retry_improved(old,new))
        self.assertFalse(vision.retry_improved(old,dict(new,right_obs='unclear')))
        self.assertTrue(vision.retry_improved(old,dict(new,right_obs='pink hair')))

    def test_action_grounding(self):
        import qwen_bridge as q
        layers={'动作':'tying her hair, giving a bouquet'}
        q.ground_actions('扎高马尾的女孩正抱着花束奔跑', layers, False)
        self.assertEqual(layers['动作'], 'high ponytail, cradling a bouquet, running mid-stride')
        for source in ('正在扎高马尾，送给她花束','穿跑步鞋','两位女孩奔跑','不要奔跑','两位女性，左边抱花束，右边喝茶'):
            original={'动作':'tying her hair, giving a bouquet'}
            plan=q.rescue_missing_semantics(source, {'layers':original.copy()})
            self.assertEqual(plan['layers']['动作'],original['动作'])

    def test_uncertain_count_and_prop_only_are_not_repaired(self):
        import vision
        data=dict(multi=False,cast=[],choices={},text='',interaction='',blueprint={'duet_control':True})
        fields=dict(people=4,feet='yes',setting='',action='',outfit='')
        audit=dict(problems=['核对花束'],mismatches=[dict(kind='prop',confirmed=True)])
        with patch('vision.observe',side_effect=[fields,'3']),patch('qwen_bridge.audit_observation',return_value=audit):
            result=vision.inspect(None,None,data)
        self.assertEqual(result['expected'],2)
        self.assertIn('核对花束', result['problems'])
        self.assertNotIn('count_confirmed',result)
        self.assertNotIn('repair_patch',result)

    def check_run(self, first_seed, expected_seeds, *, retained=False, **options):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            app = w.Desktop()
            data = dict(draft(), seed=str(first_seed), **options)
            job = {'id': 1}
            seeds = []

            def draw(*args, seed, **kwargs):
                seeds.append(seed)
                image = folder / f'{len(seeds)}.png'
                image.touch()
                return image

            with patch.object(w.a, 'BINDINGS', folder / 'bindings.json'), patch.object(w.a, 'generate', draw):
                app._work(job, data, *w.prepare(data), None)
            self.assertFalse(job.get('error'), job)
            self.assertEqual(seeds, expected_seeds)
            shown = app.status(0, False)['recent'][0]
            selected=seeds[0] if retained else seeds[-1]
            if retained:
                self.assertTrue(shown['vision']['retained'])
                self.assertEqual(shown['image'],'1.png')
                self.assertTrue((folder/'2.png').exists())
                self.assertNotIn('first',shown)
            self.assertEqual(shown['seed'], str(selected))
            recipe = w.studio.read_json(w.studio.recipe_path(folder / shown['image']), {})
            self.assertEqual(recipe['seed'], selected)

    def test_bad_or_unverified_retry_keeps_original(self):
        original=dict(problems=['wrong count'],expected=2,people=4,count_confirmed=True)
        for candidate in (dict(problems=[],people=3), dict(problems=['new defect'],people=2),
                          dict(problems=[],people=2,audit={'mismatches':[{'confirmed':True}]}),
                          RuntimeError('review interrupted')):
            with self.subTest(candidate=candidate),patch('vision.inspect',side_effect=[original,candidate]):
                self.check_run(123,[123,124],vision='repair',retained=True)

    def test_targeted_retry_respects_seed_policy(self):
        large = 2**64 - 1
        for bump in (False, True):
            first = dict(problems=['review'], repair_patch=dict(bump_seed=bump))
            with self.subTest(bump=bump), patch('vision.inspect', side_effect=[first, dict(problems=[])]):
                self.check_run(large, [large, 0 if bump else large], vision='repair', blueprint={'anchor': 'park'})

    def test_legacy_retry_and_batch_still_advance(self):
        large = 2**53 + 1
        cropped = dict(problems=['crop'], confirmed=True, full=True, people=1, feet='no')
        with patch('vision.inspect', side_effect=[cropped, dict(problems=[],feet='yes',people=1)]):
            self.check_run(large, [large, large+1], vision='repair')
        self.check_run(large, [large, large+1, large+2], count=3)

    @unittest.skipUnless(shutil.which('node'), 'Node required for chat tests')
    def test_chat_persists_and_reuses_exact_result_seed(self):
        root = Path(__file__).resolve().parent
        room = (root/'room.js').read_text('utf8')
        ui = (root/'ui.js').read_text('utf8')
        logic = '\n'.join([
            room[room.index('function persistRoom'):room.index('function roomLanguage')],
            room[room.index('let roomRevision'):room.index('function compareTurns')],
            ui[ui.index('async function buildDrawing'):],
        ])
        subprocess.run(['node', '-'], check=True, encoding='utf8', input=logic + r"""
const assert=require('node:assert/strict');
const plan={text:'park',cast:[],choices:{}}, r={plan,seed:'9007199254740993'};
const t={turns:[r],busy:true},threads=[t],roomActive=t,roomStarted=true;
const revision=1,showRoom=()=>{},defaults=()=>({}),prefs={};
const roomJobs=new Map([[1,{t,r}]]),jobs={current:{id:1,image:'first.png',seed:r.seed}};
let roomSerial=0,saved;
async function call(name,rows){
 if(name==='save_chats')saved=JSON.parse(JSON.stringify(rows))[0].turns[0];
 if(name==='setup')return {checks:{'精细插画':true,'文本编码':true,'图像解码':true}};
}
(async()=>{
 syncRoom();
 assert.equal(saved.seed,'9007199254740993');
 jobs.current=null;
 jobs.recent=[{id:1,image:'retry.png',seed:'18446744073709551615'}];
 syncRoom();
 assert.equal(saved.first,'first.png');
 assert.equal(saved.image,'retry.png');
 assert.equal(saved.seed,'18446744073709551615');
 const next=await buildDrawing(plan,{},saved,'精细插画');
 assert.equal(next.seed,'18446744073709551615');
})().catch(error=>{console.error(error);process.exitCode=1});
""")
