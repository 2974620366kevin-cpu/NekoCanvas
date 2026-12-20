import unittest

import workbench as w


class EverydayDuets(unittest.TestCase):
    def setUp(self):
        self.ui = w.Desktop()

    def test_three_scenes(self):
        for action, correction in [('牵手','手没牵上'), ('击掌','手掌没碰到'), ('递花','没有接到花')]:
            first = self.ui.duet_plan('千早爱音和长崎素世'+action)
            self.assertEqual(first['duet'],action)
            changed = self.ui.duet_plan(correction,first)
            self.assertTrue(changed['feedback'])
            self.assertNotEqual(first['text'],changed['text'])
            self.assertEqual(first['cast'],changed['cast'])
            self.assertFalse(changed['regional'])
            prompt,_,cast=w.prepare(dict(changed,multi=True,count=1,pack=''))
            positive,_,regions=w.a.compile_prompt(prompt,lambda _:None,cast=cast,
                interaction=changed['interaction'],regional=changed['regional'])
            self.assertFalse(regions)
            self.assertIn('Chihaya Anon',positive)
            self.assertIn('Nagasaki Soyo',positive)

    def test_swap_giver(self):
        original=self.ui.duet_plan('爱音给素世递花')
        swapped=self.ui.duet_plan('送花的人反了', original)
        self.assertEqual(original['cast'],swapped['cast'][::-1])

    def test_no_inheritance(self):
        first=self.ui.duet_plan('爱音和素世击掌')
        old=dict(first,text='unrelated content',choices={'场景':'图书馆'})
        plan=self.ui.duet_plan('手掌没碰到',old)
        self.assertNotIn('unrelated',plan['text'])
        self.assertEqual(plan['choices'],{})

    def test_only_scoped_templates(self):
        for prompt in ('千早爱音弹钢琴','不要牵手','爱音和素世在图书馆击掌','手没牵上','爱音和爱音牵手'):
            self.assertIsNone(self.ui.duet_plan(prompt))
