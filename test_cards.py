import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import workbench as w
import updates


class VisualTests(unittest.TestCase):
    def test_recipes(self):
        cards=json.loads((w.ROOT/'cards.json').read_text('utf8'))
        for key in ('服装','场景','动作'):
            self.assertEqual(set(w.BASE[key]),set(cards[key]))
            specs=[]
            for value in cards[key].values():
                title,recipe=value.split('|')
                self.assertTrue(title and recipe)
                specs.append(recipe)
                if key=='动作':
                    self.assertEqual(len(list(map(int,recipe.split()[:18]))),18)
            self.assertEqual(len(specs),len(set(specs)))

    def test_upgrade(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)/'existing'
            root.mkdir()
            old=root/'custom-presets.json'
            old.write_text('{}')
            pkg=root/'NekoCanvas-v2.0.0.zip'
            with ZipFile(pkg,'w') as bundle:
                for file in ['anima_prompt.py','Start-NekoCanvas.bat','workbench.py','ui.js']:
                    bundle.writestr('NekoCanvas/'+file,'test')
            gallery=root/'generated'
            dest=updates.stage(pkg,root,root/'runtime',gallery)
            self.assertEqual(old.read_bytes(),(dest/old.name).read_bytes())
            self.assertEqual(json.loads((dest/'local.json').read_text())['output'],str(gallery))
            with self.assertRaises(FileExistsError):
                updates.stage(pkg,root,root/'runtime',gallery)

    def test_reject_bad_update(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            for entry in ['../evil','local.json','sub/../../escape','C:/other','prefs:stream']:
                pkg=root/'NekoCanvas-v2.0.0.zip'
                with ZipFile(pkg,'w') as bundle:
                    bundle.writestr('NekoCanvas/'+entry,'x')
                with self.assertRaises(ValueError):
                    updates.stage(pkg,root,root,root)


class CoverTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        for obj,attr,value in [(w.a,'OUTPUT',root),(w.studio,'COVERS',root/'covers.json'),
                               (w.cards,'PATH',root/'custom-presets.json')]:
            change=patch.object(obj,attr,value)
            change.start()
            self.addCleanup(change.stop)
        catalog=patch.dict(w.CAT)
        catalog.start()
        self.addCleanup(catalog.stop)
        self.ui=w.Desktop()
        self.file=root/'demo.png'
        w.Image.new('RGB',(8,8)).save(self.file)

    def test_pin_restore(self):
        for group in ('动作','场景','服装'):
            key=next(iter(w.BASE[group]))
            pinned=self.ui.pin_card(group,key,self.file.name)
            self.assertEqual(pinned[group+'/'+key],self.file.name)
            self.assertEqual(self.ui.pin_card(group,key,''),{})
            self.assertTrue(self.file.exists())

    def test_invalid_cover(self):
        with self.assertRaises(ValueError):
            self.ui.pin_card('场景','invalid',self.file.name)
        key=next(iter(w.BASE['动作']))
        with self.assertRaises((ValueError,FileNotFoundError)):
            self.ui.pin_card('动作',key,'../demo.png')
        with self.assertRaises(FileNotFoundError):
            self.ui.pin_card('动作',key,'missing.png')

    def test_personal_cover_lifecycle(self):
        self.ui.change_preset('动作','','甲','wave',False)
        self.ui.pin_card('动作','甲',self.file.name)
        result=self.ui.change_preset('动作','甲','乙','wave',False)
        self.assertEqual(result['covers'],{'动作/乙':self.file.name})
        result=self.ui.change_preset('动作','乙','','',True)
        self.assertEqual(result['covers'],{})
        self.assertTrue(self.file.exists())
