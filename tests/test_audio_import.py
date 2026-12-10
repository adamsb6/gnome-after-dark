"""Resource names must keep the Windows resource type, not just a numeric ID."""
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from adaudio import directory, source_for
from adextract import Resource


class AudioImportTests(unittest.TestCase):
    def test_sound_and_bitmap_with_same_id_keep_distinct_names(self):
        def record(kind, rid, name):
            data = b'CLASS\0' + name.encode() + b'\0'
            return struct.pack('<HHH', 6 + len(data), kind | 32768, rid | 32768) + data
        resource = Resource(15, 1, record(2, 1, 'MARBLES') + record(3000, 1, 'ONSCREEN'))
        names = directory([resource])
        self.assertEqual(names[(2, 1)], 'MARBLES')
        self.assertEqual(names[(3000, 1)], 'ONSCREEN')

    def test_release_disambiguates_rainforest_from_classic_rain(self):
        root = Path('/disc')
        self.assertEqual(source_for({'id': 'rainforest', 'edition': 'RAIN.AD 4.0'}, root), root / 'AD40/RAIN.AD')
        self.assertEqual(source_for({'id': 'hardrain', 'edition': 'RAIN.AD 3.x'}, root), root / 'CLASSIC/RAIN.AD')

    def test_star_trek_import_preserves_verified_shared_cue_assignments(self):
        import json
        from adadditionalaudio import ST_SOUND
        modules = json.loads((Path(__file__).resolve().parents[1] / 'desktop/audio-manifests.json').read_text())['modules']
        self.assertEqual(ST_SOUND['final-frontier'], [1005])
        self.assertEqual(ST_SOUND['horta'], [1700])
        self.assertIn(1800, ST_SOUND['brain-cells'])
        self.assertNotIn(1800, ST_SOUND['final-frontier'])
        shared = modules['star-trek-sounder']['cues']
        for name, ids in ST_SOUND.items():
            self.assertEqual(modules['star-trek-' + name]['cues'],
                             {str(key): shared[str(key)] for key in ids})
