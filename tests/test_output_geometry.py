import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop'))
from lock_prepare import output_geometry


class OutputGeometryTests(unittest.TestCase):
    def test_fractional_and_mixed_scale_outputs(self):
        monitors = [
            dict(name='eDP-1', width=2880, height=1920, scale=1.6),
            dict(name='DP-1', width=3840, height=2160, scale=2),
            dict(name='DP-2', width=1920, height=1080, scale=1),
        ]
        self.assertEqual(output_geometry(monitors), {
            'eDP-1': dict(width=1800, height=1200, scale=1.6),
            'DP-1': dict(width=1920, height=1080, scale=2),
            'DP-2': dict(width=1920, height=1080, scale=1),
        })

    def test_rotated_and_flipped_rotated_modes(self):
        for transform in range(8):
            dimensions = (1920, 1080) if transform % 2 == 0 else (1080, 1920)
            output = output_geometry([dict(name='DP-1', width=3840, height=2160, scale=2, transform=transform)])['DP-1']
            self.assertEqual((output['width'], output['height']), dimensions)

    def test_invalid_output_does_not_hide_valid_ones(self):
        for scale in [0, -1, float('nan'), float('inf'), None]:
            monitors = [dict(name='bad', width=2880, height=1920, scale=scale), dict(name='good', width=1920, height=1080)]
            self.assertEqual(output_geometry(monitors), {'good': dict(width=1920, height=1080, scale=1)})


if __name__ == '__main__':
    unittest.main()
