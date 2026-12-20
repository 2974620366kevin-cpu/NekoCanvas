"""Regression tests for the chat UI; no GPU required."""
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class ConversationTests(unittest.TestCase):
    def test_chat_is_text_only(self):
        html = (ROOT/'room.html').read_text('utf8')
        self.assertIn('id="wish"',html)
        self.assertIn('id="paintNow"',html)
        for key in ['duetPicker','renderMode','checkArt','ideaList']:
            self.assertNotIn(key,html)

    @unittest.skipUnless(shutil.which('node'), 'Node required for JS tests')
    def test_read_turn(self):
        script = (ROOT/'room.js').read_text('utf8')
        logic = script[script.index('function readTurn'):script.index('async function sendWish')]
        subprocess.run(['node','-'],input=logic+r"""
const assert=require('node:assert/strict'), L=(zh,en)=>zh;
const a={plan:{id:1}}, b={plan:{id:2}}, c={plan:{id:3}};
const t={turns:[a,b,c]};
assert.equal(readTurn(t,'用第一张，改成半身').prior,a);
assert.equal(readTurn(t,'按第二张改').prior,b);
assert.equal(readTurn(t,'回到上一张，改成全身').prior,b);
assert.equal(readTurn(t,'再来一张').again,c);
assert.ok(readTurn(t,'这张不对').reply);
assert.ok(readTurn(t,'没有互动').reply);
assert.equal(readTurn(t,'不是夜晚，而是清晨').text,'把夜晚换成清晨');
const ask=readTurn(t,'背景不对');
assert.ok(ask.reply);
t.turns.push(ask);
const edit=readTurn(t,'换成海边');
assert.equal(edit.prior,c);
assert.equal(edit.text,'背景换成海边');
t.turns.push({reply:'?',pending:'改成挥手',base:2});
assert.equal(readTurn(t,'右边那个').text,'右边改成挥手');
""", encoding='utf8',check=True)
