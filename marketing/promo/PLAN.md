# The 30-second promo: plan, and how to keep it up to date

A 30-second promo video for **Kick Off 2 School**, for **Instagram Reels and WhatsApp Status**: vertical (9:16,
1080 × 1920), at most 30 s, under 16 MB. The game is live on Google Play, so the first cut ends on the Google Play badge
only. An App Store cut can be added later by adding Apple's badge and flipping one switch (see "Adding the App Store"
below). The same edit can also be built at 16:9 (YouTube, the website, Google Play's promo video) after rendering the
landscape shots.

| File | What it is |
|---|---|
| `promo.json` | **The edit**: shots, lengths, captions, sound, store badges, variants and formats. Most changes happen here. |
| `blender/promo_shots.py` | Renders the 3D shots from the game's own models, poses and streets. |
| `compose.py` | Builds the finished videos from the edit: shots, captions, logo, end card, badges and soundtrack. |
| `tools/promo_audio` | Writes the game's own music and sound effects to WAV files (the game's generators, compiled unchanged). |
| `shots/portrait/`, `shots/landscape/` | The rendered Blender shots (`.mp4`, `.png`) and their sound cues (`.json`), one set per orientation. They are committed, so a change to the edit needs no new render. |
| `footage/screenshots/`, `footage/video/` | Gameplay screenshots and videos (or Higgsfield clips). A file dropped here replaces the Blender shot with the same name. |
| `badges/` | The official store badges. |
| `out/` | The finished videos and a contact sheet for each. |

## 1. Where it goes

| Cut | For | Status |
|---|---|---|
| `play`, 1080 × 1920 | **Instagram Reels and WhatsApp Status** while the game is only on Google Play (TikTok and YouTube Shorts take it too). 29.9 s, under 16 MB. | **Built** |
| `appstore`, 1080 × 1920 | The same, linking only to the iPhone game. | Turned off until the game is live on the App Store |
| `both`, 1080 × 1920 | The same, once the game is in both stores. | Turned off |
| any variant at 1920 × 1080 | YouTube, the website, and Google Play's own promo video field (a YouTube link). Add `"1920x1080"` to the variant's formats after `promo_shots.py --landscape --jobs 2` (about an hour). | Landscape shots not rendered yet |
| App Store **App Preview** | The video on the App Store page itself. | Needs captured gameplay (section 5) |

**Posting.** Instagram: post as a Reel. Cover: the end card or the logo frame. WhatsApp: post the file to Status as it
is. It is 29.9 s, so WhatsApp won't cut it. Neither shows a link inside the video, so the end card says **SEARCH
"KICK OFF 2 SCHOOL"** above the badge. Put the Play link in the Reel's caption or your bio, and in the Status caption.

**Safe zones.** Instagram covers the top 14 % of a Reel (its header) and the bottom quarter (the caption, the name and
the music), and its buttons run down the right edge in the lower half. WhatsApp Status covers less: a thin bar at the top
and the reply box at the bottom. So the vertical layout keeps the words between 15 % and 30 % of the height, the kids in
the middle, and the call to action and badge between 66 % and 79 %, centred.

**An App Preview is not the promo.** Apple only accepts footage captured from the app itself on an App Preview: no 3D
renders, no AI-generated clips and no store badges. It must be 15 to 30 seconds long, at the size of each device slot. Make
it from screen recordings (section 5), using the same edit and captions.

## 2. The story (58 beats of the game's music: 30.0 s, ending at 29.9 s in the vertical cut)

The music is the game's own Florida street loop: tropical house at 116 BPM, so one beat is 0.517 s. The promo starts at bar
13, in the groove. The drop arrives at 8.3 s, with the gameplay. The breakdown arrives at 24.8 s, under the end card. Every
cut falls on a beat.

