import time

from ok import og
from ok.core.events import communicate
from ok.core.notifications import alert_error
from ok.device.macos import MacCapture
from ok.ui.qt.common.design_system import configure_page_layout
from ok.ui.qt.kit import theme
from ok.ui.qt.shell import diagnostics
from ok.ui.qt.widget.Card import Card
from ok.ui.qt.widget.CustomTab import CustomTab
from PySide6.QtCore import QCoreApplication, QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import QHeaderView, QListWidgetItem, QTableWidgetItem, QWidget
from qfluentwidgets import (
    FluentIcon,
    ListWidget,
    PrimaryPushButton,
    PushButton,
    SettingCard,
    SwitchButton,
    TableWidget,
    Theme,
    TransparentPushButton,
    isDarkTheme,
    setTheme,
)

from src.ui.common import column, line
from src.ui.Diagnostics import ExportDialog
from src.ui.i18n import tr
from src.ui.TaskBoard import TaskBoard
from src.ui.Workbench import Workbench


class _StartCard(SettingCard):
    def __init__(self):
        super().__init__(FluentIcon.CONNECT, tr("工作台"))
        self.iconLabel.setFixedSize(30, 30)
        self.capture_button = PushButton(FluentIcon.ZOOM, tr("截图"))
        self.refresh_button = PushButton(FluentIcon.SYNC, tr("刷新"))
        self.start_button = PrimaryPushButton(FluentIcon.PLAY, tr("连接游戏"))
        for button in (self.capture_button, self.refresh_button, self.start_button):
            self.hBoxLayout.addSpacing(6)
            self.hBoxLayout.addWidget(button)


