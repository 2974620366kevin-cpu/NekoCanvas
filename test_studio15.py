import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

import quality
import workbench as w


class CompositionTests(unittest.TestCase):
    def test_edges(self):
        for count in (2,3,4):
            self.assertEqual(len(quality.layout_edges(count)),count+1)
        for invalid in ([100],[4],[50,60],[25.5],[-8],['40']):
            with self.assertRaises(ValueError):
                quality.layout_edges(2,invalid)

    def test_unequal_layout_covers_both_passes(self):
        for splits in ([60],[26,74],[20,40,68]):
            graph={'6':{'inputs':{'width':1152,'height':768}},'7':{'inputs':{}}}
            prompts=['person'+str(i) for i in range(len(splits)+1)]
            quality.regional_guidance(graph,prompts,splits=splits)
            quality.refine(graph,splits=splits)
            for base,width in ((21,1152),(51,1536)):
                cursor=0
                for i,text in enumerate(prompts):
                    self.assertEqual(graph[str(base-1+3*i)]['inputs']['text'],text)
                    area=graph[str(base+3*i)]['inputs']
                    self.assertEqual(cursor,area['x'])
                    self.assertEqual(area['width']%16,0)
                    cursor+=area['width']
                    self.assertAlmostEqual(cursor/width,(list(splits)+[100])[i]/100,delta=.01)
                self.assertEqual(cursor,width)

    def test_personal_stars_keep_other_preferences(self):
        with TemporaryDirectory() as t,patch.object(w,'PREFS',Path(t)/'prefs.json'):
            app=w.Desktop()
            role=next(iter(w.CAT['角色']))
            app.preferences('zh',True,True)
            self.assertEqual(app.star_role(role),[role])
            app.preferences('en',False,True)
            self.assertEqual(json.loads(w.PREFS.read_text(encoding='utf8'))['roles'],[role])
            self.assertEqual(app.star_role(role),[])
            self.assertEqual(json.loads(w.PREFS.read_text(encoding='utf8'))['lang'],'en')
            with self.assertRaises(ValueError):
                app.star_role('invalid')

    def test_review_regions_follow_cast(self):
        names=list(w.CAT['角色'])[:2]
        data=dict(multi=True,cast=[[name,'','',''] for name in names],choices={},
                  text='',count=1,pack='',regional=True,splits=[60],interaction='各自动作')
        review=w.Desktop().inspect_prompt(data)
        self.assertTrue(review['people'][0].startswith('0–60%'))
        self.assertTrue(review['people'][1].startswith('60–100%'))

    def test_catalog_assets(self):
        for category,total in [('角色',77),('服装',55),('动作',30)]:
            self.assertEqual(sum(key.startswith(category+'/') for key in w.SAMPLES),total)
        for key,name in w.SAMPLES.items():
            category,card=key.split('/',1)
            self.assertIn(card,w.CAT[category])
            self.assertEqual(Path(name).name,name)
            with Image.open(w.ROOT/'samples'/name) as im:
                self.assertEqual(im.format,'WEBP')
                self.assertFalse(im.getexif())
                im.verify()
        with self.assertRaises(KeyError):
            w.Desktop().sample('../local.json')


class CastingTests(unittest.TestCase):
    def test_explicit_role_limits_alias_expansion(self):
        prompt=w.a.prepare_prompt('togawa sakiko, amiya, garden',w.a.FAST,
                                  lambda _:None,selected_role='togawa sakiko')
        self.assertIn('bang dream!',prompt)
        self.assertNotIn('arknights',prompt)
        self.assertIn('amber eyes',prompt)

    def test_unknown_role_does_not_silently_change(self):
        with self.assertRaises(ValueError):
            w.a.prepare_prompt('portrait',w.a.FAST,lambda _:None,selected_role='missing')

    def test_manual_mentions_still_work(self):
        prompt=w.a.prepare_prompt('togawa sakiko, chihaya anon',w.a.FAST,lambda _:None)
        self.assertIn('Togawa Sakiko has',prompt)
        self.assertIn('Chihaya Anon has',prompt)
