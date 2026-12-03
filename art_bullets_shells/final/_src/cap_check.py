import sys, json, pathlib
sys.path.insert(0, '/workspace/share/uploaded_game/tools')
from roomcap_common import launch, sync_playwright, boot
OUT = pathlib.Path('/tmp/final_check'); OUT.mkdir(exist_ok=True)
NAMES = ["bullet_smg", "bullet_smg_t3", "bullet_pistol", "bullet_pistol_t3", "bullet_shotgun", "bullet_shotgun_t3", "bullet_watch", "bullet_watch_t3", "bullet_rocket_f1", "bullet_rocket_f2", "bullet_rocket_t3_f1", "bullet_rocket_t3_f2", "bullet_laser_t1", "bullet_laser_t2", "bullet_laser_t3", "bullet_turret", "bullet_turret_cyan", "ebullet_spitter", "ebullet_sniper", "ebullet_inferno", "ebullet_boss", "ebullet_boss_final", "shell_smg", "shell_pistol", "shell_shotgun"]
NB = r"""(()=>{const N=%s;const img={};for(const n of N){const i=new Image();i.src='/_bs/'+n+'@2x.png';img[n]=i;}
function put(ctx,n,ox){const i=img[n];if(!i||!i.complete||!i.naturalWidth)return false;ctx.drawImage(i,-i.naturalWidth/4+(ox||0),-i.naturalHeight/4,i.naturalWidth/2,i.naturalHeight/2);return true;}
window.__NB={img,
 drawP(ctx,b){const t=(b.tier||1);
   if(b.isLaser)return put(ctx,'bullet_laser_t'+Math.min(3,t),-5);
   if(b.wid==='rocket'){return put(ctx,'bullet_rocket'+(t>=3?'_t3':'')+'_f'+(((performance.now()/83)|0)%%2+1));}
   if(b.wid){return put(ctx,'bullet_'+b.wid+(t>=3?'_t3':''));}
   if(b.cb1Turret)return put(ctx,b.color==='#22d3ee'?'bullet_turret_cyan':'bullet_turret');
   return false;},
 drawE(ctx,eb){const sp=Math.hypot(eb.vx,eb.vy);let k;
   if(eb.radius<=6.01)k=sp>300?'sniper':'spitter';else if(eb.radius<7.2)k='boss';else k=sp>250?'inferno':'boss_final';
   if(k==='sniper')ctx.rotate(Math.atan2(eb.vy,eb.vx));
   return put(ctx,'ebullet_'+k);}};})();""" % json.dumps(NAMES)
SEED = "(()=>{let s=12345>>>0;window.__reseed=(v)=>{s=v>>>0;};Math.random=function(){s=(s+0x6D2B79F5)>>>0;let t=s;t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};})();"
SCENE = r"""([weps, shooters, targets]) => {
  const D = window.__dbg; D.startWave(3); const G = D.game;
  G.waveTime = 9999; G.waveMaxTime = 9999; G.spawnTimer = 1e9; G.spawns.length = 0; G.enemies.length = 0; G.trees.length = 0;
  if (G.energyStones) G.energyStones.length = 0; G.weapons.length = 0;
  for (const [id, t] of weps) G.weapons.push(D.createWeaponInstance(id, t));
  for (const [x, y] of targets) D.materializeEnemy({ kind: 'shielder', x, y });
  for (const [k, x, y] of shooters) D.materializeEnemy({ kind: k, x, y });
  const fixed = G.enemies.map(e => [e.x, e.y]);
  window.__SIM = (dt) => {
    const p = G.player; p.x = 0; p.y = 0; p.vx = 0; p.vy = 0; p.invuln = 99; G.xpNeeded = 1e12; G.waveTime = 9999; G.spawnTimer = 1e9;
    G.camera.x = 0; G.camera.y = 0;
    G.enemies.forEach((e, i) => { if (fixed[i]) { e.x = fixed[i][0]; e.y = fixed[i][1]; } e.speed = 0; e.vx = 0; e.vy = 0; e.maxHp = 1e9; e.hp = 1e9; e.spawnAnim = 0; if (e.kind === 'shielder') e.aiTimer = 9; });
    for (const w of G.weapons) { if (w.cd > 0.12) w.cd = 0.12; }
  };
}"""
SCENES = {
  'a_t1': dict(weps=[['smg',1],['pistol',1],['shotgun',1],['laser',1],['watch',1]], shooters=[], targets=[[210,-50],[235,30],[205,110],[-215,-40],[-235,40],[-205,115]]),
  'b_t3': dict(weps=[['smg',3],['pistol',3],['shotgun',3],['laser',3],['watch',3]], shooters=[], targets=[[210,-50],[235,30],[205,110],[-215,-40],[-235,40],[-205,115]]),
  'e_rocket': dict(weps=[['rocket',1]], shooters=[], targets=[[300,-30],[-290,30]]),
  'c_enemy': dict(weps=[['smg',1],['pistol',1]], shooters=[['spitter',-250,-80],['sniper',260,-150],['inferno',-210,140],['boss_mid',240,110]], targets=[]),
  'd_boss_final': dict(weps=[['smg',2],['shotgun',2]], shooters=[['boss_final',90,-120],['spitter',-230,90]], targets=[[200,40]]),
}
def run(side, port):
    with sync_playwright() as pw:
        b = launch(pw)
        for sc, cfg in SCENES.items():
            if len(sys.argv) > 3 and sc not in sys.argv[3].split(','): continue
            ctx = b.new_context(viewport={'width': 1280, 'height': 720}, device_scale_factor=2)
            ctx.add_init_script("try{localStorage.setItem('tudou_agent_guide_seen_v1','1')}catch(e){}"); ctx.add_init_script(SEED)
            if side == 'new': ctx.add_init_script(NB)
            pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.clock.install(); boot(pg, f'http://127.0.0.1:{port}/index.html')
            pg.evaluate("() => window.__reseed(777)")
            pg.evaluate(SCENE, [cfg['weps'], cfg['shooters'], cfg['targets']])
            pg.wait_for_timeout(1000)
            pg.clock.pause_at(pg.evaluate("Date.now()") + 500); pg.clock.run_for(600)
            d = OUT / side / sc; d.mkdir(parents=True, exist_ok=True)
            for i in range(90):
                pg.clock.run_for(33)
                if i >= (4 if sc == 'e_rocket' else 20) and i % 2 == 0: pg.screenshot(path=str(d / f'{i:03d}.png'), clip={'x': 240, 'y': 130, 'width': 800, 'height': 460})
            print(side, sc, errs[:3], flush=True); ctx.close()
        b.close()
run(sys.argv[1], sys.argv[2])
