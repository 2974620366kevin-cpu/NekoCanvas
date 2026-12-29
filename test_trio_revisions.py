import workbench as w,local_writer as l,qwen_bridge as q
brief='左边是长崎素世穿米色毛衣端着红茶杯，中间是千早爱音穿粉色外套双手比耶，右边是椎名立希穿黑色夹克双手抱胸，三人在窗边咖啡馆，半身'
from unittest import TestCase, mock
from PIL import Image
import pose_edit as pe
import vision


class TrioRevisions(TestCase):
    def setUp(self):
        self.parse=w.Desktop().direct
        for patch in (
            mock.patch.object(l,'installed',return_value=True),
            mock.patch.object(l,'infer',side_effect=AssertionError('unexpected model fallback')),
            mock.patch.object(q,'decompose_group',return_value={
                'scene':'cafe by the window','interaction':'',
                'subjects':{'Alice':'beige sweater, holding a teacup',
                            'Bella':'pink jacket, both hands making a peace sign',
                            'Cara':'black jacket, arms crossed over chest'}})):
            patch.start()
            self.addCleanup(patch.stop)
        self.first=self.compose(brief)

    def compose(self,text,prior=None):
        return l.compose('.', '2',text,self.parse,w.CAT,w.a.CHARACTERS,prior)

    def test_address_and_change_setting(self):
        for text in ('中间改成挥手','千早爱音改成挥手','爱音改成挥手','让中间的人挥手'):
            with self.subTest(text=text):
                second=self.compose(text,self.first)
                third=self.compose('背景换成图书馆',second)
                self.assertEqual(third['choices']['场景'],'图书馆')
                for plan in (second,third):
                    self.assertEqual([r[0] for r in plan['cast']],[r[0] for r in self.first['cast']])
                    self.assertTrue(plan['blueprint']['soft_regions'])
                    self.assertFalse(plan['regional'])
                    self.assertEqual([q.observed_gesture(s['pose']) for s in plan['blueprint']['subjects']],
                                     ['端杯','挥手','抱胸'])

    def test_all_three_and_repeated_gesture(self):
        plan=self.compose('左边比耶，中间挥手，右边托腮',self.first)
        self.assertEqual([q.observed_gesture(s['pose']) for s in plan['blueprint']['subjects']],
                         ['比耶','挥手','托腮'])
        anchor=self.compose('右边也挥手',plan)['blueprint']['anchor']
        self.assertEqual(anchor.count('friendly wave'),2)
        self.assertEqual(anchor.count('('),anchor.count(')'))

    def test_clarification(self):
        for text in ('改成挥手','改成抱胸','改成双手抱胸'):
            with self.assertRaisesRegex(ValueError,'中间'):
                self.compose(text,self.first)
        with self.assertRaises(ValueError):
            pe.intent('只让中间椎名立希挥手',self.first,has_source=True)
        result=self.compose('中间改成抱胸',self.first)
        self.assertIn('arms crossed',result['blueprint']['subjects'][1]['pose'])

    def test_pronoun_follows_unique_edit_across_scene_change(self):
        plan=self.compose('让中间的人改成比心',self.first)
        eyes=self.compose('再让她闭眼',plan)
        next_plan=self.compose('背景换成图书馆',eyes)
        self.assertNotIn('表情',next_plan['layers'])
        self.assertEqual([s['expression'] for s in next_plan['blueprint']['subjects']],
                         ['', 'closed eyes', ''])
        self.assertIn('heart',next_plan['blueprint']['subjects'][1]['pose'])
        self.assertEqual(pe.intent('只让她挥手',next_plan,has_source=True)['side'],'center')
        self.assertEqual(pe.intent('我想让她闭眼，其他不动',next_plan,has_source=True)['side'],'center')
        self.assertEqual(pe.intent('只让右边的人挥手',next_plan,has_source=True)['side'],'right')
        edited=pe.revised_plan(next_plan,pe.intent('只让右边的人挥手',next_plan,has_source=True),
                               w.CAT,w.a.CHARACTERS)
        self.assertEqual(pe.intent('再让她闭眼',edited,has_source=True)['side'],'right')
        both=self.compose('中间挥手，左边托腮',edited)
        with self.assertRaisesRegex(ValueError,'中间'):
            self.compose('让她闭眼',both)
        self.assertEqual(l.resolve_followup('她们都挥手',plan),'她们都挥手')

    def test_trio_handoff_and_instruments(self):
        d=q.sanitize_decomp('平泽唯弹吉他，秋山澪拉小提琴',dict(subjects={
            'Alice':'playing guitar, right hand drawing bow',
            'Bella':'playing violin, both hands on strings'}))
        self.assertIn('strumming',d['subjects']['Alice'])
        self.assertIn('drawing bow',d['subjects']['Bella'])
        plan=self.first
        plan['subjectDetails']={plan['cast'][0][0]:'extending a bouquet of roses',
                                plan['cast'][1][0]:'receiving white roses'}
        bp=q.build_blueprint(plan,w.CAT,w.a.CHARACTERS)
        self.assertFalse(bp['soft_regions'])
        self.assertIn('single bouquet',bp['interaction_text'])
        self.assertIn('center person',bp['anchor'])
        self.assertNotIn('head bowed',q.merge_detail('head bowed, hands holding a book','waving',replace=('动作',)))

    def test_local_chain(self):
        prior=self.first
        for text,idx in [('只让爱音比心',1),('只让右边的人闭眼',2),('只让左边的人微笑',0)]:
            edit=pe.intent(text,prior,has_source=True)
            self.assertEqual(edit['target_idx'],idx)
            after=pe.revised_plan(prior,edit,w.CAT,w.a.CHARACTERS)
            for i in {0,1,2}-{idx}:
                self.assertEqual(prior['blueprint']['subjects'][i],after['blueprint']['subjects'][i])
            prior=after
        self.assertIn('heart',prior['blueprint']['subjects'][1]['pose'])
        self.assertIn('closed eyes',prior['blueprint']['subjects'][2]['expression'])

    def test_trio_mask(self):
        im=Image.new('RGB',(900,600))
        faces=[(750,160,180),(150,160,180),(450,160,180)]
        edit=dict(side='center',kind='action')
        _,mask,_=pe._trio_region(im,faces,edit)
        x,_,r,_=mask.getbbox()
        self.assertTrue(300<=x<r<=600)
        self.assertEqual(mask.getpixel((450,160)),0)
        for bad in [faces[:2],faces+[(500,300,80)],faces[:2]+[(220,160,180)]]:
            with self.assertRaises(ValueError):
                pe._trio_region(im,bad,edit)

    def test_closed_eyes_override_book_gaze(self):
        plan=self.first
        for text in ('只让左边的人捧书','只让左边的人闭眼'):
            edit=pe.intent(text,plan,has_source=True)
            plan=pe.revised_plan(plan,edit,w.CAT,w.a.CHARACTERS)
        left=self.compose('背景换成图书馆',plan)['blueprint']['subjects'][0]
        self.assertIn('open book',left['pose'])
        self.assertNotIn('eyes focused',left['pose'])
        self.assertIn('closed eyes',left['expression'])

    def test_waving_neighbour_inside_boundary(self):
        im=Image.new('RGB',(1536,864))
        faces=[(283,263,344),(764,273,363),(1235,229,352)]
        edit=dict(side='center',kind='action',subject={'wavers':[0]})
        _,mask,_=pe._trio_region(im,faces,edit,[(553,440,303)])
        self.assertEqual(mask.getpixel((607,440)),0)
        self.assertGreater(mask.getpixel((764,610)),200)

    def test_middle_report_only(self):
        obs=vision.parse_left_right('Left: holding tea\nMiddle: waving\nRight: arms crossed')
        obs['people']=3
        bp=self.first['blueprint']
        audit=q.audit_observation(bp,obs)
        self.assertTrue(any('中间' in v for v in audit['problems']))
        self.assertFalse(q.build_repair_patch(bp,audit))
        self.assertFalse(q.observed_gesture('not waving'))

    def test_wave_scoped_to_one_actor(self):
        for side in (0,2):
            plan=self.first
            wave,flowers=plan['cast'][side],plan['cast'][2-side]
            wave[1]='互动 · 挥手打招呼'
            flowers[1]=''
            plan['subjectDetails'][flowers[0]]='holding a bouquet of sunflowers with both hands'
            for two in (False,True):
                plan['subjectDetails'][wave[0]]='waving both hands' if two else 'waving right hand'
                bp=q.build_blueprint(plan,w.CAT,w.a.CHARACTERS)
                pos,neg,_=w.a.compile_prompt('upper body',lambda _:None,mode=w.a.FINE,
                    cast=[(w.CAT['角色'][s['role']],'','','') for s in bp['subjects']],blueprint=bp)
                self.assertIn('bouquet of sunflowers with both hands',pos)
                self.assertEqual('waving both hands' in neg,not two)
                self.assertEqual('single raised hand beside shoulder' in bp['subjects'][side]['pose'],not two)
                if two:
                    self.assertIn('waving both hands',pos)
                    self.assertNotIn('raising one open hand',bp['subjects'][side]['pose'])

    def test_gaze_idempotent(self):
        text='两人背靠背站着，都回头看镜头'
        value=q.sanitize_decomp(text,dict(subjects={'Alice':'white dress, facing Bella, looking away',
                                                  'Bella':'standing with back to camera, looking at lens'}))
        self.assertEqual(value,q.sanitize_decomp(text,value))
        self.assertEqual(value['subjects']['Alice'],'white dress, looking back at the viewer')
