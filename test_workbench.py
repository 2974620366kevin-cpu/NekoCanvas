import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import time
import threading

from PIL import Image
import workbench as w


def draft():
    return dict(text='sunlit park', choices={'角色':'邦邦 · 丰川祥子'},multi=False,
                cast=[], interaction='各自动作', mode=w.a.FAST,seed='11',count=1,regional=True,
                face=False,hand=False,enhance=False,preset=w.a.RECOMMENDED, export='原尺寸',
                pack='',trigger='',strength=.65,refMode='角色',fidelity='均衡',reference='')


class WorkspaceTests(unittest.TestCase):
    def test_individual_and_group(self):
        data=draft()
        self.assertEqual(w.prepare(data)[0],'togawa sakiko\nsunlit park')
        data.update(multi=True,cast=[['邦邦 · 丰川祥子','','',''],['邦邦 · 千早爱音','','','']])
        text,_,people=w.prepare(data)
        self.assertEqual(text,'sunlit park')
        self.assertEqual(people[1][0],'chihaya anon')
        data['cast'][1]=data['cast'][0]
        with self.assertRaises(ValueError):
            w.prepare(data)

    def test_gallery_stays_local(self):
        for name in ('../other.png','a.xyz','C:/other.png','x.png:stream'):
            with self.assertRaises(ValueError):
                w.gallery_file(name)

    def test_queue_order_recipe_and_filter(self):
        with TemporaryDirectory() as tmp, patch.object(w.a,'OUTPUT',Path(tmp)):
            desk=w.Desktop()
            started=threading.Event()
            release=threading.Event()
            calls=[]
            def render(text,report,mode,**kwargs):
                started.set()
                release.wait(4)
                calls.append(kwargs['seed'])
                path=Path(tmp)/f"art{calls[-1]}.png"
                Image.new('RGB',(40,40)).save(path)
                return path
            with patch.object(w.a,'generate',render):
                for i in range(4):
                    self.assertIn('id',desk.submit(dict(draft(),seed=str(10+i))))
                self.assertTrue(started.wait(2))
                desk.control(4,'top')
                desk.control(3,'stop')
                release.set()
                for _ in range(150):
                    if not desk.status(0,False)['current']:
                        break
                    time.sleep(.02)
                self.assertEqual(calls,[10,13,11])
                self.assertEqual(len(desk.status(-1,True)['files']),3)
                self.assertEqual(desk.info('art11.png')['recipe']['seed'],'11')
                self.assertEqual(len(desk.find('丰川祥子')),3)

    def test_invalid_seed(self):
        self.assertIn('error',w.Desktop().submit(dict(draft(),seed='-1')))

    def test_draft_order(self):
        with TemporaryDirectory() as tmp, patch.object(w,'DRAFT',Path(tmp)/'draft.json'):
            ui=w.Desktop()
            ui.save({'text':'new'},2)
            ui.save({'text':'old'},1)
            self.assertEqual(ui.init()['draft']['text'],'new')
