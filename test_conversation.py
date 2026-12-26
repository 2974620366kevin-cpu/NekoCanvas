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
assert.equal(readTurn(t,'手指还是不对，换个构图再试一次').again,c);
assert.equal(readTurn(t,'换个构图，背景改成海边').again,undefined);
assert.equal(readTurn(t,'不是夜晚，而是清晨').text,'把夜晚换成清晨');
const branch={turns:[a,{error:'failed',plan:{}},b,c]};
branch.turns.push(readTurn(branch,'回到第一张'));
branch.turns.push(readTurn(branch,'背景不对'));
assert.equal(readTurn(branch,'海边').prior,a);
assert.equal(readTurn(branch,'海边').text,'背景换成海边');
assert.equal(readTurn(branch,'第二张，挥手').text,'挥手');
assert.equal(readTurn(branch,'换个主题，画一只猫').prior,undefined);
branch.turns.push(readTurn(branch,'重新开始'));
assert.equal(readTurn(branch,'小猫').prior,undefined);
assert.equal(readTurn(t,'重新画一张').again,c);
assert.ok(readTurn(t,'算了').reply);
assert.ok(readTurn(t,'第十二张').reply);
assert.equal(readTurn({turns:[...Array(11).fill(a),b,c]},'第十二张，挥手').prior,b);
const pair={turns:[{plan:{cast:[['A'],['B']]}}]};
assert.ok(readTurn(pair,'她们还是各干各的').reply);
assert.equal(readTurn(pair,'两人手没碰到，改成击掌').text,'改成击掌');
assert.equal(readTurn(pair,'不是各看各的，而是低头看同一本书').text,'低头看同一本书');
assert.equal(readTurn(pair,'不是教室，而是公园').text,'把教室换成公园');
const ask=readTurn(t,'背景不对');
assert.ok(ask.reply);
t.turns.push(ask);
const edit=readTurn(t,'换成海边');
assert.equal(edit.prior,c);
assert.equal(edit.text,'背景换成海边');
t.turns.push({reply:'?',pending:'改成挥手',base:2});
assert.equal(readTurn(t,'右边那个').text,'右边改成挥手');
const hi=readTurn(t,'高清细化');
assert.equal(hi.again,c);
assert.equal(hi.upgrade.enhance,true);
assert.equal(hi.upgrade.keepSeed,true);
assert.equal(readTurn(t,'精修这张').upgrade.enhance,true);
assert.equal(readTurn(t,'修一下脸').upgrade.face,true);
const lightAsk=readTurn(t,'光线不对');
assert.ok(lightAsk.reply);
t.turns.push(lightAsk);
assert.equal(readTurn(t,'夕阳逆光').text,'光线换成夕阳逆光');
const styleAsk=readTurn(t,'画风不对');
assert.ok(styleAsk.reply);
t.turns.push(styleAsk);
assert.equal(readTurn(t,'水彩').text,'画风换成水彩');
assert.equal(readTurn(t,'开启看图自动修正').visionMode,'repair');
assert.equal(readTurn(t,'开启看图检查').visionMode,'check');
assert.equal(readTurn(t,'关闭看图检查').visionMode,'off');
""", encoding='utf8',check=True)
