# Builds the promo videos from promo.json: the shots (Blender renders, gameplay screenshots or video), the captions, the
# logo, the end card with the store badges of each cut, and the game's own music and sound effects (PLAN.md).
#
#   python3 marketing/promo/compose.py                      every enabled variant, in each of its formats
#   python3 marketing/promo/compose.py --variant play       one variant (even if not enabled), its formats
#   python3 marketing/promo/compose.py --variant both --format 1080x1080
#   python3 marketing/promo/compose.py --check              only the checks (badges present, no Android or Google Play
#                                                           in an iPhone cut), no video
#   ... --sheet-only                                        only the contact sheet (one frame per shot), no video
#   ... --draft                                             the Blender shots from promo_shots.py --preview (minutes, not hours):
#                                                           a rough cut to check an edit before the full render
#
# Writes out/kick_off_2_school_promo_<variant>_<format>.mp4 (H.264 + AAC, 30 fps) and a contact sheet beside it.
# Needs Python 3 with Pillow and numpy, ffmpeg, and dotnet 8 the first time (the music, by tools/promo_audio).
import json, math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
EDIT = json.load(open(os.path.join(HERE, 'promo.json')))
FPS, BPM = EDIT['fps'], EDIT['bpm']
BEAT = 60.0 / BPM
SCRATCH = os.environ.get('PROMO_SCRATCH', '/tmp/kickoff_promo')
DRAFT = '--draft' in sys.argv
FONTS = os.path.join(REPO, 'Assets', '_Game', 'Resources', 'Fonts')
LOGO = os.path.join(REPO, 'Assets', '_Game', 'Resources', 'UI', 'KickOffLogo.png')
STICKERS = os.path.join(REPO, 'Assets', '_Game', 'Resources', 'UI', 'Stickers')

# UITheme's colours (UI/Kit/UITheme.cs), sRGB 0-255
NAVY = (36, 51, 102)
ACCENT = (250, 138, 46)
GOLD = (255, 204, 51)
INK = (28, 33, 51)
SKY_TOP = (56, 110, 176)
SKY_BOTTOM = (120, 171, 224)
WHITE = (255, 255, 255)

# What an iPhone cut and App Review must never read (docs/LEARNINGS.md H8; GameLogicTests.NoTextOnIosNamesAnotherPlatform).
IOS_FORBIDDEN = ('android', 'google', 'play store')


def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name), max(1, int(round(size))))


def ease_out_back(t, s=1.9):
    t = max(0.0, min(1.0, t)) - 1.0
    return 1.0 + t * t * ((s + 1) * t + s)


def smooth(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)


# ===================================================================================================================== checks
def texts_of(variant):
    out = []
    for s in EDIT['shots']:
        out += [c.get('text', '') for c in s.get('captions', [])] + [c.get('kicker', '') for c in s.get('captions', [])]
    ec = EDIT['end_card']
    out += [ec.get('tagline', ''), ec.get('facts', ''), ec.get('cta', '')]
    for st in variant['stores']:
        out += [EDIT['stores'][st].get('legal', ''), EDIT['stores'][st]['name']]
    return [t for t in out if t]


def check(name, variant):
    problems = []
    for st in variant['stores']:
        if st not in EDIT['stores']:
            problems.append('store "%s" is not in promo.json\'s stores' % st)
            continue
        badge = os.path.join(HERE, EDIT['stores'][st]['badge'])
        if not os.path.exists(badge):
            problems.append('%s: its badge %s is missing (PLAN.md, "Adding the App Store")' % (st, os.path.relpath(badge, REPO)))
    if variant.get('ios_only'):
        for st in variant['stores']:
            if EDIT['stores'].get(st, {}).get('platform') != 'ios':
                problems.append('an iPhone cut can only show the App Store badge, not %s (docs/LEARNINGS.md H8)' % st)
        for t in texts_of(variant):
            for word in IOS_FORBIDDEN:
                if word in t.lower():
                    problems.append('an iPhone cut says "%s" ("%s"): App Review rejects another platform\'s name (H8)' % (word, t))
        for s in EDIT['shots']:
            for src in s['sources']:
                if any(w in src.lower() for w in ('android', 'google', 'playstore', 'play_store', 'play-store')):
                    problems.append('%s\'s source %s looks like Android footage: an iPhone cut needs iPhone footage' % (s['id'], src))
    for f in variant['formats']:
        if f not in EDIT['formats']:
            problems.append('format %s is not in promo.json\'s formats' % f)
    beats = sum(s['beats'] for s in EDIT['shots'])
    if abs(beats * BEAT - 30.0) > 0.25:
        problems.append('the edit is %.2f s long (%g beats): Play and the App Store both want 30 s at most' % (beats * BEAT, beats))
    return ['%s: %s' % (name, p) for p in problems]


