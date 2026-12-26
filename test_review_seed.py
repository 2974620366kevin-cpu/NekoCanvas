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
    def check_run(self, first_seed, expected_seeds, **options):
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
            self.assertEqual(shown['seed'], str(seeds[-1]))
            recipe = w.studio.read_json(w.studio.recipe_path(folder / shown['image']), {})
            self.assertEqual(recipe['seed'], seeds[-1])

    def test_targeted_retry_respects_seed_policy(self):
        large = 2**64 - 1
        for bump in (False, True):
            first = dict(problems=['review'], repair_patch=dict(bump_seed=bump))
            with self.subTest(bump=bump), patch('vision.inspect', side_effect=[first, dict(problems=[])]):
                self.check_run(large, [large, 0 if bump else large], vision='repair', blueprint={'anchor': 'park'})

    def test_legacy_retry_and_batch_still_advance(self):
        large = 2**53 + 1
        cropped = dict(problems=['crop'], confirmed=True, full=True, people=1, feet='no')
        with patch('vision.inspect', side_effect=[cropped, dict(problems=[])]):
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
