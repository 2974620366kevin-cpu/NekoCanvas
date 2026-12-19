import unittest
from unittest.mock import patch, MagicMock
import updates


class ReleaseTests(unittest.TestCase):
    def test_versions(self):
        self.assertFalse(updates.inspect_release(dict(tag_name='v1.4.0')))
        if not updates.PREVIEW:
            self.assertFalse(updates.inspect_release(dict(tag_name='v1.5.0')))
        for tag in ('v1.3.0', 'v1.2.0'):
            self.assertFalse(updates.inspect_release(dict(tag_name=tag)))
        with self.assertRaises(ValueError):
            updates.inspect_release(dict(tag_name='v2.0.0', prerelease=True))
        with self.assertRaises(ValueError):
            updates.inspect_release(dict(tag_name='../file'))
        self.assertEqual(updates.inspect_release(dict(tag_name='v1.10.0')), {'tag':'v1.10.0'})

    def test_download_requires_exact_asset(self):
        name = 'NekoCanvas-v1.6.0.zip'
        asset = dict(browser_download_url=updates.BASE+'/download/v1.6.0/'+name,
                     size=300, digest='sha256:'+'b'*64)
        data = dict(tag_name='v1.6.0', assets=[asset])
        self.assertEqual(updates.inspect_release(data)['name'],name)
        for k,v in [('size',0),('digest',None),('browser_download_url','https://example.org')]:
            data['assets']=[dict(asset,**{k:v})]
            self.assertNotIn('url', updates.inspect_release(data))

    @patch('updates.requests.get')
    def test_rate_limit(self,get):
        page=MagicMock(url=updates.BASE+'/tag/v1.6.0')
        get.side_effect=[MagicMock(status_code=403),page]
        self.assertEqual(updates.latest(),{'tag':'v1.6.0'})

    @patch('updates.latest',return_value={'tag':'v1.6.0'})
    def test_no_unverified_download(self,get):
        with self.assertRaises(ValueError):
            updates.download('v1.6.0','.')

    def test_stable_version_metadata(self):
        from pathlib import Path
        root=Path(__file__).parent
        tag='v'+'.'.join(map(str,updates.VERSION))
        if updates.PREVIEW:
            self.assertEqual(updates.inspect_release(dict(tag_name=tag)),{'tag':tag})
            label='v'+'.'.join(map(str,updates.VERSION[:2]))+' Preview'
            for file in ['workbench.py','ui.js','Setup-NekoCanvas.ps1']:
                self.assertIn(label,(root/file).read_text('utf-8-sig'))
            return
        for doc in ['README.en.md','README.md']:
            content=(root/doc).read_text('utf8')
            self.assertIn(updates.BASE+'/latest',content)
            self.assertIn('NekoCanvas-'+tag+'.zip',content)
        for file in ['workbench.py','ui.js','Setup-NekoCanvas.ps1']:
            self.assertIn(tag,(root/file).read_text('utf-8-sig'))

    def test_shortcut_and_artwork_packaged(self):
        from pathlib import Path
        root=Path(__file__).parent
        for file in ['Create-Shortcut.ps1','Launcher.cs','docs/neko.ico','cards.js','cards.json']:
            self.assertTrue((root/file).is_file())
