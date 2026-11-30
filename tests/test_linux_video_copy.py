import io
import threading
import unittest
from types import SimpleNamespace
from native.audio import AudioLevels
from native.audio_tracks import AudioTracks
from native.linux_playback import can_copy_video
from native.mobile import MobileSession

class VideoCopyPolicy(unittest.TestCase):
    def test_h264_uses_original_video_with_flat_or_processed_audio(self):
        self.assertTrue(can_copy_video('h264',0))
        self.assertTrue(can_copy_video('h264',250))
    def test_existing_encoder_remains_for_compatibility_and_video_padding(self):
        for codec in [None,'mpeg2video','hevc','mpeg4']:
            self.assertFalse(can_copy_video(codec,0))
        self.assertFalse(can_copy_video('h264',-250))
        self.assertFalse(can_copy_video('h264',0,mobile=True))
        self.assertFalse(can_copy_video('h264',0,failed=True))
        self.assertFalse(can_copy_video('h264',0,profile='High 10'))
    def test_packet_pts_can_start_at_one_and_invalid_timestamps_are_ignored(self):
        levels=AudioLevels()
        levels.read(io.BytesIO(b'video:1:N/A\nvideo:2:nan\nvideo:3:1.48\nvideo:4:1.52\n'))
        self.assertEqual(levels.video_start,1.48)
    def test_existing_encoder_clock_is_preserved(self):
        levels=AudioLevels();levels.read(io.BytesIO(b'video:0:0\nvideo:1:0.04\n'))
        self.assertEqual(levels.video_start,0)

class MobileShutdown(unittest.TestCase):
    def test_status_is_available_while_shutdown_waits_for_a_request(self):
        entered=threading.Event();release=threading.Event();answered=threading.Event()
        class Server:
            def shutdown(self):entered.set();release.wait(2)
            def server_close(self):pass
        session=MobileSession(None,None,None,RuntimeError);session.server=Server()
        closer=threading.Thread(target=session.stop);closer.start()
        try:
            self.assertTrue(entered.wait(1))
            def status():
                self.assertIsNone(session.status()['url']);answered.set()
            reader=threading.Thread(target=status);reader.start()
            self.assertTrue(answered.wait(.5),'Session lock held during blocking shutdown')
        finally:
            release.set();closer.join(2)
            if 'reader' in locals():reader.join(2)

if __name__=='__main__':unittest.main()
