from types import SimpleNamespace

from ok import og
from ok.ui.qt.common.config import Language
from ok.ui.qt.common.config import cfg as settings
from ok.ui.qt.common.design_system import configure_page_layout
from ok.ui.qt.widget.Tab import Tab
from ok.util.GlobalConfig import NOTIFICATION_OPTION_NAME
from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import QButtonGroup, QLabel, QWidget
from qfluentwidgets import ComboBox, RadioButton, Theme

from src.ui.i18n import tr


class _Appearance:
    themeMode = SimpleNamespace(valueChanged=settings.theme_changed)
    language = SimpleNamespace(valueChanged=settings.language_changed)
    set_theme_mode = staticmethod(settings.set_theme_mode)

    def get(self, item):
        return settings.language if item is self.language else Theme[settings.theme_mode.upper()]

    def set(self, item, value):
        if item is self.language:
            settings.set_language(value)


cfg = _Appearance()


class SettingsHost(Tab):
    def __init__(self):
        super().__init__()
        from src.ui.Preferences import Preferences

        configure_page_layout(self.vBoxLayout)
        self.basic_group = QWidget(self)
        buttons = QButtonGroup(self)
        self.themeCard = SimpleNamespace(buttonGroup=buttons, choiceLabel=QLabel(self))
        self.themeCard.choiceLabel.hide()
        for mode, label in [('auto', '跟随系统'), ('light', '浅色'), ('dark', '深色')]:
            button = RadioButton(tr(label), self)
            button.setProperty('mode', mode)
            buttons.addButton(button)
        buttons.buttonClicked.connect(lambda button: settings.set_theme_mode(button.property('mode')))
        settings.theme_changed.connect(self.update_theme)
        self.update_theme()
        combo = ComboBox(self)
        options = {Language.AUTO: tr('跟随系统'), Language.CHINESE_SIMPLIFIED: '简体中文',
                   Language.CHINESE_TRADITIONAL: '繁體中文', Language.ENGLISH: 'English', Language.JAPANESE: '日本語'}
        if settings.language not in options:
            options[settings.language] = settings.language.value.nativeLanguageName()
        self.languageCard = SimpleNamespace(comboBox=combo, optionToText=options)
        for key, label in options.items():
            combo.addItem(label, userData=key)
        self.update_language()
        combo.currentIndexChanged.connect(lambda index: settings.set_language(combo.itemData(index)))
        settings.language_changed.connect(self.update_language)
        configs = {name: (config, schema) for name, config, schema in og.executor.global_config.get_all_visible_configs()}
        self.preferences = Preferences(self, configs['Basic Options'], configs[NOTIFICATION_OPTION_NAME])
        self.vBoxLayout.setAlignment(Qt.AlignmentFlag(0))
        self.vBoxLayout.addStretch(1)

    def update_theme(self):
        for button in self.themeCard.buttonGroup.buttons():
            if button.property('mode') == settings.theme_mode:
                button.setChecked(True)
                self.themeCard.choiceLabel.setText(button.text())

    def update_language(self):
        combo = self.languageCard.comboBox
        with QSignalBlocker(combo):
            combo.setCurrentIndex(list(self.languageCard.optionToText).index(settings.language))

    def goto_config(self, key):
        return self.preferences.locate(key)