# ===================================================================================================================== sources
class Source:
    """Frames for one shot, at the output size: a video (Blender render, gameplay capture, a Higgsfield clip), a still
    moved over (a render or a screenshot), or a card drawn here."""

    def __init__(self, shot, W, H, n):
        self.shot, self.W, self.H, self.n = shot, W, H, n
        self.path = None
        self.orient = 'portrait' if H > W else 'landscape'
        for src in shot['sources']:
            if src.startswith('card:'):
                self.kind, self.card = 'card', src[5:]; break
            src = src.replace('{orient}', self.orient)
            p = os.path.join(SCRATCH, 'preview', src[len('shots/'):]) if DRAFT and src.startswith('shots/') else os.path.join(HERE, src)
            if os.path.exists(p):
                self.path = p
                self.kind = 'video' if p.lower().endswith(('.mp4', '.mov', '.webm', '.mkv')) else 'still'
                break
        else:
            raise SystemExit('%s: none of its sources exist (%s, for %s). Render the Blender shots first: '
                             'python3 marketing/promo/blender/promo_shots.py%s'
                             % (shot['id'], ', '.join(shot['sources']), self.orient, '' if self.orient == 'portrait' else ' --landscape'))
        self.proc = None
        self.meta = {}
        side = os.path.splitext(self.path)[0] + '.json' if self.path else None
        if side and os.path.exists(side):
            self.meta = json.load(open(side))
        if self.kind == 'still':
            self.img = Image.open(self.path).convert('RGB')
            sw, sh = self.img.size
        elif self.kind == 'video':
            sw, sh = (int(v) for v in subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                                                       'stream=width,height', '-of', 'csv=p=0:s=x', self.path],
                                                      capture_output=True, text=True, check=True).stdout.strip().split('x')[:2])
        # A wide picture in a tall frame (landscape gameplay in a Reel) is shown whole across the middle, over a blurred,
        # darkened fill of itself, unless the shot says "fit": "cover" (fill the frame, cropping the sides).
        self.band = (self.kind != 'card' and sw / sh >= 1.2 and W / H <= 0.8 and shot.get('fit', 'auto') != 'cover')
        self.i = 0

    def describe(self):
        return os.path.relpath(self.path, HERE) if self.path else 'card:' + self.card

    def frame(self):
        i = self.i; self.i += 1
        if self.kind == 'video':
            return self._video()
        if self.kind == 'still':
            return self._still(i)
        return CARDS[self.card](self, i)

    def _video(self):
        if self.proc is None:
            W, H = self.W, self.H
            if self.band:
                vf = ('[0:v]fps=%d,split[a][b];[a]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,boxblur=24:2,'
                      'eq=brightness=-0.12:saturation=1.1[bg];[b]scale=%d:-2:flags=lanczos[fg];[bg][fg]overlay=0:(H-h)*0.46'
                      % (FPS, W, H, W, H, W))
                args = ['-filter_complex', vf]
            else:
                # cover the frame: scale to fill, crop the middle (focus_x moves the crop sideways)
                fx = self.shot.get('focus_x', 0.5)
                args = ['-vf', 'scale=%d:%d:force_original_aspect_ratio=increase:flags=lanczos,crop=%d:%d:(in_w-%d)*%g:(in_h-%d)/2,fps=%d'
                        % (W, H, W, H, W, fx, H, FPS)]
            self.proc = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-i', self.path] + args + ['-f', 'rawvideo',
                                          '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            self.last = None
        size = self.W * self.H * 3
        buf = self.proc.stdout.read(size)
        if len(buf) == size:
            self.last = Image.frombuffer('RGB', (self.W, self.H), buf)
        elif self.last is None:
            raise SystemExit('%s: could not read %s' % (self.shot['id'], self.path))
        return self.last.copy()      # (a clip shorter than its slot holds its last frame)

    def _still(self, i):
        key = 'move_portrait' if self.orient == 'portrait' and 'move_portrait' in self.shot else 'move'
        mv = self.shot.get(key, {'from': [1.0, 0.5, 0.5], 'to': [1.08, 0.5, 0.5]})
        u = smooth(i / max(1, self.n - 1)) if mv.get('ease') else i / max(1, self.n - 1)
        z0, x0, y0 = mv['from']; z1, x1, y1 = mv['to']
        z = z0 + (z1 - z0) * u; cx = x0 + (x1 - x0) * u; cy = y0 + (y1 - y0) * u
        if self.band:
            if not hasattr(self, 'bandbg'):
                bg = cover(self.img, self.W, self.H).filter(ImageFilter.GaussianBlur(24 * self.W / 1080))
                self.bandbg = Image.blend(bg, Image.new('RGB', bg.size, (10, 16, 40)), 0.3)
            fh = int(self.W * self.img.height / self.img.width)
            fg = framed(self.img, self.W, fh, z, cx, cy)
            out = self.bandbg.copy(); out.paste(fg, (0, int((self.H - fh) * 0.46)))
            return out
        return framed(self.img, self.W, self.H, z, cx, cy)

    def close(self):
        if self.proc:          # (the rest of a clip past its slot isn't needed)
            self.proc.kill(); self.proc.stdout.close(); self.proc.wait(); self.proc = None


