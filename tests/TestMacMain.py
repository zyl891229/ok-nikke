import os
import sys
import unittest
from copy import deepcopy
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch


@unittest.skipUnless(sys.platform == 'darwin', 'macOS desktop')
class TestMacMain(unittest.TestCase):
    def test_original_pages_and_navigation(self):
        self.enterContext(patch.dict(os.environ, QT_QPA_PLATFORM='offscreen'))
        self.enterContext(patch.object(sys, 'argv', ['main.py']))
        import ok

        from src.config import config
        from src.tasks.DailyTask import DailyTask
        from src.ui.DailyTab import DailyTab
        from src.ui.Preferences import Preferences
        from src.ui.TaskBoard import TaskBoard
        from src.ui.Workbench import Workbench

        directory = self.enterContext(TemporaryDirectory(dir='dev_tools'))
        self.enterContext(patch('src.globals._start_event_refresh'))
        api = self.enterContext(patch('ok.device.macos.native_api'))
        api.return_value.windows.return_value = []
        self.enterContext(patch('socket.socket.connect', side_effect=AssertionError('offline')))
        self.enterContext(patch('ok.util.shortcut.create_app_shortcut'))
        options = deepcopy(config)
        options.update(config_folder=directory, check_mutex=False, analytics=None)
        instance = ok.OK(options)
        self.addCleanup(instance.exit_event.set)
        instance.app._create_main_window()
        window = instance.app.main_window
        assert window is not None and window.start_tab is not None and instance.task_executor is not None
        self.addCleanup(window.dispose)
        self.assertIs(window.current_page(), window.start_tab)
        self.assertIsInstance(window.start_tab.workbench, Workbench)
        window.navigate_tab('onetime')
        board = window.current_page()
        assert board is not None
        self.assertIsInstance(board.board, TaskBoard)
        daily = instance.task_executor.get_task_by_class(DailyTask)
        assert isinstance(daily, DailyTask)
        daily.open_daily_settings()
        page = window.current_page()
        assert isinstance(page, DailyTab)
        self.assertIs(page.state.daily, daily)
        window.goto_global_config('Auto Start Game When App Starts')
        self.assertIs(window.current_page(), window.setting_tab)
        prefs = window.setting_tab.page().preferences
        self.assertIsInstance(prefs, Preferences)
        self.assertNotIn('启动器路径', prefs.rows)
        self.assertIn('活动结束提醒', prefs.rows)
        window.navigate_tab('about')
        self.assertIs(window.current_page(), window.about_tab)
        self.assertIsNone(window.about_tab.update_card)
        window.navigate_tab('start')
        self.assertIs(window.current_page(), window.start_tab)
        api.return_value.mouse.assert_not_called()

    def test_daily_runs_only_after_opted_in_connection_to_new_game(self):
        from ok import og

        from src.patches.basic_options import AUTO_DAILY_KEY
        from src.patches.macos import _with_connection_policy

        device = {'pid': 42, 'connected': True}
        manager = Mock()
        manager.get_preferred_device.return_value = device
        executor = Mock(exclusive_owner=None, current_task=None, paused=True, onetime_tasks=[], basic_options={})
        controller = Mock(start_exe=True, _nikke_pid=None)
        controller.exit_event.is_set.return_value = False
        controller._cancel_requested.is_set.return_value = False
        original = Mock(return_value=True)
        start = _with_connection_policy(original)
        enqueue = controller._mark_task_enabled
        with patch.multiple(og, executor=executor, device_manager=manager):
            start(controller)
            enqueue.assert_not_called()
            executor.basic_options[AUTO_DAILY_KEY] = True
            start(controller)
            enqueue.assert_not_called()
            device['pid'] = 43
            start(controller)
            start(controller)
            enqueue.assert_called_once_with(executor.get_task_by_class.return_value)
            device['pid'] = 44
            start(controller, task=Mock())
            enqueue.assert_called_once()
            device['pid'] = 45
            original.return_value = False
            start(controller)
            enqueue.assert_called_once()
