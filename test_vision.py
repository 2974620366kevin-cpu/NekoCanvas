import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import vision
import workbench as w


class VisionTests(unittest.TestCase):
    def setUp(self):
        self.d = dict(multi=False,choices={'角色':'邦邦 · 丰川祥子'},interaction='各自动作',
                      text='Full body, waving in a blue dress in a library.')
        self.fields = dict(people=1,feet='yes',setting='library',action='waving',outfit='blue dress')

    def test_parse(self):
        data = vision.parse('People: 1\nFeet: yes\nSetting: library\nOutfit: blue dress\nAction: waving')
        self.assertEqual(data,self.fields)
        with self.assertRaises(ValueError):
            vision.parse('Feet: yes')

    def test_conflict(self):
        with patch('vision.observe',side_effect=[self.fields,'CROPPED']):
            result = vision.inspect(None,None,self.d)
        self.assertEqual(result['feet'],'unclear')
        self.assertFalse(vision.correction(result))

    def test_check(self):
        with patch('vision.observe',side_effect=[dict(self.fields,feet='unclear'),'CROPPED']):
            report = vision.inspect(None,None,self.d)
        self.assertTrue(vision.correction(report))
        self.d['text']='close-up'
        self.assertFalse(vision.correction(vision.assess(self.fields,self.d)))

    def test_mismatches(self):
        result = vision.assess(dict(self.fields,people=2,action='walking',outfit='red',setting='park'),self.d)
        self.assertEqual(len(result['problems']),4)
        self.assertIsNone(vision.correction(result))

    def test_retry_limit(self):
        for mode, expected in [('off',1),('repair',2),('check',1)]:
            with TemporaryDirectory() as temp:
                ui=w.Desktop()
                d=dict(self.d,mode=w.a.FAST,preset=w.a.RECOMMENDED,regional=False,enhance=False,
                       face=False,hand=False,export='原尺寸',pack='',strength=.65,trigger='',cast=[],
                       refMode='角色',fidelity='均衡',seed='101',count=1,vision=mode)
                def generate(*args,**kwargs):
                    path=Path(temp)/f'{draw.call_count}.png'
                    path.touch()
                    return path
                job={'id':1}
                result=dict(self.fields,feet='no',confirmed=True,full=True,problems=['crop'])
                with patch.object(w.a,'generate',side_effect=generate) as draw, patch('vision.inspect',return_value=result) as check:
                    ui._work(job,d,*w.prepare(d),None)
                    self.assertFalse(job.get('error'),job)
                    self.assertEqual(draw.call_count,expected)
                    self.assertEqual(check.call_count,0 if mode=='off' else expected)
                    self.assertEqual(len(list(Path(temp).glob('*.png'))),expected)

    def test_confirmed_count_repair_and_generalized_checks(self):
        self.d['text'] = 'playing piano in a cafe'
        res = vision.assess(dict(people=2, feet='yes', setting='beach', action='standing', outfit='black coat'), self.d)
        self.assertIn('请核对场景 · 咖啡馆', res['problems'])
        self.assertIn('请核对弹钢琴动作', res['problems'])
        self.assertIsNone(vision.correction(res))
        with patch('vision.observe', side_effect=[dict(self.fields, people=2), '2']):
            confirmed = vision.inspect(None, None, self.d)
        self.assertTrue(confirmed.get('count_confirmed'))
        fix = vision.correction(confirmed)
        self.assertIsNotNone(fix)
        self.assertIn('solo', fix[0])
