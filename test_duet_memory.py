"""Offline checks against the shapes produced by the local 2B model."""
import unittest
from unittest.mock import patch
import local_writer as writer
import qwen_bridge as qb
import pose_edit
import workbench as w


class DuetMemory(unittest.TestCase):
    def setUp(self):
        self.ui=w.Desktop()
        self.left='邦邦 · 丰川祥子'
        self.right='邦邦 · 千早爱音'
        self.scene={'scene':'cafe by the window','interaction':'','subjects':{
            'Alice':'white sweater, holding a hot coffee',
            'Bella':'green jacket, reading a book'}}
        self.brief='左边是丰川祥子，穿白色毛衣，手捧一杯热咖啡，右边是千早爱音，穿绿色外套，正在看书，两人在窗边的咖啡馆，半身'

    def turn(self,text,prior=None):
        def translate(folder,size,s):
            return {'红色风衣':'red trench coat','加黄色发卡':'yellow hair clip'}[s]
        with patch.object(writer,'installed',return_value=True), \
             patch.object(writer,'infer',side_effect=translate), \
             patch.object(qb,'decompose_group',return_value=self.scene):
            return writer.compose('.', '2', text, self.ui.direct,w.CAT,w.a.CHARACTERS,prior)

    def test_subject_action(self):
        p=self.turn(self.brief)
        bp=p['blueprint']
        self.assertEqual(bp['anchor'].count('book'),1)
        self.assertIn('coffee',bp['subjects'][0]['pose'])
        self.assertIn('green jacket',bp['subjects'][1]['outfit'])
        text='右边改成挥手，其他不变'
        self.assertIsNone(pose_edit.intent(text,p))
        q=self.turn(text,p)
        self.assertEqual(q['subjectDetails'][self.right],'green jacket')
        self.assertEqual(q['subjectDetails'][self.left],self.scene['subjects']['Alice'])
        self.assertNotIn('book',str(q['blueprint']))
        self.assertIn('wave',q['blueprint']['region_prompts'][1])
        self.assertIn('reading',p['subjectDetails'][self.right])
        r=self.turn('左边的毛衣换成红色风衣',q)
        self.assertIn('red trench coat',r['blueprint']['anchor'])
        self.assertNotIn('sweater',r['blueprint']['anchor'])
        self.assertIn('coffee',r['blueprint']['region_prompts'][0])
        self.assertIn('wave',r['blueprint']['region_prompts'][1])

    def test_shared_preserves_clothes(self):
        p=self.turn('改成两个人低头看同一本书，书摊在桌上',self.turn(self.brief))
        self.assertEqual(p['interaction'],'一起看书')
        self.assertFalse(p['regional'])
        self.assertEqual(p['subjectDetails'],{self.left:'white sweater',self.right:'green jacket'})
        self.assertNotIn('coffee',p['blueprint']['anchor'])

    def test_two_targets(self):
        p=self.turn('左边改成挥手，右边改成微笑',self.turn(self.brief))
        self.assertIn('挥手',p['cast'][0][1])
        self.assertIn('微笑',p['cast'][1][2])
        self.assertIn('reading',p['blueprint']['region_prompts'][1])

    def test_location_change_does_not_translate_instructions(self):
        p=self.turn(self.brief)
        p=self.turn('右边改成挥手，其他不变',p)
        p=self.turn('把背景换到图书馆',p)
        self.assertEqual(p['choices']['场景'],'图书馆')
        self.assertNotIn('场景',p['layers'])
        self.assertNotIn('cafe',p['blueprint']['anchor'])
        self.assertIn('wave',p['blueprint']['region_prompts'][1])
        self.assertTrue(writer.REFUSAL.match('No visual details provided. Please provide a caption.'))

    def test_table_requires_compatible_scene_and_poses(self):
        p=self.turn(self.brief)
        self.assertIn('table',p['blueprint']['layout'])
        self.assertFalse(p['regional'])
        self.assertFalse(qb.shared_table(dict(p,framing='full body')))
        self.assertFalse(qb.shared_table(dict(p,interaction='一起看书')))
        self.assertFalse(qb.shared_table(dict(p,layers={'场景':'park'})))

    def test_blind_observer(self):
        bp=self.turn(self.brief)['blueprint']
        obs={'people':2,'left_obs':'dark hair, pink coat, book','right_obs':'dark hair, blue jacket, book','observed_props':'book, book'}
        issues=qb.audit_observation(bp,obs)
        self.assertNotIn('swap',[x['kind'] for x in issues['mismatches']])
        repair=qb.build_repair_patch(bp,issues)
        self.assertIn('left person',repair['anchor_boost'])
        self.assertIn('coffee',repair['regional_cues']['left'])
        self.assertNotIn('right',repair['regional_cues'])
        self.assertFalse(repair['bump_seed'])
        obs.update(observed_props='unclear')
        self.assertIsNone(qb.build_repair_patch(bp,qb.audit_observation(bp,obs)))
        obs.update(left_obs='pink, white coat, book',right_obs='blue, green jacket, cup')
        self.assertIn('swap',[x['kind'] for x in qb.audit_observation(bp,obs)['mismatches']])
