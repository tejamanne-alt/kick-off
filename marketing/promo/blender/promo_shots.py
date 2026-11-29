# The promo video's 3D shots, rendered from the game's own models in the game's toon look (marketing/promo/PLAN.md).
#
#   python3 marketing/promo/blender/promo_shots.py [shot ...] [--landscape] [--res WxH] [--samples 4] [--preview] [--jobs 1]
#       renders each shot (all of them by default) and writes marketing/promo/shots/<orientation>/<shot>.mp4 (an animated
#       shot) or <shot>.png (a still), with <shot>.json beside it: its sound cues (a kick, a coin...) for compose.py, and
#       for a still the screen positions of the people in it. Portrait (1080 x 1920, for Reels and WhatsApp Status) unless
#       --landscape (1920 x 1080). --preview renders small, every 4th frame, 2 samples, into the scratch folder
#       (PROMO_SCRATCH, default /tmp/kickoff_promo) as contact sheets, and leaves the committed shots alone.
#   tools/blender/blenv/bin/python marketing/promo/blender/promo_shots.py -- <shot> <frames dir> [--res WxH] [--samples N]
#       [--frames a:b] [--still N]   (what the driver runs for each shot: Blender as the bpy module)
#
# Nothing here copies the game or the review tools:
#   - the toon look, the people, the ball and the kits come from review/cartoon/render_scenes.py, run up to its
#     "END OF THE SHARED HELPERS" line (the Blender mirror of ToonCharacter.shader that CLAUDE.md keeps in step);
#   - the poses are the game's joint angles as tools/blender/review_poses.py lists them (its table is read, not copied);
#   - Florida's streets are laid out from Assets/_Game/Art/Models/Miami/MiamiDistricts.json, the plan StreetBuilder.Miami
#     builds the game's legs from; Kamakura's market street as tools/blender/preview_street.py lays it out.
# Each shot's length comes from promo.json (its beats at the music's tempo), plus a few frames of handle.
import math, os, sys, json, random, subprocess, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
PROMO = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(PROMO, '..', '..'))
MODELS_DIR = os.path.join(REPO, 'Assets', '_Game', 'Art', 'Models')
BLENDER_PY = os.path.join(REPO, 'tools', 'blender', 'blenv', 'bin', 'python')
SHARED = os.path.join(REPO, 'review', 'cartoon', 'render_scenes.py')
SHARED_MARK = '# ==== END OF THE SHARED HELPERS'
POSE_TABLE = os.path.join(REPO, 'tools', 'blender', 'review_poses.py')
POSE_MARK = '\ndef cells('
EDIT = json.load(open(os.path.join(PROMO, 'promo.json')))
FPS, BPM = EDIT['fps'], EDIT['bpm']
HANDLE = 6                          # frames rendered past each shot's cut, for the dissolves
STILLS = ('cast', 'end')            # shots that are one picture (the edit moves the camera over them)
ANIMATED = ('hook', 'kick', 'dribble', 'chip', 'slide', 'double_jump', 'city_florida', 'city_kamakura')


def shot_frames(sid):
    beats = next(s['beats'] for s in EDIT['shots'] if s['id'] == sid)
    return int(round(beats * 60.0 / BPM * FPS)) + HANDLE


# =====================================================================================================================
# Driver (plain Python): one Blender process per shot, then ffmpeg.
try:
    import bpy  # noqa: F401
except ImportError:
    bpy = None

if bpy is None:
    args = sys.argv[1:]
    def opt(name, default=None):
        return args[args.index(name) + 1] if name in args else default
    flags = {'--res', '--samples', '--jobs'}
    orient = 'landscape' if '--landscape' in args else 'portrait'
    if not os.path.exists(BLENDER_PY):
        raise SystemExit('Blender (the bpy module) is not set up: see tools/blender/README.md, "Installing Blender".')
    shots = [a for i, a in enumerate(args) if not a.startswith('--') and (i == 0 or args[i - 1] not in flags)] or list(ANIMATED + STILLS)
    preview = '--preview' in args
    res = opt('--res', {('portrait', True): '360x640', ('portrait', False): '1080x1920',
                        ('landscape', True): '640x360', ('landscape', False): '1920x1080'}[(orient, preview)])
    samples = opt('--samples', '2' if preview else '4')
    scratch = os.environ.get('PROMO_SCRATCH', '/tmp/kickoff_promo')
    out_dir = os.path.join(scratch, 'preview', orient) if preview else os.path.join(PROMO, 'shots', orient)
    os.makedirs(out_dir, exist_ok=True)

    def run(sid):
        frames = os.path.join(scratch, 'frames', orient, sid + ('_preview' if preview else ''))
        if os.path.isdir(frames) and '--fresh' in args:
            shutil.rmtree(frames)
        os.makedirs(frames, exist_ok=True)
        r_ = res
        w_, h_ = (int(v) for v in res.split('x'))
        if sid == 'cast' and orient == 'portrait':  # the line-up stays wide: the portrait edit pans along it
            r_ = '%dx%d' % (int(h_ * 16 / 9), h_)
        elif sid in STILLS and not preview:         # stills are drawn larger: the edit moves the camera over them
            r_ = '%dx%d' % (int(w_ * 1.25), int(h_ * 1.25))
        cmd = [BLENDER_PY, os.path.abspath(__file__), '--', sid, frames, '--res', r_, '--samples', samples]
        if preview:
            cmd += ['--step', '4']
        log = open(os.path.join(scratch, '%s_%s.log' % (sid, orient)), 'w')
        print('rendering', sid, '->', frames, flush=True)
        r = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT)
        if r.returncode != 0:
            raise SystemExit('%s failed: see %s' % (sid, log.name))
        shutil.copy(os.path.join(frames, 'shot.json'), os.path.join(out_dir, sid + '.json'))
        if sid in STILLS:
            shutil.copy(os.path.join(frames, 'still.png'), os.path.join(out_dir, sid + '.png'))
        elif preview:
            from PIL import Image
            fs = sorted(f for f in os.listdir(frames) if f.startswith('f_'))
            ims = [Image.open(os.path.join(frames, f)) for f in fs]
            w, h = ims[0].size; cols = 6; rows = (len(ims) + cols - 1) // cols
            sheet = Image.new('RGB', (cols * w, rows * h))
            for i, im in enumerate(ims):
                sheet.paste(im, ((i % cols) * w, (i // cols) * h))
            sheet.save(os.path.join(out_dir, sid + '_frames.jpg'), quality=85)
            # and a quarter-rate clip of them, for compose.py --draft
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS / 4.0), '-pattern_type', 'glob', '-i',
                            os.path.join(frames, 'f_*.png'), '-c:v', 'libx264', '-crf', '20', '-pix_fmt', 'yuv420p',
                            os.path.join(out_dir, sid + '.mp4')], check=True)
        else:
            # A visually lossless master (the edit re-encodes it): every frame, at the edit's rate.
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', os.path.join(frames, 'f_%04d.png'),
                            '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
                            os.path.join(out_dir, sid + '.mp4')], check=True)
        print('done', sid, flush=True)

    jobs = int(opt('--jobs', '1'))
    if jobs > 1:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(jobs) as ex:
            list(ex.map(run, shots))
    else:
        for sid in shots:
            run(sid)
    sys.exit(0)


