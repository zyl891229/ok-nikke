import re

import cv2
import numpy as np
from ok.feature.Box import Box


def name_label(crop):
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if crop.ndim == 3 else crop
    mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
    return cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)


def conversation_options(frame, region, scale):
    if not isinstance(frame, np.ndarray) or scale <= 0:
        return None, None
    x, y, w, h = region.x, region.y, region.width, region.height
    if x < 0 or y < 0 or x + w > frame.shape[1] // 2 or y + h > frame.shape[0]:
        return None, None

    def arrows(crop):
        b, g, r = cv2.split(crop.astype(np.int16))
        mask = ((b > 180) & (g > 145) & (b - r > 22) & (g > r)).astype(np.uint8)
        for left, top, width, height, area in cv2.connectedComponentsWithStats(mask)[2][1:]:
            if (3 * scale <= width <= 9 * scale and 6 * scale <= height <= 13 * scale
                    and .25 <= area / (width * height) <= .9):
                yield int(left + width // 2), int(top + height // 2)

    strip = frame[y:y + h]
    right = list(arrows(strip[:, ::-1][:, x:x + w]))
    pairs = sorted((cy, cx) for cx, cy in arrows(strip[:, x:x + w])
                   if any(abs(cx - rx) <= 4 * scale and abs(cy - ry) <= 3 * scale for rx, ry in right))
    if len(pairs) not in (1, 2) or (len(pairs) == 2 and pairs[1][0] - pairs[0][0] < 70 * scale):
        return None, None
    width, height = round(23 * scale), round(22 * scale)
    options = [Box(x + cx - width // 2, y + cy - height // 2, width, height, name=f'advise_option{i}')
               for i, (cy, cx) in enumerate(pairs, 1)]
    return options[0], options[1] if len(options) == 2 else None


def _joined_ones(mask):
    x, y, w, h = cv2.boundingRect(mask)
    if not 38 <= w <= 49 or not 55 <= h <= 110:
        return False
    # 窗口缩放可使两个 1 的顶端相连。下方必须仍是两条分离、等宽的竖笔。
    body = mask[y + round(h * .2):y + round(h * .9), x:x + w]
    bars = sorted(cv2.boundingRect(c) for c in cv2.findContours(body, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0])
    if len(bars) != 2 or bars[1][0] - bars[0][0] - bars[0][2] < 3 or abs(bars[0][2] - bars[1][2]) > 3:
        return False
    if np.any(mask[y + round(h * .9):y + h, x + bars[0][0] + bars[0][2]:x + bars[1][0]]):
        return False
    return all(8 <= width <= 23 and height == len(body)
               and np.all(np.count_nonzero(body[:, left:left + width], axis=1) >= width - 2)
               for left, _, width, height in bars)


def joined_wipe_count(frame, box):
    crop = frame[box.y:box.y + box.height, box.x:box.x + box.width]
    if not crop.size:
        return False
    gray = cv2.cvtColor(cv2.resize(crop, (184, 152), interpolation=cv2.INTER_CUBIC), cv2.COLOR_BGR2GRAY)
    gray = gray[15:-15, 12:-12]
    if gray.max() < 160:
        return False
    mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
    return cv2.connectedComponents(mask)[0] == 2 and _joined_ones(mask)


def mobile_battle_result(task, text_box):
    prompts = task._cache_get(('ocr', task._ocr_box_key(text_box)))
    if not isinstance(prompts, list) or not any(
            b.name.strip() == '点击任意处进行下一步' and b.confidence >= .9 for b in prompts):
        return False
    result = (.34, .34, .66, .80)
    boxes = task._region_ocr_cached(task._ocr_box_key(result), result)
    labels = {b.name.strip().upper() for b in boxes if b.confidence >= .9}
    if 'TOTAL DAMAGE' in labels:
        return True
    return 'REWARD' in labels and any(
        re.fullmatch(r'(?:[I1|]\s+)?\d+-\d+\s+(?:EVENT|CHALLENGE)', s) for s in labels)


def champion_result_visible(task):
    labels = {b.name.strip().upper() for b in task.ocr(.35, .08, .65, .44) if b.confidence >= .9}
    return {'[WINNER]', 'CHAMPION ARENA'} <= labels
