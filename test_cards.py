import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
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