# =====================================================================================================================
# Inside Blender: build one shot and render it.
from mathutils import Vector, Quaternion, Matrix  # noqa: E402

ARGS = sys.argv[sys.argv.index('--') + 1:]          # (not `argv`: render_scenes.py's helpers set their own)
SHOT, FRAMES = ARGS[0], ARGS[1]
def opt(name, default=None):
    return ARGS[ARGS.index(name) + 1] if name in ARGS else default
W, H = (int(v) for v in opt('--res', '1080x1920').split('x'))
SAMPLES = int(opt('--samples', '4'))
PORTRAIT = H > W           # 9:16 for Reels and WhatsApp Status: each camera's angle is then across, not up


def pick(landscape, portrait):
    return portrait if PORTRAIT else landscape

# ---- the shared toon helpers (render_scenes.py above its marker), as if it were run for a scene called 'promo' ----
_src = open(SHARED).read()
if SHARED_MARK not in _src:
    raise SystemExit('%s has lost its "%s" line: promo_shots.py runs everything above it.' % (SHARED, SHARED_MARK))
_argv = sys.argv
sys.argv = [_argv[0], '--', MODELS_DIR, FRAMES, 'promo', str(W), str(H)]
exec(compile(_src[:_src.index(SHARED_MARK)], SHARED, 'exec'))
sys.argv = _argv

# ---- the game's poses, from review_poses.py's table ----
_src = open(POSE_TABLE).read()
if POSE_MARK not in _src:
    raise SystemExit('%s: its pose table no longer ends at "def cells(": update promo_shots.py.' % POSE_TABLE)
_ns = {'__file__': POSE_TABLE, '__name__': 'review_poses'}
exec(compile(_src[:_src.index(POSE_MARK)], POSE_TABLE, 'exec'), _ns)
GAME_POSES = {name: pose for name, pose, _l, _y in _ns['POSES']}
MIRROR = _ns['mirror']
for _k, _v in GAME_POSES.items():
    POSES.setdefault(_k, _v)
RUN = _ns['run_pose']
TUCK = _ns['TUCK']


def pose(name, mirrored=False):
    p = dict(GAME_POSES[name])
    return MIRROR(p) if mirrored else p


def blend(a, b, t):
    """Joint angles between two poses (t 0..1, eased)."""
    t = max(0.0, min(1.0, t)); t = t * t * (3 - 2 * t)
    return {k: a[k] + (b[k] - a[k]) * t for k in a}


def tuck(spin):
    """The double jump's tuck, spun `spin` degrees forward (KidAnimator: the lean carries the turn)."""
    return P(lean=6 + spin, **TUCK)


random.seed(11)
S.render.fps = FPS
EVENTS = []          # (seconds into the shot, sound effect)
NOTES = {}           # anything else compose.py needs (a still's figure positions)


def event(t, sfx, gain_db=0.0):
    EVENTS.append({'at': round(t, 3), 'sfx': sfx, 'gain_db': gain_db})


