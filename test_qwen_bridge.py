"""Unit tests for the Qwen <-> Anima structured bridge and closed-loop repair."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import anima_prompt as a
import qwen_bridge as qb
import quality
import vision
import workbench as w


class QwenBridgeTests(unittest.TestCase):
    def test_grammar_decompose_group_and_solo(self):
        fake_group = (
            'Scene: rainy cafe at night\n'
            'Interaction: none\n'
            'Alice: dark blue dress, holding coffee cup\n'
            'Bella: standing, waving hand\n'
        )
        with patch('qwen_bridge.subprocess.run') as run:
            run.return_value.returncode = 0
            run.return_value.stdout = fake_group.encode('utf8')
            run.return_value.stderr = b''
            out = qb.decompose_group('.', '2', 'Alice穿深蓝裙喝咖啡，Bella站着挥手', ['Alice', 'Bella'])
        self.assertEqual(out['scene'], 'rainy cafe at night')
        self.assertEqual(out['interaction'], '')
        self.assertEqual(out['subjects']['Alice'], 'dark blue dress, holding coffee cup')
        self.assertEqual(out['subjects']['Bella'], 'standing, waving hand')

        fake_solo = 'Pose: smiling, waving\nOutfit: white dress\nScene: beach at sunset\n'
        with patch('qwen_bridge.subprocess.run') as run:
            run.return_value.returncode = 0
            run.return_value.stdout = fake_solo.encode('utf8')
            run.return_value.stderr = b''
            out_s = qb.decompose_solo('.', '2', '穿白裙在海边微笑挥手')
        self.assertEqual(out_s['outfit'], 'white dress')
        self.assertEqual(out_s['scene'], 'beach at sunset')

        with patch('qwen_bridge.subprocess.run') as run:
            run.return_value.returncode = 0
            run.return_value.stdout = b"Pose: I cannot generate this.\nOutfit: none\nScene: none\n"
            run.return_value.stderr = b''
            with self.assertRaises(ValueError):
                qb.decompose_solo('.', '2', 'test')

        self.assertTrue(qb.is_joint_interaction('Alice puts a scarf around Bella'))
        self.assertTrue(qb.is_joint_interaction('walking hand in hand'))
        self.assertFalse(qb.is_joint_interaction('standing near a window'))

    def test_blueprint_and_dual_stage_graph(self):
        plan = {
            'choices': {'场景': '窗边咖啡馆'},
            'layers': {'光线': 'warm yellow lighting'},
            'cast': [['邦邦 · 丰川祥子', '', '', ''], ['邦邦 · 千早爱音', '', '', '']],
            'subjectDetails': {
                '邦邦 · 丰川祥子': 'dark blue dress, holding coffee cup',
                '邦邦 · 千早爱音': 'standing, smiling, waving hand',
            },
            'interaction': '各自动作',
            'regional': True,
            'framing': 'upper body',
            'aspect': 'landscape',
            'text': 'upper body. warm yellow lighting',
        }
        bp = qb.build_blueprint(plan, w.CAT, a.CHARACTERS)
        self.assertEqual(len(bp['region_prompts']), 2)
        self.assertIn('coffee cup', bp['region_prompts'][0])
        self.assertIn('waving hand', bp['region_prompts'][1])
        self.assertNotIn('coffee cup', bp['region_prompts'][1])
        self.assertEqual(bp['region_strength'], 0.44)
        self.assertEqual(bp['region_end'], 0.78)
        self.assertIn('2girls', bp['anchor'])
        self.assertIn('togawa sakiko', bp['anchor'])
        self.assertIn('coffee', bp['checklist']['props'])

        # Graph wiring test with structural_anchor + regional_guidance(end=0.78) + refine()
        captured = {}

        def fake_run(wf, _report):
            captured.update(wf)
            return Path('dummy.png')

        with TemporaryDirectory() as tmp, patch.object(a,'INSTALL',Path(tmp)), \
                patch.object(a, 'start_comfy'), patch.object(a, 'run_workflow', side_effect=fake_run):
            model=Path(tmp)/'models'/'diffusion_models'/a.FINE_MODEL
            model.parent.mkdir(parents=True)
            model.touch()
            a.generate(
                plan['text'], lambda _: None, a.FINE, preset=a.CUSTOM,
                cast=tuple((w.CAT['角色'][r[0]], '', '', '') for r in plan['cast']),
                regional=True, enhance=True, blueprint=bp,
            )
        self.assertEqual(captured['7']['inputs']['sampler_name'], 'er_sde')
        self.assertEqual(captured['70']['class_type'], 'CLIPTextEncode')
        self.assertEqual(captured['71']['class_type'], 'ConditioningSetTimestepRange')
        self.assertEqual(captured['71']['inputs']['end'], 0.45)
        self.assertEqual(captured['72']['class_type'], 'ConditioningCombine')
        self.assertEqual(captured['7']['inputs']['positive'], ['72', 0])
        self.assertEqual(captured['21']['inputs']['strength'], 0.44)
        self.assertEqual(captured['80']['class_type'], 'ConditioningSetTimestepRange')
        self.assertEqual(captured['80']['inputs']['end'], 0.78)
        self.assertEqual(captured['50']['inputs']['text'], bp['region_prompts'][0])
        self.assertEqual(captured['53']['inputs']['text'], bp['region_prompts'][1])

    def test_audit_and_repair_patches(self):
        # Solo outfit color mismatch + missing prop
        solo_plan = {
            'choices': {'角色': '邦邦 · 丰川祥子'},
            'layers': {'服装': 'white dress', '动作': 'holding a red umbrella'},
            'cast': [],
            'interaction': '各自动作',
            'regional': False,
            'framing': 'full body, feet in frame',
            'text': 'full body, feet in frame. white dress, holding a red umbrella',
        }
        bp = qb.build_blueprint(solo_plan, w.CAT, a.CHARACTERS)
        obs = {
            'people': 1, 'feet': 'no', 'confirmed': True,
            'setting': 'street', 'outfit': 'blue dress', 'action': 'standing',
            'observed_props': 'none',
        }
        audit = qb.audit_observation(bp, obs)
        kinds = {m['kind'] for m in audit['mismatches']}
        self.assertEqual(kinds, {'crop', 'outfit', 'prop'})
        patch_data = qb.build_repair_patch(bp, audit)
        self.assertIn('(white dress:1.25)', patch_data['anchor_boost'])
        self.assertIn('(umbrella:1.25)', patch_data['anchor_boost'])
        self.assertIn('blue dress', patch_data['negative_add'])
        self.assertEqual(patch_data['anchor_end'], 0.58)
        self.assertTrue(patch_data['bump_seed'])
        self.assertFalse(patch_data['regional'])

        # Duet left/right swap
        duet_plan = {
            'choices': {},
            'layers': {},
            'cast': [['邦邦 · 丰川祥子', '', '', ''], ['邦邦 · 千早爱音', '', '', '']],
            'interaction': '各自动作',
            'regional': True,
            'framing': '',
            'text': '',
        }
        duet_bp = qb.build_blueprint(duet_plan, w.CAT, a.CHARACTERS)
        swap_obs = {
            'people': 2, 'feet': 'yes', 'setting': 'park', 'outfit': 'uniform', 'action': 'waving',
            'left_obs': 'pink hair, waving', 'right_obs': 'blue hair, smiling',
        }
        swap_audit = qb.audit_observation(duet_bp, swap_obs)
        self.assertTrue(any(m['kind'] == 'swap' for m in swap_audit['mismatches']))
        swap_patch = qb.build_repair_patch(duet_bp, swap_audit)
        self.assertTrue(swap_patch['regional'])
        self.assertEqual(swap_patch['region_strength'], 0.55)
        self.assertTrue(swap_patch['bump_seed'])

    def test_workbench_closed_loop_repair_with_blueprint(self):
        solo_plan = {
            'choices': {'角色': '邦邦 · 丰川祥子'},
            'layers': {'服装': 'white dress'},
            'cast': [],
            'interaction': '各自动作',
            'regional': False,
            'framing': '',
            'text': 'white dress',
        }
        bp = qb.build_blueprint(solo_plan, w.CAT, a.CHARACTERS)
        with TemporaryDirectory() as temp:
            ui = w.Desktop()
            d = dict(
                multi=False, choices={'角色': '邦邦 · 丰川祥子'}, interaction='各自动作',
                text='white dress', mode=a.FINE, preset=a.CUSTOM, regional=False, enhance=False,
                face=False, hand=False, export='原尺寸', pack='', strength=0.65, trigger='', cast=[],
                refMode='角色', fidelity='均衡', seed='202', count=1, vision='repair', blueprint=bp,
            )
            calls = []

            def fake_generate(*args, **kwargs):
                calls.append((kwargs.get('blueprint'), kwargs.get('extra_negative'), kwargs.get('seed')))
                p = Path(temp) / f'out_{len(calls)}.png'
                p.touch()
                return p

            bad_review = {
                'people': 1, 'feet': 'yes', 'setting': 'park', 'outfit': 'blue dress', 'action': 'standing',
                'problems': ['服装颜色可能偏差（期望白色）'],
                'repair_patch': {
                    'anchor_boost': '(white dress:1.25)',
                    'anchor_end': 0.58,
                    'negative_add': 'blue dress',
                    'region_strength': 0.38,
                    'regional': False,
                    'bump_seed': True,
                    'summary': '修正服装颜色',
                },
            }
            good_review = {
                'people': 1, 'feet': 'yes', 'setting': 'park', 'outfit': 'white dress', 'action': 'standing',
                'problems': [],
            }
            job = {'id': 1}
            with patch.object(a, 'generate', side_effect=fake_generate), \
                 patch('vision.inspect', side_effect=[bad_review, good_review]):
                ui._work(job, d, *w.prepare(d), None)
            self.assertFalse(job.get('error'), job)
            self.assertEqual(len(calls), 2)
            self.assertIn('(white dress:1.25)', calls[1][0]['anchor'])
            self.assertEqual(calls[1][0]['anchor_end'], 0.58)
            self.assertIn('blue dress', calls[1][1])
            self.assertNotEqual(calls[0][2], calls[1][2])
            self.assertEqual(vision.parse_left_right('Left: blue hair\nRight: pink hair'),
                             {'left_obs': 'blue hair', 'right_obs': 'pink hair'})


if __name__ == '__main__':
    unittest.main()
