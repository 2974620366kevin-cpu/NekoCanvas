import unittest
from pathlib import Path
from unittest.mock import patch
import catalog
import packs
from workspace_packs import PackLibrary


class PackDiscovery(unittest.TestCase):
    def test_cached_translation_is_scoped_to_channel(self):
        lib=PackLibrary(Path('.'))
        with patch.object(catalog,'search',return_value=packs.featured()) as search:
            self.assertEqual(lib.library('爱音','cn')['term'],'chihaya anon')
            lib.library('千早爱音','cn')
            search.assert_called_once_with('chihaya anon',channel='cn')
            lib.library('爱音','global')
            self.assertEqual(search.call_count,2)

    def test_file_search_and_dedup(self):
        from dataclasses import replace
        item=replace(packs.featured()[0],title='test/Anima',version='Anon_Chihaya.safetensors')
        index=[dict(id=item.title,siblings=[dict(rfilename=item.version)])]
        with patch.object(catalog,'_directory',return_value=index),patch.object(catalog,'hf_files',return_value=[item,item]):
            self.assertEqual(catalog.hf_search('chihaya anon'),[item])

    def test_one_provider_down(self):
        with patch.object(catalog,'ms_search',side_effect=TimeoutError),patch.object(catalog,'hf_search',return_value=packs.featured()):
            self.assertEqual(catalog.search('','cn'),packs.featured())
