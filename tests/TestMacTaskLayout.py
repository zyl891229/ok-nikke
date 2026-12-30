import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import cv2
import numpy as np
from ok import og
from ok.feature.Box import Box
from ok.feature.FeatureSet import FeatureSet
from ok.task.exceptions import TaskDisabledException

from src.tasks.base._popups import PopupsMixin
from src.tasks.EventTask import EventTask
from tests.support.offline import config


@unittest.skipUnless(sys.platform == 'darwin', 'macOS desktop')
class TestMacTaskLayout(unittest.TestCase):
    def event_entry(self, title, *, login=False, prompts=('TOUCH TO.CONTINUE',)):
        task = EventTask(Mock(), None)
        row = Box(1016, 522, 196, 130, name='WINTERFESTIVAL')
        hits = [Box(828, 1018, 264, 28, name=p, confidence=.99) for p in prompts]
        labels = [Box(812, 803, 200, 50, name=name, confidence=.98) for name in title]
        self.enterContext(patch.object(task, 'ocr', side_effect=[hits, labels]))
        self.enterContext(patch.object(task, 'is_screen', side_effect=lambda name: login and name == 'login_page'))
        self.enterContext(patch.object(task, 'click_box'))
        self.enterContext(patch.object(task, '_wait_menu_ready'))
        self.enterContext(patch.object(PopupsMixin, '_try_close_one_popup', return_value=False))
        self.enterContext(patch.object(task, 'dismiss_all_popups', side_effect=lambda **kw: task._try_close_one_popup()))
        self.enterContext(patch.object(task, 'wait_until', side_effect=lambda cond, **kw: kw['pre_action']()))
        return task, row, hits

    def test_event_cover_is_scoped_to_clicked_event_and_checks_title(self):
        task, row, hits = self.event_entry(['WINTER!', 'Festival'])
        self.assertFalse(task._try_close_one_popup())
        self.assertTrue(task._enter_event(row))
        self.assertEqual(task.click_box.call_count, 2)
        task.click_box.assert_called_with(hits[0], after_sleep=1)
        self.assertFalse(task._try_close_one_popup())

    def test_event_cover_ignores_login_other_titles_and_ambiguous_prompts(self):
        for title, login, prompts in [(['WINTERFESTIVAL'], True, ['TOUCH TO CONTINUE']),
                                      (['OTHER'], False, ['TOUCH TO CONTINUE']),
                                      (['WINTERFESTIVAL'], False, ['TOUCH TO START']),
                                      (['WINTERFESTIVAL'], False, ['TOUCH TO CONTINUE'] * 2)]:
            with self.subTest(title=title, login=login, prompts=prompts):
                task, row, _ = self.event_entry(title, login=login, prompts=prompts)
                self.assertFalse(task._enter_event(row))
                task.click_box.assert_called_once_with(row, after_sleep=10)

    def test_event_cover_propagates_manual_stop_and_clears_context(self):
        task, row, _ = self.event_entry(['WINTERFESTIVAL'])
        task.click_box.side_effect = [None, TaskDisabledException('stop')]
        with self.assertRaises(TaskDisabledException):
            task._enter_event(row)
        self.assertFalse(task._try_close_one_popup())

    def features(self, title_pixels):
        from ok.device.macos import MacCapture

        settings = config['template_matching']
        capture = Mock(spec=MacCapture, title_bar_pixels=title_pixels)
        self.enterContext(patch.object(og, 'device_manager', SimpleNamespace(capture_method=capture)))
        return FeatureSet(False, settings['coco_feature_json'],
                          settings['default_horizontal_variance'], settings['default_vertical_variance'],
                          settings['default_threshold'], feature_processor=settings['feature_processor'])

    def test_lobby_panels_track_window_chrome_without_moving_shop(self):
        source = cv2.imread('tests/images/lobby.png')
        assert source is not None
        for width, height, top in [(1920, 1080, 28), (2560, 1440, 56)]:
            with self.subTest(width=width, top=top):
                original = self.features(0)
                frame = cv2.resize(source, (width, height))
                window = np.zeros_like(frame)
                panels = [('box_lobby_left_side_panel', 'coop'), ('box_lobby_right_side_panel', 'event_icon')]
                names = ['shop', *(name for pair in panels for name in pair)]
                baseline = {}
                for name in names:
                    box = original.get_box_by_name(frame, name)
                    assert box is not None
                    baseline[name] = box
                for panel, _ in panels:
                    box = baseline[panel]
                    x, y, w, h = box.x, box.y, box.width, box.height
                    window[y + top:y + h + top, x:x + w] = frame[y:y + h, x:x + w]
                adjusted = self.features(top)
                shop = adjusted.get_box_by_name(window, 'shop')
                assert shop is not None
                self.assertEqual(shop.y, baseline['shop'].y)
                for panel, icon in panels:
                    box = adjusted.get_box_by_name(window, panel)
                    assert box is not None
                    self.assertEqual(box.y, baseline[panel].y + top)
                    hits = adjusted.find_feature(window, icon, box=box, use_gray_scale=icon == 'coop')
                    self.assertEqual(len(hits), 1)
                    self.assertAlmostEqual(hits[0].y, baseline[icon].y + top, delta=1)

    def test_outpost_counter_and_list_button_follow_the_top_bar(self):
        for top in (0, 28, 56):
            with self.subTest(top=top):
                features = self.features(top)
                anchored = {'box_outpost_bf_count': 89, 'box_outpost_bf_list': 88, 'box_outpost_bf_card1': 165}
                fixed = {'bulletin_board': 1001, 'command_center': 884, 'box_outpost_bf_entry': 892,
                         'outpost_bf_confirm': 659, 'outpost_bf_building_close': 1006}
                for name, y in (anchored | fixed).items():
                    box = features.get_box_for_size(1920, 1080, name)
                    assert box is not None
                    expected = y + top if name in anchored else y
                    self.assertEqual(box.y, expected)
                    self.assertEqual(features.feature_dict[name].y, expected)

    def test_shop_grid_and_free_refresh_follow_title_without_moving_dialog(self):
        from src.tasks.ShopTask import ShopTask

        for top in (0, 28):
            with self.subTest(top=top):
                features = self.features(top)
                task = ShopTask(Mock(method=SimpleNamespace(width=1920, height=1080)), None)
                for name, y in [('box_shop_title', 397), ('shop_general', 408), ('shop_arena', 667),
                                ('shop_recyling', 836), ('box_shop_general_refresh', 483),
                                ('box_shop_general_free', 471), ('general_shop_free_item', 742),
                                ('box_shop_item_area', 520)]:
                    box = features.get_box_for_size(1920, 1080, name)
                    assert box is not None
                    self.assertEqual(box.y, y + top)
                self.assertEqual(task._cell_center(1, 1), (192, 655 + top))
                self.assertEqual(task._cell_center(1, 2), (354, 655 + top))
                self.assertEqual(task._cell_box(2, 1).y, 792 + top)
                for name, y in [('shop_buy_confirm', 898), ('shop_buy_close', 175), ('shop_buy_max', 647),
                                ('general_shop_refresh_free', 565), ('general_shop_refresh_confirm', 662),
                                ('general_shop_refresh_cancel', 664)]:
                    dialog = features.get_box_for_size(1920, 1080, name)
                    assert dialog is not None
                    self.assertEqual(dialog.y, y)
