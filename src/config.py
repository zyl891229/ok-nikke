import os
import sys
from pathlib import Path

from src.patches import apply_all
from src.patches.template_memory import compact_region, mac_region

apply_all()

if sys.platform == 'darwin':
    from src.mac_input import MacTouch as DesktopInteraction
else:
    from src.win_input import SyntheticTouch as DesktopInteraction

VERSION_FILE = 'version.txt'


def _read_version():
    """版本由构建流程和 update.py 写入 version.txt，源码会随检出版本被替换。"""
    candidates = []
    try:
        candidates.append(os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), VERSION_FILE))
    except Exception:
        pass
    candidates.append(os.path.join(os.getcwd(), VERSION_FILE))
    for path in candidates:
        try:
            with open(path, encoding='utf-8') as f:
                text = f.read().lstrip('\ufeff').strip()
            if text:
                return text
        except OSError:
            continue
    return 'dev'


version = _read_version()

_PROJECT_URL = 'https://github.com/c6n1aa/ok-nikke'
_LINKS = {
    'github': _PROJECT_URL,
    'share': f'Download from {_PROJECT_URL}/releases',
    'download': f'{_PROJECT_URL}/releases',
    'faq': f'{_PROJECT_URL}/blob/HEAD/docs/getting-started.md',
}

config = {
    'custom_tasks': False,
    'debug': False,
    'config_folder': 'configs',
    'global_configs': [],
    'gui_icon': 'icons/icon.png',
    'wait_until_before_delay': 0,
    'wait_until_check_delay': 0,
    'wait_until_settle_time': 1,
    'ocr': {
        'lib': 'onnxocr',
        'auto_simplify': False,
        'params': {
            'use_openvino': False,
            'use_npu': False
        }
    },
    'windows': {
        'exe': ['nikke.exe'],
        'interaction': [DesktopInteraction],
        'capture_method': ['WGC', 'BitBlt_RenderFull', 'BitBlt'],
        'check_hdr': False,
        'force_no_hdr': False,
        'require_bg': True
    },
    'start_timeout': 120,
    'gui': {
        'type': 'qt',
        'window_size': {
            'width': 1200,
            'height': 800,
            'min_width': 900,
            'min_height': 600,
        },
    },
    'supported_resolution': {
        'ratio': '16:9',
        'min_size': (1600, 900),
        'resize_to': [(2560, 1440), (1920, 1080), (1600, 900)],
    },
    'links': {
        'default': _LINKS,
        'en_US': {**_LINKS, 'faq': f'{_PROJECT_URL}/blob/HEAD/docs/en/getting-started.md'},
    },
    'screenshots_folder': "screenshots",
    'gui_title': 'ok-nikke',
    'about': 'ok-nikke 是非官方开源工具。使用自动化功能可能导致游戏账号受限或封禁，请自行评估风险。',
    'template_matching': {
        'feature_processor': mac_region if sys.platform == 'darwin' else compact_region,
        'coco_feature_json': os.path.join('assets', 'coco_annotations.json'),
        'default_horizontal_variance': 0.002,
        'default_vertical_variance': 0.002,
        'default_threshold': 0.8,
    },
    'version': version,
    'my_app': ['src.globals', 'Globals'],
    'onetime_tasks': [
        ["src.tasks.DailyTask", "DailyTask"],
        ["src.tasks.HarvestTask", "HarvestTask"],
        ["src.tasks.OutpostDefenseTask", "OutpostDefenseTask"],
        ["src.tasks.CashShopTask", "CashShopTask"],
        ["src.tasks.ShopTask", "ShopTask"],
        ["src.tasks.RecruitTask", "RecruitTask"],
        ["src.tasks.OutpostTask", "OutpostTask"],
        ["src.tasks.ArkTask", "ArkTask"],
        ["src.tasks.RaidTask", "RaidTask"],
        ["src.tasks.EventTask", "EventTask"]
    ],
    'trigger_tasks': [
    ],
    'custom_tabs': [
        ["src.ui.DailyTab", "DailyTab"],
    ],
}

if sys.platform == 'darwin':
    from src.mac_vision import name_label
    from src.patches.language import _effective_language

    config.pop('windows')
    config['gui']['settings_page'] = ['src.patches.settings_compat', 'SettingsHost']
    config['custom_tabs'][:0] = [
        ['src.patches.ui_compat', 'WorkbenchTab'],
        ['src.patches.ui_compat', 'TaskBoardTab'],
    ]
    config['locale'] = _effective_language().value.name()
    config['ocr']['region_processors'] = {'box_advise_nikke_name': name_label}
    config['macos'] = {
        'bundle_id': 'com.proximabeta.nikke',
        'resize_outer_frame': True,
        'insets': (0, 0, 0, 0),
        'profile': Path(__file__).resolve().parents[1] / 'assets/keymaps/NIKKE.playmap',
        'interaction': DesktopInteraction,
        'input_mode': 'auto',
    }
