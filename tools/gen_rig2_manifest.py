#!/usr/bin/env python3
"""Generate complete art_src/rig2/manifest.json for all 15 playable heroes + merchant + chaser + cny_cosmetics + item_gear + cny_lobby."""
import json, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / 'art_src' / 'rig2' / 'manifest.json'


def fem_faces(override_normal=None, override_crit=None, y=-34, sc=0.40, ex_sc=0.25):
    d = {
        'face_normal': {'layer': 'face', 'source': 'raw/balanced.jpg', 'crop': [48, 430, 222, 565],  'anchor': [0.5, 0.5], 'offset': [0, y], 'abs_scale': sc},
        'face_hurt':   {'layer': 'face', 'source': 'raw/balanced.jpg', 'crop': [224, 430, 372, 565], 'anchor': [0.5, 0.5], 'offset': [0, y], 'abs_scale': sc},
        'face_crit':   {'layer': 'face', 'source': 'raw/balanced.jpg', 'crop': [374, 430, 532, 565], 'anchor': [0.5, 0.5], 'offset': [0, y], 'abs_scale': sc},
        'face_happy':  {'layer': 'face', 'source': 'raw/balanced.jpg', 'crop': [532, 430, 694, 565], 'anchor': [0.5, 0.5], 'offset': [0, y], 'abs_scale': sc},
        'face_sweat':  {'layer': 'face', 'source': 'raw/balanced.jpg', 'crop': [694, 430, 852, 565], 'anchor': [0.5, 0.5], 'offset': [0, y], 'abs_scale': sc},
        'face_ko':     {'layer': 'face', 'source': 'raw/balanced.jpg', 'crop': [852, 430, 992, 565], 'anchor': [0.5, 0.5], 'offset': [0, y], 'abs_scale': sc},
    }
    if override_normal:
        d['face_normal'] = {'layer': 'face', 'source': 'raw/sheet_extra_faces.jpg', 'crop': override_normal, 'anchor': [0.5, 0.5], 'offset': [0, y], 'abs_scale': ex_sc}
    if override_crit:
        d['face_crit'] = {'layer': 'face', 'source': 'raw/sheet_extra_faces.jpg', 'crop': override_crit, 'anchor': [0.5, 0.5], 'offset': [0, y], 'abs_scale': ex_sc}
    return d


def male_faces(override_normal=None, override_crit=None, y=-34, sc=0.39, ex_sc=0.26):
    d = {
        'face_normal': {'layer': 'face', 'source': 'raw/onearm.jpg', 'crop': [25, 400, 205, 545],  'anchor': [0.5, 0.5], 'offset': [0, y], 'abs_scale': sc},
        'face_hurt':   {'layer': 'face', 'source': 'raw/onearm.jpg', 'crop': [206, 400, 350, 545], 'anchor': [0.5, 0.5], 'offset': [0, y], 'abs_scale': sc},
        'face_crit':   {'layer': 'face', 'source': 'raw/onearm.jpg', 'crop': [352, 400, 520, 545], 'anchor': [0.5, 0.5], 'offset': [0, y], 'abs_scale': sc},
        'face_happy':  {'layer': 'face', 'source': 'raw/onearm.jpg', 'crop': [520, 400, 675, 545], 'anchor': [0.5, 0.5], 'offset': [0, y], 'abs_scale': sc},
        'face_sweat':  {'layer': 'face', 'source': 'raw/onearm.jpg', 'crop': [676, 395, 852, 545], 'anchor': [0.5, 0.5], 'offset': [0, y], 'abs_scale': sc},
        'face_ko':     {'layer': 'face', 'source': 'raw/onearm.jpg', 'crop': [852, 400, 998, 545], 'anchor': [0.5, 0.5], 'offset': [0, y], 'abs_scale': sc},
    }
    if override_normal:
        d['face_normal'] = {'layer': 'face', 'source': 'raw/sheet_extra_faces.jpg', 'crop': override_normal, 'anchor': [0.5, 0.5], 'offset': [0, y], 'abs_scale': ex_sc}
    if override_crit:
        d['face_crit'] = {'layer': 'face', 'source': 'raw/sheet_extra_faces.jpg', 'crop': override_crit, 'anchor': [0.5, 0.5], 'offset': [0, y], 'abs_scale': ex_sc}
    return d


def std_hands():
    return {
        'hand_l': {'layer': 'hands', 'source': 'raw/shared_base.jpg', 'crop': [90, 595, 260, 770],  'anchor': [0.5, 0.5], 'offset': [-90, 22], 'abs_scale': 0.34},
        'hand_r': {'layer': 'hands', 'source': 'raw/shared_base.jpg', 'crop': [770, 595, 940, 770], 'anchor': [0.5, 0.5], 'offset': [90, 22],  'abs_scale': 0.34},
    }


def shoe_pair(src, crop, sc=0.28, flip_left=False, oy=80):
    return {
        'foot_l': {'layer': 'foot_l', 'source': src, 'crop': crop, 'anchor': [0.5, 0.35], 'offset': [-30, oy], 'abs_scale': sc, 'flip_x': bool(flip_left)},
        'foot_r': {'layer': 'foot_r', 'source': src, 'crop': crop, 'anchor': [0.5, 0.35], 'offset': [30, oy],  'abs_scale': sc, 'flip_x': not bool(flip_left)},
    }


