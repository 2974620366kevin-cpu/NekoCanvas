"""Chat-local revisions: routing, source protection and hard pixel boundaries."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
from PIL import Image
import pose_edit as p
import workbench as w


class PoseTests(unittest.TestCase):
    pair={'cast':[['A'],['B']], 'interaction':'双人 · 击掌'}

    def test_route(self):
        self.assertEqual(p.intent('只改手，让击掌的指尖对齐',self.pair)['kind'],'palms')
        self.assertEqual(p.intent('让右边的人闭上眼睛',self.pair)['side'],'right')
        self.assertIsNone(p.intent('把背景换成海边',self.pair))
        self.assertIsNone(p.intent('让她闭上眼睛',None))
        with self.assertRaisesRegex(ValueError,'左边还是右边'):
            p.intent('只让她闭眼',self.pair)
        with self.assertRaises(ValueError):
            p.intent('只改她的头发，其他地方不要动',self.pair)

    def test_deleted_source(self):
        self.assertIn('error',w.Desktop().imagine('右边闭眼',self.pair,'../lost.png'))

    def test_missing_pose(self):
        with self.assertRaises(ValueError):
            p.palm_guide(Image.new('RGB',(256,256),'white'))

    @patch('pathlib.Path.is_file',return_value=True)
    @patch('detailer.detect')
    def test_pair_wave_keeps_face_and_other_person(self,detect,_):
        image=Image.new('RGB',(1000,600),'white')
        detect.return_value=[(250,190,220),(750,190,220)]
        for side,x in [('left',250),('right',750)]:
            _,mask,_=p.locate(image,dict(kind='action',action_zh='挥手',side=side,people=2))
            self.assertEqual(mask.crop((x-36,165,x+36,215)).getbbox(),None)
            self.assertGreater(mask.getpixel((x,420)),200)
            self.assertIsNone(mask.crop((500,0,1000,600) if side=='left' else (0,0,500,600)).getbbox())

    @patch('pathlib.Path.is_file',return_value=True)
    @patch('detailer.detect',return_value=[(490,160,200),(510,430,210)])
    def test_vertical_pair_has_no_clear_left(self,*_):
        with self.assertRaisesRegex(ValueError,'左右'):
            p.locate(Image.new('RGB',(1000,600)),dict(kind='eyes',side='left',people=2))

    @patch('pathlib.Path.is_file',return_value=True)
    @patch('detailer.detect')
    def test_two_hands_on_left_are_not_one_per_person(self,detect,_):
        image=Image.new('RGB',(1000,600),'white')
        faces=[(250,190,220),(750,190,220)]
        for side in ('left','right'):
            detect.side_effect=[faces,[(100,350,110),(350,370,105)]]
            with self.assertRaises(ValueError):
                p.locate(image,dict(kind='hand',side=side,people=2))

    @patch('pose_edit.locate')
    def test_bounded(self,locate):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'input.png'
            image=Image.new('RGB',(600,400),'white')
            image.save(path)
            box=(420,200,230)
            guide,mask=p.region(image,box,'eyes',[(150,200,260)])
            locate.return_value=(guide,mask,box)

            def render(*args,**kwargs):
                self.assertNotIn('in profile',args[0])
                result=path.parent/kwargs['patch_folder']/'patch.png'
                Image.new('RGB',image.size,'black').save(result)
                return result

            recipe={}
            out=p.run(path,dict(kind='eyes',side='right'),'fine',123,print,recipe,render)
            self.assertNotEqual(out,path)
            with Image.open(out) as edited,Image.open(path) as source:
                changed=np.any(np.asarray(edited)!=np.asarray(source),axis=2)
                self.assertTrue(changed.any())
                self.assertFalse(changed[np.asarray(mask)==0].any())
                self.assertFalse(changed[:,:300].any())
                self.assertTrue(np.all(np.asarray(source)==255))
            self.assertEqual(w.studio.info(out)[1],123)
            self.assertEqual(len(list(Path(tmp).iterdir())),2)
