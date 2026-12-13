import unittest
from unittest.mock import patch, MagicMock
import updates


class ReleaseTests(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(updates.inspect_release(dict(tag_name='v1.4.0')),{'tag':'v1.4.0'})
        for tag in ('v1.3.0', 'v1.2.0'):
            self.assertFalse(updates.inspect_release(dict(tag_name=tag)))
        with self.assertRaises(ValueError):
            updates.inspect_release(dict(tag_name='v2.0.0', prerelease=True))
        with self.assertRaises(ValueError):
            updates.inspect_release(dict(tag_name='../file'))
        self.assertEqual(updates.inspect_release(dict(tag_name='v1.10.0')), {'tag':'v1.10.0'})

    def test_download_requires_exact_asset(self):
        name = 'NekoCanvas-v1.5.0.zip'
        asset = dict(browser_download_url=updates.BASE+'/download/v1.5.0/'+name,
                     size=300, digest='sha256:'+'b'*64)
        data = dict(tag_name='v1.5.0', assets=[asset])
        self.assertEqual(updates.inspect_release(data)['name'],name)
        for k,v in [('size',0),('digest',None),('browser_download_url','https://example.org')]:
            data['assets']=[dict(asset,**{k:v})]
            self.assertNotIn('url', updates.inspect_release(data))

    @patch('updates.requests.get')
    def test_rate_limit(self,get):
        page=MagicMock(url=updates.BASE+'/tag/v1.6.0')
        get.side_effect=[MagicMock(status_code=403),page]
        self.assertEqual(updates.latest(),{'tag':'v1.6.0'})

    @patch('updates.latest',return_value={'tag':'v1.5.0'})
    def test_no_unverified_download(self,get):
        with self.assertRaises(ValueError):
            updates.download('v1.5.0','.')
