import struct
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from admedia import expand_szdd, fat12_files, extract_floppy, installer_strings
from adaudio import normalise_adpcm_wave


def chunk(tag, data):
    return tag + struct.pack('<I', len(data)) + data + (b'\0' if len(data) % 2 else b'')


class MediaTests(unittest.TestCase):
    def test_szdd_literals_and_truncated_input(self):
        packed = b'SZDD\x88\xf0\x27\x33AT' + struct.pack('<I', 5) + b'\x1fHello'
        self.assertEqual(expand_szdd(packed), b'Hello')
        with self.assertRaises(ValueError): expand_szdd(packed[:-1])
        self.assertEqual(expand_szdd(b'plain'), b'plain')

    def test_fat12_extracts_and_expands_a_compressed_file(self):
        packed = b'SZDD\x88\xf0\x27\x33AT' + struct.pack('<I', 5) + b'\x1fHello'
        image = bytearray(5*512)
        struct.pack_into('<HBH', image, 11, 512, 1, 1)
        image[16] = 1; struct.pack_into('<H', image, 17, 16); struct.pack_into('<H', image, 22, 1)
        image[512:518] = b'\xf0\xff\xff\xff\x0f\0'
        image[1024:1035] = b'HELLO   TX_'; image[1035] = 32
        struct.pack_into('<H', image, 1050, 2); struct.pack_into('<I', image, 1052, len(packed))
        image[1536:1536+len(packed)] = packed
        self.assertEqual(list(fat12_files(image)), [('HELLO.TX_', packed)])
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder); (path/'disk.img').write_bytes(image)
            self.assertEqual(extract_floppy(path/'disk.img', path/'out'), 1)
            self.assertEqual((path/'out/HELLO.TXT').read_bytes(), b'Hello')
        image[515:518] = b'\x02\0\0'
        with self.assertRaises(ValueError): list(fat12_files(image))

    def test_installer_data_is_parsed_without_running_it(self):
        data=b'prefixa\x0a\0archivekeya\x7f\0short'
        self.assertIn(b'archivekey', list(installer_strings(data)))
        self.assertNotIn(b'short', list(installer_strings(data)))

    def test_adpcm_trims_only_an_impossible_tail_and_preserves_sample_count(self):
        fmt=struct.pack('<HHIIHH',2,1,11025,5578,256,4)
        body=b'WAVE'+chunk(b'fmt ',fmt)+chunk(b'fact',struct.pack('<I',491))+chunk(b'data',b'\0'*258)
        data=b'RIFF'+struct.pack('<I',len(body))+body
        cleaned,samples=normalise_adpcm_wave(data)
        self.assertEqual(samples,491)
        self.assertEqual(struct.unpack_from('<I',cleaned,cleaned.index(b'data')+4)[0],256)
        # A partial block with a predictor header is kept, unlike the two-byte tail.
        body=b'WAVE'+chunk(b'fmt ',fmt)+chunk(b'data',b'\0'*263)
        valid=b'RIFF'+struct.pack('<I',len(body))+body
        self.assertEqual(normalise_adpcm_wave(valid)[0],valid)


if __name__ == '__main__': unittest.main()
