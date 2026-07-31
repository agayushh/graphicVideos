# graphicVideos — July 2026

**Watch them here → https://agayushh.github.io/graphicVideos/**

Four 10-second motion studies, each one exploring a single graphic-design technique, plus two longer films.
Every frame and every sound is built in code: no stock footage, no stock audio, no editing timeline.

| # | Study | Technique | Palette |
|---|-------|-----------|---------|
| 01 | [**Tessera**](videos/01_tessera.mp4) | Mosaic: tiles laid by hand, a flip wave, subdivision into finer tesserae, then blown away | terracotta · teal · ochre |
| 02 | [**Kinetic**](videos/02_kinetic.mp4) | Kinetic type: *stretch, squash, spin, repeat, stop*, where every word does what it says | paper · black · one red |
| 03 | [**Cut & Paste**](videos/03_cut_and_paste.mp4) | Collage: stop-motion on twelves, torn paper, riso overprint, halftone, rubber stamps | fluoro pink · riso blue · yellow |
| 04 | [**Optics**](videos/04_optics.mp4) | Op-art: warped stripes, moiré, a vortex, and a word that only exists while it moves | black · white |

| 05 | [**Arcline**](videos/05_arcline.mp4) | Launch film for a fictional data platform: metaballs, bento dashboard, network globe, particle logo reveal (20 s) | violet · cyan · lime |
| 06 | [**Showreel**](videos/06_showreel.mp4) | Motion reel: kinetic type, geometry, 3D point cloud, data story, beat-cut montage (32 s) | vermilion · ink · paper |

All four studies are 1920×1080. Tessera, Kinetic and Optics run at 60 fps; Cut & Paste runs at 24 fps, animated on twelves.

## Notes on each study

**01 · Tessera.** Every tile has its own slight rotation, size and tone, and sits on grout. The lettering is set tile by tile on the grid instead of sampled from a font, the way a mosaicist would lay it. Sound: marimba plus ceramic clicks timed to the tiles actually landing.

**02 · Kinetic.** Swiss-style constraint: two typefaces, one accent colour. Bounces use real bounce curves, the stretch overshoots elastically, and "stop." freezes both picture and sound for a full second.

**03 · Cut & Paste.** Inks are multiplied like a risograph, so blue over pink prints purple, and every ink layer drifts slightly out of register each frame. Edges are torn, letters are cut from mismatched papers, and the stamps carry ink texture. Sound: lo-fi beat with paper, scissors, tape and typewriter foley.

**04 · Optics.** Computed per pixel. The edges are anti-aliased against the pattern's own frequency so they stay sharp at any scale. In the last section the word *LOOK* is made only of motion: the stripes inside the letters move against the stripes outside, and the shift ends on a whole number of periods, so the word disappears when the motion stops.

## The films

`films/` holds the source for both. Each has a picture script and a matching soundtrack script:

```bash
cd films
python3 audio.py && python3 reel.py            # showreel  -> reel_video.mp4 + reel_audio.wav
python3 arcline_audio.py && python3 arcline.py  # Arcline   -> arcline_video.mp4 + arcline_audio.wav
```

The picture is rendered silent; mux it with its .wav using ffmpeg (see the encode settings in `studies/fxlib.py`).

## Render it yourself

Requirements: Python 3.10+, `ffmpeg`, and the fonts URW Gothic, URW Bookman, C059, Nimbus Sans / Nimbus Sans Narrow and Courier 10 Pitch (these ship with most Linux distributions through the `fonts-urw-base35` package).

```bash
pip install -r requirements.txt
cd studies
python3 tessera.py      # writes videos/01_tessera.mp4 (and its .wav)
python3 kinetic.py
python3 collage.py
python3 optics.py

python3 optics.py --stills 2.5,6.0,8.6   # preview single frames as PNG
```

## Layout

```
studies/
  fxlib.py     render pipeline: cairo frames -> numpy finish (paper, grain, vignette) -> ffmpeg
  sfx.py       small synthesiser and foley kit used for every soundtrack
  typo.py      easing curves and type-setting helpers
  tessera.py   kinetic.py   collage.py   optics.py
films/
  reel.py  audio.py          the showreel and its soundtrack
  arcline.py  arcline_audio.py  the Arcline launch film and its soundtrack
videos/
  01_tessera.mp4   02_kinetic.mp4   03_cut_and_paste.mp4   04_optics.mp4
  05_arcline.mp4   06_showreel.mp4
index.html     the showcase page (GitHub Pages, served from main)
assets/posters/  still frames used as video posters
```