def framed(img, W, H, z, cx, cy):
    """The part of img a W x H frame sees, zoomed z times past filling it, centred at (cx, cy) as fractions of img."""
    iw, ih = img.size
    scale = max(W / iw, H / ih) * z
    cw, ch = W / scale, H / scale
    left = min(max(0.0, cx * iw - cw / 2), iw - cw); top = min(max(0.0, cy * ih - ch / 2), ih - ch)
    return img.resize((W, H), Image.BICUBIC, box=(left, top, left + cw, top + ch))


def cover(img, W, H):
    return framed(img, W, H, 1.0, 0.5, 0.5)


def card_stickers(src, i):
    """The sticker album (the game's own 23 sticker pictures, Resources/UI/Stickers) filling up, for when there is no
    screenshot of it yet."""
    W, H = src.W, src.H
    if not hasattr(src, 'bg'):
        g = np.linspace(0, 1, H)[:, None, None]
        top, bot = np.array(SKY_TOP, float), np.array(SKY_BOTTOM, float)
        arr = np.repeat(top * (1 - g) + bot * g, W, axis=1).astype(np.uint8)
        src.bg = Image.fromarray(arr, 'RGB')
        files = sorted(f for f in os.listdir(STICKERS) if f.endswith('.png'))
        src.stickers = [Image.open(os.path.join(STICKERS, f)).convert('RGBA') for f in files]
        rng = np.random.default_rng(23)
        src.order = rng.permutation(len(files))
        src.tilt = rng.uniform(-9, 9, len(files))
    u = min(W, H) / 1080.0
    im = src.bg.copy()
    d = ImageDraw.Draw(im, 'RGBA')
    cols, rows = (8, 3) if W >= H else (5, 5)
    cell = min((W * 0.86) / cols, (H * 0.6) / rows)
    pw, ph = cell * cols + 60 * u, cell * rows + 60 * u
    px, py = (W - pw) / 2, H * 0.56 - ph / 2
    d.rounded_rectangle((px + 10 * u, py + 14 * u, px + pw + 10 * u, py + ph + 14 * u), 28 * u, fill=(10, 20, 50, 70))
    d.rounded_rectangle((px, py, px + pw, py + ph), 28 * u, fill=(251, 252, 255, 245))
    shown = int(min(len(src.stickers), 4 + i * 0.6))
    for k, idx in enumerate(src.order):
        r, c = divmod(idx, cols)
        cx, cy = px + 30 * u + (c + 0.5) * cell, py + 30 * u + (r + 0.5) * cell
        slot = cell * 0.84
        d.rounded_rectangle((cx - slot / 2, cy - slot / 2, cx + slot / 2, cy + slot / 2), 14 * u, fill=(214, 222, 236, 255))
        if k >= shown:
            continue
        age = (i - (k - 4) / 0.6) if k >= 4 else 99
        s = ease_out_back(age / 5.0) if age < 5 else 1.0
        st = src.stickers[idx]
        size = max(2, int(slot * 0.96 * s))
        st2 = st.resize((size, size), Image.LANCZOS).rotate(src.tilt[k], resample=Image.BICUBIC, expand=True)
        im.paste(st2, (int(cx - st2.width / 2), int(cy - st2.height / 2)), st2)
    return im


CARDS = {'stickers': card_stickers}


