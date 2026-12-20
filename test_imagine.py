import unittest
from unittest.mock import patch

import local_writer as writer
import workbench as w


class ImagineTests(unittest.TestCase):
    def plan(self, text, prior=None):
        return writer.compose('.', '2', text, w.Desktop().direct, w.CAT, w.a.CHARACTERS, prior)

    @patch('local_writer.infer', return_value='Alice waves.')
    def test_revision(self, model):
        first = self.plan('帮我画一张祥子穿蓝色裙子在图书馆挥手，全身照，不要路人')
        self.assertIn('feet in frame', first['text'])
        second = self.plan('背景换成日落时的海边，其他不变', first)
        self.assertIn('日落时的海边', model.call_args.args[2])
        self.assertNotIn('图书馆', model.call_args.args[2])
        third = self.plan('把蓝色换成绿色', second)
        self.assertIn('绿色裙子在日落时的海边', third['source'])
        self.assertIn('bystanders',third['negativeExtra'])
        self.assertEqual(first['choices']['角色'],third['choices']['角色'])
        self.assertEqual(first['choices']['动作'],third['choices']['动作'])
        self.assertEqual(first['choices']['场景'],'图书馆')
        self.assertNotIn('场景',third['choices'])
        self.assertIn('图书馆',first['source'])

    @patch('local_writer.infer', return_value='Bella walks with Alice.')
    def test_layout(self, model):
        self.assertFalse(self.plan('祥子和爱音并肩散步')['regional'])
        self.assertTrue(self.plan('左边祥子右边爱音并肩散步')['regional'])
        self.assertEqual(self.plan('祥子和爱音一起散步，半身')['interaction'],'各自动作')

    def test_ambiguous(self):
        for text in ('不要帽子', '特写，全身照', ''):
            with self.assertRaises(ValueError):
                self.plan(text)

    def test_negative(self):
        first = self.plan('a black cat')
        second = self.plan('不要文字',first)
        self.assertEqual(first['text'],second['text'])
        pos, neg, _ = w.a.compile_prompt(second['text'], lambda _:None,
                                          extra_negative=second['negativeExtra'])
        self.assertIn('lettering',neg)
        self.assertNotIn('lettering',pos)

    @patch('local_writer.infer', return_value='Alice smiles.')
    def test_new_cast(self, model):
        with self.assertRaises(ValueError):
            self.plan('加入爱音',self.plan('祥子微笑'))

    @patch('local_writer.infer', side_effect=AssertionError('Known presets need no translation'))
    def test_three_turns(self, model):
        first=self.plan('祥子在音乐教室弹钢琴，侧面视角，窗外夕阳')
        second=self.plan('背景换成图书馆',first)
        last=self.plan('换成看书',second)
        self.assertEqual(last['choices']['角色'],'邦邦 · 丰川祥子')
        self.assertEqual(last['choices']['场景'],'图书馆')
        self.assertEqual(last['choices']['动作'],'日常 · 翻开书页')
        self.assertIn('side view',last['text'])
        self.assertIn('弹钢琴',first['choices']['动作'])
        self.assertNotIn('琴',str(last))

    @patch('local_writer.infer', return_value='warm evening light')
    def test_named_subject_is_independent_of_translation(self, model):
        plan=self.plan('祥子挥手，夕阳照在头发上')
        self.assertEqual(plan['choices']['角色'],'邦邦 · 丰川祥子')
        self.assertIn('挥手',plan['choices']['动作'])
        self.assertNotIn('祥子',model.call_args.args[2])
        plan=self.plan('换成双手托腮',plan)
        self.assertIn('cheeks',plan['text'])
        self.assertNotIn('动作',plan['choices'])

    def test_repeated_frame(self):
        shot=self.plan('祥子全身照')
        for _ in range(3):
            shot=self.plan('改成全身照',shot)
        self.assertEqual(shot['text'].count('full body'),1)
        self.assertNotIn('full body',self.plan('改成半身',shot)['text'])

    def test_left_only(self):
        base=self.plan('左边祥子挥手，右边爱音看书')
        changed=self.plan('左边改成弹钢琴',base)
        self.assertIn('弹钢琴',changed['cast'][0][1])
        self.assertEqual(changed['cast'][1],base['cast'][1])
        self.assertIn('挥手',base['cast'][0][1])
        pair=self.plan('两人牵手',changed)
        self.assertIn('牵手',pair['interaction'])
        self.assertFalse(any(r[1] for r in pair['cast']))
        self.assertIn('挥手',self.plan('右边改成挥手',pair)['cast'][1][1])

    def test_quality_and_pose(self):
        for phrase in ('祥子弹钢琴，不要路人','祥子弹钢琴，爱音挥手，不要路人'):
            plan=self.plan(phrase)
            prompt,fragments,cast=w.prepare(dict(plan,multi=bool(plan['cast']),count=1,pack=''))
            pos,neg,regions=w.a.compile_prompt(prompt,lambda _:None,w.a.FINE,preset=w.a.CUSTOM,
                selected_role=fragments.get('角色'),cast=cast,regional=bool(cast),extra_negative=plan['negativeExtra'])
            self.assertIn(w.a.POSITIVE_DEFAULT,pos)
            self.assertIn(w.a.NEGATIVE_DEFAULT,neg)
            self.assertIn('bystanders',neg)
            self.assertIn('piano',pos)
            if cast:
                self.assertIn('piano',regions[0])
                self.assertIn('wave',regions[1])
