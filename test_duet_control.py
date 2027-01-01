"""Integration coverage for text-only and optional Anima duet guidance."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch

import anima_prompt as a
import duet_control as dc
from duet_pose import control_plan
import installer


class DuetTests(unittest.TestCase):
    def test_solo_pose_hands_and_scene(self):
        for text,hand,item in [('左手抱着一束黄色郁金香花束，举起自己的右手微笑挥手','right','yellow tulips'),
                              ('左手挥手，右手抱着一只橘猫','left','orange tabby cat')]:
            prior=self.plan(text)
            spec=prior['blueprint']['solo_pose']
            self.assertEqual(spec['hand'],hand)
            positive=dc.solo_condition(spec,'raising one open hand in a friendly wave, other arm relaxed at the side')
            self.assertIn(item,positive)
            self.assertIn('front view',positive)
            self.assertNotIn('relaxed',positive)
            scene=control_plan(spec)
            self.assertLess(scene['width'],scene['height'])
            person,=scene['characters']
            self.assertEqual(person['hand_gestures'][hand],'wave_open')
            self.assertIn('grip',person['hand_gestures'].values())
            for edit,keep in [('背景换成图书馆',True),('背景换成公园，手放下',False),('换成坐姿',False)]:
                new=dict(blueprint={},cast=[])
                dc.annotate(new,'',prior,edit)
                self.assertEqual('solo_pose' in new['blueprint'],keep)

    def test_scene_change_clears_duplicate_location_in_action(self):
        import workbench as w
        import local_writer
        ui=w.Desktop()
        prior=self.plan('右手抱着一只橘猫，左手挥手')
        prior.update(source='',choices={},interaction='各自动作',regional=False,subjectDetails={},
                     framing='full body',aspect='',text='standing on wooden pier, holding a cat',
                     layers={'场景':'seaside wooden pier','动作':'standing on wooden pier, holding a cat'})
        with patch('local_writer.installed',return_value=False),patch('local_writer.infer',return_value='library'):
            plan=local_writer.compose('.','2','背景换成图书馆，其他不变',ui.direct,w.CAT,w.a.CHARACTERS,prior)
        self.assertNotIn('pier',plan['text'])
        self.assertIn('standing',plan['text'])
        self.assertIn('library',plan['blueprint']['setting'])
        self.assertEqual(plan['blueprint']['solo_pose']['prop'],'cat')

    def test_no_forced_solo_pose(self):
        for text in ('左手抱猫，左手挥手','左边右手抱猫，右边左手挥手','左手抱猫，右手不要挥手',
                     '两个人左手抱花，右手挥手','抱猫挥手','左手抱猫，右手拿相机'):
            self.assertIsNone(dc.solo_pose(text),text)

    def test_solo_optional_graph(self):
        bp=self.plan('左手抱花，右手挥手')['blueprint']
        with TemporaryDirectory() as td:
            root=Path(td)
            models=root/'models/diffusion_models'
            models.mkdir(parents=True)
            for file in (a.FAST_MODEL,a.FINE_MODEL):
                (models/file).touch()
            with patch.object(a,'INSTALL',root),patch.object(a,'REFERENCE_INPUT',root),patch.object(a,'start_comfy'),patch.object(a,'render',side_effect=lambda graph,*args:graph),patch.object(dc,'available',return_value=True) as ready:
                def run(mode=a.FINE,aspect=''):
                    return a.generate('one woman',lambda _:None,mode=mode,aspect=aspect,compiled=True,blueprint=bp)
                self.assertNotIn('622',run(a.FAST))
                self.assertNotIn('622',run(aspect='landscape'))
                ready.return_value=False
                self.assertNotIn('622',run())
                ready.return_value=True
                try:
                    import duet_mesh
                except ImportError:
                    self.skipTest('Optional CPU dependencies missing')
                graph=run()
                self.assertEqual(graph['622']['inputs']['strength'],.65)
                self.assertNotIn('623',graph)
                self.assertNotIn('637',graph)
                self.assertFalse(list(root.glob('duet-*')))

    def test_replace_both_props_after_background_change(self):
        import copy
        import director
        import local_writer
        from test_chat_revisions import ChatRevisions
        catalog=ChatRevisions.catalog
        def turn(text,prior=None):
            return local_writer.compose('.', '2',text,
                lambda t:director.parse(t,catalog,[],[]),catalog,[],prior)
        with patch('local_writer.installed',return_value=False),patch('local_writer.infer',return_value='holding a bouquet, holding tea'):
            for start in ('左边丰川祥子抱花，右边千早爱音喝茶','左边抱花，右边喝茶'):
                old=turn('背景改成图书馆',turn(start))
                snapshot=copy.deepcopy(old)
                new=turn('改成右边拿相机，左边抱猫',old)
                self.assertEqual(old,snapshot)
                self.assertEqual(new['choices']['场景'],'图书馆')
                self.assertEqual(new['cast'],old['cast'])
                self.assertNotRegex(new['text'],r'bouquet|tea')
                self.assertIn('on the left holding a cat',new['text'])
                spec=new['blueprint']['duet_control']
                self.assertEqual((spec['left_props'],spec['right_props']),(['cat'],['camera']))
                if new['cast']:
                    self.assertEqual(set(new['blueprint']['checklist']['props']),{'cat','camera'})
                again=turn('左边看书，右边喝咖啡',new)
                self.assertNotRegex(again['text'],r'cat|camera')
                for mixed in ('左边抱猫，右边拿相机，天空下雨','左边抱猫，右边也抱猫','左边抱猫'):
                    self.assertIsNone(dc.replace_pair(mixed,old,catalog,[]))

    def test_background_and_clothing_do_not_claim_props(self):
        for text in ('左边在咖啡馆，右边抱猫','左边戴猫耳，右边看书','左边靠着书架，右边拿相机',
                     '左边用手机拍照，右边抱猫','左边看向白猫，右边读书','左边没拿书，右边抱猫',
                     '左边抱猫又拿相机，右边喝茶','左边右手捧书左手挥手，右边抱猫'):
            with self.subTest(text=text):
                self.assertIsNone(dc.identify(text,2))

    def test_short_dialogue_props(self):
        for text,left,right in [('左边抱花，右边喝茶','bouquet','cup'),
                                ('右侧双手抱猫，左侧捧书，背景是咖啡馆','book','cat'),
                                ('左边拿一杯玫瑰花茶，右边举相机，后面有书架','cup','camera')]:
            with self.subTest(text=text):
                spec=self.plan(text)['blueprint']['duet_control']
                self.assertEqual((spec['left_props'],spec['right_props']),([left],[right]))
                self.assertFalse(dc.valid(dict(spec,left_props=[left,'teddy']),2))

    def test_prop_continuity_in_scenic_locations(self):
        prior=self.plan('左边抱猫，右边举相机')
        for edit,keep in [('背景改成樱花公园',True),('背景换成图书馆',True),
                          ('背景换成花园，右边改为喝茶',False),('换到书店背景，左边别抱猫',False)]:
            new=dict(blueprint={},cast=[])
            dc.annotate(new,'',prior,edit)
            self.assertEqual('duet_control' in new['blueprint'],keep,edit)

    def plan(self, text='左边金发女子戴眼镜，举起自己的右手挥手，右边蓝发女子闭眼弹木吉他'):
        p = dict(blueprint={}, cast=[], source=text)
        dc.annotate(p, text)
        return p

    def test_bind(self):
        spec = self.plan()['blueprint']['duet_control']
        self.assertEqual((spec['player'],spec['hand']), (1,'right'))
        self.assertIn('glasses',spec['cues'][0])
        self.assertNotIn('guitar',spec['cues'][0])
        p = control_plan(spec)
        self.assertEqual(p['props'][0]['owner'],'char_1')
        self.assertEqual(p['characters'][0]['hand_gestures']['right'],'wave_open')
        self.assertNotIn('wave_open',p['characters'][1]['hand_gestures'].values())

    def test_reverse(self):
        spec = self.plan('右侧小美用左手挥手，左侧小明拉小提琴')['blueprint']['duet_control']
        self.assertEqual((spec['player'],spec['hand']), (0,'left'))
        self.assertEqual(control_plan(spec)['props'][0]['owner'],'char_0')

    def test_ambiguous(self):
        for text in ['左边弹吉他，右边弹吉他','左边拉小提琴，右边挥手','两人共撑雨伞拥抱',
                     '分屏，左边弹吉他，右边举右手挥手','左边不要弹吉他，右边用左手挥手']:
            self.assertIsNone(dc.identify(text,2))
        self.assertEqual(dc.identify('互相拥抱',2)['kind'],'hug')
        self.assertIsNone(dc.identify('互相拥抱',3))
        self.assertFalse(dc.valid({'kind':'violin'},2))

    def test_change_scene_only(self):
        p = self.plan()
        for edit,keep in [('背景换成公园',True),('调整画风',True),('换成双手抱胸',False),
                          ('换到公园背景，右边改成双手抱胸',False)]:
            new = dict(blueprint={}, cast=[])
            dc.annotate(new,'',p,edit)
            self.assertEqual('duet_control' in new['blueprint'],keep)

    def test_discovery(self):
        self.assertFalse(dc.available(lambda _: {}))
        def info(route):
            if route.endswith('Loader'):
                return {'ModelPatchLoader':dict(input=dict(required=dict(name=[[dc.PATCH]])))}
            names='model model_patch image strength start_percent end_percent'.split()
            return {'AnimaLLLiteApply':dict(input=dict(required=dict.fromkeys(names)))}
        self.assertTrue(dc.available(info))

    def test_graph(self):
        bp = self.plan()['blueprint']
        with TemporaryDirectory() as td:
            root = Path(td)
            models = root/'models/diffusion_models'
            models.mkdir(parents=True)
            for name in [a.FAST_MODEL,a.FINE_MODEL]:
                (models/name).touch()
            def capture(graph,*args):
                for n in graph.values():
                    if n['class_type']=='LoadImage':
                        self.assertTrue((root/n['inputs']['image']).is_file())
                return graph
            def run(mode=a.FINE, **kw):
                return a.generate('two women',lambda _:None,mode=mode,preset=a.CUSTOM,
                                  compiled=True,blueprint=bp,**kw)
            with patch.object(a,'INSTALL',root), patch.object(a,'REFERENCE_INPUT',root), patch.object(a,'start_comfy'), patch.object(a,'render',side_effect=capture), patch.object(dc,'available',return_value=False) as ready:
                plain=run()
                self.assertNotIn('622',plain)
                self.assertIn('shared background',plain['4']['inputs']['text'])
                self.assertEqual(plain['91']['class_type'],'ConditioningSetArea')
                self.assertGreater(plain['6']['inputs']['width'],plain['6']['inputs']['height'])
                ready.return_value=True
                self.assertNotIn('622',run(a.FAST))
                self.assertNotIn('622',run(aspect='portrait'))
                with patch.object(dc,'attach',side_effect=ImportError):
                    self.assertNotIn('622',run())
                try:
                    import duet_mesh
                except ImportError:
                    self.skipTest('Optional CPU dependencies missing')
                for zero,key,excluded in [(True,'40','18'),(False,'18','40')]:
                    graph=run(cfg_zero_star=zero)
                    self.assertNotIn(excluded,graph)
                    self.assertEqual(graph[key]['inputs']['model'],['622',0])
                    self.assertEqual(graph['622']['inputs']['model'],['1',0])
                    self.assertEqual(graph['91']['inputs']['strength'],.45)
                    self.assertEqual(graph['92']['inputs']['end'],.55)
                    self.assertFalse(list(root.glob('duet-*')))

    def test_optional_install(self):
        meta=json.loads((installer.APP/'models.json').read_text('utf8'))['duet']
        self.assertEqual(meta['file'],dc.PATCH)
        with patch.object(installer,'manifest',return_value=[]), patch.object(installer,'fetch',side_effect=OSError('offline')) as fetch:
            installer.install_models(Path('.'),False,False)
            fetch.assert_not_called()
            installer.install_models(Path('.'),True,False)
            self.assertEqual(fetch.call_args.args[1],Path('models/model_patches')/dc.PATCH)

    def test_one_safe_retry(self):
        spec = self.plan()['blueprint']['duet_control']
        with TemporaryDirectory() as tmp, patch.object(dc,'available',return_value=True), patch.object(dc,'attach'):
            calls = []
            def draw(graph):
                calls.append(graph)
                if len(calls)==1:
                    raise dc.ControlRejected('unsupported patch')
                return graph
            original = {'7':{'inputs':{}}}
            self.assertIs(dc.render_optional(original,spec,tmp,lambda _:None,lambda _:None,draw),original)
            self.assertEqual(len(calls),2)
            self.assertIsNot(calls[0],original)
            with patch('anima_prompt.render',side_effect=RuntimeError('cancelled')) as cancelled:
                with self.assertRaisesRegex(RuntimeError,'cancelled'):
                    dc.render_optional(original,spec,tmp,lambda _:None,lambda _:None,cancelled)
                cancelled.assert_called_once()

    def test_validation_error_scope(self):
        from io import BytesIO
        from urllib.error import HTTPError
        for node,kind in [('622',dc.ControlRejected),('631',dc.ControlRejected),('4',RuntimeError)]:
            payload=json.dumps(dict(node_errors={node:{'errors':[{'message':'invalid'}]}})).encode()
            error=HTTPError('http://localhost/prompt',400,'invalid',{},BytesIO(payload))
            with patch.object(a,'urlopen',side_effect=error), self.assertRaises(kind) as cm:
                a.request('/prompt',{'prompt':{'622':{}}})
            self.assertIs(type(cm.exception),kind)

    def test_wave_hand_ignores_prop_hand(self):
        spec = self.plan('左边蓝发女子右手抱猫，举起左手挥手，右边黑发女子弹吉他')['blueprint']['duet_control']
        self.assertEqual((spec['player'], spec['hand']), (1, 'left'))

    def test_disjoint_props_identify_and_negatives(self):
        u35 = '阳光明媚的庭院露台桌旁，两位成年女性坐在一起：画面左边的蓝发女子戴黄色草帽，睁眼双手抱着一束粉色花束；右边的棕发女子戴黑色贝雷帽，闭眼双手捧着一杯热茶离开桌面。'
        p = self.plan(u35)
        spec = p['blueprint']['duet_control']
        self.assertEqual(spec['kind'], 'props')
        self.assertTrue(spec['seated'])
        self.assertEqual(spec['left_props'], ['bouquet'])
        self.assertEqual(spec['right_props'], ['cup'])
        self.assertTrue(dc.valid(spec, 2))
        self.assertIn('potted flowers', spec['neg_cues'][0])
        self.assertIn('cup', spec['neg_cues'][0])
        self.assertIn('bouquet', spec['neg_cues'][1])
        self.assertNotIn('beret', spec['neg_cues'][0])
        self.assertNotIn('straw hat', spec['neg_cues'][1])

        p04 = self.plan('秋日神社前，画面左边的黑发女子双手捧着一盏发光的纸灯笼；右边的粉发女子双手举着打开的折扇。')
        self.assertEqual(p04['blueprint']['duet_control']['left_props'], ['lantern'])
        self.assertEqual(p04['blueprint']['duet_control']['right_props'], ['fan'])
        self.assertIsNone(dc.identify('左边女孩捧着咖啡，右边女孩捧着红茶', 2))

    def test_props_graph_dual_channel_and_fallback(self):
        bp = self.plan('庭院圆桌旁坐着：画面左边的蓝发女子双手抱着粉色花束；右边的棕发女子双手捧着热茶离开桌面。')['blueprint']
        with TemporaryDirectory() as td:
            root = Path(td)
            models = root/'models/diffusion_models'
            models.mkdir(parents=True)
            for name in [a.FAST_MODEL, a.FINE_MODEL]:
                (models/name).touch()
            def capture(graph, *args):
                for n in graph.values():
                    if n['class_type'] == 'LoadImage':
                        self.assertTrue((root/n['inputs']['image']).is_file())
                return graph
            with patch.object(a,'INSTALL',root), patch.object(a,'REFERENCE_INPUT',root), patch.object(a,'start_comfy'), patch.object(a,'render',side_effect=capture), patch.object(dc,'available',return_value=True):
                try:
                    import duet_mesh
                except ImportError:
                    self.skipTest('Optional CPU dependencies missing')
                for zero,key,excluded in [(True,'40','18'),(False,'18','40')]:
                    graph = a.generate('two women', lambda _:None, mode=a.FINE, preset=a.CUSTOM,
                                       compiled=True, blueprint=bp, cfg_zero_star=zero)
                    self.assertNotIn(excluded, graph)
                    self.assertEqual(graph[key]['inputs']['model'], ['622', 0])
                    self.assertAlmostEqual(graph['622']['inputs']['strength'], 0.50)
                    self.assertAlmostEqual(graph['622']['inputs']['end_percent'], 0.45)
                    self.assertAlmostEqual(graph['91']['inputs']['strength'], 0.55)
                    self.assertAlmostEqual(graph['95']['inputs']['strength'], 0.55)
                    self.assertIn('mask_left_half', graph['623']['inputs']['image'])
                    self.assertIn('mask_right_half', graph['625']['inputs']['image'])
                    self.assertEqual(graph['7']['inputs']['negative'], ['637', 0])
                    self.assertAlmostEqual(graph['631']['inputs']['strength'], 0.55)
                    self.assertAlmostEqual(graph['632']['inputs']['end'], 0.42)
                    self.assertFalse(list(root.glob('duet-*')))
