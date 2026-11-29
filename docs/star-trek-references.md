# Star Trek: original playback references

The original sprites do not define a module's staging. The first Star Trek port
extracted authentic resources but did not compare its scene composition with
original playback. The following reference audit corrects that gap. Rendering
without errors and requesting valid sound IDs are separate checks from fidelity.

## Method

Read Vortitron's [pipeline documentation](https://github.com/Vortitron/after-dark/blob/gh-pages/tools/README.md),
especially **What is actually in there**, **Choreography is in the resources**,
and **Checked against the originals**. The process is:

1. Decode the original resources, including masks, palettes, fonts and data tables.
2. Recover composition and timing from recorded scores when they exist.
3. For modules staged in code, inspect original playback and the original code/data.
4. Compare actual rendered scenes, including intermediate poses and transitions.

The 1992 Star Trek modules do **not** contain the later `8100`/`8102` or
`OFMM`/`OFST`/`OFTB` scores. Running the later choreography exporter cannot recover
their staging. Their NE executables contain the composition logic. AINF provides
frame bounds and flags; it does not provide character attachment coordinates.

References were inspected on 2026-11-28. All sixteen recordings below are
Padawanmage71's original software demonstrations, published in August 2015.
The recordings show the Star Trek set hosted by **After Dark 4.03** on Windows.
Our assets come from the user's **1992 two-floppy Windows release**. Those are
different source environments: video compression, display stretching, palette
management and release differences must not be mistaken for original sprite data.
Keep the recovered 1992 artwork rather than recoloring it by eye to match a video.

Downloaded MP4s and timestamped contact sheets are local research materials in
`/tmp/after-dark-original-videos/`; they are not shipped as screensaver assets.
The checked-in [audit](star-trek-reference-audit.json) records watched timestamps,
observations, original code offsets and remaining uncertainty for every module.
[Schematic alignment measurements](star-trek-alignments.json) record the per-piece
matching evidence. Match scores measure geometric pixel support, not complete
perceptual or behavioral equivalence.

The comparison stage is 640×360, matching the recordings' sprite proportions.
Other aspect ratios expand the stage while preserving artwork proportions. This
corrects the former 480-pixel height baseline that shrank instruments relative to
the screen width on widescreen displays.

The largest corrections are the gray Final Exam console, six vertical Sickbay
gauges and original diagnoses, separate Mission cameras, original schematic
colors and measured component joins, stationary Space backdrop, assembled Spock
poses, full-screen Tholian weaving and uneven Tribble piles. Ion Storm now uses
its original fixed-point complex orbit equations. Atlas maps, palette combination
and globe lookup tables are recovered from the original code; no synthetic
sine textures, guessed bump normals or added Lambert lighting remain.

This is still a translation. Full Mission/Spock state machines and audio
synchronization, Frontier's random mode selection and CIRC projection, Shuttle
Panel's layout, Space's cloud generator, Sickbay profile semantics and Tribble
visit/clearing timing are not fully reproduced. The audit calls out these gaps.
Recovered 1992 palettes also differ visibly from the later recording in places.

## Recordings

| Module | Original recording |
| --- | --- |
| Brain Cells | [01/16](https://www.youtube.com/watch?v=gxMwpp-KtgU) |
| Communications | [02/16](https://www.youtube.com/watch?v=42TnMDVqmk8) |
| Final Exam | [03/16](https://www.youtube.com/watch?v=59OD8mXe2Gg) |
| Final Frontier | [04/16](https://www.youtube.com/watch?v=K7UlTm63HVI) |
| Horta | [05/16](https://www.youtube.com/watch?v=buRo9bOsU-k) |
| Ion Storm | [06/16](https://www.youtube.com/watch?v=xFigDjgFm3k) |
| Planetary Atlas | [07/16](https://www.youtube.com/watch?v=6Q0Q3NvUA9Y) |
| Scotty's Files | [08/16](https://www.youtube.com/watch?v=pyul9mBysFY) |
| Ship Panels | [09/16](https://www.youtube.com/watch?v=oOGGvGjYxKw) |
| Sickbay | [10/16](https://www.youtube.com/watch?v=8vcfTZ9c49s) |
| Sounder | [11/16](https://www.youtube.com/watch?v=EpecPW6UHo4) |
| Space | [12/16](https://www.youtube.com/watch?v=jp50ztVWO18) |
| Spock | [13/16](https://www.youtube.com/watch?v=YeDCfweGVgA) |
| The Mission | [14/16](https://www.youtube.com/watch?v=6_Ip8HtYowA) |
| Tholian Web | [15/16](https://www.youtube.com/watch?v=KbOfHoGfLFQ) |
| Tribbles | [16/16](https://www.youtube.com/watch?v=5HTwWCrVgrs) |

## Repeatable browser snapshots

`tools/trek_snapshot.py` uses the production JavaScript renderer and decoded
artwork. It fixes the random seed, wall clock and simulation step, and disables
sound. It does not use the live desktop, user settings, idle timers or lock.
The tool requires Chromium, Python and Pillow. It checks the actual CSS viewport
and removes any extra capture rows added by Chromium's window geometry.

```sh
python tools/trek_snapshot.py sickbay /tmp/sickbay-15.png --seconds 15
python tools/trek_snapshot.py ship-panels /tmp/coolant-15.png \
  --seconds 15 --option 'display=Coolant Temp.'
python tools/trek_snapshot.py tholian-web /tmp/web-120.png --seconds 120
```

Use several timestamps and control choices per module. A successful render is
not an assertion that a frame matches the original; inspect it alongside the
linked recording and record any unverified behavior explicitly.