# ===================================================================================================================== overlays
class Look:
    """The overlays, drawn at the output size (u: one unit is a pixel at 1080 on the short side)."""

    def __init__(self, W, H):
        self.W, self.H = W, H
        self.u = min(W, H) / 1080.0
        self.logo_src = Image.open(LOGO).convert('RGBA')
        self.cache = {}

    def text_block(self, text, fnt, fill, stroke=0, stroke_fill=INK, shadow=None):
        bbox = fnt.getbbox(text, stroke_width=stroke)
        w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        pad = int(stroke + (shadow[1] if shadow else 0) + 4)
        im = Image.new('RGBA', (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        if shadow:
            sh = Image.new('RGBA', im.size, (0, 0, 0, 0))
            ImageDraw.Draw(sh).text((pad - bbox[0] + shadow[1] * 0.4, pad - bbox[1] + shadow[1]), text, font=fnt, fill=shadow[0],
                                    stroke_width=stroke, stroke_fill=shadow[0])
            im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(shadow[1] * 0.35)))
            d = ImageDraw.Draw(im)
        d.text((pad - bbox[0], pad - bbox[1]), text, font=fnt, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
        return im

    def ribbon(self, text, height, kicker=None):
        """The logo's ribbon (KickOffLogo.Ribbon): a slanted navy band over an orange accent stripe, white Lilita One
        letters; a kicker is a small gold tag on its left end."""
        key = ('ribbon', text, height, kicker)
        if key in self.cache:
            return self.cache[key]
        fnt = font('LilitaOne-Regular.ttf', height * 0.62)
        tw = fnt.getbbox(text)[2]
        slant = height * 0.32
        kw = 0
        kim = None
        if kicker:
            kf = font('LilitaOne-Regular.ttf', height * 0.4)
            kim = self.text_block(kicker, kf, INK)
            kw = kim.width + height * 0.5
        w = int(tw + height * 1.3 + slant * 2 + kw)
        h = int(height * 1.32)
        im = Image.new('RGBA', (w + 8, h + 8), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        off = height * 0.16
        d.polygon([(slant + off, off * 1.2 + height * 0.12), (w + off, off * 1.2 + height * 0.12), (w - slant + off, height + off * 1.2 + height * 0.12),
                   (off, height + off * 1.2 + height * 0.12)], fill=ACCENT + (255,))
        d.polygon([(slant, 0), (w, 0), (w - slant, height), (0, height)], fill=NAVY + (250,))
        x = slant + height * 0.45
        if kim:
            d.polygon([(slant * 0.9 + height * 0.2, height * 0.16), (slant + kw - height * 0.05, height * 0.16),
                       (slant + kw - height * 0.05 - slant * 0.7, height * 0.84), (slant * 0.2 + height * 0.2, height * 0.84)], fill=GOLD + (255,))
            im.alpha_composite(kim, (int(slant * 0.55 + height * 0.3), int((height - kim.height) / 2)))
            x = slant + kw + height * 0.15
        txt = self.text_block(text, fnt, WHITE)
        im.alpha_composite(txt, (int(x), int((height - txt.height) / 2 + height * 0.02)))
        self.cache[key] = im
        return im

    def logo(self, width):
        """KickOffLogo: the "Kick OFF 2" lettering (Resources/UI/KickOffLogo.png) over "S C H O O L" on the ribbon."""
        key = ('logo', width)
        if key in self.cache:
            return self.cache[key]
        lw = int(width)
        lh = int(self.logo_src.height * lw / self.logo_src.width)
        lettering = self.logo_src.resize((lw, lh), Image.LANCZOS)
        rib_h = width * 58 / 740
        rib = self.ribbon(' '.join('SCHOOL'), rib_h)
        rib = rib.resize((int(width * 600 / 740), int(rib.height * width * 600 / 740 / rib.width)), Image.LANCZOS)
        gap = width * 4 / 740
        im = Image.new('RGBA', (lw, int(lh + gap + rib.height)), (0, 0, 0, 0))
        sh = Image.new('RGBA', im.size, (0, 0, 0, 0))
        sh.alpha_composite(lettering, (0, 0))
        sh = Image.fromarray(np.dstack([np.zeros(sh.size[::-1] + (3,), np.uint8), (np.asarray(sh)[..., 3] * 0.45).astype(np.uint8)]), 'RGBA')
        sh = sh.filter(ImageFilter.GaussianBlur(width * 0.012))
        im.alpha_composite(sh, (int(width * 0.006), int(width * 0.014)))
        im.alpha_composite(rib, (int((lw - rib.width) / 2), int(lh + gap)))
        im.alpha_composite(lettering, (0, 0))
        self.cache[key] = im
        return im

    def paste_scaled(self, base, im, cx, cy, scale, alpha=1.0, angle=0.0):
        if scale <= 0.01 or alpha <= 0.01:
            return
        w, h = max(1, int(im.width * scale)), max(1, int(im.height * scale))
        im2 = im.resize((w, h), Image.BICUBIC)
        if angle:
            im2 = im2.rotate(angle, resample=Image.BICUBIC, expand=True)
        if alpha < 1.0:
            a = np.asarray(im2).copy(); a[..., 3] = (a[..., 3] * alpha).astype(np.uint8); im2 = Image.fromarray(a, 'RGBA')
        base.alpha_composite(im2, (int(cx - im2.width / 2), int(cy - im2.height / 2)))


def caption(look, base, cap, beat, beats):
    """A caption at `beat` beats into its shot."""
    at, until = cap.get('at', 0.15), cap.get('until', beats - 0.05)
    if beat < at or beat > until:
        return
    W, H, u = look.W, look.H, look.u
    t_in = (beat - at) * BEAT          # seconds since it came in
    t_out = (until - beat) * BEAT      # seconds until it goes
    tall = H > W           # a Reel or a Status: the top 14 % and the bottom quarter are under the app's own buttons
    if cap['style'] == 'punch':
        key = ('punch', cap['text'], W)
        if key not in look.cache:
            def block(text):
                return look.text_block(text, font('Bangers-Regular.ttf', (165 if tall else 150) * u), WHITE, stroke=int(9 * u),
                                       stroke_fill=NAVY, shadow=((10, 20, 50, 170), int(14 * u)))
            im = block(cap['text'])
            if im.width > W * 0.92:      # too wide: two lines, split at the space nearest the middle
                words = cap['text'].split()
                k = min(range(1, len(words)), key=lambda k: abs(len(' '.join(words[:k])) - len(' '.join(words[k:]))))
                a_, b_ = block(' '.join(words[:k])), block(' '.join(words[k:]))
                im = Image.new('RGBA', (max(a_.width, b_.width), int(a_.height * 0.86 + b_.height)), (0, 0, 0, 0))
                im.alpha_composite(a_, ((im.width - a_.width) // 2, 0))
                im.alpha_composite(b_, ((im.width - b_.width) // 2, int(a_.height * 0.86)))
            look.cache[key] = im
        im = look.cache[key]
        s = ease_out_back(t_in / 0.32) * (1.0 - 0.25 * smooth(1 - t_out / 0.18) if t_out < 0.18 else 1.0)
        a = min(1.0, t_in / 0.08) * (min(1.0, t_out / 0.15))
        look.paste_scaled(base, im, W * 0.5, H * (0.235 if tall else 0.15), s, a, angle=-3.0)
    else:
        rib = look.ribbon(cap['text'], int((96 if tall else 74) * u), cap.get('kicker'))
        if rib.width > W * 0.9:
            rib = rib.resize((int(W * 0.9), int(rib.height * W * 0.9 / rib.width)), Image.LANCZOS)
        slide = 1.0 - smooth(t_in / 0.22)
        a = min(1.0, t_out / 0.12)
        x0 = (W - rib.width) / 2 if tall else W * 0.045
        x = x0 - slide * (x0 + rib.width + W * 0.05)
        y = H * (0.155 if tall else 0.085)
        if a < 1.0:
            arr = np.asarray(rib).copy(); arr[..., 3] = (arr[..., 3] * a).astype(np.uint8); rib = Image.fromarray(arr, 'RGBA')
        base.alpha_composite(rib, (int(x), int(y)))


def logo_slam(look, base, lg, beat):
    at, until = lg['at'], lg['until']
    if beat < at:
        return
    t = (beat - at) * BEAT
    W, H = look.W, look.H
    width = W * 0.5 if W >= H else W * 0.84
    s = ease_out_back(t / 0.45, 2.2)
    bob = math.sin(t * 2.2) * look.u * 6
    look.paste_scaled(base, look.logo(width), W * 0.5, H * (0.42 if W >= H else 0.36) + bob, s, min(1.0, t / 0.1))


def end_card(look, base, beat, beats, stores):
    """The end card: the logo, the tagline and facts, the call to action and the badges of this cut's stores, then the
    legal line of each badge. 16:9: a column on the left over a navy wash, the kids on the right. 9:16 (a Reel, a
    Status): the logo and the words at the top, the kids in the middle, the badges below them and above the app's own
    buttons (the bottom quarter). Square: one centred column over a dim wash."""
    W, H, u = look.W, look.H, look.u
    ec = EDIT['end_card']
    t = beat * BEAT
    land, tall = W / H >= 1.4, H / W >= 1.5
    if 'wash' not in look.cache:
        x = np.linspace(0, 1, W)[None, :]
        y = np.linspace(0, 1, H)[:, None]
        if land:
            a = np.clip(1.0 - (x - 0.18) / 0.42, 0, 1) ** 1.4 * 0.82
        elif tall:
            a = np.maximum(0.74 * np.clip(1.0 - y / 0.42, 0, 1) ** 1.2, 0.8 * np.clip((y - 0.56) / 0.22, 0, 1))
        else:
            a = 0.5 + 0.25 * np.clip(1.0 - y / 0.9, 0, 1)
        a = np.broadcast_to(a, (H, W))
        wash = np.zeros((H, W, 4), np.uint8); wash[..., :3] = (18, 28, 64); wash[..., 3] = (a * 255).astype(np.uint8)
        look.cache['wash'] = Image.fromarray(wash, 'RGBA')
    wash = look.cache['wash']
    k = smooth(t / 0.5)
    if k < 1.0:
        arr = np.asarray(wash).copy(); arr[..., 3] = (arr[..., 3] * k).astype(np.uint8); base.alpha_composite(Image.fromarray(arr, 'RGBA'))
    else:
        base.alpha_composite(wash)
    col_x = W * 0.27 if land else W * 0.5
    lw = W * 0.4 if land else W * (0.66 if tall else 0.6)
    logo_y = H * (0.27 if land else 0.175 if tall else 0.22)
    look.paste_scaled(base, look.logo(lw), col_x, logo_y + math.sin(t * 2.0) * 4 * u, ease_out_back((t - 0.1) / 0.45, 2.0), min(1.0, max(0.0, (t - 0.1) / 0.1)))
    y = logo_y + lw * 0.27
    big = 1.05 if tall else 1.0
    for text, size, colour, delay in ((ec['tagline'], 58, WHITE, 0.45), (ec['facts'], 36, (214, 226, 255), 0.6)):
        key = ('ec', text, size, W)
        if key not in look.cache:
            look.cache[key] = look.text_block(text, font('LilitaOne-Regular.ttf' if size > 40 else 'VarelaRound-Regular.ttf', size * u * big), colour,
                                              shadow=((5, 10, 30, 160), int(6 * u)))
        im = look.cache[key]
        a = smooth((t - delay) / 0.25)
        look.paste_scaled(base, im, col_x, y + im.height / 2 + (1 - a) * 20 * u, 1.0, a)
        y += im.height + 8 * u
    # the call to action and the badges, side by side (in a tall frame: under the kids, above the app's buttons)
    badges = [Image.open(os.path.join(HERE, EDIT['stores'][s]['badge'])).convert('RGBA') for s in stores]
    if badges:
        y = H * 0.665 if tall else y + 26 * u
        key = ('cta', ec['cta'], W)
        if key not in look.cache:
            look.cache[key] = look.text_block(ec['cta'], font('LilitaOne-Regular.ttf', 40 * u * big), GOLD, shadow=((5, 10, 30, 160), int(5 * u)))
        cta = look.cache[key]
        a = smooth((t - 0.8) / 0.25)
        look.paste_scaled(base, cta, col_x, y + cta.height / 2, 1.0, a)
        y += cta.height + 10 * u
        bh = (165 if tall else 150) * u      # (the badges' own clear space is inside their pictures)
        scaled = [b.resize((int(b.width * bh / b.height), int(bh)), Image.LANCZOS) for b in badges]
        total = sum(b.width for b in scaled) + 10 * u * (len(scaled) - 1)
        if total > W * 0.94:              # two badges in a narrow frame: smaller, still the same height as each other
            k_ = W * 0.94 / total
            scaled = [b.resize((int(b.width * k_), int(b.height * k_)), Image.LANCZOS) for b in scaled]
            total *= k_
        x = col_x - total / 2
        for j, b in enumerate(scaled):
            pop = ease_out_back((t - 0.95 - 0.12 * j) / 0.35, 1.6)
            look.paste_scaled(base, b, x + b.width / 2, y + b.height / 2, pop, min(1.0, max(0.0, (t - 0.95 - 0.12 * j) / 0.1)))
            x += b.width + 10 * u
        y += max(b.height for b in scaled)
    legal = '   '.join(EDIT['stores'][s]['legal'] for s in stores if EDIT['stores'][s].get('legal'))
    if legal:
        key = ('legal', legal, W)
        if key not in look.cache:
            im = look.text_block(legal, font('VarelaRound-Regular.ttf', 19 * u), (220, 228, 245))
            if im.width > W * 0.94:
                im = im.resize((int(W * 0.94), int(im.height * W * 0.94 / im.width)), Image.LANCZOS)
            look.cache[key] = im
        im = look.cache[key]
        if tall:
            lx, ly = W / 2, y + 6 * u + im.height / 2
        else:
            lx = max(im.width / 2 + 24 * u, col_x) if land else W / 2      # (under the column, on the wash)
            ly = H - im.height / 2 - 14 * u
        look.paste_scaled(base, im, lx, ly, 1.0, 0.85 * smooth((t - 0.9) / 0.3))


# ===================================================================================================================== audio
def music_track(seconds, rate):
    m = EDIT['music']
    path = os.path.join(SCRATCH, 'audio', 'music_%s.wav' % m['soundscape'])
    if not os.path.exists(path):
        print('making the music with tools/promo_audio (dotnet)...', flush=True)
        subprocess.run(['dotnet', 'run', '-c', 'Release', '--project', os.path.join(REPO, 'tools', 'promo_audio'), '--',
                        os.path.join(SCRATCH, 'audio'), m['soundscape']], check=True, stdout=subprocess.DEVNULL)
    w = wave.open(path)
    assert w.getframerate() == rate, 'the game\'s audio rate changed'
    a = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, 2).astype(np.float32) / 32768.0
    start = int(round((m['start_bar'] - 1) * 4 * BEAT * rate))
    n = int(round(seconds * rate))
    idx = (np.arange(n) + start) % len(a)            # (the loop is seamless)
    out = a[idx] * (10 ** (m.get('gain_db', 0.0) / 20))
    fade = int(m.get('fade_out_beats', 1.5) * BEAT * rate)
    out[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 1.5
    out[:int(0.02 * rate)] *= np.linspace(0, 1, int(0.02 * rate))[:, None]
    return out


def sfx(name, rate):
    path = os.path.join(SCRATCH, 'audio', 'sfx_%s.wav' % name)
    if not os.path.exists(path):
        raise SystemExit('no sound effect %s (tools/promo_audio writes them with the music)' % name)
    w = wave.open(path)
    return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0


def soundtrack(timeline, seconds, path):
    rate = 22050          # Synth.SampleRate: the game's own; ffmpeg resamples for the video
    mix = music_track(seconds, rate)
    cues = []
    for sh, start, n, src in timeline:
        for e in src.meta.get('events', []):
            if e['at'] < n / FPS:
                cues.append((start / FPS + e['at'], e['sfx'], e.get('gain_db', 0.0)))
    for c in EDIT.get('sfx', []):
        st = next((start for sh, start, n, src in timeline if sh['id'] == c['shot']), None)
        if st is not None:
            cues.append((st / FPS + c['at'] * BEAT, c['sfx'], c.get('gain_db', 0.0)))
    for at, name, gain in cues:
        s = sfx(name, rate) * (10 ** ((gain - 3.0) / 20))
        i = int(at * rate)
        j = min(len(mix), i + len(s))
        if i < len(mix):
            mix[i:j] += s[:j - i, None]
    peak = np.abs(mix).max()
    if peak > 0.98:
        mix *= 0.98 / peak
    w = wave.open(path, 'w'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(rate)
    w.writeframes((mix * 32767).astype(np.int16).tobytes()); w.close()
    return cues


# ===================================================================================================================== the edit
def timeline_for(W, H):
    out, start = [], 0
    for sh in EDIT['shots']:
        end = int(round((sum(s['beats'] for s in EDIT['shots'][:EDIT['shots'].index(sh) + 1])) * BEAT * FPS))
        n = end - start
        out.append((sh, start, n, Source(sh, W, H, n + 12)))
        start = end
    return out, start


def build(vname, variant, fmt, sheet_only=False):
    F = EDIT['formats'][fmt]
    W, H = F['width'], F['height']
    look = Look(W, H)
    timeline, total = timeline_for(W, H)
    if F.get('max_seconds'):           # (WhatsApp Status takes 30 s: end a few frames early, into the music's fade)
        total = min(total, int(F['max_seconds'] * FPS))
    os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
    os.makedirs(SCRATCH, exist_ok=True)
    stem = os.path.join(SCRATCH, 'draft') if DRAFT else os.path.join(HERE, 'out')
    os.makedirs(stem, exist_ok=True)
    stem = os.path.join(stem, 'kick_off_2_school_promo_%s_%s%s' % (vname, fmt, '_draft' if DRAFT else ''))
    print('%s %s: %d frames (%.2f s)' % (vname, fmt, total, total / FPS))
    for sh, start, n, src in timeline:
        print('  %5.2f s  %-14s %s' % (start / FPS, sh['id'], src.describe()))
    enc = None
    if not sheet_only:
        wav = os.path.join(SCRATCH, 'promo_%s_%s.wav' % (vname, fmt))
        soundtrack(timeline, total / FPS, wav)
        # a format's maxrate ("4M") caps the bitrate (a 30 s Status stays under WhatsApp's 16 MB), with twice that as buffer
        rate_cap = ['-maxrate', F['maxrate'], '-bufsize', '%dM' % (2 * int(F['maxrate'].rstrip('M')))] if F.get('maxrate') else []
        enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H),
                                '-r', str(FPS), '-i', '-', '-i', wav,
                                '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-ar', '48000',
                                '-c:v', 'libx264', '-preset', 'slow', '-crf', str(F.get('crf', 17)), '-pix_fmt', 'yuv420p', '-profile:v', 'high']
                               + rate_cap + [
                                '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-shortest', stem + '.mp4'],
                               stdin=subprocess.PIPE)
    sheet = []
    prev_tail = None
    written = 0
    for k, (sh, start, n, src) in enumerate(timeline):
        trans = sh.get('in', {})
        nxt = timeline[k + 1][0] if k + 1 < len(timeline) else None
        hold = nxt.get('in', {}).get('frames', 0) if nxt and nxt.get('in', {}).get('kind') == 'dissolve' else 0
        frames_needed = n + hold
        tail = []
        for i in range(frames_needed):
            img = src.frame().convert('RGBA')
            beat = i / FPS / BEAT
            for cap in sh.get('captions', []):
                caption(look, img, cap, beat, sh['beats'])
            if 'logo' in sh:
                logo_slam(look, img, sh['logo'], beat)
            if sh.get('end_card'):
                end_card(look, img, beat, sh['beats'], variant['stores'])
            if i >= n:                      # frames under the next shot's dissolve
                tail.append(img.convert('RGB')); continue
            frame = img.convert('RGB')
            kind, tf = trans.get('kind'), trans.get('frames', 0)
            if kind == 'dissolve' and prev_tail and i < len(prev_tail):
                frame = Image.blend(prev_tail[i], frame, (i + 1) / (len(prev_tail) + 1))
            elif kind == 'flash' and i < tf:
                frame = Image.blend(frame, Image.new('RGB', frame.size, WHITE), 0.85 * (1 - i / tf))
            elif kind == 'fade' and i < tf:
                frame = Image.blend(Image.new('RGB', frame.size, (0, 0, 0)), frame, i / tf)
            if i == int(n * 0.6):
                sheet.append((sh['id'], frame.copy()))
            if enc and written < total:
                enc.stdin.write(frame.tobytes())
            written += 1
        src.close()
        prev_tail = tail
    if enc:
        enc.stdin.close(); enc.wait()
        if enc.returncode != 0:
            raise SystemExit('ffmpeg failed')
        print('wrote', stem + '.mp4' if DRAFT else os.path.relpath(stem + '.mp4', REPO))
    # the contact sheet: one frame from each shot
    cw = 480; chh = int(cw * H / W)
    cols = 4; rows = math.ceil(len(sheet) / cols)
    board = Image.new('RGB', (cols * cw, rows * (chh + 26)), (24, 26, 32))
    d = ImageDraw.Draw(board)
    for j, (sid, im) in enumerate(sheet):
        r, c = divmod(j, cols)
        board.paste(im.resize((cw, chh), Image.LANCZOS), (c * cw, r * (chh + 26) + 26))
        d.text((c * cw + 6, r * (chh + 26) + 4), sid, fill=(230, 230, 230), font=font('VarelaRound-Regular.ttf', 16))
    board.save(stem + '_sheet.jpg', quality=88)
    print('wrote', stem + '_sheet.jpg' if DRAFT else os.path.relpath(stem + '_sheet.jpg', REPO))


def main():
    args = sys.argv[1:]
    def opt(name):
        return args[args.index(name) + 1] if name in args else None
    names = [opt('--variant')] if opt('--variant') else [k for k, v in EDIT['variants'].items() if v.get('enabled')]
    problems = []
    for nme in names:
        if nme not in EDIT['variants']:
            raise SystemExit('no variant %s (variants: %s)' % (nme, ', '.join(EDIT['variants'])))
        problems += check(nme, EDIT['variants'][nme])
    if '--check' in args:
        # also check every variant, enabled or not, for what doesn't depend on files still to come
        for nme, v in EDIT['variants'].items():
            problems += [p for p in check(nme, v) if 'is missing' not in p and p not in problems]
    if problems:
        raise SystemExit('promo.json:\n  ' + '\n  '.join(problems))
    if '--check' in args:
        print('promo.json: checks pass for', ', '.join(EDIT['variants'])); return
    for nme in names:
        v = EDIT['variants'][nme]
        for fmt in ([opt('--format')] if opt('--format') else v['formats']):
            build(nme, v, fmt, '--sheet-only' in args)


if __name__ == '__main__':
    main()
