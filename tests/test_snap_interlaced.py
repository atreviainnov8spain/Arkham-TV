"""The Parallels Snap must classify copied video before exposing it to WebKit."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app import TV
from native.audio import AudioLevels


class SnapInterlacedPlayback(unittest.TestCase):
    def test_first_fragment_selects_desktop_compatibility_without_blocking_original_recordings(self):
        for inspected, order, fallback in ((True, "tt", True), (True, "unknown", True),
                                            (True, "progressive", False), (False, "tt", False)):
            with self.subTest(inspected=inspected, order=order), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                tv = TV(folder)
                channel = "570000000-533"
                tv.channels[channel] = {"id": channel, "width": 1920, "height": 1080}
                for name in ("init.mp4", "segment-000000.m4s"):
                    (folder / name).touch()
                stream = {"id": "a" * 16, "channel": channel, "folder": folder,
                          "video_mode": "copy", "levels": AudioLevels(), "checking_scan_type": inspected}
                tv.stream = stream
                metadata = {"streams": [{"codec_type": "video", "width": 1920, "height": 1080,
                                         "field_order": order}], "packets": [{"dts_time": "0.0"}]}
                with patch("app.subprocess.check_output", return_value=json.dumps(metadata).encode()), \
                        patch("app.platform.system", return_value="Linux"), patch.object(tv, "start_stream") as restart:
                    tv.remember_stream_size(stream)
                self.assertEqual(restart.called, fallback)
                self.assertNotIn(channel, tv.linux_copy_failed)
                self.assertFalse(stream.get("checking_scan_type"))
                if fallback:
                    self.assertEqual(tv.linux_copy_reason[channel], "snap-parallels-interlaced")
                else:
                    self.assertEqual(stream["levels"].video_start, 0)
