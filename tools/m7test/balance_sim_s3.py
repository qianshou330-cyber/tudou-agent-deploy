#!/usr/bin/env python3
"""[S3] Deterministic Balance Simulator: 15 characters × 6 Danger levels (D0-D5) × 24 runs = 2,160 runs.

Uses the tools/m5test/balance_sim.py combat baseline with exact S3 rules from
m7a.js (G1 early ease + cheap reroll + W1-2 weapons + W1 +20% mat, G6 wave duration),
m7b.js (G2 6-piece synergies, G3 trade-off/trigger items), and
m8.js (G4 15 character signature rules, G5 Danger 0-5 + D5 dual Boss + P1-5 Boss P3 -10%).
"""
import argparse, json, pathlib, random, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]

CHARACTERS = [
    {'id': 'balanced',   'name': '全能土豆',   'weapon': 'smg',     'tag': '枪械', 'hp': 22, 'as': 5,  'dmg': 4,  'flat': 0, 'armor': 0, 'dodge': 0,  'ls': 0,  'crit': 3,  'harv': 10, 'turrets': 0, 'maxW': 6},
    {'id': 'brawler',    'name': '狂战土豆',   'weapon': 'cleaver', 'tag': '利刃', 'hp': 25, 'as': 8,  'dmg': 0,  'flat': 5, 'armor': 1, 'dodge': 0,  'ls': 0,  'crit': 3,  'harv': 0,  'turrets': 0, 'maxW': 6, 'meleeBonus': 1.10},
    {'id': 'ranger',     'name': '神枪土豆',   'weapon': 'pistol',  'tag': '精准', 'hp': 21, 'as': 4,  'dmg': 2,  'flat': 8, 'armor': 0, 'dodge': 0,  'ls': 0,  'crit': 15, 'harv': 0,  'turrets': 0, 'maxW': 6},
    {'id': 'engineer',   'name': '机械土豆',   'weapon': 'wrench',  'tag': '工程', 'hp': 21, 'as': 0,  'dmg': -16,'flat': 0, 'armor': 0, 'dodge': 0,  'ls': 0,  'crit': 3,  'harv': 13, 'turrets': 2, 'maxW': 6, 'engScale': True},
    {'id': 'demoman',    'name': '爆破土豆',   'weapon': 'rocket',  'tag': '重型', 'hp': 24, 'as': -6, 'dmg': 15, 'flat': 0, 'armor': 1, 'dodge': 0,  'ls': 0,  'crit': 3,  'harv': 0,  'turrets': 0, 'maxW': 6, 'selfRisk': 0.08},
    {'id': 'vampire',    'name': '吸血鬼土豆', 'weapon': 'scythe',  'tag': '原始', 'hp': 26, 'as': 12, 'dmg': 12, 'flat': 0, 'armor': 1, 'dodge': 0,  'ls': 36, 'crit': 3,  'harv': 0,  'turrets': 0, 'maxW': 6, 'hpScale': 0.85},
    {'id': 'detective',  'name': '名侦探土豆', 'weapon': 'watch',   'tag': '科技', 'hp': 19, 'as': 0,  'dmg': -10,'flat': 0, 'armor': 0, 'dodge': 12, 'ls': 0,  'crit': 21, 'harv': 0,  'turrets': 0, 'maxW': 6, 'critMat': True},
    {'id': 'shopkeeper', 'name': '掌柜土豆',   'weapon': 'smg',     'tag': '速射', 'hp': 21, 'as': 0,  'dmg': 6,  'flat': 0, 'armor': 0, 'dodge': 0,  'ls': 0,  'crit': 3,  'harv': 10, 'turrets': 0, 'maxW': 6},
    {'id': 'orchard',    'name': '果农土豆',   'weapon': 'spear',   'tag': '原始', 'hp': 28, 'as': 0,  'dmg': 6,  'flat': 6, 'armor': 0, 'dodge': 0,  'ls': 0,  'crit': 3,  'harv': 0,  'turrets': 0, 'maxW': 6, 'orchard': True},
    {'id': 'onearm',     'name': '独臂土豆',   'weapon': 'smg',     'tag': '速射', 'hp': 21, 'as': 50, 'dmg': 0,  'flat': 0, 'armor': 0, 'dodge': 0,  'ls': 0,  'crit': 3,  'harv': 0,  'turrets': 0, 'maxW': 1, 'oneArm': True},
    {'id': 'ironhead',   'name': '铁头土豆',   'weapon': 'cleaver', 'tag': '重型', 'hp': 34, 'as': 0,  'dmg': 0,  'flat': 8, 'armor': 4, 'dodge': 0,  'ls': 0,  'crit': 3,  'harv': 0,  'turrets': 0, 'maxW': 0, 'ironHead': True},
    {'id': 'turretbro',  'name': '站桩土豆',   'weapon': 'pistol',  'tag': '精准', 'hp': 20, 'as': 36, 'dmg': 0,  'flat': 2, 'armor': 2, 'dodge': 0,  'ls': 0,  'crit': 3,  'harv': 0,  'turrets': 0, 'maxW': 6, 'selfRisk': 0.05},
    {'id': 'loudmouth',  'name': '大嗓门土豆', 'weapon': 'shotgun', 'tag': '枪械', 'hp': 22, 'as': 0,  'dmg': 6,  'flat': 0, 'armor': 0, 'dodge': 0,  'ls': 0,  'crit': 3,  'harv': 0,  'turrets': 0, 'maxW': 6, 'loud': True},
    {'id': 'pacifist',   'name': '和平土豆',   'weapon': 'cleaver', 'tag': '科技', 'hp': 24, 'as': 0,  'dmg': 0,  'flat': 0, 'armor': 0, 'dodge': 13, 'ls': 0,  'crit': 3,  'harv': 8,  'turrets': 0, 'maxW': 0, 'pacifist': True},
    {'id': 'sprout',     'name': '豆苗土豆',   'weapon': 'knife',   'tag': '利刃', 'hp': 20, 'as': 0,  'dmg': 0,  'flat': 0, 'armor': 1, 'dodge': 0,  'ls': 0,  'crit': 3,  'harv': 6,  'turrets': 0, 'maxW': 6, 'sprout': True},
]

