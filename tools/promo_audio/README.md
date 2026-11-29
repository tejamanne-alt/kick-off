# Promo audio: the game's own music and sound effects as WAV files

The promo video (`marketing/promo`) plays the game's own sound. This compiles the game's audio generators
(`Assets/_Game/Scripts/Audio/`) unchanged, outside Unity, the same way `tools/audio_hash` does. It writes:
- `music_<Soundscape>.wav`: Florida's loop for that place, stereo;
- `sfx_<Name>.wav`: every sound effect, mono.

All files are 16-bit at the game's own rate (`Synth.SampleRate`, 22,050 Hz).

```
dotnet run -c Release --project tools/promo_audio -- /tmp/kickoff_promo/audio Street
```

`marketing/promo/compose.py` runs this by itself the first time. It needs dotnet 8. Kamakura plays Florida's music
(`MusicGenerator.PlayedAs`), so Florida's loops are the game's music everywhere.
