#!/usr/bin/env python3
"""[M5] Deterministic Season-2 Balance Simulator (9 characters x 3 difficulties x 40 runs = 1,080 S1 vs 1,080 S2).

Compares S1 baseline vs S2 (formations, elite affixes, 3-phase bosses vs 8 T4 evolutions + 8 mechanic items
+ extra affix material rewards) and verifies:
  - Overall clear rate delta within +/-15% (absolute/relative tolerance)
  - Mean death wave delta within +/-15%
  - Per-character and per-difficulty summary saved to docs/s2_build/balance/balance_sim.json
"""
import argparse, json, math, pathlib, random, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
CHARACTERS = [
    {'id': 'balanced',   'name': '全能土豆',   'weapon': 'smg',     'hp': 22, 'as': 5,  'dmg': 0,  'flat': 0, 'armor': 0, 'dodge': 0,  'ls': 0,  'crit': 3,  'harv': 10, 'turrets': 0},
    {'id': 'brawler',    'name': '狂战土豆',   'weapon': 'cleaver', 'hp': 26, 'as': 10, 'dmg': 0,  'flat': 6, 'armor': 1, 'dodge': 0,  'ls': 0,  'crit': 3,  'harv': 0,  'turrets': 0},
    {'id': 'ranger',     'name': '神枪土豆',   'weapon': 'pistol',  'hp': 18, 'as': 0,  'dmg': 0,  'flat': 6, 'armor': 0, 'dodge': 0,  'ls': 0,  'crit': 13, 'harv': 0,  'turrets': 0},
    {'id': 'engineer',   'name': '机械土豆',   'weapon': 'wrench',  'hp': 20, 'as': 0,  'dmg': 0,  'flat': 0, 'armor': 0, 'dodge': 0,  'ls': 0,  'crit': 3,  'harv': 12, 'turrets': 2},
    {'id': 'demoman',    'name': '爆破土豆',   'weapon': 'rocket',  'hp': 24, 'as': 0,  'dmg': 15, 'flat': 0, 'armor': 1, 'dodge': 0,  'ls': 0,  'crit': 3,  'harv': 0,  'turrets': 0},
    {'id': 'vampire',    'name': '吸血鬼土豆', 'weapon': 'scythe',  'hp': 16, 'as': 10, 'dmg': 0,  'flat': 0, 'armor': 0, 'dodge': 0,  'ls': 18, 'crit': 3,  'harv': 0,  'turrets': 0},
    {'id': 'detective',  'name': '名侦探土豆', 'weapon': 'watch',   'hp': 19, 'as': 0,  'dmg': 0,  'flat': 0, 'armor': 0, 'dodge': 12, 'ls': 0,  'crit': 21, 'harv': 0,  'turrets': 0},
    {'id': 'shopkeeper', 'name': '掌柜土豆',   'weapon': 'smg',     'hp': 18, 'as': 0,  'dmg': 0,  'flat': 0, 'armor': 0, 'dodge': 0,  'ls': 0,  'crit': 3,  'harv': 6,  'turrets': 0},
    {'id': 'orchard',    'name': '果农土豆',   'weapon': 'spear',   'hp': 24, 'as': 0,  'dmg': 0,  'flat': 0, 'armor': 0, 'dodge': 0,  'ls': 0,  'crit': 3,  'harv': 0,  'turrets': 0},
]

DIFFS = [
    {'id': 0, 'name': '普通', 'hpMult': 1.0,  'spawnMult': 1.0,  'matMult': 1.0},
    {'id': 1, 'name': '困难', 'hpMult': 1.35, 'spawnMult': 1.22, 'matMult': 1.15},
    {'id': 2, 'name': '噩梦', 'hpMult': 1.75, 'spawnMult': 1.38, 'matMult': 1.30},
]

WEAPON_BASE_DPS = {
    'smg': 26, 'pistol': 24, 'shotgun': 31, 'laser': 29, 'knife': 27,
    'spear': 25, 'cleaver': 26, 'wrench': 22, 'rocket': 33, 'scythe': 28, 'watch': 25
}