| Time | Beats | Shot | What you see | On screen | Sound |
|---|---|---|---|---|---|
| 0.0 | 8 | `hook` | Little Havana (Florida leg FL1-1) in the morning. Low and close beside **Max** as he dribbles past the murals and shops. | **LATE FOR SCHOOL?** | a whistle, touches |
| 4.1 | 8 | `kick` | Max traps the ball and kicks it sky-high. The camera follows it up into the sky. | the **logo** slams in on the sky | the kick |
| 8.3 | 4 | `dribble` | The game's lens. **Mia** dribbles along the Underline (FL3-1) and picks up a row of coins. | DRIBBLE ALL THE WAY TO SCHOOL | coins (the drop lands here) |
| 10.3 | 4 | `chip` | **Hana** chips the ball over a barricade on Brickell Avenue (FL1-2) and hops after it. | CHIP IT OVER WALLS | kick, jump, land |
| 12.4 | 4 | `slide` | **Kai** slides under a boom barrier on the bayfront (FL1-3). | SLIDE UNDER BARRIERS | slide |
| 14.5 | 4 | `double_jump` | **Leo** leaps a gap in the Riverwalk (FL2-2) with the double jump's tuck spin. | DOUBLE JUMP THE GAPS | jump, double jump, land |
| 16.6 | 4 | `city_florida` | **Zoe** on Miami's bayfront: the sea, the cruise ship, the skyline. | `2 CITIES` RUN THROUGH MIAMI | |
| 18.6 | 4 | `city_kamakura` | Hana down Kamakura's market street: noren, nobori banners, drinks machines, the hills. | `2 CITIES` AND KAMAKURA, JAPAN | |
| 20.7 | 4 | `cast` | All six kids in a row, each in one of the game's poses (the vertical cut pans along them). | PLAY AS 6 KIDS | |
| 22.8 | 4 | `collect` | The sticker album filling up with the game's 23 stickers. | COLLECT ALL 23 STICKERS | |
| 24.8 | 10 | `end` | **Max and Mia** cheer at the gate of Bayside Elementary. | logo, "Dribble all the way to school!", "No ads • Plays offline", SEARCH "KICK OFF 2 SCHOOL", **the store badges** | the school bell |

Every kid appears at least once, and Mia appears three times. Every claim is the store listing's own: no ads, plays
offline, six kids, 23 stickers. The two cities are the game's own, Florida and Kamakura (README). If a claim stops being
true, change it in `promo.json` and run `compose.py` again (docs/LEARNINGS.md A9).

## 3. How each shot is made, and how to replace it

Each shot in `promo.json` lists its `sources` in order, and the first one that exists is used. For example:

```
"sources": ["footage/video/chip.mp4", "footage/screenshots/chip.png", "shots/chip.mp4"]
```

1. **Blender (now).** `blender/promo_shots.py` builds each shot from the game itself, natively in 9:16 (cropping 16:9
   renders would leave the kids blurred and cut off):
   - the kits' FBX models and atlases (`Assets/_Game/Art/Models`);
   - Florida's legs laid out from `MiamiDistricts.json`, the plan the game builds them from;
   - the six kids, posed with the game's joint angles every frame. The angles are read from `tools/blender/review_poses.py`'s table: the run cycle at the game's stride rate, the kick, the chip, the slide, the jump, and the double jump's tuck;
   - the toon look of `review/cartoon/render_scenes.py`, the Blender mirror of `ToonCharacter.shader`.

   The action shots use the game's lens and tilt (CameraFollow2D). In 9:16 the frame is 3.8 m across, so a kid is about
   a fifth of the height. The hook, the kick and the cities have their own cameras. The line-up of all six kids stays
   wide, and the vertical edit pans along it.
2. **Gameplay screenshots (next).** Run *Kick Off > Store Screenshots (Play mode)* at 1920 × 1080 (docs/GOOGLE_PLAY_LISTING.md).
   Copy a picture to `footage/screenshots/<shot>.png`: `dribble`, `chip`, `slide`, `double_jump`, `city_florida`,
   `city_kamakura`, `cast` or `collect`. The sticker album (`07`) is the best one for `collect`. A still gets a slow push-in,
   which a shot's `move` (or `move_portrait`) can change (`[zoom, centre x, centre y]` at the start and at the end).
   **The game is landscape, so in the vertical cut a screenshot or recording is shown whole across the middle**, over a
   blurred, darkened fill of itself (a "band"). Set `"fit": "cover"` on a shot to fill the frame instead, cropping the
   sides (`focus_x` picks where).
3. **Gameplay video, or Higgsfield (later).** A clip at `footage/video/<shot>.mp4` beats both. It is scaled to fill the
   frame, and if it is too short its last frame is held. Record the phone at 60 fps or more and trim each clip to the
   moment in the table. Moments worth capturing:
   - a row of coins;
   - a chip over a wall;
   - a slide under a barrier;
   - a double jump over a gap;
   - a Florida leg and a Kamakura leg;
   - the sticker album and the Locker Room.

   **Higgsfield** image-to-video clips can start from the Blender stills (`shots/portrait/cast.png`,
   `shots/portrait/end.png`) or a hook frame. Ask it for 9:16. Check every frame against the user's standing preferences (docs/LEARNINGS.md): each kid's own face, hair and
   outfit, never a generic anime kid. Never use Higgsfield clips in an App Preview.

The captions, logo, end card and badges are drawn by `compose.py` on top of whichever source is used. So the words never
need re-rendering, and a new screenshot or clip only needs `compose.py` run again.

