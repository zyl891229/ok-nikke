import random
from contextlib import contextmanager

from ok.device.macos import MacInteraction

from src.mac_vision import champion_result_visible


class MacTouch(MacInteraction):
    CLICK_JITTER = 3

    @contextmanager
    def input_session(self, task):
        from src.tasks.NikkeBaseTask import NikkeBaseTask

        with super().input_session(task):
            if isinstance(task, NikkeBaseTask) and self.capture.api.has_keymap_menu(self.capture.window):
                with self.mapped_pointer('f6'):
                    yield
            else:
                yield

    def click(self, x=-1, y=-1, move_back=False, name=None, down_time=0.05, move=True, key='left',
              *, keep_cursor=False):
        if key != 'left' or x == -1 or y == -1:
            return False
        task = self.session_task
        if name == '点击进行下一步' and task is not None and champion_result_visible(task):
            x = round(self.capture.width * task._MODAL_BLANK_CLOSE_X)
            y = round(self.capture.height * task._MODAL_BLANK_CLOSE_Y)
        self.capture.get_abs_cords(x, y)
        x = min(self.capture.width - 1, max(0, x + random.randint(-self.CLICK_JITTER, self.CLICK_JITTER)))
        y = min(self.capture.height - 1, max(0, y + random.randint(-self.CLICK_JITTER, self.CLICK_JITTER)))
        return super().click(x, y, move_back=move_back, name=name, move=move, key=key, keep_cursor=keep_cursor,
                             down_time=max(down_time, 0.05) + random.uniform(0, 0.02))

    def _perform_swipe(self, from_x, from_y, to_x, to_y, duration, settle_time, wait):
        if not self.mouse_down(from_x, from_y):
            return
        try:
            # Let PlayCover register the press before the first drag event.
            wait(.05)
            steps = max(1, int(duration / 100))
            for i in range(1, steps + 1):
                x = round(from_x + (to_x - from_x) * i / steps)
                y = round(from_y + (to_y - from_y) * i / steps)
                self.move(x, y)
                wait(0.01)
        finally:
            self.mouse_up()
        if settle_time > 0:
            wait(settle_time)

    def scroll(self, x, y, scroll_amount):
        if scroll_amount:
            self.swipe(x, y, x, y + (200 if scroll_amount > 0 else -200), duration=300)
