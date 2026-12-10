# Star Trek audio resource audit

The original importer incorrectly treated the ST_SND.DLL resource ranges as
one consecutive group per module. These are shared sound categories: the
Windows modules request a base and an index, and reuse clips from other groups.
This caused Final Frontier to play a Brain Cells effect, among other mix-ups.

The corrected mappings were checked against the 1992 Windows distribution
([disk images](https://archive.org/details/startrektosscreensaver1992win)).
All 71 extracted RIFF payload hashes match the existing manifest hashes; the
encoded assets were correct and do not need replacement. The defect was routing.
Module hashes are recorded in `star-trek-inventory.json`.

The following are 16-bit NE segment:offset locations, not file offsets. The
arguments are pushed as index, base before the sound-database receiver.

| Module | Original evidence | Resource IDs |
| --- | --- | --- |
| Final Frontier | FRONTIER.AD 9:03c9 (`push 5; push 1000`), repeated at 04ac, 0602, 0a52 | **1005**, the opening narration; never 1800 |
| Brain Cells | BRAINCEL.AD 3:0567/071c loop over indices 0–1 at base 1800; 05a4/075b index 2 at base 1900; further calls load 1803 | 1800, 1801, 1803, 1902 |
| Tribbles | TRIBBLE.AD 2:09b1–0aaa loads indices 2, 3, 0, 1 at base 1600 and index 5 at base 1900 | 1600–1603, 1905 |
| Horta | HORTA.AD 2:0399 and 04d0 (`push 0; push 1700`) | 1700 |
| Sickbay | SICKBAY.AD 3:0373 and 6df5 load selected quote index at base 1200; 2:0362 loads 1904 | 1200–1206, 1904 |
| Final Exam | FINAL.AD 3:08fa–09ef initializes eleven base/index pairs; 0b23 also loads 1105 | 1000, 1202, 1308, 1001, 1501, 1505, 1507, 1504, 1003, 1106, 1002; 1105 |
| Communications | COMMS.AD 5:1600, 6:0c5c–0cc4 and subsequent sound calls | 1700, 1100, 1101, 1910, 1900 |
| The Mission | MISSION.AD data segment 130:0432–04b9 contains base/index pairs; 012c has base 1600 with indices 0–1; code 15:018c loads 1912 | Explicit shared set in importer |
| Ship's Panels | PANELS.AD sound calls in segments 2, 4, 6, 7, 8, 11–13 | Panel effects plus shared voice/alert clips; explicit set in importer |
| Spock | SPOCK.AD sound calls in segments 5, 7, 8 | Spock clips plus shared voice/effect clips; explicit set in importer |

`tools/adadditionalaudio.py` now uses explicit IDs instead of assigning each
module an entire hundred-number range. `desktop/audio-manifests.json` and the
generated desktop catalog use those assignments. Sounder intentionally retains
all shared sounds and Jim.wav.

This fixes clip ownership in the existing reconstructed animations. Their event
timing and selection remain approximations; this is not a claim that every
original scene's sound sequence is reproduced. Original audio in additional
modules such as Scotty's and Tholian Web is still outside the implemented set.

`tests/startrek.mjs` exercises the animations and checks the expected sound IDs
for the corrected events, including the original WAV hash for Final Frontier.
This catches cross-wiring even when the wrongly selected clip exists.
