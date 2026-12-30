import re
from functools import wraps

from src.mac_vision import conversation_options, joined_wipe_count, mobile_battle_result
from src.patches.template_memory import mac_title_pixels


def _event_title_matches(name, labels):
    expected = re.sub(r'[\W_]', '', name).casefold()
    remaining = expected
    for label in labels:
        word = re.sub(r'[\W_]', '', label.name).casefold()
        if label.confidence >= .9 and len(word) >= 3:
            remaining = remaining.replace(word, '', 1)
    return len(expected) >= 4 and len(remaining) <= len(expected) * .4


def _event_cover(task, after_sleep):
    title = getattr(task, '_mac_event_cover', None)
    if not title:
        return False
    prompts = [b for b in task.ocr(.30, .90, .70, .99)
               if b.confidence >= .9 and re.fullmatch(r'TOUCH[\s.]+TO[\s.]+CONTINUE', b.name.strip(), re.I)]
    if len(prompts) != 1 or task.is_screen('login_page') or task.is_screen('event_main'):
        return False
    if not _event_title_matches(title, task.ocr(.25, .48, .75, .95)):
        return False
    task._mac_event_cover = None
    task.click_box(prompts[0], after_sleep=after_sleep)
    task.log_info('已点击活动开场页的继续按钮')
    return True


def _patch_event_cover():
    from src.tasks.EventTask import EventTask

    original_enter = EventTask._enter_event

    @wraps(original_enter)
    def enter_event(task, row_box):
        # _find_event_row 将日历或内置横幅的 display_name 写入命中框。
        task._mac_event_cover = getattr(row_box, 'name', None)
        try:
            return original_enter(task, row_box)
        finally:
            task._mac_event_cover = None

    def close_popup(task, after_sleep=1):
        return super(EventTask, task)._try_close_one_popup(after_sleep) or _event_cover(task, after_sleep)

    EventTask._enter_event = enter_event
    EventTask._try_close_one_popup = close_popup


def _with_connection_policy(original):
    from ok import og

    from src.patches.basic_options import AUTO_DAILY_KEY
    from src.tasks.DailyTask import DailyTask

    @wraps(original)
    def start(controller, task=None, exit_after=False):
        executor = og.executor
        auto = (task is None and controller.start_exe and executor.paused
                and executor.exclusive_owner is None and executor.current_task is None
                and not any(item.enabled for item in executor.onetime_tasks)
                and executor.basic_options.get(AUTO_DAILY_KEY, False))
        started = original(controller, task, exit_after)
        if started:
            device = og.device_manager.get_preferred_device() or {}
            pid = device.get('pid')
            previous = getattr(controller, '_nikke_pid', None)
            controller._nikke_pid = pid
            if (auto and pid and pid != previous and device.get('connected')
                    and not controller._cancel_requested.is_set() and not controller.exit_event.is_set()
                    and executor.current_task is None and not any(item.enabled for item in executor.onetime_tasks)):
                daily = executor.get_task_by_class(DailyTask)
                if daily is not None:
                    controller._mark_task_enabled(daily)
        return started

    return start


def close_mobile_review(self):
    close = self.find_scaled_template(
        "common_close", self._COMMON_CLOSE_TEMPLATE, box=self.box_of_screen(.59, .28, .65, .36))
    if close is None:
        return False
    labels = {b.name.strip() for b in self.ocr(.36, .49, .64, .68) if b.confidence >= .9}
    if not {'给意见', '关闭'} <= labels or not any('操控妮姬的感觉' in s for s in labels):
        return False
    self.click_box(close, after_sleep=1)
    self.log_info("已关闭移动端评价弹窗。")
    return True


def apply():
    from ok.core.start_controller import StartController

    from src.tasks.NikkeBaseTask import NikkeBaseTask
    from src.tasks.OutpostDefenseTask import OutpostDefenseTask
    from src.tasks.OutpostTask import OutpostTask
    from src.tasks.ShopTask import ShopTask

    if getattr(NikkeBaseTask, '_mac_recognition_installed', False):
        return
    StartController._do_start = _with_connection_policy(StartController._do_start)
    _patch_event_cover()

    original_notice = NikkeBaseTask._close_notice_popup
    original_result = NikkeBaseTask._esc_visible
    original_count = OutpostDefenseTask._wipe_count
    original_find = OutpostTask.find_one
    original_cell = ShopTask._cell_box

    @wraps(original_cell)
    def cell_box(task, row, col):
        box = original_cell(task, row, col)
        box.y += mac_title_pixels() or 0
        return box

    @wraps(original_notice)
    def close_notice(task):
        return original_notice(task) or close_mobile_review(task)

    @wraps(original_result)
    def result_visible(task, text_box):
        return original_result(task, text_box) or mobile_battle_result(task, text_box)

    @wraps(original_count)
    def wipe_count(task):
        count = original_count(task)
        if count is not None:
            return count
        frame = task.executor.nullable_frame()
        if frame is not None and joined_wipe_count(frame, task.get_box_by_name('wipe_out_count')):
            return '11'
        return None

    @wraps(original_find)
    def find_one(task, feature_name=None, *args, **kwargs):
        found = original_find(task, feature_name, *args, **kwargs)
        if found is not None or feature_name not in ('advise_option1', 'advise_option2'):
            return found
        region = kwargs.get('box')
        frame = task.executor.nullable_frame()
        if frame is None or getattr(region, 'name', None) != 'box_advise_option_mark':
            return None
        other = 'advise_option2' if feature_name == 'advise_option1' else 'advise_option1'
        if original_find(task, other, *args, **kwargs) is not None:
            return None
        options = conversation_options(frame, region, task._ref_scale())
        return options[0 if feature_name == 'advise_option1' else 1]

    NikkeBaseTask._force_foreground = lambda self: False
    NikkeBaseTask._close_notice_popup = close_notice
    NikkeBaseTask._esc_visible = result_visible
    OutpostDefenseTask._wipe_count = wipe_count
    OutpostTask.find_one = find_one
    ShopTask._cell_box = cell_box
    NikkeBaseTask._mac_recognition_installed = True
