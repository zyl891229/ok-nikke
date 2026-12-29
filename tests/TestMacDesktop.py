import sys
import threading
import unittest
from unittest.mock import Mock, patch

import numpy as np


@unittest.skipUnless(sys.platform == 'darwin', 'macOS desktop')
class TestMacDesktop(unittest.TestCase):
    def test_waits_for_pointer_without_activating_or_sending_keys(self):
        from ok import og
        from ok.device.macos import Window, bind, discover, resolve_target

        from src.config import config
        from src.tasks.base._foreground import ForegroundMixin

        spec = resolve_target(config)
        assert spec is not None
        self.assertEqual(spec['input_mode'], 'auto')
        self.assertNotIn('profile', spec)
        api = Mock()
        api.windows.return_value = [Window(8, 23, 'demo', 'NIKKE', 'NIKKE', '', (0, 0, 800, 450))]
        api.foreground.return_value = False
        api.frame.return_value = np.zeros((450, 800, 3), np.uint8)
        exit_event = threading.Event()
        with patch('ok.device.macos.native_api', return_value=api):
            capture, device = bind(discover(spec)['mac_8'], spec, exit_event)
        self.addCleanup(device.on_destroy)
        capture.get_frame()
        task = Mock(paused=False)
        task.executor.paused = False
        task.executor.interaction = device
        with patch.object(og, 'device_manager', Mock(interaction=device)), device.input_session(task):
            self.assertTrue(ForegroundMixin.bring_game_to_front(task))
            with patch.object(exit_event, 'wait', side_effect=[False]) as wait:
                api.foreground.side_effect = [False, False] + [True] * 15
                device.click(20, 30, down_time=0)
                wait.assert_called_once()
        api.activate.assert_not_called()
        api.key.assert_not_called()
        self.assertEqual([c.args[0] for c in api.mouse.call_args_list], ['move', 'down', 'up'])
