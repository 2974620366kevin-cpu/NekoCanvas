import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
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

    def test_shared_book(self):
        first=self.plan('祥子和爱音在图书馆一起看书')
        self.assertEqual(first['interaction'],'一起看书')
        self.assertFalse(first['regional'])
        self.assertFalse(any(row[1] for row in first['cast']))
        individual=self.plan('左边祥子看书，右边爱音挥手')
        self.assertTrue(individual['regional'])
        shared=self.plan('不要各看各的，两人低头看同一本书',individual)
        self.assertEqual(shared['interaction'],'一起看书')
        self.assertNotIn('wave',shared['text'])
        self.assertIn('looking down',shared['text'])

    def test_duet_correction(self):
        first=self.plan('祥子和爱音击掌')
        edited=self.plan('像在合十，改成两个人笑着高举手臂击掌，手掌在头顶上方碰到，半身', first)
        self.assertIn('overhead',edited['text'])
        self.assertIn('smiling',edited['text'])
        prompt,_,cast=w.prepare(dict(edited,multi=True,count=1,pack=''))
        pos,neg,regions=w.a.compile_prompt(prompt,lambda _:None,cast=cast,
            interaction=edited['interaction'],regional=edited['regional'])
        self.assertIn('above their heads',pos)
        self.assertNotIn('prayer',pos)
        self.assertNotIn('between their faces',pos)
        self.assertFalse(regions)
        precise=self.plan('掌心完全贴合，手指并拢朝上，指尖对齐',edited)
        for part in ['overhead','palms pressed flat','fingers together','fingertips touching']:
            self.assertIn(part,precise['text'])
        changed=self.plan('改成牵手散步',precise)
        self.assertNotIn('overhead',changed['text'])
        self.assertNotIn('palms pressed',changed['text'])

    def test_duet_keep_prop(self):
        first=self.plan('祥子和爱音共撑一把伞')
        edited=self.plan('保留这把伞，两个人转头看着对方笑，镜头拉远一点',first)
        self.assertEqual(edited['interaction'],'双人 · 共撑一把伞')
        self.assertIn('looking at each other',edited['text'])
        self.assertIn('medium shot',edited['text'])
        self.assertEqual(edited['cast'],first['cast'])

    @patch('local_writer.infer',return_value='Two people working on the same puzzle.')
    def test_unlisted_duet(self, model):
        plan=self.plan('祥子和爱音肩并肩一起拼一幅拼图')
        self.assertFalse(plan['regional'])
        self.assertIn('puzzle',plan['text'])
        self.assertTrue(self.plan('祥子和爱音各自看自己的书')['regional'])
        self.assertTrue(self.plan('左边祥子看书，右边爱音挥手')['regional'])

    @patch('local_writer.infer',return_value='Each person reads their own book.')
    def test_switch_between_independent_and_shared(self, model):
        first=self.plan('祥子和爱音击掌')
        shared=self.plan('不要击掌了，改成一起看书',first)
        model.assert_not_called()
        self.assertEqual(shared['interaction'],'一起看书')
        separate=self.plan('改成各看各的书',shared)
        self.assertTrue(separate['regional'])
        self.assertEqual(separate['interaction'],'各自动作')
        self.assertEqual(separate['text'],'Each person reads their own book.')

    def test_book_position(self):
        first=self.plan('祥子和爱音在图书馆一起看书')
        edited=self.plan('不要各看各的，两个人低头看同一本书，书摊在桌上',first)
        self.assertIn('open book lying flat',edited['text'])
        self.assertEqual(edited['choices']['场景'],'图书馆')
        self.assertNotIn('book',self.plan('改成击掌',edited)['text'])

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

    @patch('local_writer.infer', return_value='Alice puts a scarf around Bella.')
    def test_relational_duet_translation_and_non_regional(self, model):
        plan = self.plan('祥子给爱音戴围巾，雪夜街灯')
        self.assertIn('Alice', model.call_args.args[2])
        self.assertIn('Bella', model.call_args.args[2])
        self.assertFalse(plan['regional'])
        self.assertIn('Togawa Sakiko puts a scarf around Chihaya Anon', plan['text'])

    def test_clean_output_and_refusal(self):
        self.assertEqual(writer.clean_output('Revised English caption: / a cat on a chair..  '), 'a cat on a chair')
        self.assertEqual(writer.clean_output('"soft sunlight on grass"'), 'soft sunlight on grass')
        self.assertTrue(writer.REFUSAL.match("I cannot generate content containing sexual acts."))
        self.assertTrue(writer.REFUSAL.match("Sorry, I can't help with that."))
        self.assertFalse(writer.REFUSAL.match("a girl smiling in a library"))

    @patch('local_writer.infer', return_value='soft ocean breeze')
    def test_aspect_ratio_and_avatar(self, model):
        wide = self.plan('祥子在海边，16:9电脑壁纸')
        self.assertEqual(wide['aspect'], 'wide')
        self.assertNotIn('壁纸', model.call_args.args[2])
        self.assertNotIn('16:9', wide['text'])
        avatar = self.plan('祥子头像')
        self.assertEqual(avatar['aspect'], 'square')
        self.assertIn('close-up', avatar['framing'])

    @patch('local_writer.infer', return_value='by the window')
    def test_lighting_layer_replacement(self, model):
        first = self.plan('祥子在窗边，暖黄色灯光')
        self.assertIn('warm yellow indoor lighting', first['text'])
        second = self.plan('光线换成月光', first)
        self.assertIn('moonlight', second['text'])
        self.assertNotIn('warm yellow indoor lighting', second['text'])

    @patch('local_writer.infer', side_effect=['red dress under cherry tree looking at phone', 'white sweater under cherry tree looking at phone'])
    def test_compound_clause_preserved_on_outfit_change(self, model):
        first = self.plan('祥子穿红色连衣裙在樱花树下看手机')
        self.assertIn('other', first['layers'])
        second = self.plan('衣服换成白色毛衣', first)
        self.assertIn('cherry tree', second['text'])
        self.assertIn('white sweater', second['text'])

    @patch('local_writer.infer', side_effect=['utility poles', 'on the street'])
    def test_dynamic_exclusion(self, model):
        first = self.plan('祥子在街道，不要戴耳机，背景不要有电线杆')
        self.assertIn('headphones', first['negativeExtra'])
        self.assertIn('utility poles', first['negativeExtra'])
        self.assertNotIn('headphones', first['text'])
        self.assertNotIn('utility poles', first['text'])
        self.assertIn('street', first['text'])

    def test_compiled_prompt_quality_and_sampler(self):
        pos_f, neg_f, _ = w.a.compile_prompt(
            'togawa sakiko\nfull body, feet in frame', lambda _: None,
            w.a.FINE, preset=w.a.CUSTOM, selected_role='togawa sakiko',
        )
        self.assertIn('1girl, solo', pos_f)
        self.assertNotIn('\n', pos_f)
        self.assertNotIn('..', pos_f)
        self.assertIn('cropped legs', neg_f)
        self.assertIn('painterly anime illustration', pos_f)

        pos_m, _, _ = w.a.compile_prompt(
            'gojou satoru\nclose-up', lambda _: None,
            w.a.FINE, preset=w.a.CUSTOM, selected_role='gojou satoru',
        )
        self.assertIn('1boy, solo', pos_m)
        self.assertIn('delicate facial features', pos_m)

        pos_cel, _, _ = w.a.compile_prompt(
            'togawa sakiko\n' + w.a.STYLES['清爽动画赛璐珞'], lambda _: None,
            w.a.FINE, preset=w.a.CUSTOM, selected_role='togawa sakiko',
        )
        self.assertIn('cel shading', pos_cel)
        self.assertNotIn('painterly anime illustration', pos_cel)

        pos_closed, neg_closed, _ = w.a.compile_prompt(
            'togawa sakiko\nclose-up, closed eyes', lambda _: None,
            w.a.FINE, preset=w.a.CUSTOM, selected_role='togawa sakiko',
        )
        self.assertNotIn('expressive detailed eyes', pos_closed)
        self.assertIn('open eyes', neg_closed)

        pos_grp, _, _ = w.a.compile_prompt(
            'from behind, back view', lambda _: None,
            w.a.FINE, preset=w.a.CUSTOM,
            cast=[('togawa sakiko', '', '', ''), ('chihaya anon', '', '', '')],
        )
        self.assertIn('2girls', pos_grp)
        self.assertIn('anime illustration', pos_grp)
        self.assertNotIn('all faces visible', pos_grp)
        self.assertNotIn('..', pos_grp)

        # Verify sampler selection for FINE mode vs FAST mode
        captured = {}
        def fake_run(wf, _report):
            captured['sampler'] = wf['7']['inputs']['sampler_name']
            captured['size'] = (wf['6']['inputs']['width'], wf['6']['inputs']['height'])
            return w.Path('dummy.png')
        with TemporaryDirectory() as tmp, patch.object(w.a,'INSTALL',Path(tmp)), \
                patch.object(w.a, 'start_comfy'), patch.object(w.a, 'run_workflow', side_effect=fake_run):
            folder=Path(tmp)/'models'/'diffusion_models'
            folder.mkdir(parents=True)
            for name in (w.a.FINE_MODEL,w.a.FAST_MODEL):
                (folder/name).touch()
            w.a.generate('togawa sakiko', lambda _: None, w.a.FINE, preset=w.a.CUSTOM, aspect='wide')
            self.assertEqual(captured['sampler'], 'er_sde')
            self.assertEqual(captured['size'], (1536, 864))
            w.a.generate('togawa sakiko', lambda _: None, w.a.FAST, preset=w.a.CUSTOM, aspect='square')
            self.assertEqual(captured['sampler'], 'euler')
            self.assertEqual(captured['size'], (960, 960))