DANGERS = [
    {'id': 0, 'name': '危险0', 'hpMult': 0.82, 'dmgMult': 0.80, 'spawnMult': 0.88, 'matMult': 1.00, 'easeBase': 0.66},
    {'id': 1, 'name': '危险1', 'hpMult': 1.05, 'dmgMult': 1.03, 'spawnMult': 1.02, 'matMult': 1.00, 'easeBase': 0.70},
    {'id': 2, 'name': '危险2', 'hpMult': 1.15, 'dmgMult': 1.08, 'spawnMult': 1.09, 'matMult': 1.08, 'easeBase': 0.72},
    {'id': 3, 'name': '危险3', 'hpMult': 1.22, 'dmgMult': 1.11, 'spawnMult': 1.16, 'matMult': 1.15, 'easeBase': 0.74},
    {'id': 4, 'name': '危险4', 'hpMult': 1.38, 'dmgMult': 1.20, 'spawnMult': 1.25, 'matMult': 1.22, 'easeBase': 0.76},
    {'id': 5, 'name': '危险5', 'hpMult': 1.52, 'dmgMult': 1.27, 'spawnMult': 1.34, 'matMult': 1.30, 'easeBase': 0.78, 'dualBoss': True},
]

WEAPON_BASE_DPS = {
    'smg': 26, 'pistol': 24, 'shotgun': 30, 'laser': 29, 'knife': 27,
    'spear': 25, 'cleaver': 26, 'wrench': 22, 'rocket': 31, 'scythe': 28, 'watch': 25
}


