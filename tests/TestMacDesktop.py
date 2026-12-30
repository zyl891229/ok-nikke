import plistlib
import runpy
import sys
import threading
import unittest
from unittest.mock import Mock, patch

import numpy as np


@unittest.skipUnless(sys.platform == 'darwin', 'macOS desktop')
class TestMacDesktop(unittest.TestCase):
    def test_champion_result_taps_blank_only_on_verified_winner_screen(self):
        from ok.device.macos import MacInteraction

        from src.tasks.ArkTask import ArkTask

        device, api, stub, _ = self.desktop()
        api.has_keymap_menu.return_value = False
        task = ArkTask(stub.executor, None)
        labels = [Mock(confidence=.99), Mock(confidence=.99)]
        labels[0].name, labels[1].name = '[WINNER]', 'CHAMPION ARENA'
        with device.input_session(task), patch.object(task, 'ocr', side_effect=[labels, labels[1:]]), \
                patch.object(MacInteraction, 'click') as click, patch('src.mac_input.random.randint', return_value=0):
            device.click(900, 820, name='点击进行下一步')
            self.assertEqual(click.call_args.args, (1248, 450))
            device.click(900, 820, name='点击进行下一步')
            self.assertEqual(click.call_args.args, (900, 820))

    def test_interception_finish_requires_both_mobile_prompt_and_damage(self):
        from ok.feature.Box import Box

        from src.mac_vision import mobile_battle_result

        task = Mock()
        prompt = Box(0, 0, 80, 20, name='点击任意处进行下一步', confidence=.98)
        damage = Box(0, 0, 80, 20, name='TOTAL DAMAGE', confidence=.99)
        task._cache_get.return_value = [prompt]
        task._region_ocr_cached.side_effect = [[], [damage]]
        self.assertFalse(mobile_battle_result(task, prompt))
        self.assertTrue(mobile_battle_result(task, prompt))

    def test_event_sweep_requires_stage_reward_and_continue_prompt(self):
        from ok.feature.Box import Box

        from src.mac_vision import mobile_battle_result

        task = Mock()
        prompt = Box(0, 0, 80, 20, name='点击任意处进行下一步', confidence=.98)
        stage = Box(0, 0, 80, 20, name='I 1-11 EVENT', confidence=.92)
        reward = Box(0, 0, 80, 20, name='REWARD', confidence=.99)
        task._cache_get.return_value = [prompt]
        challenge = Box(0, 0, 80, 20, name='| 1-7 CHALLENGE', confidence=.96)
        task._region_ocr_cached.side_effect = [[stage], [reward], [stage, reward], [challenge, reward]]
        self.assertFalse(mobile_battle_result(task, prompt))
        self.assertFalse(mobile_battle_result(task, prompt))
        self.assertTrue(mobile_battle_result(task, prompt))
        self.assertTrue(mobile_battle_result(task, prompt))
        task._cache_get.return_value = []
        self.assertFalse(mobile_battle_result(task, prompt))

    def test_mobile_conversation_requires_pairs_on_the_same_row(self):
        from ok.feature.Box import Box

        from src.mac_vision import conversation_options

        image = np.zeros((300, 600, 3), np.uint8)
        region = Box(30, 20, 80, 250)
        for y in [65, 162]:
            image[y:y + 8, 52:55] = (250, 205, 120)
            image[y + 2:y + 6, 55:57] = (250, 205, 120)
        self.assertEqual(conversation_options(image, region, 1), (None, None))
        image[:, 300:] = image[:, :300][:, ::-1]
        first, second = conversation_options(image, region, 1)
        assert first is not None and second is not None
        self.assertLess(first.y, second.y)
        image[150:, 300:] = 0
        self.assertIsNone(conversation_options(image, region, 1)[1])

    def test_mobile_review_requires_prompt_and_buttons(self):
        from src.patches.macos import close_mobile_review

        task = Mock()
        text = [Mock(confidence=.99) for _ in range(3)]
        for box, label in zip(text, ['给意见', '关闭', '操控妮姬的感觉怎么样？'], strict=True):
            box.name = label
        task.ocr.return_value = text[:2]
        self.assertFalse(close_mobile_review(task))
        task.click_box.assert_not_called()
        task.ocr.return_value = text
        self.assertTrue(close_mobile_review(task))
        task.click_box.assert_called_once_with(task.find_scaled_template.return_value, after_sleep=1)

    def test_wipe_count_accepts_joined_caps_but_not_a_zero_or_a_single_stem(self):
        from src.mac_vision import _joined_ones

        mask = np.zeros((122, 160), np.uint8)
        mask[15:25, 54:94] = 255
        mask[16:100, 61:73] = 255
        self.assertFalse(_joined_ones(mask))
        mask[16:100, 82:94] = 255
        self.assertTrue(_joined_ones(mask))
        mask[95:100, 73:82] = 255
        self.assertFalse(_joined_ones(mask))
        mask[95:100, 73:82] = 0
        mask[55:90, 82:94] = 0
        self.assertFalse(_joined_ones(mask))

    def test_debug_entry_starts_without_windows_elevation(self):
        with patch('ok.OK') as app, patch('src.config.config', {}) as config:
            runpy.run_module('main_debug', run_name='__main__')
            self.assertTrue(config['debug'])
            app.assert_called_once_with(config)
            app.return_value.start.assert_called_once_with()

    def desktop(self):
        from ok.device.macos import Window, bind, discover, resolve_target

        from src.config import config

        spec = resolve_target(config)
        assert spec is not None
        self.assertEqual(spec['input_mode'], 'auto')
        api = Mock()
        api.windows.return_value = [
            Window(7, 22, 'demo', 'NIKKE', 'NIKKE', '', (0, 0, 800, 450)),
            Window(8, 23, 'com.proximabeta.nikke', 'NIKKE', 'NIKKE', '', (0, 0, 800, 450)),
        ]
        api.foreground.return_value = False
        api.has_keymap_menu.return_value = True
        api.window_stream.return_value.read.return_value = np.zeros((900, 1600, 3), np.uint8)
        exit_event = threading.Event()
        with patch('ok.device.macos.native_api', return_value=api):
            devices = discover(spec)
            self.assertEqual(set(devices), {'mac_8'})
            capture, device = bind(devices['mac_8'], spec, exit_event)
        self.addCleanup(device.on_destroy)
        capture.get_frame()
        task = Mock(paused=False)
        task.executor.paused = False
        task.executor.interaction = device
        return device, api, task, exit_event

    def test_background_click_uses_scoped_playcover_binding(self):
        from src.tasks.NikkeBaseTask import NikkeBaseTask

        device, api, task, _ = self.desktop()
        assert device.profile is not None
        profile = plistlib.loads(device.profile.read_bytes())
        self.assertEqual(profile['bundleIdentifier'], device.capture.window.bundle_id)
        self.assertEqual([b['keyName'] for b in profile['buttonModels']], ['F6'])
        with device.input_session(NikkeBaseTask(task.executor, None)), patch.object(device, '_mapped_tap') as tap:
            device.click(400, 200)
            tap.assert_called_once()
            self.assertTrue(device.mapped_pointer_enabled)
        self.assertFalse(device.mapped_pointer_enabled)
        api.mouse.assert_not_called()
        api.activate.assert_not_called()

    def test_without_playtools_does_not_load_mapping(self):
        from src.tasks.NikkeBaseTask import NikkeBaseTask

        device, api, task, _ = self.desktop()
        api.has_keymap_menu.return_value = False
        with device.input_session(NikkeBaseTask(task.executor, None)):
            self.assertFalse(device.mapped_pointer_enabled)

    def test_window_title_offset_uses_each_features_anchor(self):
        from ok import og

        from src.config import config

        device, api, _, _ = self.desktop()
        api.title_bar_height.return_value = 28
        with patch.object(og, 'device_manager', Mock(capture_method=device.capture)):
            for name, expected in [('mission', 156), ('mailbox', 156), ('box_cash_shop_tab_bars', 156),
                                   ('advise_page_icon', 156), ('ark_tribe_tower', 128), ('box_tower_enter', 128),
                                   ('friend_close', 100), ('ark', 100)]:
                feature = Mock(y=100)
                config['template_matching']['feature_processor'](name, feature)
                self.assertEqual(feature.y, expected, name)

    def test_swipe_timing_retina_coordinates_and_release(self):
        device, api, task, _ = self.desktop()
        api.foreground.return_value = True
        with device.input_session(task), patch.object(device, '_wait', return_value=True) as wait:
            device.swipe(800, 800, 800, 400, 400, settle_time=.2)
            self.assertEqual([c.args[0] for c in wait.call_args_list], [.05] + [.01] * 4 + [.2])
            self.assertEqual([c.args[:2] for c in api.mouse.call_args_list], [
                ('down', (400, 400)), ('drag', (400, 350)), ('drag', (400, 300)),
                ('drag', (400, 250)), ('drag', (400, 200)), ('up', (400, 200)),
            ])
            api.mouse.reset_mock()
            wait.side_effect = InterruptedError
            with self.assertRaises(InterruptedError):
                device.swipe(800, 800, 800, 400, 400)
            self.assertEqual([c.args[0] for c in api.mouse.call_args_list], ['down', 'up'])
            self.assertFalse(device.has_held_inputs)
            api.mouse.reset_mock()
            wait.side_effect = [True, InterruptedError]
            with self.assertRaises(InterruptedError):
                device.swipe(800, 800, 800, 400, 400)
            self.assertEqual([c.args[0] for c in api.mouse.call_args_list], ['down', 'drag', 'up'])
            self.assertFalse(device.has_held_inputs)

    def test_waits_for_pointer_without_activating_or_sending_keys(self):
        from ok import og

        from src.tasks.base._foreground import ForegroundMixin

        device, api, task, exit_event = self.desktop()
        with patch.object(og, 'device_manager', Mock(interaction=device)), device.input_session(task):
            self.assertTrue(ForegroundMixin.bring_game_to_front(task))
            with patch.object(exit_event, 'wait', side_effect=[False]) as wait:
                api.foreground.side_effect = [False, False] + [True] * 15
                with patch.object(device, '_wait', return_value=True) as hold:
                    device.click(20, 30, down_time=0)
                    self.assertGreaterEqual(hold.call_args.args[0], .05)
                    self.assertLessEqual(hold.call_args.args[0], .07)
                wait.assert_called_once()
        api.activate.assert_not_called()
        api.key.assert_not_called()
        self.assertEqual([c.args[0] for c in api.mouse.call_args_list], ['move', 'down', 'up'])
