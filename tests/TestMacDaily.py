import os
import sys
import unittest
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch


@unittest.skipUnless(sys.platform == 'darwin', 'macOS desktop')
class TestMacDaily(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(patch.dict(os.environ, QT_QPA_PLATFORM='offscreen'))
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from ok import og
        from ok.device.macos import MacCapture, Window
        from ok.util.config import Config
        from PySide6.QtWidgets import QStackedWidget

        from src.config import config
        from src.patches.ui_compat import TaskBoardTab, WorkbenchTab
        from src.tasks.DailyTask import DailyTask
        from src.ui.DailyTab import DailyTab
        from src.ui.task_state import task_state

        Path('dev_tools').mkdir(exist_ok=True)
        folder = self.enterContext(TemporaryDirectory(dir='dev_tools'))
        self.enterContext(patch('src.event_calendar.load_snapshot', return_value=None))
        self.executor = Mock(current_task=None, exclusive_owner=None, paused=False, onetime_task_queue=[],
                             basic_options={}, debug=False)
        self.manager = Mock(windows_capture_config=None, macos_config=config['macos'], config={})
        self.device = {'device': 'macos', 'nick': 'NIKKE', 'pid': 23, 'window_id': 8, 'imei': 'mac_8',
                       'connected': True, 'resolution': '1920x1080', 'model': 'com.proximabeta.nikke'}
        self.manager.get_devices.return_value = [self.device]
        self.manager.get_preferred_device.return_value = self.device
        self.manager.get_preferred_capture.return_value = 'ScreenCaptureKit'
        self.manager.available_capture_methods.return_value = ['ScreenCaptureKit']
        self.manager.get_preferred_interaction.return_value = 'MacTouch'
        self.manager.available_interaction_methods.return_value = ['MacTouch']
        self.capture = self.manager.capture_method = Mock(spec=MacCapture)
        self.capture.window = Window(8, 23, 'com.proximabeta.nikke', 'NIKKE', 'NIKKE', '', (0, 0, 1920, 1080))
        self.window = QStackedWidget()
        self.window.stackedWidget = self.window
        self.window.switchTo = self.window.setCurrentWidget
        self.addCleanup(self.window.deleteLater)
        self.addCleanup(self.window.hide)
        self.enterContext(patch.multiple(og, executor=self.executor, device_manager=self.manager,
                                         app=Mock(tr=str), config=config, main_window=self.window))
        og.app.start_controller.starting = False
        self.executor.device_manager = self.manager
        tasks = {}
        for module, name in config['onetime_tasks']:
            cls = getattr(import_module(module), name)
            task = cls(self.executor, og.app)
            task.config = Config(name, task.default_config, folder=folder)
            tasks[cls] = task
        self.executor.get_task_by_class.side_effect = tasks.get
        self.executor.onetime_tasks = list(tasks.values())
        self.daily = tasks[DailyTask]
        self.state = task_state()
        self.addCleanup(self.state.dispose)
        pages = {}
        for module, name in config['custom_tabs']:
            cls = getattr(import_module(module), name)
            if cls not in (WorkbenchTab, TaskBoardTab, DailyTab):
                continue
            page = pages[cls] = cls()
            page.executor = self.executor
            self.window.addWidget(page)
        self.home = self.window.start_tab = pages[WorkbenchTab]
        self.addCleanup(self.home.dispose)
        self.board = pages[TaskBoardTab]
        self.page = pages[DailyTab]
        self.window.resize(1000, 700)
        self.window.show()
        self.app.processEvents()

    def test_registered_pages_share_original_task_state_and_navigation(self):
        from src.ui.TaskBoard import TaskBoard
        from src.ui.Workbench import Workbench

        self.assertIsInstance(self.home.workbench, Workbench)
        self.assertIsInstance(self.board.board, TaskBoard)
        for state in (self.home.workbench.state, self.board.board.state, self.page.state):
            self.assertIs(state, self.state)
        self.daily.open_daily_settings()
        self.assertIs(self.window.currentWidget(), self.page)
        self.assertEqual(list(self.page.selectors), list(self.state.tasks))
        for key, task in self.state.tasks.items():
            self.window.switchTo(self.board)
            self.board.board.rows[key].edit.click()
            self.assertIs(self.window.currentWidget(), self.page)
            self.assertIs(self.page.editor.task, task)
            self.assertEqual(self.page.memberships[key].isChecked(), self.daily.config[key])
            self.page.back.click()
            self.assertIs(self.window.currentWidget(), self.board)
        self.window.switchTo(self.home)
        self.home.workbench.progress.items['收获'].click()
        self.assertIs(self.window.currentWidget(), self.page)
        self.page.back.click()
        self.assertIs(self.window.currentWidget(), self.home)

    def test_daily_membership_run_lock_and_stop(self):
        from ok import og

        self.daily.open_daily_settings()
        self.page.select_task('收获')
        initial = self.daily.config['收获']
        self.page.memberships['收获'].setChecked(not initial)
        self.assertEqual(self.daily.config['收获'], not initial)
        self.assertEqual(self.home.workbench.progress.items['收获'].isHidden(), initial)
        self.page.actions.primary.click()
        og.app.start_controller.start.assert_called_once_with(self.daily)
        self.executor.current_task = self.daily
        self.state.sync()
        self.assertFalse(self.page.memberships['收获'].isEnabled())
        self.assertFalse(self.page.editor.content.isEnabled())
        self.page.set_member('收获', initial)
        self.assertEqual(self.daily.config['收获'], not initial)
        self.page.actions.stop.click()
        self.executor.stop_current_task.assert_called_once_with()

    def test_fluent_controls_follow_framework_theme(self):
        from ok.ui.qt.kit import Theme, theme
        from qfluentwidgets import isDarkTheme

        self.addCleanup(theme.set_theme, theme.mode)
        for mode in (Theme.DARK, Theme.LIGHT):
            theme.set_theme(mode)
            self.assertEqual(isDarkTheme(), mode == Theme.DARK)
            for page in (self.home, self.board, self.page):
                self.window.switchTo(page)
                self.app.processEvents()
                self.assertEqual(page.horizontalScrollBar().maximum(), 0)

    def test_opening_shop_preserves_legacy_list(self):
        shop = self.state.tasks['商店']
        key = '优先购买列'
        shop.config[key] = ['旧商品']
        self.page.select_task('商店')
        self.assertEqual(shop.config[key], ['旧商品'])
        row = self.page.editor.rows[key]
        item = shop.config_type[key]['options_available'][0]
        row.list_modified([item])
        self.assertEqual(shop.config[key], [item])

    def test_interception_modes_and_reset_preserve_completion(self):
        ark = self.state.tasks['方舟']
        ark.config['_execution_states'] = {'interception': 123}
        self.page.select_task('方舟')
        editor = self.page.editor
        editor.mode.options['特殊'].click()
        self.assertTrue(ark.config['拦截战'])
        self.assertFalse(ark.config['异常拦截战'])
        self.assertTrue(editor.rows['BOSS选择'].isHidden())
        with patch('src.ui.TaskEditor.confirm_reset', return_value=True) as confirm:
            self.executor.current_task = self.daily
            editor.reset_group()
            confirm.assert_not_called()
            self.executor.current_task = None
            editor.reset_group()
            confirm.assert_called_once()
        self.assertFalse(ark.config['拦截战'])
        self.assertTrue(ark.config['异常拦截战'])
        self.assertEqual(ark.config['_execution_states'], {'interception': 123})

    def test_workbench_uses_picker_only_for_matching_paused_capture(self):
        from ok import og

        self.assertTrue(self.home.workbench.hotkey.isHidden())
        self.assertEqual(self.home.capture_list.item(0).text(), 'ScreenCaptureKit')
        self.assertEqual(self.home.interaction_list.item(0).text(), 'MacTouch')
        self.assertFalse(self.home.picker_button.isEnabled())
        self.executor.paused = True
        self.state.sync()
        self.assertTrue(self.home.picker_button.isEnabled())
        self.home.picker_button.click()
        self.capture.select_window.assert_called_once_with()
        with patch('src.patches.ui_compat.alert_error') as alert:
            self.device['pid'] = 42
            self.home.pick_window()
            self.device['pid'] = 23
            self.executor.paused = False
            self.home.pick_window()
            self.assertEqual(alert.call_count, 2)
        self.capture.select_window.assert_called_once_with()
        self.executor.paused = True
        self.state.sync()
        self.home.workbench.actions.primary.click()
        og.app.start_controller.start.assert_called_once_with()
