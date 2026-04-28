# Music Beds

Drop royalty-free `.mp3` (or `.wav`) tracks into this directory for use as
the compilation music bed. The Channel Config references one track by path:

```yaml
clips_config:
  music_bed: "03-Channels/funny-cats-compilation/music/upbeat-bed.mp3"
```

## Sourcing

Use only **royalty-free** music with a license that permits use on a
monetized YouTube channel. Recommended sources:

- [Pixabay Music](https://pixabay.com/music/) — free, no attribution required
- [YouTube Audio Library](https://studio.youtube.com/) — free, may require attribution
- [Free Music Archive](https://freemusicarchive.org/) — license varies per track

**Do NOT** drop in copyrighted music. Compilation videos already attract
Content ID claims on the clip audio; adding a copyrighted bed escalates
the risk to a strike.

## Encoding

- Format: mp3, 192–320 kbps, or wav 44.1 kHz / 16-bit
- Length: at least the longest expected video (~15 min) — the editor
  loops shorter tracks via `aloop`, but seamless loop points are nicer
- Volume: don't pre-mix loud — the editor applies `volume=0.25` and
  sidechain-ducking before mixing under clip audio