def std_shoes(oy=80):
    return {
        'foot_l': {'layer': 'foot_l', 'source': 'raw/shared_base.jpg', 'crop': [245, 750, 495, 945], 'anchor': [0.5, 0.35], 'offset': [-30, oy], 'abs_scale': 0.28},
        'foot_r': {'layer': 'foot_r', 'source': 'raw/shared_base.jpg', 'crop': [545, 750, 800, 945], 'anchor': [0.5, 0.35], 'offset': [30, oy],  'abs_scale': 0.28},
    }


def navy_shoes(oy=80):
    return {
        'foot_l': {'layer': 'foot_l', 'source': 'raw/balanced.jpg', 'crop': [540, 820, 755, 990], 'anchor': [0.5, 0.35], 'offset': [-30, oy], 'abs_scale': 0.32},
        'foot_r': {'layer': 'foot_r', 'source': 'raw/balanced.jpg', 'crop': [770, 820, 990, 990], 'anchor': [0.5, 0.35], 'offset': [30, oy],  'abs_scale': 0.32},
    }


def build_manifest():
    sheets = []

    # 0. Shared canonical potato body base
    sheets.append({
        'id': 'shared_base', 'kind': 'shared', 'name': '共享身体基准', 'raw': 'raw/shared_base.jpg',
        'parts': {
            'body':   {'layer': 'body',   'crop': [260, 80, 760, 610], 'anchor': [0.5, 0.52], 'offset': [0, 0]},
            'hand_l': {'layer': 'hands',  'crop': [90, 595, 260, 770], 'anchor': [0.5, 0.5],  'offset': [-92, 18]},
            'hand_r': {'layer': 'hands',  'crop': [770, 595, 940, 770],'anchor': [0.5, 0.5],  'offset': [92, 18]},
            'foot_l': {'layer': 'foot_l', 'crop': [245, 750, 495, 945],'anchor': [0.5, 0.35], 'offset': [-30, 80]},
            'foot_r': {'layer': 'foot_r', 'crop': [545, 750, 800, 945],'anchor': [0.5, 0.35], 'offset': [30, 80]},
        },
    })

    # 1. balanced (全能土豆)
    sheets.append({
        'id': 'balanced', 'kind': 'hero', 'name': '全能土豆', 'squad': 'street',
        'raw': 'raw/balanced.jpg', 'body_from': 'shared_base', 'oneArm': False,
        'parts': {
            'body':        {'layer': 'body',       'crop': [35, 45, 358, 405],   'anchor': [0.5, 0.52], 'offset': [0, 0]},
            'hair_back':   {'layer': 'hair_back',  'crop': [358, 45, 672, 405],  'anchor': [0.5, 0.45], 'offset': [0, -18], 'mul': 1.12},
            'hair_front':  {'layer': 'hair_front', 'crop': [672, 45, 995, 405],  'anchor': [0.5, 0.44], 'offset': [0, -22], 'mul': 1.10, 'hollow_center': True, 'hollow_x': 0.5, 'hollow_y': 0.62, 'open_chin_bridge': True, 'chin_y': 0.72, 'chin_x0': 0.27, 'chin_x1': 0.73},
            **fem_faces(y=-30, sc=0.42),
            'clothes':     {'layer': 'clothes', 'source': 'raw/balanced_clothes.jpg', 'fit': 'template', 'allow_sleeves': True, 'max_sleeve_px': 18},
            'hand_peace':  {'layer': 'hands', 'crop': [795, 620, 935, 780], 'anchor': [0.5, 0.5], 'offset': [94, -14], 'mul': 0.92},
            'hand_l':      {'layer': 'hands', 'crop': [30, 852, 165, 990],  'anchor': [0.5, 0.5], 'offset': [-90, 22], 'mul': 0.90},
            'hand_r':      {'layer': 'hands', 'crop': [390, 840, 525, 990], 'anchor': [0.5, 0.5], 'offset': [90, 22],  'mul': 0.90},
            **navy_shoes(80),
        },
    })

    # 2. onearm (独臂土豆)
    sheets.append({
        'id': 'onearm', 'kind': 'hero', 'name': '独臂土豆', 'squad': 'street',
        'raw': 'raw/onearm.jpg', 'body_from': 'shared_base', 'oneArm': True,
        'parts': {
            'body':        {'layer': 'body',       'crop': [185, 50, 500, 395], 'anchor': [0.5, 0.52], 'offset': [0, 0]},
            'hair_front':  {'layer': 'hair_front', 'crop': [505, 55, 835, 315], 'anchor': [0.5, 0.65], 'offset': [2, -64], 'mul': 1.04},
            **male_faces(y=-34, sc=0.40),
            'clothes':     {'layer': 'clothes',    'source': 'raw/onearm_clothes.jpg', 'fit': 'template', 'allow_sleeves': False},
            'face_acc':    {'layer': 'face_acc',   'crop': [595, 605, 720, 735], 'anchor': [0.5, 0.5],  'offset': [42, -16], 'mul': 0.44},
            'bracer':      {'layer': 'back',       'crop': [770, 595, 945, 750], 'anchor': [0.5, 0.5],  'offset': [-64, 40], 'mul': 0.46},
            'hand_r':      {'layer': 'hands',      'crop': [410, 785, 565, 960], 'anchor': [0.5, 0.5],  'offset': [90, 22],  'mul': 0.82},
            'foot_l':      {'layer': 'foot_l',     'crop': [565, 775, 782, 955], 'anchor': [0.5, 0.35], 'offset': [-30, 82], 'mul': 0.64},
            'foot_r':      {'layer': 'foot_r',     'crop': [782, 775, 995, 955], 'anchor': [0.5, 0.35], 'offset': [30, 82],  'mul': 0.64},
        },
    })

    # 3. brawler (狂战土豆)
    sheets.append({
        'id': 'brawler', 'kind': 'hero', 'name': '狂战土豆', 'squad': 'street',
        'raw': 'raw/shared_base.jpg', 'body_from': 'shared_base', 'oneArm': False,
        'parts': {
            'hair_front': {'layer': 'hair_front', 'source': 'raw/sheet_h1_street_hair.jpg', 'crop': [10, 38, 342, 342],
                           'anchor': [0.5, 0.62], 'offset': [0, -68], 'abs_scale': 0.45,
                           'hollow_center': True, 'hollow_x': 0.5, 'hollow_y': 0.72, 'open_chin_bridge': True, 'chin_y': 0.76, 'chin_x0': 0.14, 'chin_x1': 0.86},
            **male_faces(override_normal=[270, 82, 514, 294], override_crit=[510, 94, 758, 306], y=-40, sc=0.36, ex_sc=0.25),
            'clothes': {'layer': 'clothes', 'source': 'raw/brawler_clothes.jpg', 'fit': 'template', 'allow_sleeves': True, 'max_sleeve_px': 16},
            **std_hands(),
            **shoe_pair('raw/sheet_h4_loud_shoes.jpg', [518, 546, 762, 758], sc=0.28),
        },
    })

    # 4. ranger (神枪土豆)
    sheets.append({
        'id': 'ranger', 'kind': 'hero', 'name': '神枪土豆', 'squad': 'street',
        'raw': 'raw/shared_base.jpg', 'body_from': 'shared_base', 'oneArm': False,
        'parts': {
            'hair_back':  {'layer': 'hair_back',  'source': 'raw/sheet_h1_street_hair.jpg', 'crop': [694, 18, 1014, 402],
                           'anchor': [0.5, 0.46], 'offset': [0, -34], 'abs_scale': 0.52},
            'hair_front': {'layer': 'hair_front', 'source': 'raw/sheet_h1_street_hair.jpg', 'crop': [362, 18, 682, 498],
                           'anchor': [0.5, 0.42], 'offset': [0, -48], 'abs_scale': 0.49,
                           'hollow_center': True, 'hollow_x': 0.5, 'hollow_y': 0.50, 'open_chin_bridge': True, 'chin_y': 0.54, 'chin_x0': 0.28, 'chin_x1': 0.72},
            'head_acc':   {'layer': 'head_acc',   'source': 'raw/sheet_h1_street_hair.jpg', 'crop': [38, 362, 306, 486],
                           'anchor': [0.5, 0.5],  'offset': [0, -76], 'abs_scale': 0.34},
            **male_faces(y=-38, sc=0.36),
            'clothes': {'layer': 'clothes', 'source': 'raw/ranger_clothes.jpg', 'fit': 'template', 'allow_sleeves': False},
            **std_hands(),
            **shoe_pair('raw/sheet_h4_loud_shoes.jpg', [518, 546, 762, 758], sc=0.28),
        },
    })

    # 5. vampire (吸血鬼土豆)
    sheets.append({
        'id': 'vampire', 'kind': 'hero', 'name': '吸血鬼土豆', 'squad': 'street', 'defaultSkin': 'vampire',
        'raw': 'raw/shared_base.jpg', 'body_from': 'shared_base', 'oneArm': False,
        'parts': {
            'hair_back':  {'layer': 'hair_back',  'source': 'raw/sheet_h1_street_hair.jpg', 'crop': [290, 520, 538, 890],
                           'anchor': [0.5, 0.44], 'offset': [0, -38], 'abs_scale': 0.62},
            'hair_front': {'layer': 'hair_front', 'source': 'raw/sheet_h1_street_hair.jpg', 'crop': [8, 520, 288, 890],
                           'anchor': [0.5, 0.44], 'offset': [0, -46], 'abs_scale': 0.54,
                           'hollow_center': True, 'hollow_x': 0.5, 'hollow_y': 0.58, 'open_chin_bridge': True, 'chin_y': 0.60, 'chin_x0': 0.26, 'chin_x1': 0.74},
            **male_faces(override_normal=[14, 70, 278, 274], y=-36, sc=0.38, ex_sc=0.27),
            'clothes': {'layer': 'clothes', 'source': 'raw/vampire_clothes.jpg', 'fit': 'template', 'allow_sleeves': False},
            **std_hands(),
            **shoe_pair('raw/sheet_h4_loud_shoes.jpg', [778, 518, 1014, 762], sc=0.27),
        },
    })

    # 6. detective (名侦探土豆)
    sheets.append({
        'id': 'detective', 'kind': 'hero', 'name': '名侦探土豆', 'squad': 'street',
        'raw': 'raw/shared_base.jpg', 'body_from': 'shared_base', 'oneArm': False,
        'parts': {
            'hair_front': {'layer': 'hair_front', 'source': 'raw/sheet_h1_street_hair.jpg', 'crop': [538, 560, 776, 845],
                           'anchor': [0.5, 0.62], 'offset': [0, -72], 'abs_scale': 0.58},
            **male_faces(override_normal=[760, 378, 1000, 642], y=-34, sc=0.38, ex_sc=0.28),
            'clothes': {'layer': 'clothes', 'source': 'raw/detective_clothes.jpg', 'fit': 'template', 'allow_sleeves': False},
            **std_hands(),
            **std_shoes(80),
        },
    })

    # 7. shopkeeper (掌柜土豆)
    sheets.append({
        'id': 'shopkeeper', 'kind': 'hero', 'name': '掌柜土豆', 'squad': 'street',
        'raw': 'raw/shared_base.jpg', 'body_from': 'shared_base', 'oneArm': False,
        'parts': {
            'hair_front': {'layer': 'hair_front', 'source': 'raw/sheet_h1_street_hair.jpg', 'crop': [780, 550, 1016, 845],
                           'anchor': [0.5, 0.56], 'offset': [0, -68], 'abs_scale': 0.57},
            **male_faces(override_normal=[754, 78, 1024, 298], y=-32, sc=0.38, ex_sc=0.28),
            'clothes': {'layer': 'clothes', 'source': 'raw/shopkeeper_clothes.jpg', 'fit': 'template', 'allow_sleeves': False},
            'coin_prop': {'layer': 'head_acc', 'source': 'raw/sheet_h2_hats_merchant.jpg', 'crop': [774, 778, 1014, 1014],
                          'anchor': [0.5, 0.5], 'offset': [74, -46], 'abs_scale': 0.17},
            **std_hands(),
            **navy_shoes(80),
        },
    })

    # 8. orchard (果农土豆)
    sheets.append({
        'id': 'orchard', 'kind': 'hero', 'name': '果农土豆', 'squad': 'street',
        'raw': 'raw/shared_base.jpg', 'body_from': 'shared_base', 'oneArm': False,
        'parts': {
            'hair_front': {'layer': 'hair_front', 'source': 'raw/sheet_h2_hats_merchant.jpg', 'crop': [14, 46, 342, 302],
                           'anchor': [0.5, 0.62], 'offset': [0, -66], 'abs_scale': 0.48,
                           'hollow_bottom_oval': True, 'oval_cy': 0.86, 'oval_rx': 0.44, 'oval_ry': 0.46},
            'head_acc':   {'layer': 'head_acc',   'source': 'raw/sheet_h2_hats_merchant.jpg', 'crop': [398, 94, 626, 266],
                           'anchor': [0.5, 0.92], 'offset': [0, -90], 'abs_scale': 0.28},
            **male_faces(y=-32, sc=0.39),
            'clothes': {'layer': 'clothes', 'source': 'raw/orchard_clothes.jpg', 'fit': 'template', 'allow_sleeves': False},
            **std_hands(),
            **std_shoes(80),
        },
    })

    # 9. demoman (爆破土豆)
    sheets.append({
        'id': 'demoman', 'kind': 'hero', 'name': '爆破土豆', 'squad': 'street',
        'raw': 'raw/shared_base.jpg', 'body_from': 'shared_base', 'oneArm': False,
        'parts': {
            'hair_front': {'layer': 'hair_front', 'source': 'raw/sheet_h2_hats_merchant.jpg', 'crop': [702, 46, 1002, 240],
                           'anchor': [0.5, 0.68], 'offset': [0, -76], 'abs_scale': 0.50},
            **male_faces(override_crit=[510, 94, 758, 306], y=-34, sc=0.38, ex_sc=0.26),
            'clothes': {'layer': 'clothes', 'source': 'raw/demoman_clothes.jpg', 'fit': 'template', 'allow_sleeves': False},
            **std_hands(),
            **shoe_pair('raw/sheet_h4_loud_shoes.jpg', [262, 518, 506, 762], sc=0.27),
        },
    })

    # 10. ironhead (铁头土豆)
    sheets.append({
        'id': 'ironhead', 'kind': 'hero', 'name': '铁头土豆', 'squad': 'street',
        'raw': 'raw/shared_base.jpg', 'body_from': 'shared_base', 'oneArm': False,
        'parts': {
            'hair_front': {'layer': 'hair_front', 'source': 'raw/sheet_h2_hats_merchant.jpg', 'crop': [702, 338, 1002, 554],
                           'anchor': [0.5, 0.72], 'offset': [0, -78], 'abs_scale': 0.50},
            **male_faces(override_normal=[270, 82, 514, 294], y=-44, sc=0.34, ex_sc=0.23),
            'clothes': {'layer': 'clothes', 'source': 'raw/ironhead_clothes.jpg', 'fit': 'template', 'allow_sleeves': True, 'max_sleeve_px': 16},
            **std_hands(),
            **shoe_pair('raw/sheet_h4_loud_shoes.jpg', [262, 518, 506, 762], sc=0.27),
        },
    })

    # 11. engineer (机械土豆)
    sheets.append({
        'id': 'engineer', 'kind': 'hero', 'name': '机械土豆', 'squad': 'iceblue',
        'raw': 'raw/shared_base.jpg', 'body_from': 'shared_base', 'oneArm': False,
        'parts': {
            'hair_back':  {'layer': 'hair_back',  'source': 'raw/sheet_h3_iceblue_pets.jpg', 'crop': [266, 36, 594, 298],
                           'anchor': [0.5, 0.50], 'offset': [0, -44], 'abs_scale': 0.60},
            'hair_front': {'layer': 'hair_front', 'source': 'raw/sheet_h3_iceblue_pets.jpg', 'crop': [4, 30, 266, 298],
                           'anchor': [0.5, 0.52], 'offset': [0, -54], 'abs_scale': 0.60,
                           'hollow_center': True, 'hollow_x': 0.5, 'hollow_y': 0.66, 'open_chin_bridge': True, 'chin_y': 0.72, 'chin_x0': 0.22, 'chin_x1': 0.78},
            'head_acc':   {'layer': 'head_acc',   'source': 'raw/sheet_h3_iceblue_pets.jpg', 'crop': [574, 294, 750, 514],
                           'anchor': [0.5, 0.86], 'offset': [2, -84], 'abs_scale': 0.34},
            **fem_faces(override_normal=[278, 378, 520, 642], y=-39, sc=0.38, ex_sc=0.23),
            'clothes': {'layer': 'clothes', 'source': 'raw/engineer_clothes.jpg', 'fit': 'template', 'allow_sleeves': True, 'max_sleeve_px': 18},
            **std_hands(),
            **shoe_pair('raw/sheet_h4_loud_shoes.jpg', [10, 518, 242, 762], sc=0.26),
        },
    })

    # 12. turretbro (站桩土豆)
    sheets.append({
        'id': 'turretbro', 'kind': 'hero', 'name': '站桩土豆', 'squad': 'iceblue',
        'raw': 'raw/shared_base.jpg', 'body_from': 'shared_base', 'oneArm': False,
        'parts': {
            'hair_back':  {'layer': 'hair_back',  'source': 'raw/sheet_h3_iceblue_pets.jpg', 'crop': [6, 510, 270, 978],
                           'anchor': [0.5, 0.42], 'offset': [0, -14], 'abs_scale': 0.47},
            'hair_front': {'layer': 'hair_front', 'source': 'raw/sheet_h3_iceblue_pets.jpg', 'crop': [758, 26, 1024, 502],
                           'anchor': [0.5, 0.42], 'offset': [0, -16], 'abs_scale': 0.47,
                           'hollow_center': True, 'hollow_x': 0.5, 'hollow_y': 0.38, 'open_chin_bridge': True, 'chin_y': 0.44, 'chin_x0': 0.25, 'chin_x1': 0.75},
            'head_acc':   {'layer': 'head_acc',   'source': 'raw/sheet_h3_iceblue_pets.jpg', 'crop': [314, 518, 486, 770],
                           'anchor': [0.5, 0.80], 'offset': [82, -32], 'abs_scale': 0.34},
            **fem_faces(y=-32, sc=0.39),
            'clothes': {'layer': 'clothes', 'source': 'raw/turretbro_clothes.jpg', 'fit': 'template', 'allow_sleeves': True, 'max_sleeve_px': 15},
            **std_hands(),
            **shoe_pair('raw/sheet_h4_loud_shoes.jpg', [10, 518, 242, 762], sc=0.26),
        },
    })

    # 13. pacifist (和平土豆)
    sheets.append({
        'id': 'pacifist', 'kind': 'hero', 'name': '和平土豆', 'squad': 'iceblue',
        'raw': 'raw/shared_base.jpg', 'body_from': 'shared_base', 'oneArm': False,
        'parts': {
            'hair_front': {'layer': 'hair_front', 'source': 'raw/sheet_h3_iceblue_pets.jpg', 'crop': [530, 510, 774, 774],
                           'anchor': [0.5, 0.54], 'offset': [0, -52], 'abs_scale': 0.62,
                           'hollow_center': True, 'hollow_x': 0.5, 'hollow_y': 0.62, 'open_chin_bridge': True, 'chin_y': 0.68, 'chin_x0': 0.16, 'chin_x1': 0.84},
            'head_acc':   {'layer': 'head_acc',   'source': 'raw/sheet_h3_iceblue_pets.jpg', 'crop': [794, 598, 994, 754],
                           'anchor': [0.5, 0.70], 'offset': [-68, -24], 'abs_scale': 0.34},
            **fem_faces(override_normal=[28, 378, 268, 642], y=-33, sc=0.38, ex_sc=0.26),
            'clothes': {'layer': 'clothes', 'source': 'raw/pacifist_clothes.jpg', 'fit': 'template', 'allow_sleeves': False},
            **std_hands(),
            **shoe_pair('raw/sheet_h4_loud_shoes.jpg', [10, 518, 242, 762], sc=0.26),
        },
    })

    # 14. sprout (豆苗土豆)
    sheets.append({
        'id': 'sprout', 'kind': 'hero', 'name': '豆苗土豆', 'squad': 'iceblue',
        'raw': 'raw/shared_base.jpg', 'body_from': 'shared_base', 'oneArm': False,
        'parts': {
            'hair_back':  {'layer': 'hair_back',  'source': 'raw/sheet_h3_iceblue_pets.jpg', 'crop': [6, 510, 270, 978],
                           'anchor': [0.5, 0.42], 'offset': [0, -14], 'abs_scale': 0.47},
            'hair_front': {'layer': 'hair_front', 'source': 'raw/sheet_h3_iceblue_pets.jpg', 'crop': [758, 26, 1024, 502],
                           'anchor': [0.5, 0.42], 'offset': [0, -16], 'abs_scale': 0.47,
                           'hollow_center': True, 'hollow_x': 0.5, 'hollow_y': 0.38, 'open_chin_bridge': True, 'chin_y': 0.44, 'chin_x0': 0.25, 'chin_x1': 0.75},
            'head_acc':   {'layer': 'head_acc',   'source': 'raw/sheet_h4_loud_shoes.jpg',   'crop': [766, 10, 1024, 386],
                           'anchor': [0.5, 0.94], 'offset': [0, -82], 'abs_scale': 0.25},
            **fem_faces(override_normal=[278, 378, 520, 642], y=-38, sc=0.38, ex_sc=0.23),
            'clothes': {'layer': 'clothes', 'source': 'raw/sprout_clothes.jpg', 'fit': 'template', 'allow_sleeves': False},
            **std_hands(),
            **shoe_pair('raw/sheet_h4_loud_shoes.jpg', [10, 518, 242, 762], sc=0.27),
        },
    })

    # 15. loudmouth (大嗓门土豆)
    sheets.append({
        'id': 'loudmouth', 'kind': 'hero', 'name': '大嗓门土豆', 'squad': 'iceblue',
        'raw': 'raw/shared_base.jpg', 'body_from': 'shared_base', 'oneArm': False,
        'parts': {
            'hair_back':  {'layer': 'hair_back',  'source': 'raw/sheet_h4_loud_shoes.jpg', 'crop': [306, 14, 574, 418],
                           'anchor': [0.25, 0.30], 'offset': [48, -68], 'abs_scale': 0.35},
            'hair_front': {'layer': 'hair_front', 'source': 'raw/sheet_h4_loud_shoes.jpg', 'crop': [0, 42, 294, 406],
                           'anchor': [0.5, 0.58], 'offset': [0, -68], 'abs_scale': 0.53,
                           'hollow_center': True, 'hollow_x': 0.5, 'hollow_y': 0.68, 'open_chin_bridge': True, 'chin_y': 0.75, 'chin_x0': 0.20, 'chin_x1': 0.80},
            'head_acc':   {'layer': 'head_acc',   'source': 'raw/sheet_h4_loud_shoes.jpg', 'crop': [566, 202, 766, 382],
                           'anchor': [0.5, 0.85], 'offset': [-30, -90], 'abs_scale': 0.32},
            **fem_faces(override_normal=[278, 378, 520, 642], override_crit=[520, 378, 762, 642], y=-36, sc=0.38, ex_sc=0.23),
            'clothes': {'layer': 'clothes', 'source': 'raw/loudmouth_clothes.jpg', 'fit': 'template', 'allow_sleeves': False},
            **std_hands(),
            **shoe_pair('raw/sheet_h4_loud_shoes.jpg', [518, 546, 762, 758], sc=0.27),
        },
    })

    # 16. merchant (波间商人 NPC)
    sheets.append({
        'id': 'merchant', 'kind': 'npc', 'name': '波间商人', 'squad': 'npc',
        'raw': 'raw/shared_base.jpg', 'body_from': 'shared_base', 'oneArm': False,
        'parts': {
            'back':        {'layer': 'back',     'source': 'raw/sheet_h2_hats_merchant.jpg', 'crop': [354, 410, 674, 738],
                            'anchor': [0.5, 0.55], 'offset': [0, -6], 'abs_scale': 0.58},
            'face_normal': {'layer': 'face',     'source': 'raw/sheet_extra_faces.jpg',      'crop': [278, 730, 512, 968],
                            'anchor': [0.5, 0.5],  'offset': [0, -34], 'abs_scale': 0.30},
            'face_happy':  {'layer': 'face',     'source': 'raw/sheet_extra_faces.jpg',      'crop': [28, 730, 268, 968],
                            'anchor': [0.5, 0.5],  'offset': [0, -34], 'abs_scale': 0.30},
            'face_acc':    {'layer': 'face_acc', 'source': 'raw/sheet_h2_hats_merchant.jpg', 'crop': [0, 810, 250, 982],
                            'anchor': [0.5, 0.5],  'offset': [0, -28], 'abs_scale': 0.44},
            'clothes':     {'layer': 'clothes',  'source': 'raw/merchant_clothes.jpg', 'fit': 'template', 'allow_sleeves': False},
            **std_hands(),
            **std_shoes(80),
        },
    })

    # 17. chaser (追击小怪 Art Gate sample)
    sheets.append({
        'id': 'chaser', 'kind': 'monster', 'name': '追击小怪',
        'raw': 'raw/chaser.jpg', 'oneArm': False,
        'parts': {
            'body':        {'layer': 'body',     'crop': [55, 55, 380, 400],   'anchor': [0.5, 0.52], 'offset': [0, 0]},
            'head_acc':    {'layer': 'head_acc', 'crop': [405, 100, 710, 335], 'anchor': [0.5, 0.68], 'offset': [0, -54], 'mul': 1.05},
            'back':        {'layer': 'back',     'crop': [790, 150, 975, 340], 'anchor': [0.25, 0.5], 'offset': [52, -8], 'mul': 1.00},
            'face_normal': {'layer': 'face',     'crop': [105, 485, 345, 675], 'anchor': [0.5, 0.5],  'offset': [0, -10], 'mul': 0.90},
            'face_hurt':   {'layer': 'face',     'crop': [435, 485, 665, 675], 'anchor': [0.5, 0.5],  'offset': [0, -10], 'mul': 0.90},
            'face_ko':     {'layer': 'face',     'crop': [730, 485, 950, 675], 'anchor': [0.5, 0.5],  'offset': [0, -10], 'mul': 0.90},
            'hand_l':      {'layer': 'hands',    'crop': [115, 755, 290, 935], 'anchor': [0.5, 0.5],  'offset': [-84, 18], 'mul': 0.78},
            'hand_r':      {'layer': 'hands',    'crop': [325, 755, 495, 935], 'anchor': [0.5, 0.5],  'offset': [84, 18],  'mul': 0.78},
            'foot_l':      {'layer': 'foot_l',   'crop': [565, 770, 725, 925], 'anchor': [0.5, 0.3],  'offset': [-30, 82], 'mul': 0.80},
            'foot_r':      {'layer': 'foot_r',   'crop': [770, 770, 925, 925], 'anchor': [0.5, 0.3],  'offset': [30, 82],  'mul': 0.80},
        },
    })

    # 18. cny_cosmetics (2027 丁未羊年全员通用皮肤部件包)
    sheets.append({
        'id': 'cny_cosmetics', 'kind': 'overlay', 'name': '2027羊年新春皮肤部件',
        'raw': 'raw/sheet_c1_cny_skins.jpg', 'body_from': 'shared_base',
        'parts': {
            'cny_sheep_hat':     {'layer': 'head_acc', 'source': 'raw/sheet_c1_cny_skins.jpg',   'crop': [18, 70, 474, 350],   'anchor': [0.5, 0.66], 'offset': [0, -76], 'abs_scale': 0.38},
            'cny_lion_hat':      {'layer': 'head_acc', 'source': 'raw/sheet_c1_cny_skins.jpg',   'crop': [538, 34, 966, 354],  'anchor': [0.5, 0.68], 'offset': [0, -74], 'abs_scale': 0.38},
            'cny_melon_hat':     {'layer': 'head_acc', 'source': 'raw/sheet_h2_hats_merchant.jpg','crop': [514, 794, 766, 998],'anchor': [0.5, 0.75], 'offset': [0, -76], 'abs_scale': 0.44},
            'cny_fu_clip':       {'layer': 'head_acc', 'source': 'raw/sheet_c1_cny_skins.jpg',   'crop': [342, 734, 522, 982], 'anchor': [0.5, 0.5],  'offset': [44, -64], 'abs_scale': 0.24},
            'cny_lion_cape':     {'layer': 'back',     'source': 'raw/sheet_c1_cny_skins.jpg',   'crop': [18, 398, 374, 678],  'anchor': [0.5, 0.40], 'offset': [0, 12],  'abs_scale': 0.56},
            'cny_redpack_bag':   {'layer': 'back',     'source': 'raw/sheet_c1_cny_skins.jpg',   'crop': [714, 390, 1010, 678],'anchor': [0.5, 0.52], 'offset': [0, -4],  'abs_scale': 0.58},
            'cny_gold_shades':   {'layer': 'face_acc', 'source': 'raw/sheet_c1_cny_skins.jpg',   'crop': [18, 794, 342, 934],  'anchor': [0.5, 0.5],  'offset': [0, -34], 'abs_scale': 0.34},
            'cny_blush_face':    {'layer': 'face',     'source': 'raw/sheet_extra_faces.jpg',    'crop': [28, 730, 268, 968],  'anchor': [0.5, 0.5],  'offset': [0, -30], 'abs_scale': 0.30},
            'cny_sheep_shoe_l':  {'layer': 'foot_l',   'source': 'raw/sheet_c1_cny_skins.jpg',   'crop': [530, 770, 778, 950], 'anchor': [0.5, 0.38], 'offset': [-30, 82],'abs_scale': 0.28, 'flip_x': True},
            'cny_sheep_shoe_r':  {'layer': 'foot_r',   'source': 'raw/sheet_c1_cny_skins.jpg',   'crop': [530, 770, 778, 950], 'anchor': [0.5, 0.38], 'offset': [30, 82], 'abs_scale': 0.28, 'flip_x': False},
            'cny_tangzhuang':    {'layer': 'clothes',  'source': 'raw/cny_tangzhuang_clothes.jpg', 'fit': 'template', 'allow_sleeves': False},
            'cny_firework_proj': {'layer': 'hands',    'source': 'raw/sheet_c1_cny_skins.jpg',   'crop': [790, 742, 994, 974], 'anchor': [0.5, 0.5],  'offset': [0, 0],   'abs_scale': 0.26},
        },
    })

    # 19. item_gear (16 件局内道具可视化挂载部件包)
    sheets.append({
        'id': 'item_gear', 'kind': 'overlay', 'name': '局内16件道具外观部件',
        'raw': 'raw/sheet_i1_item_gears.jpg', 'body_from': 'shared_base',
        'parts': {
            'item_mine_pack':    {'layer': 'back',     'source': 'raw/sheet_i1_item_gears.jpg', 'crop': [0, 38, 258, 290],    'anchor': [0.5, 0.52], 'offset': [0, -8],  'abs_scale': 0.66},
            'item_thorn_cape':   {'layer': 'back',     'source': 'raw/sheet_i1_item_gears.jpg', 'crop': [250, 30, 522, 322],  'anchor': [0.5, 0.42], 'offset': [0, 6],   'abs_scale': 0.68},
            'item_turret_mount': {'layer': 'back',     'source': 'raw/sheet_i1_item_gears.jpg', 'crop': [518, 46, 778, 286],  'anchor': [0.5, 0.55], 'offset': [48, -22],'abs_scale': 0.42},
            'item_greed_sack':   {'layer': 'back',     'source': 'raw/sheet_i1_item_gears.jpg', 'crop': [778, 38, 1018, 294], 'anchor': [0.5, 0.55], 'offset': [-48, 10],'abs_scale': 0.52},
            'item_fire_boot_l':  {'layer': 'foot_l',   'source': 'raw/sheet_i1_item_gears.jpg', 'crop': [14, 362, 238, 530],  'anchor': [0.5, 0.40], 'offset': [-30, 80],'abs_scale': 0.30, 'flip_x': True},
            'item_fire_boot_r':  {'layer': 'foot_r',   'source': 'raw/sheet_i1_item_gears.jpg', 'crop': [14, 362, 238, 530],  'anchor': [0.5, 0.40], 'offset': [30, 80], 'abs_scale': 0.30, 'flip_x': False},
            'item_spring_boot_l':{'layer': 'foot_l',   'source': 'raw/sheet_i1_item_gears.jpg', 'crop': [290, 378, 482, 694], 'anchor': [0.5, 0.25], 'offset': [-26, 72],'abs_scale': 0.19, 'flip_x': True},
            'item_spring_boot_r':{'layer': 'foot_r',   'source': 'raw/sheet_i1_item_gears.jpg', 'crop': [290, 378, 482, 694], 'anchor': [0.5, 0.25], 'offset': [26, 72], 'abs_scale': 0.19, 'flip_x': False},
            'item_jet_boot_l':   {'layer': 'foot_l',   'source': 'raw/sheet_i1_item_gears.jpg', 'crop': [494, 370, 774, 530], 'anchor': [0.5, 0.40], 'offset': [-30, 80],'abs_scale': 0.26, 'flip_x': True},
            'item_jet_boot_r':   {'layer': 'foot_r',   'source': 'raw/sheet_i1_item_gears.jpg', 'crop': [494, 370, 774, 530], 'anchor': [0.5, 0.40], 'offset': [30, 80], 'abs_scale': 0.26, 'flip_x': False},
            'item_clover_clip':  {'layer': 'head_acc', 'source': 'raw/sheet_i1_item_gears.jpg', 'crop': [778, 358, 910, 510], 'anchor': [0.5, 0.5],  'offset': [-44, -64],'abs_scale': 0.32},
            'item_antenna':      {'layer': 'head_acc', 'source': 'raw/sheet_i1_item_gears.jpg', 'crop': [910, 354, 1014, 510],'anchor': [0.5, 0.95], 'offset': [0, -82], 'abs_scale': 0.36},
            'item_berserk_mask': {'layer': 'face_acc', 'source': 'raw/sheet_i1_item_gears.jpg', 'crop': [10, 774, 246, 1018], 'anchor': [0.5, 0.5],  'offset': [0, -30], 'abs_scale': 0.34},
            'item_tac_goggles':  {'layer': 'face_acc', 'source': 'raw/sheet_i1_item_gears.jpg', 'crop': [250, 822, 518, 966], 'anchor': [0.5, 0.5],  'offset': [0, -36], 'abs_scale': 0.36},
            'item_rust_scope':   {'layer': 'face_acc', 'source': 'raw/sheet_i1_item_gears.jpg', 'crop': [530, 802, 750, 990], 'anchor': [0.5, 0.5],  'offset': [22, -36],'abs_scale': 0.24},
            'item_vamp_fangs':   {'layer': 'face_acc', 'source': 'raw/sheet_i1_item_gears.jpg', 'crop': [790, 842, 1002, 950],'anchor': [0.5, 0.5],  'offset': [0, -14], 'abs_scale': 0.26},
            'item_mash_armor':   {'layer': 'clothes',  'source': 'raw/item_mash_armor_clothes.jpg', 'fit': 'template', 'allow_sleeves': False},
            'item_lead_vest':    {'layer': 'clothes',  'source': 'raw/item_lead_vest_clothes.jpg',  'fit': 'template', 'allow_sleeves': False, 'nudge': [0, 3]},
            'item_kevlar':       {'layer': 'clothes',  'source': 'raw/item_kevlar_clothes.jpg',     'fit': 'template', 'allow_sleeves': False},
        },
    })

    # 20. cny_lobby (2027 新春大厅装饰素材)
    sheets.append({
        'id': 'cny_lobby', 'kind': 'overlay', 'name': '2027新春大厅装饰素材',
        'raw': 'raw/sheet_cny1_lobby.jpg',
        'parts': {
            'cny_emblem':         {'layer': 'head_acc', 'source': 'raw/sheet_cny1_lobby.jpg', 'crop': [82, 58, 446, 490],   'anchor': [0.5, 0.5], 'offset': [0, 0], 'abs_scale': 0.55},
            'cny_lantern':        {'layer': 'head_acc', 'source': 'raw/sheet_cny1_lobby.jpg', 'crop': [594, 46, 942, 510],  'anchor': [0.5, 0.0], 'offset': [0, 0], 'abs_scale': 0.42},
            'cny_papercut_sheep': {'layer': 'head_acc', 'source': 'raw/sheet_cny1_lobby.jpg', 'crop': [54, 554, 478, 978],  'anchor': [0.5, 0.5], 'offset': [0, 0], 'abs_scale': 0.45},
            'cny_redpack_icon':   {'layer': 'head_acc', 'source': 'raw/sheet_cny1_lobby.jpg', 'crop': [622, 574, 914, 954], 'anchor': [0.5, 0.5], 'offset': [0, 0], 'abs_scale': 0.45},
        },
    })

    data = {'version': 'rig2-full-v2.1', 'refBodyW2x': 148, 'sheets': sheets}
    OUT_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'[gen_rig2_manifest] wrote {len(sheets)} sheets -> {OUT_PATH}')


if __name__ == '__main__':
    build_manifest()