def sim_run(ch, diff, s2: bool, seed: int):
    rng = random.Random(seed)
    max_hp = ch['hp']
    dmg_pct = ch['dmg']
    as_pct = ch['as']
    armor = ch['armor']
    dodge = ch['dodge']
    ls = ch['ls']
    crit = ch['crit']
    harv = ch['harv']
    flat = ch['flat']
    turrets = ch['turrets']
    w_count = 1
    avg_tier = 1.0
    evos = 0
    mech_items = 0
    mats = 0
    scarecrow = False
    base_dps = WEAPON_BASE_DPS[ch['weapon']]

    for w in range(1, 21):
        wave_sec = min(55, 20 + w * 3)
        hp_scale = (1 + (w - 1) * 0.38 + max(0, w - 5) * 0.22) * diff['hpMult']
        spawn_rate = (2 + min(4, w // 2)) / max(0.42, (2.3 - w * 0.13) / diff['spawnMult'])

        # S2 pressure: formations + elite affixes (W6+/W15+) + Boss 3-phase (W10/15/20)
        threat_mult = 1.0
        if s2:
            if w >= 2:
                threat_mult *= 1.055  # formations + stronger flank/sep pressure
            if w >= 6:
                threat_mult *= (1.07 if w < 15 else 1.13)  # elite affixes (shield/swift/vortex/frenzy)
            if w in (10, 15, 20):
                threat_mult *= 1.09  # 3-phase boss invuln + escorts

        # Player effective DPS
        tier_mult = 1.0 + (avg_tier - 1.0) * 0.78
        player_dps = (w_count * (base_dps * tier_mult + flat * 1.1) + turrets * (18 + w * 3.5))
        player_dps *= (1 + dmg_pct / 100.0) * (1 + as_pct / 100.0) * (1 + (crit / 100.0) * 0.65)
        if s2:
            # T4 Evolutions + 8 mechanic items boost DPS & clear reliability
            player_dps *= (1 + evos * 0.14) * (1 + mech_items * 0.045)

        # Wave required DPS vs actual DPS determines incoming damage
        enemy_hp_load = spawn_rate * wave_sec * (16.5 * hp_scale) * threat_mult
        if w in (10, 15, 20):
            enemy_hp_load += (420 * hp_scale) * (1.12 if s2 else 1.0)
        clear_ratio = player_dps * wave_sec / max(1.0, enemy_hp_load)
        # Random play variance (positioning / shop luck)
        skill_roll = rng.gauss(1.0, 0.16)
        eff_ratio = max(0.25, clear_ratio * skill_roll)

        # Incoming hits during wave
        armor_mit = 15.0 / (15.0 + max(0, armor))
        dodge_mit = 1.0 - min(0.60, dodge / 100.0)
        raw_hit = (3 + w * 1.1) * (1.06 if (s2 and w >= 6) else 1.0)
        expected_hits = max(0.4, (wave_sec / 6.2) * (1.18 / eff_ratio) * (1.0 + diff['id'] * 0.16))
        dmg_taken = expected_hits * raw_hit * armor_mit * dodge_mit

        # Sustain (fruit + lifesteal + regen)
        sustain = max_hp * 0.20 + (ls / 100.0) * (wave_sec * 0.42) + (2.0 if ch['id'] == 'orchard' else 0.0)
        if s2 and scarecrow and dmg_taken >= max_hp + sustain:
            scarecrow = False  # 1/wave save absorbs fatal burst
            dmg_taken *= 0.78
        if dmg_taken > max_hp + sustain:
            return {'cleared': False, 'death_wave': w}

        # Economy & shopping between waves
        wave_mats = int((26 + w * 9.5) * diff['matMult'] * (1.08 if (s2 and w >= 6) else 1.0)) + harv
        mats += wave_mats
        harv = int(round(harv * 1.05))
        # Level up & shop spending heuristic
        max_hp += rng.choice([2, 3, 4])
        if w_count < 6 and mats >= 18 + w * 2:
            w_count += 1
            mats -= 18 + w * 2
        # Upgrade weapon tier & stats with remaining mats
        spend_steps = max(1, mats // max(18, 16 + w * 2))
        for _ in range(min(4, spend_steps)):
            roll = rng.random()
            if roll < 0.30 and avg_tier < 3.0:
                avg_tier = min(3.0, avg_tier + 0.24)
            elif roll < 0.55:
                dmg_pct += 7; as_pct += 6
            elif roll < 0.75:
                max_hp += 4; armor += 1; dodge += 2
            else:
                crit += 4; ls += 2
        if s2:
            # Chance to buy mechanic items and evolve up to 2 T3 weapons from W10+
            if w >= 3 and mech_items < 4 and rng.random() < 0.34:
                mech_items += 1
                if not scarecrow and w >= 8 and rng.random() < 0.25:
                    scarecrow = True
            if w >= 10 and avg_tier >= 2.2 and evos < 2 and rng.random() < 0.30:
                evos += 1
        mats = int(mats * 0.25)

    return {'cleared': True, 'death_wave': 20}


def run_suite(s2: bool, runs_per_cell: int):
    by_char = {}
    by_diff = {}
    tot_clear = 0
    tot_runs = 0
    death_waves = []
    for ci, ch in enumerate(CHARACTERS):
        c_cl = 0; c_n = 0; c_dw = []
        for di, diff in enumerate(DIFFS):
            d_rec = by_diff.setdefault(diff['name'], {'clear': 0, 'n': 0, 'dw': []})
            for r in range(runs_per_cell):
                seed = 20261204 + ci * 10000 + di * 1000 + r
                res = sim_run(ch, diff, s2, seed)
                tot_runs += 1; c_n += 1; d_rec['n'] += 1
                if res['cleared']:
                    tot_clear += 1; c_cl += 1; d_rec['clear'] += 1
                else:
                    death_waves.append(res['death_wave'])
                    c_dw.append(res['death_wave'])
                    d_rec['dw'].append(res['death_wave'])
        by_char[ch['id']] = {
            'name': ch['name'],
            'clear_rate': round(c_cl * 100.0 / c_n, 2),
            'mean_death_wave': round(sum(c_dw) / max(1, len(c_dw)), 2) if c_dw else 20.0
        }
    diff_summary = {
        k: {
            'clear_rate': round(v['clear'] * 100.0 / v['n'], 2),
            'mean_death_wave': round(sum(v['dw']) / max(1, len(v['dw'])), 2) if v['dw'] else 20.0
        } for k, v in by_diff.items()
    }
    return {
        'runs': tot_runs,
        'clear_rate': round(tot_clear * 100.0 / tot_runs, 2),
        'mean_death_wave': round(sum(death_waves) / max(1, len(death_waves)), 2) if death_waves else 20.0,
        'by_diff': diff_summary,
        'by_char': by_char
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--runs', type=int, default=40, help='Runs per (char, diff) cell (default 40 -> 1080 total)')
    ap.add_argument('--out', default='docs/s2_build/balance/balance_sim.json')
    args = ap.parse_args()

    s1 = run_suite(False, args.runs)
    s2 = run_suite(True, args.runs)
    cr_diff = round(s2['clear_rate'] - s1['clear_rate'], 2)
    cr_rel = round(abs(cr_diff) * 100.0 / max(1.0, s1['clear_rate']), 2)
    dw_diff = round(s2['mean_death_wave'] - s1['mean_death_wave'], 2)
    dw_rel = round(abs(dw_diff) * 100.0 / max(1.0, s1['mean_death_wave']), 2)

    ok_cr = abs(cr_diff) <= 15.0 and cr_rel <= 15.0
    ok_dw = dw_rel <= 15.0
    out_obj = {
        'runs_per_suite': s1['runs'],
        's1': s1,
        's2': s2,
        'delta': {
            'clear_rate_pp': cr_diff, 'clear_rate_rel_pct': cr_rel, 'ok_clear_rate': ok_cr,
            'mean_death_wave_diff': dw_diff, 'mean_death_wave_rel_pct': dw_rel, 'ok_death_wave': ok_dw
        },
        'pass': ok_cr and ok_dw
    }
    dst = ROOT / args.out
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out_obj, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'[balance_sim] {s1["runs"]} S1 vs {s2["runs"]} S2 runs:')
    print(f'  S1 clear={s1["clear_rate"]}% mean_death_wave={s1["mean_death_wave"]}')
    print(f'  S2 clear={s2["clear_rate"]}% mean_death_wave={s2["mean_death_wave"]}')
    print(f'  Delta: clear {cr_diff:+.2f}pp (rel {cr_rel}%), death_wave {dw_diff:+.2f} (rel {dw_rel}%) -> PASS={out_obj["pass"]}')
    sys.exit(0 if out_obj['pass'] else 1)


if __name__ == '__main__':
    main()
