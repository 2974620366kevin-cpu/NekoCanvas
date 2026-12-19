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
        self.assertEqual(first['choices'],third['choices'])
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
