"""A broadcast joined mid-GOP can have audio well before the first video DTS."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from native.linux_playback import LIVE_FRAGMENT_CLOCK


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg tools")
class LinuxFragmentClock(unittest.TestCase):
    def test_late_video_keeps_its_offset_even_when_player_ignores_edits(self):
        encoders = subprocess.check_output(["ffmpeg", "-hide_banner", "-encoders"], text=True)
        demuxers = subprocess.check_output(["ffmpeg", "-hide_banner", "-demuxers"], text=True)
        if "libx264 " not in encoders or " lavfi " not in demuxers:
            self.skipTest("the synthetic broadcast needs FFmpeg with lavfi and libx264")

        def offset(path, *options):
            result = subprocess.check_output([
                "ffprobe", "-v", "error", *options, "-show_packets",
                "-show_entries", "packet=stream_index,pts_time", "-of", "json", path,
            ])
            first = {}
            for packet in json.loads(result)["packets"]:
                first.setdefault(packet["stream_index"], float(packet["pts_time"]))
            return first[0] - first[1]

        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            source = folder / "broadcast.ts"
            subprocess.run([
                "ffmpeg", "-v", "error", "-itsoffset", "0.8", "-f", "lavfi",
                "-i", "color=s=160x90:r=25:d=2", "-f", "lavfi",
                "-i", "sine=sample_rate=48000:duration=3", "-map", "0:v", "-map", "1:a",
                "-c:v", "libx264", "-threads:v", "1", "-bf", "2", "-fps_mode", "passthrough",
                "-c:a", "aac", str(source),
            ], check=True)
            expected = offset(source)
            self.assertGreater(expected, 0.6)
            subprocess.run([
                "ffmpeg", "-v", "error", "-i", source, "-map", "0:v", "-map", "0:a",
                "-c", "copy", "-bsf:a", "aac_adtstoasc", "-f", "hls", "-hls_segment_type", "fmp4", *LIVE_FRAGMENT_CLOCK,
                folder / "live.m3u8",
            ], check=True)
            media = folder / "fragment.mp4"
            media.write_bytes((folder / "init.mp4").read_bytes() + (folder / "live0.m4s").read_bytes())
            self.assertAlmostEqual(offset(media, "-ignore_editlist", "1"), expected, delta=.005)


if __name__ == "__main__":
    unittest.main()