## 4. Variants, and adding the App Store

Each variant names the stores whose badges its end card shows, and the formats it is built in. The end card lays out
whichever badges a variant lists, side by side, with each badge's legal line at the foot.

**Adding the App Store** (once the game is live there):
1. Download Apple's official black "Download on the App Store" badge (US English, SVG or PNG) from
   *Apple Marketing Tools* (`tools.applemarketingtools.com`). Save it as `badges/app_store_en.png`, at least 600 px wide,
   with no margin added. Don't redraw or recolour a badge.
2. In `promo.json`, set `"enabled": true` on `appstore` and on `both`.
3. Run `python3 marketing/promo/compose.py`. It takes about two minutes per cut, with no Blender needed.

Order the badges App Store first, then Google Play, as `both` lists them. Show them at the same height. Each store's
`legal` line is printed under the badges.

**The App Store cut must never name Android or Google Play** (docs/LEARNINGS.md H8: App Review rejected build 7 for this).
`compose.py` refuses to build a variant with `"ios_only": true` if any of these is true:
- it shows a store other than the App Store;
- any caption, end-card line or legal line says "Android", "Google" or "Play Store";
- a source's file name looks like Android footage.

It can't see inside the pictures, so for the App Store cut also check by eye: no Android status bar or navigation bar in any
screenshot or recording. Capture those on an iPhone. `python3 marketing/promo/compose.py --check` runs the checks alone.

## 5. Making it

```
# once per machine: Blender as the bpy module (tools/blender/README.md), ffmpeg, dotnet 8, Python 3 with Pillow and numpy
python3 marketing/promo/blender/promo_shots.py --preview --jobs 2      # every shot, small, every 4th frame (10 minutes)
python3 marketing/promo/compose.py --variant play --draft              # a rough cut from those previews, to check the edit
python3 marketing/promo/blender/promo_shots.py --jobs 2                # the final 9:16 shots into shots/portrait/ (hours: see below)
python3 marketing/promo/blender/promo_shots.py chip slide              # just these shots
python3 marketing/promo/blender/promo_shots.py --landscape --jobs 2    # the 16:9 shots into shots/landscape/
python3 marketing/promo/compose.py                                     # every enabled variant -> out/
python3 marketing/promo/compose.py --variant play --sheet-only         # just the contact sheet, to check the edit quickly
```

`PROMO_SCRATCH` sets the scratch folder (default `/tmp/kickoff_promo`). It holds the rendered frames, the game's audio and
the logs. A render that stops part-way resumes where it left off, because frames already on disk are skipped.

**Rendering times** (a 4-core cloud machine, software OpenGL, 1080 × 1920, 4 samples, `--jobs 2`): the whole set, eight
animated shots (670 frames) and the two stills, took 66 minutes (November 2026). Run nothing else heavy alongside: a second
render or an encode can double it. 4 samples look the same
as 8 (a mean difference of 0.2 in 255). Half-size shadows, two shadow steps and no fast GI halve the time with the same
picture (0.6 in 255). The stills render 1.25 times larger, for the push-in, in a minute or two. `--preview` takes about 10
minutes for everything. A machine with a GPU is far faster.

**The soundtrack.** It is the game's music (the Street loop from bar 13, faded over the last beat and a half). Each shot's
sound cues are its `.json` events: the kicks, coins, jumps and the slide, as the game's own sound effects. On top of those
come `promo.json`'s `sfx`: the whistle at the start and the school bell on the end card. The mix is normalised to
-14 LUFS, the level Instagram and YouTube play at. The vertical format is capped at 4 Mbit/s (`maxrate`) and 29.9 s
(`max_seconds`), so a Status stays under WhatsApp's 16 MB and 30 s.

## 6. What still needs doing, and who does it

- [ ] **Watch the Play cut** (`out/kick_off_2_school_promo_play_1080x1920.mp4`) on a phone and mark changes: shots,
  captions or timing.
- [ ] **Post it** as a Reel and to WhatsApp Status, with the Play link in the caption (section 1).
- [ ] **Gameplay screenshots:** run the screenshot tour at 1920 × 1080 and drop the best ones into `footage/screenshots/` (section 3).
- [ ] **Gameplay video:** record the moments in section 3 on the phone, trim them, and drop them into `footage/video/`.
  Or make 9:16 Higgsfield clips, checked against the characters' looks.
- [ ] **For YouTube or Play's promo video field:** render the landscape shots and build the 16:9 cut (section 1).
- [ ] **When the App Store listing is live:** the steps in section 4, then an App Preview from iPhone recordings (section 1).
