import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import custom_presets as cards
import installer
import workbench as w


class PersonalTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)/'test.json'
        p=patch.object(cards,'PATH',self.path)
        p.start()
        self.addCleanup(p.stop)

    def test_cards(self):
        for key,base in w.BASE.items():
            cards.change(w.BASE,key,'','我的','my tag')
            self.assertEqual(cards.read()[key]['我的'],'my tag')
            with self.assertRaises(ValueError):
                cards.change(w.BASE,key,'我的',next(iter(base)),'bad')
            cards.change(w.BASE,key,'我的','改名','new')
            self.assertEqual(cards.read()[key],{'改名':'new'})
            cards.change(w.BASE,key,'改名','','',True)
            self.assertFalse(cards.read()[key])

    def test_group(self):
        with patch.dict(w.CAT):
            w.merge_cards({'动作':{'挥挥手呀':'wave hello'}})
            people=list(w.CAT['角色'])
            d=dict(multi=True,choices={},interaction='各自动作',text='',count=1,pack='',
                   cast=[[people[0],'挥挥手呀','',''],[people[1],'','','']])
            self.assertEqual([x[1] for x in w.prepare(d)[2]],['wave hello',''])

    def test_corrupt(self):
        self.path.write_bytes(b'{')
        with self.assertRaises(ValueError):
            cards.change(w.BASE,'场景','','test','test')
        self.assertEqual(self.path.read_bytes(),b'{')

    def test_resume(self):
        self.path.with_suffix('.json.part').write_bytes(b'a')
        response=io.BytesIO(b'bc')
        response.status=206
        response.headers={'Content-Range':'bytes 1-2/3'}
        with patch.object(installer,'urlopen',return_value=response) as get:
            installer.fetch('https://example.org',self.path,3,hashlib.sha256(b'abc').hexdigest())
            self.assertEqual(get.call_args.args[0].get_header('Range'),'bytes=1-')
        with self.assertRaises(RuntimeError):
            installer.fetch('https://example.org',self.path,3,'bad')
        self.assertEqual(self.path.read_bytes(),b'abc')

    def test_manifest(self):
        self.assertEqual(len(list(installer.manifest())),3)
        self.assertEqual(len(list(installer.manifest(True))),4)
        for url,path,size,digest in installer.manifest(True,True):
            self.assertTrue(url.startswith('https://huggingface.co/'))
            self.assertRegex(digest,'^[a-f0-9]{64}$')
            self.assertGreater(size,0)
            self.assertFalse(path.is_absolute() or '..' in path.parts)
