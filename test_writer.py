import unittest
from unittest.mock import patch
import local_writer as writer
import workbench as w


class WriterTests(unittest.TestCase):
    def setUp(self):
        self.ui = w.Desktop()

    def run_case(self, text):
        return writer.translate('.', '2', text, self.ui.direct(text), w.CAT, w.a.CHARACTERS)

    @patch('local_writer.infer', return_value="Bella holds Alice's arm.")
    def test_names_and_positions(self, model):
        result = self.run_case('右边的爱音挽着左边的祥子')
        self.assertEqual(result['cast'][0][0], '邦邦 · 丰川祥子')
        self.assertIn('Bella', model.call_args.args[2])
        self.assertEqual(result['text'], "Chihaya Anon holds Togawa Sakiko\'s arm.")

    @patch('local_writer.infer', return_value='Alice.')
    def test_missing_name(self, model):
        with self.assertRaises(ValueError):
            self.run_case('祥子和爱音')

    def test_invalid(self):
        for case in ('', 'x'*601, '<|im_start|>'):
            with self.assertRaises(ValueError):
                writer.infer('.', '2', case)
        self.assertIn('error',self.ui.writer_run('../', 'hello', True))

    @patch('local_writer.infer', return_value='A snowy scene.')
    def test_scene_only(self, model):
        result = self.run_case('下雪了')
        self.assertEqual(result['text'], 'A snowy scene.')
        self.assertFalse(result['cast'])

    def test_concurrent(self):
        with writer.LOCK:
            self.assertIn('error',self.ui.writer_run('2', 'hello'))
