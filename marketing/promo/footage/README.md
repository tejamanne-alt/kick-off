# Footage: gameplay screenshots and video for the promo

A file here replaces the Blender render of the shot with the same name (`promo.json` tries each shot's sources in
order). Run `python3 marketing/promo/compose.py` again afterwards: no Blender needed.

| Shot | `screenshots/<shot>.png` (1920 × 1080) or `video/<shot>.mp4` | What it should show |
|---|---|---|
| `hook` | video only | a kid dribbling along a street, close (about 4 s) |
| `kick` | video only | a big kick into the sky (about 4 s; the logo lands on the sky) |
| `dribble` | either | a run with the ball through a row of coins |
| `chip` | either | the ball chipped over a wall, the kid jumping after it |
| `slide` | either | a slide under a barrier |
| `double_jump` | either | a double jump over a gap |
| `city_florida` | either | a Florida leg (Miami) |
| `city_kamakura` | either | a Kamakura level |
| `cast` | either | the kid picker, or all six kids |
| `collect` | either | the sticker album (the screenshot tour's `07_album`) |

- **Screenshots:** *Kick Off > Store Screenshots (Play mode)* at 1920 × 1080 (docs/GOOGLE_PLAY_LISTING.md). A still gets a
  slow push-in; a shot's `move` in `promo.json` changes it.
- **Video:** record the phone at 60 fps or more, and trim it to the moment. Any size works. In the vertical cut (Reels,
  Status), a landscape recording is shown whole across the middle over a blurred fill of itself. With `"fit": "cover"` on
  the shot it fills the frame instead, its sides cropped (`focus_x` in `promo.json` picks where). It plays from its first
  frame for the shot's length; if it is shorter, its last frame is held.
- **Higgsfield clips** go in `video/` the same way; ask for 9:16 so they fill a Reel. Check every frame against the kids' own looks (docs/LEARNINGS.md,
  "Standing preferences of the user"). Never use them in the App Store's App Preview.
- **For the App Store cut:** iPhone captures only. No Android status or navigation bar may show (docs/LEARNINGS.md H8).