class WorkbenchTab(CustomTab):
    page_role = "start"
    icon = "home"
    capture_finished = Signal()

    @property
    def name(self):
        return "工作台"

    @property
    def add_after_default_tabs(self):
        return False

    def __init__(self):
        super().__init__()
        theme.changed.connect(self.sync_theme)
        self.sync_theme()
        configure_page_layout(self.vBoxLayout)
        self.start_card = _StartCard()
        self.add_widget(self.start_card)
        self.start_card.capture_button.clicked.connect(self.capture)
        self.capture_finished.connect(self.capture_ready)
        self.start_card.refresh_button.clicked.connect(self.refresh_devices)

        self.selector_widget = QWidget()
        selectors = line(self.selector_widget)
        self.device_list = ListWidget()
        self.capture_list = ListWidget()
        self.interaction_list = ListWidget()
        device_layout = column()
        device_layout.addWidget(self.device_list)
        self.device_container = Card(tr("游戏窗口"), device_layout, stretch=1)
        self.picker_button = TransparentPushButton(FluentIcon.VIDEO, f"macOS · {tr('游戏窗口')}…")
        self.picker_button.setToolTip(f"{tr('暂停执行器')} → macOS · {tr('游戏窗口')}")
        self.picker_button.clicked.connect(self.pick_window)
        self.device_container.add_top_widget(self.picker_button)
        self.capture_container = Card(tr("截图方式"), self.capture_list, stretch=1)
        self.interaction_container = Card(tr("交互方式"), self.interaction_list, stretch=1)
        for panel in (self.device_container, self.capture_container, self.interaction_container):
            selectors.addWidget(panel)
        self.add_widget(self.selector_widget, 1)
        self.device_list.currentItemChanged.connect(self.select_device)
        self.capture_list.currentTextChanged.connect(self.select_capture)
        self.interaction_list.currentTextChanged.connect(self.select_interaction)

        self.debug_layout = line()
        self.open_logs_button = PushButton(FluentIcon.COMMAND_PROMPT, tr("查看日志"))
        self.open_logs_button.clicked.connect(lambda: communicate.tab.emit("log"))
        self.export_log_button = PushButton(FluentIcon.FEEDBACK, tr("导出日志"))
        self.export_log_button.clicked.connect(self.export_logs)
        self.open_log_folder_button = PushButton(FluentIcon.FOLDER, QCoreApplication.translate("StartTab", "Log Folder"))
        self.open_log_folder_button.clicked.connect(diagnostics.open_log_folder)
        self.open_screenshot_folder_button = PushButton(
            FluentIcon.FOLDER, QCoreApplication.translate("StartTab", "Screenshot Folder"))
        self.open_screenshot_folder_button.clicked.connect(diagnostics.open_screenshot_folder)
        self.open_install_folder_button = PushButton(
            FluentIcon.FOLDER, QCoreApplication.translate("StartTab", "Install Folder"))
        self.open_install_folder_button.clicked.connect(diagnostics.open_install_folder)
        self.ocr_button = PushButton(FluentIcon.SEARCH, "OCR")
        self.ocr_button.clicked.connect(diagnostics.ocr_log)
        self.overlay_switch = SwitchButton(parent=self)
        self.overlay_switch.hide()
        if og.config.get("debug"):
            self.overlay_switch.setOnText(f"Overlay · {tr('开')}")
            self.overlay_switch.setOffText(f"Overlay · {tr('关')}")
            self.overlay_switch.setChecked(og.app.overlay_state()["boxes"])
            self.overlay_switch.checkedChanged.connect(lambda value: og.app.set_overlay_setting("boxes", value))
            self.overlay_switch.show()
        self.add_card(tr("排障与日志"), self.debug_layout)
        self.workbench = Workbench(self)
        self.workbench.state.changed.connect(self.update_selection)
        self.update_capture(True)
        communicate.adb_devices.connect(self.update_capture)

    def sync_theme(self):
        if theme.is_dark() != isDarkTheme():
            setTheme(Theme.DARK if theme.is_dark() else Theme.LIGHT, save=False)

    def capture(self):
        self.start_card.capture_button.setEnabled(False)
        diagnostics.capture_screenshot(lambda _: self.capture_finished.emit())

    def capture_ready(self):
        self.start_card.capture_button.setEnabled(True)

    def export_logs(self):
        dialog = ExportDialog(self.window())
        dialog.exec()
        dialog.deleteLater()

    def refresh_devices(self):
        self.start_card.refresh_button.setEnabled(False)
        og.device_manager.refresh()

    def paired_capture(self):
        device = og.device_manager.get_preferred_device() or {}
        capture = og.device_manager.capture_method
        if (not og.executor.paused or self.workbench.state.blocked or self.workbench.state.busy
                or device.get("device") != "macos" or not device.get("connected")
                or not isinstance(capture, MacCapture)
                or (device.get("window_id"), device.get("pid")) != (capture.window.id, capture.window.pid)):
            return None
        return capture

    def pick_window(self):
        capture = self.paired_capture()
        if capture is None:
            alert_error(f"{tr('暂停执行器')} → {tr('刷新游戏窗口')}")
            return
        try:
            capture.select_window()
        except Exception as error:
            alert_error(str(error))

    def update_selection(self):
        self.picker_button.setEnabled(self.paired_capture() is not None)
        for widget in (self.device_list, self.capture_list, self.interaction_list):
            widget.setEnabled(bool(og.executor.paused))

    def select_device(self, item):
        if item is not None:
            og.device_manager.set_preferred_device(imei=item.data(Qt.UserRole)["imei"])
            self.update_capture(True)

    def select_capture(self, name):
        if name:
            og.device_manager.set_capture(name)

    def select_interaction(self, name):
        if name:
            og.device_manager.set_interaction(name)

    def update_capture(self, finished=True):
        manager = og.device_manager
        preferred = manager.get_preferred_device() or {}
        with QSignalBlocker(self.device_list):
            self.device_list.clear()
            for device in manager.get_devices():
                item = QListWidgetItem(device.get("nick") or "NIKKE")
                item.setData(Qt.UserRole, device)
                self.device_list.addItem(item)
                if device["imei"] == preferred.get("imei"):
                    self.device_list.setCurrentItem(item)
        for widget, choices, selected in (
            (self.capture_list, manager.available_capture_methods(), manager.get_preferred_capture()),
            (self.interaction_list, manager.available_interaction_methods(), manager.get_preferred_interaction()),
        ):
            with QSignalBlocker(widget):
                widget.clear()
                widget.addItems(choices)
                if selected in choices:
                    widget.setCurrentRow(choices.index(selected))
        self.start_card.refresh_button.setEnabled(bool(finished))
        self.update_selection()
        self.workbench.refresh()
        self.workbench.reflow(self.viewport().width())

    def dispose(self):
        theme.changed.disconnect(self.sync_theme)
        communicate.adb_devices.disconnect(self.update_capture)


class TaskBoardTab(CustomTab):
    page_role = "onetime"
    icon = "tasks"

    @property
    def name(self):
        return "任务"

    def __init__(self):
        super().__init__()
        configure_page_layout(self.vBoxLayout)
        self.task_info_table = TableWidget()
        self.task_info_table.setColumnCount(2)
        self.task_info_table.setHorizontalHeaderLabels(
            [QCoreApplication.translate("TaskTab", text) for text in ("Info", "Value")])
        self.task_info_table.verticalHeader().hide()
        self.task_info_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.task_info_container = self.add_card(tr("执行信息"), self.task_info_table)
        self.board = TaskBoard(self)
        self.board.state.tasks_reloaded.connect(self.board.reload)

    def has_task(self, task):
        return task is self.board.state.daily or task in self.board.state.tasks.values()

    def select_task(self, task, scroll_to=True):
        if scroll_to and self.has_task(task):
            key = next((key for key, item in self.board.state.tasks.items() if item is task), None)
            self.ensureWidgetVisible(self.board.rows.get(key, self.board.hero))

    @staticmethod
    def time_elapsed(start_time):
        if not start_time or start_time <= 0:
            return ""
        hours, remainder = divmod(int(time.time() - start_time), 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours}h {minutes}m {seconds}s"

    @staticmethod
    def uneditable_item():
        item = QTableWidgetItem()
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        return item