def lin(c):
    return tuple(((v / 12.92) if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c[:3])


# ---------------------------------------------------------------- the world: sky for the camera, black for the lighting
def sky(horizon=(0.42, 0.66, 0.88), zenith=(0.16, 0.38, 0.72)):
    """The camera sees a sky gradient; nothing is lit by it (the toon materials take only the sun, as in render_scenes)."""
    w = bpy.data.worlds.new('sky'); S.world = w; w.use_nodes = True
    nt = w.node_tree; bg = nt.nodes['Background']
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = lin(horizon) + (1,)
    ramp.color_ramp.elements[1].position = 0.85; ramp.color_ramp.elements[1].color = lin(zenith) + (1,)
    nt.links.new(tc.outputs['Generated'], sep.inputs[0]); nt.links.new(sep.outputs['Z'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bg.inputs['Color']); bg.inputs['Strength'].default_value = 1.0
    black = nt.nodes.new('ShaderNodeBackground'); black.inputs['Color'].default_value = (0, 0, 0, 1)
    lp = nt.nodes.new('ShaderNodeLightPath'); mix = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Camera Ray'], mix.inputs['Fac'])
    nt.links.new(black.outputs['Background'], mix.inputs[1]); nt.links.new(bg.outputs['Background'], mix.inputs[2])
    nt.links.new(mix.outputs['Shader'], nt.nodes['World Output'].inputs['Surface'])
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); S.collection.objects.link(sun)
    sun.data.energy = math.pi; sun.data.angle = math.radians(1.5)
    sun.rotation_euler = (-SUNDIR).to_track_quat('-Z', 'Y').to_euler()


def clouds(spots):
    for c in spots:
        cloud(c[:3], c[3])


def haze(colour=(0.34, 0.54, 0.75), start=50.0, end=700.0, k=0.45):
    """DtsHaze, as tools/blender/preview_street.py adds it: toward the haze colour with distance, eased out."""
    hz = lin(colour) + (1,)
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        t = m.node_tree
        outn = next((n for n in t.nodes if n.type == 'OUTPUT_MATERIAL'), None)
        if outn is None or not outn.inputs['Surface'].is_linked:
            continue
        shader = outn.inputs['Surface'].links[0].from_socket
        camd = t.nodes.new('ShaderNodeCameraData')
        mr = t.nodes.new('ShaderNodeMapRange')
        mr.inputs['From Min'].default_value = start; mr.inputs['From Max'].default_value = end
        inv = t.nodes.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
        sq = t.nodes.new('ShaderNodeMath'); sq.operation = 'POWER'; sq.inputs[1].default_value = 2.0
        ease = t.nodes.new('ShaderNodeMath'); ease.operation = 'SUBTRACT'; ease.inputs[0].default_value = 1.0
        km = t.nodes.new('ShaderNodeMath'); km.operation = 'MULTIPLY'; km.inputs[1].default_value = k
        em = t.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = hz
        mix = t.nodes.new('ShaderNodeMixShader')
        t.links.new(camd.outputs['View Distance'], mr.inputs['Value'])
        t.links.new(mr.outputs['Result'], inv.inputs[1]); t.links.new(inv.outputs[0], sq.inputs[0])
        t.links.new(sq.outputs[0], ease.inputs[1]); t.links.new(ease.outputs[0], km.inputs[0])
        t.links.new(km.outputs[0], mix.inputs['Fac'])
        t.links.new(shader, mix.inputs[1]); t.links.new(em.outputs['Emission'], mix.inputs[2])
        t.links.new(mix.outputs['Shader'], outn.inputs['Surface'])


# ---------------------------------------------------------------- the kits: each model imported once, then instanced
LIB = {}


def model(kitname, name):
    key = (kitname, name)
    if key in LIB:
        return LIB[key]
    path = os.path.join(MODELS, kitname, name + '.fbx')
    if not os.path.exists(path):
        print('promo: no model', path)
        LIB[key] = None
        return None
    objs = import_fbx(path)
    cel = kitname in CELS and (CELS[kitname] is None or name in CELS[kitname])
    mat = kit_material(kitname, cel)
    col = bpy.data.collections.new('%s.%s' % (kitname, name))
    for o in objs:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
        if o.type == 'MESH':
            o.data.materials.clear(); o.data.materials.append(mat)
    LIB[key] = col
    return col


def put(kitname, name, x, z, yaw=0.0, scale=1.0, y=0.0):
    """A kit model at game position (x along the street, y up, z away from the camera), turned yaw degrees as Unity
    turns it (clockwise from above), as StreetBuilder places them."""
    col = model(kitname, name)
    if col is None:
        return None
    e = bpy.data.objects.new(name, None)
    e.instance_type = 'COLLECTION'; e.instance_collection = col
    e.location = (x, z, y); e.rotation_euler = (0, 0, -math.radians(yaw)); e.scale = (scale,) * 3
    S.collection.objects.link(e)
    return e


SIZES = {}


def width(kitname, name):
    if kitname not in SIZES:
        SIZES[kitname] = json.load(open(os.path.join(MODELS, kitname, kitname + '.json')))['models']
    return SIZES[kitname].get(name, {}).get('size', [4, 4, 4])[0]


def gbox(x0, x1, y0, y1, z0, z1, colour, name='g', linear=False):
    """A box in game coordinates, in a flat toon colour (sRGB unless linear)."""
    c = colour if linear else lin(colour)
    me = bpy.data.meshes.new(name)
    v = [(x, z, y) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me.from_pydata(v, [], f)
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    me.materials.append(plain('c%.3f_%.3f_%.3f' % c, c))
    o = bpy.data.objects.new(name, me); S.collection.objects.link(o)
    return o


# ---------------------------------------------------------------- Florida: a leg of the game's plan
SURF = {'Asphalt': (.5, .5, .52), 'Paving': (.8, .78, .74), 'Kerb': (.86, .86, .84), 'Concrete': (.76, .75, .72),
        'Cobbles': (.62, .57, .52), 'Sand': (.92, .84, .66), 'Gravel': (.76, .68, .56), 'Grass': (.52, .62, .32), 'Sea': (.3, .6, .7)}
PATH, PROP = 1.5, 1.85


def tint(rgb, surface):
    f = SURF.get(surface, (1, 1, 1))
    return tuple(min(1.0, a * b * 1.18) for a, b in zip(rgb, f))


def miami(leg, x0, x1, gaps=()):
    """One of Florida's legs between x0 and x1 (tools/blender/preview_street.py's miami(), with toon colours): the ground
    strips, the water, the land, the built shapes and every model of the plan. gaps: (a, b) stretches where the walking
    strip is cut (a gap to jump), with water below."""
    plan = json.load(open(os.path.join(MODELS, 'Miami', 'MiamiDistricts.json')))['legs'][leg]
    kind = plan['strips']
    A, B_ = x0 - 300, x1 + 300

    def strip(z0, z1, rgb, surface, top=0.0):
        cuts = [(a, b) for a, b in gaps if z1 > -1.5 + 1e-3]
        xs = [A] + [v for g in sorted(cuts) for v in g] + [B_]
        for i in range(0, len(xs), 2):
            gbox(xs[i], xs[i + 1], top - 0.2, top, z0, z1, tint(rgb, surface), 'strip')

    pave, conc, asph, kerb, grass = (.86, .85, .82), (.82, .81, .78), (.42, .43, .45), (.9, .9, .88), (.5, .64, .34)
    if kind in ('street', 'havana'):
        strip(-16.0, -8.3, conc, 'Concrete'); strip(-8.3, -8.1, kerb, 'Kerb')
        strip(-8.1, -1.7, asph, 'Asphalt', -0.14); strip(-1.7, -1.5, kerb, 'Kerb')
        strip(-1.5, PATH, conc, 'Concrete'); strip(PATH, PROP + 0.6, conc, 'Concrete')
        strip(PROP + 0.6, plan.get('back', 90.0), grass if kind == 'havana' else conc, 'Grass' if kind == 'havana' else 'Concrete')
        for zl in (-2.0, -7.8):
            gbox(A, B_, -0.14, -0.128, zl - .06, zl + .06, (.95, .95, .93), 'line')
        for xl in range(int(x0) - 60, int(x1) + 60, 6):
            gbox(xl, xl + 3, -0.14, -0.128, -4.96, -4.84, (.98, .82, .25), 'dash')
    elif kind == 'promenade':
        strip(-16.0, -1.5, grass, 'Grass'); strip(-1.5, PATH, pave, 'Paving')
        strip(PATH, plan.get('water', {}).get('z', 4.6), pave, 'Paving')
    else:
        strip(-16.0, -1.5, grass, 'Grass'); strip(-1.5, PATH, pave, 'Paving')
        strip(PATH, plan.get('water', {}).get('z', 90.0), grass, 'Grass')
    # a channel of water across the walk, its stone sides below the ground's edge; on a promenade it runs from the river
    river = plan.get('water', {}).get('z') if kind == 'promenade' else None
    zc = river if river else PROP + 0.6
    for a, b in gaps:
        gbox(a, b, -0.75, -0.55, -16, zc + 0.4, (.16, .42, .62), 'gapwater')
        gbox(a - 0.02, a, -1.0, -0.02, -16, zc, (.46, .45, .43), 'gapwall')
        gbox(b, b + 0.02, -1.0, -0.02, -16, zc, (.46, .45, .43), 'gapwall')
        if not river:
            gbox(a, b, -1.0, -0.02, zc, zc + 0.02, (.46, .45, .43), 'gapback')
    w = plan.get('water')
    if w:
        gbox(max(w['from'], A), min(w['to'], B_), w['y'] - 0.1, w['y'], w['z'], w.get('z1', w['z'] + 1200), tint((1, 1, 1), 'Sea'), 'water')
        gbox(max(w['from'], A), min(w['to'], B_), w['y'] - 0.4, 0.0, w['z'] - 0.35, w['z'], (.8, .79, .76), 'seawall')
    for l in plan.get('land', []):
        rgb = conc if l.get('surface', 'Grass') == 'Concrete' else grass
        gbox(max(l['from'], A), min(l['to'], B_), -0.2, 0.0, l['z0'], l['z1'], tint(rgb, l.get('surface', 'Grass')), 'land')
    for bx in plan.get('boxes', []):
        cx, cy, cz = bx['c']; sx, sy, sz = bx['s']
        if bx.get('rz', 0.0) == 0.0:
            gbox(cx - sx / 2, cx + sx / 2, cy - sy / 2, cy + sy / 2, cz - sz / 2, cz + sz / 2, tint(tuple(bx['rgb']), bx.get('surf')), bx['n'])
        else:
            o = gbox(-sx / 2, sx / 2, -sy / 2, sy / 2, -sz / 2, sz / 2, tint(tuple(bx['rgb']), bx.get('surf')), bx['n'])
            o.location = (cx, cz, cy); o.rotation_euler = (0, 0, math.radians(bx['rz']))
    for lb in plan.get('labels', []):
        cu = bpy.data.curves.new('label', 'FONT'); cu.body = lb['t']; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
        cu.size = lb['size'] * 4.8
        o = bpy.data.objects.new('label', cu); S.collection.objects.link(o)
        o.location = (lb['c'][0], lb['c'][2], lb['c'][1]); o.rotation_euler = (math.radians(90), 0, 0)
        c = lin(tuple(lb['rgb'])); o.data.materials.append(plain('c%.3f_%.3f_%.3f' % c, c))
    n = 0
    for it in plan['items']:
        kitname, name, x, z, yaw, scale = it[:6]
        y = it[6] if len(it) > 6 else 0.0
        if (x < x0 - 70 or x > x1 + 70) and z < 100:
            continue
        put(kitname, name, x, z, yaw, scale, y); n += 1
    print('promo: %s, %d models' % (leg, n))


def kamakura_market(x0, x1):
    """Kamakura's market street (tools/blender/preview_street.py's kamakura_market): the shops with noren and lanterns at
    the back of the footpath, nobori banners, drinks machines and a phone in the gaps, scooters; homes, trees and the
    hills behind."""
    rng = random.Random(5)
    A, B_ = x0 - 300, x1 + 300
    gbox(A, B_, -0.26, -0.06, -16.0, -1.5, tint((.62, .6, .58), 'Cobbles'), 'cobbles')
    gbox(A, B_, -0.2, 0.0, -1.5, PROP + 0.6, tint((.86, .85, .83), 'Paving'), 'paving')
    gbox(A, B_, -0.2, 0.0, PROP + 0.6, 90.0, tint((.8, .79, .77), 'Paving'), 'yard')
    gbox(A, B_, -0.25, -0.05, 90.0, 1500.0, tint((.44, .54, .32), 'Grass'), 'fields')
    shops = ['ShopSembeiKM', 'ShopSobaKM', 'ShopWagashiKM', 'ShopSouvenirKM', 'ShopFishKM', 'ShopKissaKM', 'ShopTeaKM', 'ShopSouvenirKM']
    x, i = x0 - 30, 0
    while x < x1 + 30:
        m = shops[i % len(shops)]; i += 1
        w = width('Kamakura', m)
        cx = x + w / 2
        put('Kamakura', m, cx, PROP + 0.6)
        d = rng.random()
        if d < 0.35: put('Kamakura', 'NoboriKM', cx - w / 2 + 0.5, PROP + 0.25, rng.uniform(-10, 10))
        elif d < 0.55: put('KamakuraStreet', rng.choice(['VendingKM', 'VendingKM2']), cx + w / 2 - 0.6, PROP + 0.45)
        elif d < 0.7: put('KamakuraStreet', 'ScooterKM', cx + w / 2 - 0.9, PROP + 0.35, 180)
        x += w
        if rng.random() < 0.28:
            put('KamakuraStreet', 'VendingKM', x + 0.7, PROP + 0.2)
            put('KamakuraStreet', 'PhoneBoothKM' if rng.random() < 0.5 else 'VendingKM2', x + 1.8, PROP + 0.3)
            x += 2.6
    homes = ['HouseTileKM', 'HouseMetalKM', 'HouseOldKM', 'ApartmentKM']
    x = x0 - 40
    while x < x1 + 40:
        put('Kamakura', rng.choice(homes), x, rng.uniform(16, 20))
        if rng.random() < 0.6:
            put('Plants', rng.choice(['CherryBlossom', 'BlackPine', 'Camphor', 'CherryLeaf']), x + rng.uniform(3, 6), rng.uniform(24, 30), rng.uniform(0, 360), rng.uniform(0.9, 1.2))
        x += rng.uniform(9, 13)
    for k in range(-2, 3):
        put('Terrain', 'HillsRolling', x0 + 60 + k * 140, 220, 0, 1.6)
        put('Terrain', 'ForestStrip', x0 + 30 + k * 90, 120, 0, 1.2)


# ---------------------------------------------------------------- the people and the ball, keyed frame by frame
class Kid:
    """A playable kid (render_scenes.person), posed and moved per frame with the game's joint angles. x is the body's
    centre along the street; the lowest point of the body is kept on the ground plus `lift`."""

    def __init__(self, model_name, height, bag, yaw=66.0, depth=0.0):
        self.objs = person(model_name, (0.0, depth, 0.0), yaw, 'idle', height, bag=bag)
        self.rig = [o for o in self.objs if o.type == 'ARMATURE'][0]
        self.body = [o for o in self.objs if o.type == 'MESH' and not o.name.startswith('Bag_') and not o.name.endswith('.ink')]
        self.base = self.rig.location.copy()
        self.h = height
        self.order = sorted(self.rig.pose.bones, key=lambda pb: len(pb.bone.parent_recursive))
        apply_pose(self.rig, POSES['idle'])
        self.sole = self.bone_lowest() - self.mesh_lowest()      # how far the soles lie under the lowest bone end

    def mesh_lowest(self):
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        lo = 1e9
        for o in self.body:
            ev = o.evaluated_get(dg); me = ev.to_mesh(); M = ev.matrix_world
            for i in range(0, len(me.vertices), 3):
                z = (M @ me.vertices[i].co).z
                if z < lo: lo = z
            ev.to_mesh_clear()
        return lo

    def bone_lowest(self):
        """The lowest bone end, by forward kinematics in Python (no scene update, so keying a frame is quick)."""
        rig = self.rig
        Wm = Matrix.LocRotScale(rig.location, rig.rotation_euler, rig.scale)
        mats, lo = {}, 1e9
        for pb in self.order:
            b = pb.bone
            basis = Matrix.Translation(pb.location) @ pb.rotation_quaternion.to_matrix().to_4x4()
            M = (mats[b.parent.name] @ (b.parent.matrix_local.inverted() @ b.matrix_local) if b.parent else b.matrix_local) @ basis
            mats[b.name] = M
            lo = min(lo, (Wm @ M.translation).z, (Wm @ (M @ Vector((0.0, b.length, 0.0)))).z)
        return lo

    def lowest(self):
        return self.bone_lowest() - self.sole

    def key(self, frame, x, p, lift=0.0, ground=0.0):
        apply_pose(self.rig, p)
        self.rig.location = self.base + Vector((x, 0.0, 0.0))
        self.rig.location.z += ground + lift - self.lowest()
        self.rig.keyframe_insert('location', frame=frame)
        for pb in self.rig.pose.bones:
            pb.keyframe_insert('rotation_quaternion', frame=frame)


class Ball:
    R = 0.17     # the game's ball: 34 cm across, a little larger than life

    def __init__(self):
        self.o = ball((0, 0, self.R), r=self.R)
        self.o.rotation_mode = 'XYZ'
        self.roll = 0.0
        self.last = None

    def key(self, frame, x, z=None, depth=0.0, spin=None):
        z = self.R if z is None else max(self.R, z)
        if self.last is not None:
            self.roll += (x - self.last) / self.R
        self.last = x
        self.o.location = (x, depth, z)
        self.o.rotation_euler = (0.4, self.roll if spin is None else spin, 0.2)
        self.o.keyframe_insert('location', frame=frame); self.o.keyframe_insert('rotation_euler', frame=frame)


class Dribble:
    """The run with the ball at the feet (KidAnimator / BallDribble in spirit): strides at the game's rate for the speed,
    a touch with the front foot each stride, the ball running ahead of the kid after a touch and the kid catching up."""

    def __init__(self, kid, speed, stride_freq=1.9):
        self.kid, self.speed = kid, speed
        self.rate = stride_freq * speed * 0.25          # strides per second (KidAnimator.StrideRate at a full run)
        self.touch_prev = None

    def phase(self, t):
        return 2 * math.pi * self.rate * t

    def ball_lead(self, t):
        f = ((self.phase(t) - math.pi / 2) / (2 * math.pi)) % 1.0
        k = self.kid.h / 1.5
        return (0.38 + 0.42 * math.sin(math.pi * f)) * k, f

    def touches(self, t, dt):
        """True when a touch falls between t - dt and t."""
        a = (self.phase(t - dt) - math.pi / 2) / (2 * math.pi)
        b = (self.phase(t) - math.pi / 2) / (2 * math.pi)
        return math.floor(b) > math.floor(a)


# ---------------------------------------------------------------- the camera
def camera(fov=34.0):
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); S.collection.objects.link(cam); S.camera = cam
    # Landscape: the angle is the frame's height. Portrait: the same angle is its width, so the portrait frame holds
    # across what the landscape one holds up and down, and shows more sky and street above and below.
    cam.data.sensor_fit = 'HORIZONTAL' if PORTRAIT else 'VERTICAL'
    set_fov(cam, fov)
    cam.data.clip_start = 0.2; cam.data.clip_end = 4000
    cam.rotation_mode = 'QUATERNION'
    return cam


def set_fov(cam, fov):
    if PORTRAIT: cam.data.angle_x = math.radians(fov)
    else: cam.data.angle_y = math.radians(fov)


def aim(cam, frame, pos, target, fov=None):
    cam.location = Vector(pos)
    cam.rotation_quaternion = (Vector(target) - Vector(pos)).to_track_quat('-Z', 'Y')
    cam.keyframe_insert('location', frame=frame); cam.keyframe_insert('rotation_quaternion', frame=frame)
    if fov is not None:
        set_fov(cam, fov); cam.data.keyframe_insert('lens', frame=frame)


def game_view(cam, frame, kid_x, ahead=1.5, up=1.45, fov=34.0, half=2.6, pitch=4.0):
    """CameraFollow2D's lens and tilt (34 degrees, 4 degrees down), a little closer than the game's framing (2.6 m
    half-height at the gameplay plane, not 3.6; 1.45 m above the feet and 1.5 m ahead, not 1.9 and 2.2), so the kids read
    in a 1080p video. ahead=2.2, up=1.9, half=3.6 is exactly the game's."""
    if PORTRAIT:          # (half: half the frame's width) the kid nearer the middle, a little closer
        ahead, half = 0.35, 1.9
    p = math.radians(pitch); dist = half / math.tan(math.radians(fov / 2))
    focus = Vector((kid_x + ahead, 0.0, up))
    fwd = Vector((0, math.cos(p), -math.sin(p)))
    aim(cam, frame, focus - fwd * dist, focus, fov)


def smooth(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)


# =====================================================================================================================
# The shots. Each builds its place and keys every frame; t is seconds into the shot.
def shot_hook(n):
    """0-4 s: Little Havana in the morning, close and low beside Max as he dribbles along the shops ('LATE FOR SCHOOL?')."""
    sky(); clouds([(40, 180, 42, 12), (90, 220, 55, 16), (5, 160, 30, 9)])
    x0 = 22.0
    miami('FL1-1', x0 - 10, x0 + 40)
    max_ = Kid('BackpackBoy', 1.75, 'KickOff')
    b = Ball(); run = Dribble(max_, 4.6)
    cam = camera(30)
    for f in range(1, n + 1):
        t = (f - 1) / FPS
        x = x0 + run.speed * t
        max_.key(f, x, RUN(run.phase(t)))
        lead, _ = run.ball_lead(t); b.key(f, x + lead)
        if f > 1 and run.touches(t, 1 / FPS): event(t, 'Touch', -8)
        # the camera runs alongside, a little ahead, easing in from closer still
        k = smooth(t / 3.5)
        aim(cam, f, (x + 2.6 - 0.5 * k, -5.3 - 0.8 * k, 0.9 + 0.15 * k), (x + 0.15, 0.0, pick(1.22, 0.85) + 0.05 * k))
    haze()


def shot_kick(n):
    """4-8 s: further along, Max kicks the ball sky-high toward the camera. It sails up and out of the top of the frame
    as the camera tilts up to the rooftops, the palms and the clouds (the logo lands on that sky)."""
    x0 = 58.0
    sky(); clouds([(x0 + 4, 75, 30, 8), (x0 + 20, 58, 24, 6), (x0 - 8, 100, 40, 11), (x0 + 30, 120, 46, 13), (x0 + 12, 150, 60, 16)])
    miami('FL1-1', x0 - 10, x0 + 45)
    max_ = Kid('BackpackBoy', 1.75, 'KickOff')
    b = Ball(); run = Dribble(max_, 4.6)
    cam = camera(32)
    t_kick = 1.35                 # contact
    wind = 0.16
    launch = None
    bx = x0
    for f in range(1, n + 1):
        t = (f - 1) / FPS
        if t < t_kick - wind:
            x = x0 + run.speed * t
            max_.key(f, x, RUN(run.phase(t)))
            lead, _ = run.ball_lead(t)
            bx = x + lead
            b.key(f, bx)
        else:
            # slow into the kick: the plant step, the wind-up, the swing through, then arms up as it soars
            tk = t - (t_kick - wind)
            x_at = x0 + run.speed * (t_kick - wind)
            x = x_at + run.speed * 0.55 * min(tk, 0.25) + 0.9 * max(0.0, tk - 0.25)
            if t < t_kick:
                p = blend(RUN(run.phase(t_kick - wind)), pose('kick_windup'), tk / wind)
            elif t < t_kick + 0.12:
                p = blend(pose('kick_windup'), pose('kick_contact'), (t - t_kick) / 0.12 * 1.6)
            else:
                p = blend(pose('kick_contact'), pose('celebrate_air'), (t - t_kick - 0.3) / 0.45)
            max_.key(f, x, p, lift=0.1 * math.sin(min(1.0, max(0.0, (t - t_kick - 0.3) / 0.6)) * math.pi))
            if launch is None and t >= t_kick:
                launch = (t, bx)
                event(t, 'Kick')
            if launch is None:
                bx = max(bx - 0.02, x + 0.55); b.key(f, bx)
            else:
                # up, a little ahead and toward the camera: it passes over the lens, big, out of the top of the frame
                ts = t - launch[0]
                b.key(f, launch[1] + 3.0 * ts, 0.17 + 10.5 * ts - 4.9 * ts * ts, depth=-3.2 * ts, spin=ts * 25)
        # the camera: a medium shot beside him, then a tilt up (to about 30 degrees) to the sky over the street
        if launch is None:
            aim(cam, f, (x + 1.5, -6.0, 1.45), (x + 0.5, 0.0, pick(1.1, 0.8)))
        else:
            ts = t - launch[0]
            u = smooth(ts / 1.1)
            xs = launch[1] - 0.05
            pos = Vector((xs + 1.0, -6.0 - 0.6 * u, 1.45 + 0.5 * u))
            low = Vector((xs + 0.5, 0.0, pick(1.1, 0.8)))
            high = pos + Vector((0.25, math.cos(math.radians(30)), math.sin(math.radians(30)))) * 10.0
            aim(cam, f, pos, low.lerp(high, u))
    haze()


def action_place(leg, x0, gaps=()):
    sky(); clouds([(x0 + 10, 170, 40, 11), (x0 + 60, 210, 58, 15), (x0 - 30, 190, 50, 13)])
    miami(leg, x0 - 15, x0 + 30, gaps)


def shot_dribble(n):
    """Mia dribbles along the Underline's pink houses and murals, picking up a row of coins (the game's camera)."""
    x0 = 20.0
    action_place('FL3-1', x0)
    mia = Kid('PrimaryGirl', 1.27, 'DenimBow')
    b = Ball(); run = Dribble(mia, 5.2, 2.3)
    cam = camera()
    coins = []
    for i in range(6):
        cx = x0 + 5.0 + i * 0.85
        objs = kit('Animals', 'Coin', (cx, 0.0, 0.38 + 0.18 * math.sin(i * 0.9)), anchor='centre')
        roots = [o for o in objs if o.parent is None]
        coins.append({'x': cx, 'roots': roots, 'scale': [tuple(r.scale) for r in roots], 'got': None})
    for f in range(1, n + 1):
        t = (f - 1) / FPS
        x = x0 + run.speed * t
        mia.key(f, x, RUN(run.phase(t)))
        lead, _ = run.ball_lead(t); b.key(f, x + lead)
        if f > 1 and run.touches(t, 1 / FPS): event(t, 'Touch', -8)
        for c in coins:
            if c['got'] is None and x + 0.25 >= c['x']:
                c['got'] = f; event(t, 'Coin', -3)
            # spinning; when picked up, a quick swell and gone
            k = 1.0 if c['got'] is None else (1.0 + 0.35 * (f - c['got'])) if f - c['got'] < 2 else max(0.0, 1.35 - 0.6 * (f - c['got'] - 1))
            for r, s0 in zip(c['roots'], c['scale']):
                r.scale = tuple(v * k for v in s0)
                r.rotation_euler.z = t * 4.0
                r.keyframe_insert('scale', frame=f); r.keyframe_insert('rotation_euler', frame=f)
        game_view(cam, f, x)
    haze()


def shot_chip(n):
    """Hana chips the ball over a barricade on Brickell Avenue and hops over after it (the game's camera)."""
    x0 = 37.0
    action_place('FL1-2', x0)
    wall_x = x0 + 6.0
    put('Miami', 'BarricadeMIA', wall_x, 0.0, 0)        # side on: its striped face along the street
    hana = Kid('Girl', 1.65, 'GoldenTrail')
    b = Ball(); run = Dribble(hana, 5.4, 1.9)
    cam = camera()
    t_chip, t_jump = 0.55, 0.78
    air = 0.62
    chip = None
    for f in range(1, n + 1):
        t = (f - 1) / FPS
        x = x0 + run.speed * t
        lift = 0.0
        if t < t_chip - 0.12:
            p = RUN(run.phase(t))
        elif t < t_chip + 0.1:
            p = blend(pose('kick_windup'), pose('kick_contact'), (t - (t_chip - 0.12)) / 0.2)
        elif t < t_jump:
            p = blend(pose('kick_contact'), pose('jump_rise'), (t - t_chip - 0.1) / (t_jump - t_chip - 0.1))
        elif t < t_jump + air:
            u = (t - t_jump) / air
            lift = 4 * 1.45 * u * (1 - u)
            p = blend(pose('jump_rise'), pose('jump_fall'), u * 1.3)
            if f > 1 and (t - 1 / FPS) < t_jump: event(t, 'Jump', -2)
        elif t < t_jump + air + 0.14:
            p = blend(pose('landing'), RUN(run.phase(t)), (t - t_jump - air) / 0.14)
            if (t - 1 / FPS) < t_jump + air: event(t, 'Land', -4)
        else:
            p = RUN(run.phase(t))
        hana.key(f, x, p, lift)
        if t < t_chip:
            lead, _ = run.ball_lead(t); b.key(f, x + lead)
            bx_last = x + lead
        else:
            if chip is None:
                chip = (t, bx_last); event(t, 'Kick', -2)
            ts = t - chip[0]
            fly = 1.25
            if ts < fly:
                b.key(f, chip[1] + 6.4 * ts, 0.17 + 7.0 * ts - 0.5 * 9.81 * ts * ts * 1.13)
            else:
                # bounce once, then roll on ahead of her
                tb = ts - fly
                bz = 0.17 + max(0.0, 2.2 * tb - 0.5 * 9.81 * tb * tb)
                b.key(f, chip[1] + 6.4 * fly + 5.6 * tb, bz)
                if f > 1 and (ts - 1 / FPS) < fly: event(t, 'Bounce', -6)
        game_view(cam, f, x)
    haze()


def shot_slide(n):
    """Kai slides under a boom barrier on the bayfront promenade, the ball rolling under ahead of him (the game's camera)."""
    x0 = 30.0
    action_place('FL1-3', x0)
    arm_x = x0 + 5.8
    put('Miami', 'BoomBarrierMIA', arm_x, 0.0, 0)
    kai = Kid('PrimaryBoy', 1.30, 'RaceCar')
    b = Ball(); run = Dribble(kai, 5.4, 2.3)
    cam = camera()
    t_in, t_out = 0.55, 1.2
    slid = False
    for f in range(1, n + 1):
        t = (f - 1) / FPS
        # the slide keeps its speed (KidController's slide boost), then he springs up
        x = x0 + run.speed * t
        if t < t_in:
            p = RUN(run.phase(t))
        elif t < t_in + 0.12:
            p = blend(RUN(run.phase(t_in)), pose('slide_lunge'), (t - t_in) / 0.12)
            if not slid: slid = True; event(t, 'Slide', -2)
        elif t < t_out:
            p = blend(pose('slide_lunge'), pose('slide'), (t - t_in - 0.12) / 0.15)
        elif t < t_out + 0.2:
            p = blend(pose('slide'), RUN(run.phase(t)), (t - t_out) / 0.2)
            if (t - 1 / FPS) < t_out: event(t, 'GetUp', -6)
        else:
            p = RUN(run.phase(t))
        kai.key(f, x, p)
        lead, _ = run.ball_lead(t)
        b.key(f, x + (lead if t < t_in else 0.9 + 0.2 * smooth((t - t_in) / 0.3)))
        game_view(cam, f, x)
    haze()


def shot_double_jump(n):
    """Leo leaps a gap in the Riverwalk: the chip across, the jump, the double jump's tuck spin, the landing
    (the game's camera)."""
    x0 = 24.0
    gap = (x0 + 6.2, x0 + 9.8)
    action_place('FL2-2', x0, gaps=[gap])
    leo = Kid('PrimaryBoy2', 1.32, 'KickOff')
    b = Ball(); run = Dribble(leo, 5.2, 2.3)
    cam = camera()
    t_chip, t_jump, t_dbl, t_land = 0.42, 0.75, 1.05, 1.62
    chip = None
    for f in range(1, n + 1):
        t = (f - 1) / FPS
        x = x0 + run.speed * t
        lift = 0.0
        if t < t_chip - 0.1:
            p = RUN(run.phase(t))
        elif t < t_jump:
            p = blend(pose('kick_contact'), pose('launch'), (t - t_chip) / (t_jump - t_chip))
        elif t < t_land:
            u = (t - t_jump) / (t_land - t_jump)
            # two arcs: the jump, and the double jump's higher one from its top
            if t < t_dbl:
                v = (t - t_jump) / (t_dbl - t_jump)
                lift = 1.3 * math.sin(v * math.pi / 2)
                p = blend(pose('launch'), pose('jump_rise'), v)
                if (t - 1 / FPS) < t_jump: event(t, 'Jump', -2)
            else:
                v = (t - t_dbl) / (t_land - t_dbl)
                lift = 1.3 + 1.1 * math.sin(v * math.pi) - 1.3 * v * v
                spin = 360.0 * smooth(min(1.0, v / 0.75))
                p = tuck(spin) if v < 0.75 else blend(tuck(360.0), pose('open'), (v - 0.75) / 0.2)
                if (t - 1 / FPS) < t_dbl: event(t, 'DoubleJump', -2)
        elif t < t_land + 0.16:
            p = blend(pose('landing'), RUN(run.phase(t)), (t - t_land) / 0.16)
            if (t - 1 / FPS) < t_land: event(t, 'Land', -4)
        else:
            p = RUN(run.phase(t))
        leo.key(f, x, p, max(0.0, lift))
        if t < t_chip:
            lead, _ = run.ball_lead(t); b.key(f, x + lead); bx_last = x + lead
        else:
            if chip is None:
                chip = (t, bx_last); event(t, 'Kick', -2)
            ts = t - chip[0]
            fly = 1.05
            if ts < fly:
                b.key(f, chip[1] + 5.4 * ts, 0.17 + 5.1 * ts - 0.5 * 9.81 * ts * ts)
            else:
                tb = ts - fly
                b.key(f, chip[1] + 5.4 * fly + 5.0 * tb, 0.17 + max(0.0, 1.6 * tb - 4.9 * tb * tb))
        game_view(cam, f, x)
    haze()


def shot_city_florida(n):
    """Zoe dribbles along Miami's bayfront, the sea, the boats and the skyline behind (a wider look than the game's)."""
    x0 = 40.0
    sky(); clouds([(x0 + 20, 260, 50, 16), (x0 + 90, 320, 70, 22), (x0 - 40, 280, 60, 18)])
    miami('FL1-3', x0 - 20, x0 + 40)
    zoe = Kid('PrimaryGirl2', 1.29, 'Unicorn')
    b = Ball(); run = Dribble(zoe, 5.0, 2.3)
    cam = camera(38)
    for f in range(1, n + 1):
        t = (f - 1) / FPS
        x = x0 + run.speed * t
        zoe.key(f, x, RUN(run.phase(t)))
        lead, _ = run.ball_lead(t); b.key(f, x + lead)
        aim(cam, f, pick((x + 1.5, -11.0, 2.2 - 0.3 * smooth(t / 2)), (x + 0.7, -6.0, 1.3 - 0.1 * smooth(t / 2))),
            pick((x + 2.6, 6.0, 3.0), (x + 0.8, 6.0, 2.5)))
    haze()


def shot_city_kamakura(n):
    """Hana dribbles down Kamakura's market street: the shops' noren, nobori banners, drinks machines, the hills behind."""
    x0 = 10.0
    sky((0.48, 0.68, 0.86), (0.2, 0.42, 0.72)); clouds([(x0 + 20, 220, 48, 14), (x0 + 70, 260, 62, 18), (x0 - 30, 240, 40, 12)])
    kamakura_market(x0 - 20, x0 + 40)
    hana = Kid('Girl', 1.65, 'GoldenTrail')
    b = Ball(); run = Dribble(hana, 5.0, 1.9)
    cam = camera(36)
    for f in range(1, n + 1):
        t = (f - 1) / FPS
        x = x0 + run.speed * t
        hana.key(f, x, RUN(run.phase(t)))
        lead, _ = run.ball_lead(t); b.key(f, x + lead)
        aim(cam, f, pick((x + 1.8, -11.5, 2.2), (x + 0.7, -6.5, 1.3)), pick((x + 2.6, 4.0, 2.6), (x + 0.8, 4.0, 2.4)))
    haze()


def screen_pos(cam, p):
    from bpy_extras.object_utils import world_to_camera_view
    S.frame_set(1); bpy.context.view_layer.update()       # (the camera's keyed pose, not its rest pose)
    v = world_to_camera_view(S, cam, Vector(p))
    return [round(v.x, 4), round(1.0 - v.y, 4)]


def shot_cast(n):
    """The six playable kids in a row on Little Havana's footpath, each in one of the game's poses (a still)."""
    sky(); clouds([(-20, 180, 34, 10), (25, 200, 46, 13)])
    miami('FL1-1', 20, 50)
    cx = 35.0
    kids = [('Girl', 'Hana', 1.65, 'GoldenTrail', 'idle', 24), ('BackpackBoy', 'Max', 1.75, 'KickOff', 'keepy_thigh', 30),
            ('PrimaryBoy', 'Kai', 1.30, 'RaceCar', 'celebrate_air', 18), ('PrimaryGirl', 'Mia', 1.27, 'DenimBow', 'idle', 30),
            ('PrimaryBoy2', 'Leo', 1.32, 'KickOff', 'balance', 22), ('PrimaryGirl2', 'Zoe', 1.29, 'Unicorn', 'celebrate_crouch', 26)]
    xs = [-2.95, -1.7, -0.5, 0.6, 1.75, 2.9]
    cam = camera(22)
    S.frame_set(1)
    aim(cam, 1, (cx + 0.05, -10.8, 1.3), (cx + 0.05, 0.0, 1.0))
    who = []
    for (m, name, h, bag, ps, yaw), dx in zip(kids, xs):
        person(m, (cx + dx, 0.0, 0.0), yaw, ps, h, bag=bag)
        who.append({'name': name, 'head': screen_pos(cam, (cx + dx, 0.0, h + 0.05)), 'feet': screen_pos(cam, (cx + dx, 0.0, 0.0))})
    ball((cx + xs[1] + 0.45, -0.25, 1.38), r=0.17)       # (in the air over Max's knee: a juggle)
    ball((cx + xs[4] + 0.42, -0.3, 0.17), r=0.17)
    NOTES['people'] = who
    haze()


def shot_end(n):
    """Made it! Max and Mia at the gates of Bayside Elementary, the school behind, arms up (a still for the end card)."""
    sky(); clouds([(-30, 200, 44, 13), (35, 230, 60, 17), (60, 180, 36, 10)])
    gx = 0.0
    gbox(-300, 300, -0.2, 0.0, -16.0, -1.5, tint((.5, .64, .34), 'Grass'), 'lawn')
    gbox(-300, 300, -0.2, 0.0, -1.5, PROP + 0.6, tint((.86, .85, .82), 'Paving'), 'path')
    gbox(-300, 300, -0.2, 0.0, PROP + 0.6, 400.0, tint((.5, .64, .34), 'Grass'), 'grounds')
    gbox(gx - 2.4, gx + 2.4, -0.19, 0.01, PROP + 0.6, 9.0, tint((.86, .85, .82), 'Paving'), 'walk')
    put('Florida', 'SchoolFL', gx, 9.0)
    put('Florida', 'SchoolGateFL', gx, PROP + 0.3)
    put('Florida', 'FlagpoleFL', gx + 8.5, 6.0)
    for k, x in enumerate((-13, -8.5, 8.0, 13.5)):
        put('Plants', 'PalmRoyal', gx + x, PROP + 2.4 + (k % 2), k * 70, 1.0)
    for x in (-5.5, -3.8, 3.8, 5.5):
        put('Plants', 'ShrubFlowering', gx + x, PROP + 1.2, 0, 1.3)
    put('Plants', 'LiveOak', gx - 22, 14, 30, 1.1); put('Plants', 'LiveOak', gx + 24, 15, 200, 1.15)
    cam = camera(pick(30, 38))
    S.frame_set(1)
    if PORTRAIT:      # the kids in the middle, the school and the sky over them for the logo, the walk below for the badges
        aim(cam, 1, (gx + 2.15, -7.0, 1.0), (gx + 2.15, 4.0, 1.3))
    else:             # low: the kids big on the right, the school over them
        aim(cam, 1, (gx + 0.95, -7.6, 1.3), (gx + 0.35, 4.0, 2.2))
    person('BackpackBoy', (gx + 1.55, -0.4, 0.0), 22, 'celebrate_air', 1.75, bag='KickOff')
    person('PrimaryGirl', (gx + 2.75, -0.7, 0.0), 30, 'celebrate_crouch', 1.27, bag='DenimBow')
    ball((gx + 2.2, -1.25, 0.17), r=0.17)
    NOTES['people'] = [{'name': n, 'head': screen_pos(cam, (gx + dx, dy, h)), 'feet': screen_pos(cam, (gx + dx, dy, 0.0))}
                       for n, dx, dy, h in (('Max', 1.55, -0.4, 1.8), ('Mia', 2.75, -0.7, 1.3))]
    haze()


SHOTS = {k[5:]: v for k, v in list(globals().items()) if k.startswith('shot_') and callable(v)}
if SHOT not in SHOTS:
    raise SystemExit('unknown shot %s (shots: %s)' % (SHOT, ', '.join(sorted(SHOTS))))
still = SHOT in STILLS
N = 1 if still else shot_frames(SHOT)
import time
_t0 = time.time()
SHOTS[SHOT](N)
print('promo: %s built and keyed in %.1f s' % (SHOT, time.time() - _t0))

S.render.engine = 'BLENDER_EEVEE'
S.render.resolution_x, S.render.resolution_y = W, H
S.render.film_transparent = False
S.view_settings.view_transform = 'Standard'
S.render.image_settings.file_format = 'PNG'
S.render.image_settings.color_mode = 'RGB'
S.render.dither_intensity = 0.0
S.render.filter_size = 1.5
S.eevee.taa_render_samples = SAMPLES
S.eevee.use_shadows = True
# Half the shadow map and fewer shadow steps, no fast GI (the toon look reads only the sun): half the time per frame on
# the cloud machines' software GL, and the same picture (a mean difference of 0.6 in 255; PLAN.md, "Rendering").
S.eevee.use_fast_gi = False
S.eevee.shadow_step_count = 2
S.eevee.shadow_resolution_scale = 0.5
# PROMO_EEVEE='{"shadow_resolution_scale": 0.5}' tries other EEVEE settings (timings in PLAN.md)
for k, v in json.loads(os.environ.get('PROMO_EEVEE', '{}')).items():
    setattr(S.eevee, k, v)
set_pass('colour')
S.frame_start, S.frame_end = 1, N
os.makedirs(FRAMES, exist_ok=True)
meta = {'shot': SHOT, 'frames': N, 'fps': FPS, 'size': [W, H], 'events': sorted(EVENTS, key=lambda e: e['at'])}
meta.update(NOTES)
json.dump(meta, open(os.path.join(FRAMES, 'shot.json'), 'w'), indent=1)
if still:
    S.frame_set(1)
    S.render.filepath = os.path.join(FRAMES, 'still.png')
    bpy.ops.render.render(write_still=True)
else:
    only = opt('--frames')
    if only:
        a, b = (int(v) for v in only.split(':'))
        S.frame_start, S.frame_end = a, b
    if opt('--still'):
        S.frame_set(int(opt('--still')))
        S.render.filepath = os.path.join(FRAMES, 'f_%04d.png' % int(opt('--still')))
        bpy.ops.render.render(write_still=True)
    else:
        S.render.filepath = os.path.join(FRAMES, 'f_')
        S.frame_step = int(opt('--step', '1'))
        S.render.use_overwrite = False          # a rerun picks up where an interrupted one stopped
        bpy.ops.render.render(animation=True)
print('promo shot', SHOT, N, 'frames')
