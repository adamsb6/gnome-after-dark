"""Check original record boundaries independently of renderer approximations."""
import json
import hashlib
from pathlib import Path
import struct
import sys
import unittest
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from adextract import Resource
from adstartrek import animation_groups, sickbay_data, planet_metadata
from adstartrek_texture import original_segments
from PIL import Image


def pascal(text):
    data = text.encode('cp1252')
    return bytes([len(data)]) + data


class StarTrekImportTests(unittest.TestCase):
    def test_diagnosis_pascal_lengths_not_null_terminators(self):
        fields = ['Vulcan condition', 'Caf\u00e9 symptoms', '', 'A\0B']
        data = b''.join(map(pascal, fields)) + bytes(17)
        record = Resource(1, 42, data)
        result = sickbay_data([record], {1: 'SKDI'})
        self.assertEqual(result['diagnosticCases']['42'], dict(zip(
            ('name', 'symptoms', 'treatment', 'notes'), fields)))
        for invalid in (data[:3], b''.join(map(pascal, fields)) + b'\x01'):
            with self.assertRaises(ValueError):
                sickbay_data([Resource(1, 42, invalid)], {1: 'SKDI'})

    def test_profile_fixed_fields_and_pattern_follow_the_variable_tag(self):
        selectors = bytes(range(10))
        values = list(range(1000, 1030))
        pattern = bytes(range(30))
        data = selectors + struct.pack('<30H', *values) + b'\x04' + pascal('RigFever') + pattern
        profile = sickbay_data([Resource(2, 106, data)], {2: 'SKSD'})['medicalProfiles']['106']
        self.assertEqual(profile, dict(selectors=list(selectors),
            gauges=[values[i:i + 5] for i in range(0, 30, 5)], mode=4,
            tag='RigFever', pattern=[list(pattern[i:i + 5]) for i in range(0, 30, 5)]))
        for invalid in (data[:70], data[:73], data[:-1], data + b'\x01'):
            with self.assertRaises(ValueError):
                sickbay_data([Resource(2, 106, invalid)], {2: 'SKSD'})

    def test_ainf_preserves_flags_source_rects_and_empty_frames(self):
        # A decoded bitmap can be padded; source bounds must remain literal.
        data = struct.pack('<7H8h', 256, 0, 0, 102, 113, 2, 23,
            0, 0, 46, 80, 0, 0, 0, 0)
        group = animation_groups([Resource(3, 1400, data)], {3: 'AINF'}, {'1400': {}})['1400']
        self.assertEqual(group['flags'], 23)
        self.assertNotIn('palette', group)
        self.assertEqual(group['frameCount'], 2)
        self.assertEqual(group['frames'], ['1400'])
        self.assertEqual(group['frameRects'], {'1400': [0, 0, 46, 80], '1401': [0, 0, 0, 0]})
        with self.assertRaises(ValueError):
            animation_groups([Resource(3, 1400, data[:-1])], {3: 'AINF'}, {})

    def test_shipped_metadata_contains_original_sickbay_records_and_bounds(self):
        manifest = json.loads((ROOT / 'all/art/startrek/sickbay/index.json').read_text())
        self.assertEqual(len(manifest['diagnosticCases']), 22)
        self.assertEqual(manifest['diagnosticCases']['1']['name'], 'Alkaloid Poisoning')
        self.assertEqual(manifest['diagnosticCases']['1']['treatment'], 'None')
        self.assertEqual(set(manifest['medicalProfiles']), {'100', *map(str, range(106, 128))})
        heartbeat = manifest['medicalProfiles']['100']
        self.assertEqual(heartbeat['tag'], 'heartbeat')
        self.assertEqual(heartbeat['gauges'][0], [236, 120, 85, 70, 50])
        self.assertTrue(all(len(row) == 5 for row in heartbeat['gauges'] + heartbeat['pattern']))
        mission = json.loads((ROOT / 'all/art/startrek/mission/index.json').read_text())
        self.assertEqual(mission['groups']['4230']['frameRects']['4233'], [0, 0, 0, 0])
        brain = json.loads((ROOT / 'all/art/startrek/brain-cells/index.json').read_text())
        self.assertEqual(brain['groups']['1400']['frameRects']['1400'], [0, 0, 46, 80])
        self.assertEqual(brain['bitmaps']['1400']['h'], 81)

    def test_original_texture_fields_have_complete_bounded_and_hashed_values(self):
        manifest = json.loads((ROOT / 'all/art/startrek/planetary-atlas/index.json').read_text())
        planets = {p['id']: p for p in manifest['planets']}
        maps = {p['id']: p['textureMap'] for p in manifest['planets'] if 'textureMap' in p}
        self.assertEqual(len(maps), 69)
        for ident, field in maps.items():
            self.assertEqual((field['w'], field['h']), (64, 64))
            self.assertEqual(len(field['surface']), 4096)
            self.assertEqual(len(field['detail']), 4096)
            values = field['surface'] + field['detail']
            self.assertTrue(all(isinstance(value, int) and 0 <= value <= 15 for value in values))
            self.assertEqual(hashlib.sha256(bytes(values)).hexdigest(), field['sha256'])
            self.assertEqual(field['seed'], planets[ident]['recordId'])
            sampled = field['sampledSurface']
            self.assertEqual((sampled['w'], sampled['h']), (56, 56))
            self.assertEqual(sampled['values'], [field['surface'][(y * 64 // 56) * 64 + x * 64 // 56]
                for y in range(56) for x in range(56)])
            combined = field['combined']
            self.assertEqual((combined['w'], combined['h']), (2 * planets[ident]['renderSize'], planets[ident]['renderSize']))
            self.assertEqual(len(combined['indices']), combined['w'] * combined['h'])
            self.assertTrue(all(0 <= index <= 15 for index in combined['indices']))
            self.assertEqual(hashlib.sha256(bytes(combined['indices'])).hexdigest(), combined['sha256'])
        self.assertEqual(maps[129]['sha256'], '3d706a12592370be1c33cdec10ef2a8952b70970d3e351b2d49eb9410f906499')
        self.assertEqual(maps[129]['combined']['sha256'], 'aad186561882ee93e39e5eb39e5eb33510f30bd3e787dc73a1551af202a73f4c')

    def test_planet_record_controls_image_or_procedural_path_and_diameter(self):
        records = planet_metadata([Resource(4, 201, struct.pack('<5H', 201, 2, 108, 0, 0)),
            Resource(4, 129, struct.pack('<5H', 129, 129, 144, 0, 1))], {4: 'PLNT'})
        self.assertEqual(records[201], dict(recordId=201, textureId=2, renderSize=108,
            procedural=False, textureSeed=201, staticBitmap='2002'))
        self.assertEqual(records[129]['renderSize'], 144)
        self.assertTrue(records[129]['procedural'])
        self.assertIsNone(records[129]['staticBitmap'])
        atlas = ROOT / 'all/art/startrek/planetary-atlas'
        for rid in (2000, 2001, 2002):
            with Image.open(atlas / (str(rid) + '.png')) as image:
                self.assertEqual(image.getchannel('A').getextrema(), (255, 255))

    def test_original_globe_projection_tables_cover_every_render_size(self):
        atlas = json.loads((ROOT / 'all/art/startrek/planetary-atlas/index.json').read_text())
        tables = atlas['projectionTables']
        self.assertEqual(set(tables), {str(p['renderSize']) for p in atlas['planets']})
        for size, table in tables.items():
            diameter = int(size)
            self.assertEqual(table['mapWidth'], diameter * 2)
            self.assertEqual(table['radius'], diameter // 2)
            self.assertEqual(len(table['rowHalfWidths']), diameter // 2)
            self.assertEqual(len(table['equatorOffsets']), 256)
            for values in (table['rowHalfWidths'], table['equatorOffsets']):
                self.assertEqual(values[0], 0)
                self.assertEqual(values, sorted(values))
                self.assertTrue(all(0 <= value < diameter // 2 for value in values))
            self.assertEqual(hashlib.sha256(bytes(table['rowHalfWidths'] + table['equatorOffsets'])).hexdigest(), table['sha256'])
        self.assertEqual(tables['144']['rowHalfWidths'][:5], [0, 11, 16, 20, 23])
        self.assertEqual(tables['144']['sha256'], 'da7a2203cff73ee31c4e03ee4d94a87aded3637bd5026c477d79485ed3fdd46c')

    def test_texture_loader_rejects_an_unverified_binary_before_parsing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'PLANETS.AD'
            path.write_bytes(b'An unverified binary must never be executed.')
            with self.assertRaisesRegex(ValueError, 'verified only'):
                original_segments(path)

    def test_bitmap_fonts_exclude_the_two_registration_rows(self):
        for path in (ROOT / 'all/art/startrek').glob('*/index.json'):
            manifest = json.loads(path.read_text())
            self.assertEqual(len(manifest['fonts']), 6 if path.parent.name == 'communications' else 3)
            for font in manifest['fonts'].values():
                bitmap = manifest['bitmaps'][font['bitmap']]
                with Image.open(path.parent / bitmap['file']) as image:
                    self.assertEqual(image.height, font['ascent'] + font['descent'])
                    self.assertEqual(image.height, font['sourceHeight'] - 2)
                    self.assertEqual(font['registrationRows'], 2)
                    self.assertEqual((image.width, image.height), (bitmap['w'], bitmap['h']))
                    self.assertTrue(all(0 <= x < image.width for x in font['offsets']))
                    # Source footer marks every glyph start; those marks must
                    # not survive as a solid line under otherwise blank text.
                    alpha = image.getchannel('A')
                    marked = sum(alpha.getpixel((x, image.height - 1)) > 0 for x in font['offsets'])
                    self.assertLess(marked, len(font['offsets']) // 2)


if __name__ == '__main__': unittest.main()
