"""Offline turn-by-turn regressions with a small, deterministic vocabulary."""
import unittest
from unittest.mock import patch

import director
import local_writer as writer


class ChatRevisions(unittest.TestCase):
    catalog = {
        '角色': {'邦邦 · 丰川祥子': 'togawa sakiko', '邦邦 · 千早爱音': 'chihaya anon'},
        '场景': {'图书馆': 'library', '咖啡馆': 'cafe'},
        '动作': {'日常 · 挥手打招呼': 'waving', '日常 · 翻开书页': 'reading book'},
        '表情': {}, '服装': {}, '画风': {},
    }

    def turn(self, line, previous=None):
        def parse(text):
            return director.parse(text, self.catalog, [], ['双人 · 击掌'])

        def translate(folder, size, text):
            return {'向日葵':'sunflowers', '加一朵向日葵':'a sunflower',
                    '气球':'balloon', '戴上耳机':'wearing headphones'}[text]

        with patch('local_writer.installed', return_value=False), \
             patch('local_writer.infer', side_effect=translate), \
             patch('qwen_bridge.build_blueprint', side_effect=lambda p,*_: {'aspect': p['aspect']}):
            return writer.compose('.', '2', line, parse, self.catalog, [], previous)

    def test_scene_change_does_not_restore_old_interaction(self):
        first=self.turn('祥子和爱音在图书馆一起看书')
        second=self.turn('改成击掌',first)
        last=self.turn('背景换成咖啡馆',second)
        self.assertEqual(last['interaction'],'双人 · 击掌')
        self.assertEqual(last['choices']['场景'],'咖啡馆')
        self.assertEqual(last['cast'],first['cast'])
        self.assertEqual(first['interaction'],'一起看书')

    def test_lighting_survives_later_action(self):
        plan=self.turn('祥子在图书馆看书')
        plan=self.turn('光线改为月光',plan)
        plan=self.turn('换成挥手',plan)
        self.assertIn('moonlight',plan['text'])
        self.assertIn('挥手',plan['choices']['动作'])

    def test_restore_one_exclusion_without_mutating_history(self):
        first=self.turn('祥子在图书馆，不要出现向日葵，不要戴耳机')
        second=self.turn('不要再画气球',first)
        last=self.turn('加一朵向日葵',second)
        self.assertIn('sunflowers',second['negativeExtra'])
        self.assertNotIn('sunflower',last['negativeExtra'])
        self.assertIn('sunflower',last['text'])
        self.assertIn('balloon',last['negativeExtra'])
        self.assertIn('headphones',last['negativeExtra'])
        self.assertNotIn('headphones',self.turn('戴上耳机',last)['negativeExtra'])
        self.assertNotIn('balloon',first['negativeExtra'])

    def test_avatar_and_aspect_follow_edits(self):
        first=self.turn('祥子头像')
        second=self.turn('改成挥手',first)
        self.assertEqual(second['framing'],first['framing'])
        wide=self.turn('16:9',second)
        self.assertEqual(wide['aspect'],'wide')
        self.assertEqual(wide['blueprint']['aspect'],'wide')
        self.assertEqual(second['blueprint']['aspect'],'square')
