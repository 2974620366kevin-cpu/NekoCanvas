import unittest
import workbench as w


class DirectorTests(unittest.TestCase):
    def setUp(self):
        self.ui = w.Desktop()
        self.parse = self.ui.direct

    def test_positions_and_clothing(self):
        plan = self.parse('右边是爱音穿格纹背带裙，挥手，左边是祥子穿深蓝风衣，微笑，雨后街道，正面全身')
        self.assertEqual(plan['cast'], [
            ['邦邦 · 丰川祥子', '', '笑容 · 轻轻微笑', '深蓝风衣'],
            ['邦邦 · 千早爱音', '互动 · 挥手打招呼', '', '格纹背带裙']])
        self.assertEqual(plan['choices'], {'场景':'雨后街道'})
        self.assertEqual(plan['text'], 'front view, full body, feet visible')

    def test_shared(self):
        rows = self.parse('巴潘海玲和追名丽西，两人一起挥手')['cast']
        self.assertEqual([r[0] for r in rows], ['邦邦 · 八幡海铃','邦邦 · 椎名立希'])
        self.assertTrue(all(r[1].endswith('挥手打招呼') for r in rows))

    def test_conflicts(self):
        for phrase in ('爱音，挥手，弹钢琴','左边爱音，左边祥子','阿米娅，能天使，雷妙安，牵手',
                       '素世，立希，祥子，爱音，若叶睦'):
            self.assertIn('error', self.parse(phrase))

    def test_preserve(self):
        plan = self.parse('雷妙安，不要微笑，右手挥手，星光映在水面')
        self.assertEqual(plan['choices'], {'角色':'方舟 · 蕾缪安'})
        self.assertEqual(plan['text'], '不要微笑, 右手挥手, 星光映在水面')

    def test_model_text(self):
        plan = self.parse('阿米娅，能天使，两人牵手')
        self.assertEqual(plan['interaction'], '双人 · 牵手散步')
        plan.update(multi=True, count=1, pack='', regional=True, face=False, hand=False,
                    mode=w.a.FAST, preset=w.a.RECOMMENDED, refMode='角色')
        preview = self.ui.preview_prompt(plan)
        self.assertEqual(len(preview['regions']), 2)
        self.assertIn('amiya', preview['regions'][0])
        self.assertIn('exusiai', preview['regions'][1])
        self.assertIn('extra people', preview['negative'])

    def test_solo(self):
        plan = self.parse('椎名立希穿女仆装，图书馆')
        self.assertEqual(plan['choices']['服装'],'女仆 · 经典黑白')
        self.assertEqual(plan['choices']['场景'],'图书馆')
        self.assertFalse(plan['cast'])