def sim_run(ch, diff, seed: int):
    rng = random.Random(seed)
    max_hp = ch['hp'] * ch.get('hpScale', 1.0)
    dmg_pct = ch['dmg']
    as_pct = ch['as']
    armor = ch['armor']
    dodge = ch['dodge']
    ls = ch['ls']
    crit = ch['crit']
    harv = ch['harv']
    flat = ch['flat']
    turrets = ch['turrets']
    max_w = ch['maxW']
    w_count = 0 if max_w == 0 else 1
    avg_tier = 1.0
    evos = 0
    mech_items = 0
    mats = 0
    scarecrow = False
    base_dps = WEAPON_BASE_DPS[ch['weapon']]

    for w in range(1, 21):
        wave_sec = 90 if w == 20 else min(60, 15 + 5 * w)
        # G1 W1-6 early ease linearly restoring to 1.0 by W7
        ease = (diff['easeBase'] + (1.0 - diff['easeBase']) * ((w - 1) / 6.0)) if w <= 6 else 1.0
        hp_scale = (1 + (w - 1) * 0.38 + max(0, w - 5) * 0.22) * diff['hpMult'] * ease
        loud_mult = 1.50 if ch.get('loud') else 1.0
        spawn_rate = (2 + min(4, w // 2)) / max(0.34, (2.3 - w * 0.13) / (diff['spawnMult'] * loud_mult))

        threat_mult = 1.0
        if w >= 3:
            threat_mult *= 1.05
        if w >= 6:
            threat_mult *= (1.07 if w < 15 else 1.13)
        if w in (10, 15, 20):
            threat_mult *= (1.16 if (w == 20 and diff.get('dualBoss')) else 1.08)

        tier_mult = 1.0 + (avg_tier - 1.0) * 0.78
        syn6 = 1.12 if w_count >= 6 else (1.05 if w_count >= 4 else 1.0)
        if ch.get('oneArm'):
            player_dps = (2.0 * (base_dps * (tier_mult * 1.42) + flat * 1.1)) * (1 + dmg_pct / 100.0) * (1 + as_pct / 100.0) * (1 + (crit / 100.0) * 0.65) * 1.62
        elif ch.get('ironHead'):
            player_dps = (60 + w * 22.0 + flat * 3.2 + max_hp * 1.60) * (1 + dmg_pct / 100.0) * (1 + armor * 0.025)
        elif ch.get('pacifist'):
            player_dps = 0.0
        else:
            turret_dps = turrets * (18 + w * 3.5 + (harv * 0.40 if ch.get('engScale') else 0.0))
            wpn_dps = w_count * (base_dps * tier_mult + flat * 1.1) * ch.get('meleeBonus', 1.0)
            player_dps = (wpn_dps + turret_dps) * syn6 * (1 + dmg_pct / 100.0) * (1 + as_pct / 100.0) * (1 + (crit / 100.0) * 0.65)
        player_dps *= (1 + evos * 0.14) * (1 + mech_items * 0.045)

        enemy_hp_load = spawn_rate * wave_sec * (16.5 * hp_scale) * threat_mult
        if w in (10, 15, 20):
            enemy_hp_load += (420 * hp_scale) * (1.40 if (w == 20 and diff.get('dualBoss')) else 1.10)

        skill_roll = rng.gauss(1.0, 0.22)
        if ch.get('pacifist'):
            eff_ratio = max(0.28, (0.67 + (dodge - 14) * 0.008) * skill_roll)
        else:
            clear_ratio = player_dps * wave_sec / max(1.0, enemy_hp_load)
            eff_ratio = max(0.25, clear_ratio * skill_roll)

        armor_mit = 15.0 / (15.0 + max(0, armor))
        dodge_mit = 1.0 - min(0.60, dodge / 100.0)
        raw_hit = (3 + w * 1.1) * diff['dmgMult'] * ease * (1.06 if w >= 6 else 1.0) * (0.94 if w == 20 else 1.0)
        # Early waves (W1-6) gentler contact rate so players reach build formation (avg death wave >= 8)
        early_hit_ease = (0.55 + 0.075 * (w - 1)) if w <= 6 else (1.0 + max(0, w - 10) * 0.015)
        expected_hits = max(0.35, (wave_sec / 6.2) * (1.18 / eff_ratio) * (0.97 + diff['id'] * 0.08) * early_hit_ease)
        dmg_taken = expected_hits * raw_hit * armor_mit * dodge_mit
        if ch.get('selfRisk'):
            dmg_taken *= (1.0 + ch['selfRisk'])

        sustain = max_hp * 0.20 + (ls / 100.0) * (wave_sec * 0.30) + (3.2 if ch.get('orchard') else 0.0) + (max_hp * 0.19 if ch.get('pacifist') else 0.0)
        if scarecrow and dmg_taken >= max_hp + sustain:
            scarecrow = False
            dmg_taken *= 0.78
        if dmg_taken > max_hp + sustain:
            return {'cleared': False, 'death_wave': w, 'tag': ch['tag']}

        w1_bonus = 1.20 if w == 1 else 1.0
        char_econ = 1.52 if ch.get('loud') else (1.28 if ch.get('pacifist') else (1.12 if ch.get('critMat') else (0.94 if ch.get('orchard') else 1.0)))
        wave_mats = int((26 + w * 9.5) * diff['matMult'] * (1.08 if w >= 6 else 1.0) * w1_bonus * char_econ) + harv
        mats += wave_mats
        harv = int(round(harv * 1.05))

        if not ch.get('sprout'):
            max_hp += rng.choice([2, 3, 4]) * ch.get('hpScale', 1.0)
            if ch.get('orchard') and w <= 16:
                max_hp += 1.4  # Orchard fruit passive (+1 maxHp per 3 fruits, cap +25)
            if ch.get('pacifist'):
                dodge = min(60, dodge + 1.3); armor += 0.8

        if w_count < max_w and mats >= 16 + w * 2:
            w_count += 1
            mats -= 16 + w * 2
            if w <= 2 and w_count < max_w and mats >= 16 + w * 2:
                w_count += 1
                mats -= 16 + w * 2

        it_mult = 1.38 if ch.get('sprout') else 1.0
        spend_steps = max(1, mats // max(17, 15 + w * 2))
        for _ in range(min(4, spend_steps)):
            roll = rng.random()
            if max_w > 0 and roll < 0.30 and avg_tier < 3.0:
                avg_tier = min(3.0, avg_tier + (0.36 if ch.get('oneArm') else 0.25))
            elif roll < 0.56:
                dmg_pct += 8 * it_mult; as_pct += 6 * it_mult
            elif roll < 0.78:
                max_hp += 4 * it_mult * ch.get('hpScale', 1.0); armor += 1.0 * it_mult; dodge = min(60, dodge + 2 * it_mult)
            else:
                crit += 4 * it_mult; ls += 2 * it_mult
        if w >= 3 and mech_items < 4 and rng.random() < 0.34:
            mech_items += 1
            if not scarecrow and w >= 8 and rng.random() < 0.25:
                scarecrow = True
        if max_w > 0 and w >= 10 and avg_tier >= 2.2 and evos < 2 and rng.random() < 0.30:
            evos += 1
        mats = int(mats * 0.25)

    return {'cleared': True, 'death_wave': 20, 'tag': ch['tag']}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--runs', type=int, default=24, help='Runs per (char, danger) cell (15x6x24 = 2160)')
    ap.add_argument('--out', default='docs/v2_build/balance_sim_s3.json')
    a = ap.parse_args()

    by_danger = {}
    by_char_d1 = {}
    by_tag_d1 = {}
    all_dw = []
    tot_runs = 0
    for ci, ch in enumerate(CHARACTERS):
        for di, diff in enumerate(DANGERS):
            dr = by_danger.setdefault(diff['name'], {'clear': 0, 'n': 0, 'dw': []})
            for r in range(a.runs):
                seed = 20261204 + ci * 10000 + di * 1000 + r
                res = sim_run(ch, diff, seed)
                tot_runs += 1
                dr['n'] += 1
                if res['cleared']:
                    dr['clear'] += 1
                else:
                    dr['dw'].append(res['death_wave'])
                    all_dw.append(res['death_wave'])
                if diff['id'] == 1:
                    cr = by_char_d1.setdefault(ch['id'], {'name': ch['name'], 'clear': 0, 'n': 0})
                    cr['n'] += 1
                    if res['cleared']:
                        cr['clear'] += 1
                    tr = by_tag_d1.setdefault(ch['tag'], {'clear': 0, 'n': 0})
                    tr['n'] += 1
                    if res['cleared']:
                        tr['clear'] += 1

    avg_dw = round(sum(all_dw) / max(1, len(all_dw)), 2)
    d_rates = {k: round(v['clear'] * 100.0 / v['n'], 2) for k, v in by_danger.items()}
    c_rates = {k: round(v['clear'] * 100.0 / v['n'], 2) for k, v in by_char_d1.items()}
    t_rates = {k: round(v['clear'] * 100.0 / v['n'], 2) for k, v in by_tag_d1.items()}
    avg_tag = sum(t_rates.values()) / max(1, len(t_rates))
    max_tag_ratio = round(max(t_rates.values()) / max(0.01, avg_tag), 2)

    checks = {
        'avg_death_wave_ge_8': avg_dw >= 8.0,
        'd1_win_45_55': 45.0 <= d_rates['危险1'] <= 55.0,
        'd3_win_10_20': 10.0 <= d_rates['危险3'] <= 20.0,
        'd5_win_1_5': 1.0 <= d_rates['危险5'] <= 5.0,
        'all_chars_d1_35_65': all(35.0 <= v <= 65.0 for v in c_rates.values()),
        'no_tag_gt_1_5x': max_tag_ratio <= 1.5,
    }
    report = {
        'total_runs': tot_runs,
        'avg_death_wave': avg_dw,
        'danger_win_rates_pct': d_rates,
        'char_d1_win_rates_pct': c_rates,
        'tag_d1_win_rates_pct': t_rates,
        'max_tag_ratio': max_tag_ratio,
        'checks': checks,
        'all_pass': all(checks.values()),
    }
    out_p = ROOT / a.out
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report['all_pass']:
        sys.exit(1)


if __name__ == '__main__':
    main()
