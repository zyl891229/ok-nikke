import os
from importlib import import_module

_COCO = os.path.normcase(os.path.abspath(os.path.join(
    os.path.dirname(__file__), "..", "..", "assets", "coco_annotations.json")))


def _group_annotations(data):
    first_id = {}
    ids = {}
    for image in data["images"]:
        key = (image["file_name"], image.get("width"), image.get("height"))
        ids[image["id"]] = first_id.setdefault(key, image["id"])
    for annotation in data["annotations"]:
        annotation["image_id"] = ids[annotation["image_id"]]


_TOP_ANCHORED = {
    *(f'box_rookie_arena_o{i}_{field}' for i in range(1, 4) for field in ('cp', 'free_encounter')),
    'rookie_arena_page', 'rookie_arena_refresh', 'box_rookie_arena_player_cp',
    'anomaly_interception_page',
    'mailbox', 'mission', 'friend', 'box_sub_pages_title',
    'box_lobby_left_side_panel', 'box_lobby_right_side_panel', 'coop', 'solo_raid', 'event_icon',
    'box_event_menu_mission',
    'box_outpost_bf_count', 'box_outpost_bf_list', 'box_outpost_bf_card1',
    'box_shop_title', 'shop_general', 'shop_arena', 'shop_recyling', 'box_shop_item_area',
    'box_shop_general_refresh', 'box_shop_general_free', 'general_shop_free_item',
    'cash_shop_limited_time_package', 'cash_shop_ordinary_package',
    'box_cash_shop_nav_bar', 'box_cash_shop_tab_bars',
    'cash_shop_nav_ordinary_package', 'cash_shop_nav_limited_time_package',
    'cash_shop_free_package_sold_out', 'box_cash_shop_stepup_free',
    'advise_page_icon', 'box_advise_count_feature', 'box_advise_nikke',
    'box_conversation_icon', 'conversation_cancel', 'conversation_log', 'conversation_skip',
    'ark_ranking', 'box_ark_ranking_badge',
    'battle_pause', 'box_battle_auto_aim', 'box_battle_auto_burst',
}
_CENTER_ANCHORED = {
    'arena_page', 'rookie_arena', 'special_arena', 'champion_arena',
    'box_anomaly_interception_object', 'anomaly_interception_object_selector', 'box_anomaly_interception_battle_enter',
    'ark_tribe_tower', 'ark_simulation_room', 'ark_interception', 'ark_pvp',
    'tribe_tower_mark', 'box_tribe_tower1', 'box_tribe_tower2', 'box_tribe_tower3', 'box_tribe_tower4',
    'tribe_tower_stage', 'box_tower_enter',
    'simulation_mark', 'box_simulation_badge',
}


def mac_title_pixels():
    from ok import og
    from ok.device.macos import MacCapture

    capture = getattr(og.device_manager, 'capture_method', None)
    return capture.title_bar_pixels if isinstance(capture, MacCapture) else None


def mac_region(name, feature):
    compact_region(name, feature)
    if name in _TOP_ANCHORED or name in _CENTER_ANCHORED:
        top = mac_title_pixels()
        if top is not None:
            feature.y += top if name in _TOP_ANCHORED else round(top / 2)
            if name == 'champion_arena':
                feature.x += round(130 * feature.scaling)


def compact_region(name, feature):
    if not name.startswith("box_"):
        return
    import numpy as np

    image = feature.mat
    if image.dtype == np.uint8 and image.size and image.min() == 255:
        feature.mat = np.broadcast_to(image[0, 0].copy(), image.shape)


def apply():
    module = import_module("ok.feature.FeatureSet")
    original = module.load_json

    def load_json(coco_json):
        data = original(coco_json)
        if os.path.normcase(os.path.abspath(coco_json)) == _COCO:
            _group_annotations(data)
        return data

    module.load_json = load_json
