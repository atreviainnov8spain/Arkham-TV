import unittest
from native.audio_tracks import AudioTracks, Table

def pmt(stream_type):
    # MPEG-2 PMT carrying one video and one Spanish AAC track.
    body=bytearray(b'\x02\xb0\x00\x00\x65\xc1\x00\x00\xe1\x00\xf0\x00')
    body.extend(bytes([stream_type,0xe1,0x00,0xf0,0x00]))
    body.extend(b'\x0f\xe1\x01\xf0\x06\x0a\x04spa\x00')
    length=len(body)-3+4;body[1]=0xb0|(length>>8);body[2]=length&255
    crc=0xffffffff
    for byte in body:
        crc^=byte<<24
        for _ in range(8):crc=((crc<<1)^0x04c11db7)&0xffffffff if crc&0x80000000 else (crc<<1)&0xffffffff
    return bytes(body)+crc.to_bytes(4,'big')

class PMTVideo(unittest.TestCase):
    def test_video_codec_is_discovered_without_losing_audio_track_descriptors(self):
        catalog=AudioTracks();table=Table(catalog,100)
        table.read_section(pmt(0x1b),{})
        self.assertEqual(catalog.video_codec(101),'h264')
        self.assertEqual(catalog.wait(101,0)[0]['pid'],257)
        self.assertEqual(catalog.snapshot()[101][0]['language'],'spa')
    def test_codec_change_replaces_hint_without_reusing_stale_h264(self):
        catalog=AudioTracks();table=Table(catalog,100)
        table.read_section(pmt(0x1b),{});table.read_section(pmt(0x02),{})
        self.assertEqual(catalog.video_codec(101),'mpeg2video')
        self.assertEqual(len(catalog.snapshot()[101]),1)

if __name__=='__main__':unittest.main()
