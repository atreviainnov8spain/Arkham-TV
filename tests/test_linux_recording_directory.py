import os
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from native.recordings import Recordings, default_recording_folder

class VideoDirectory(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.home=Path(self.temp.name);(self.home/'.config').mkdir()
        self.env=patch.dict(os.environ,{'HOME':str(self.home)},clear=True);self.env.start();self.addCleanup(self.env.stop)
        self.linux=patch('native.recordings.platform.system',return_value='Linux');self.linux.start();self.addCleanup(self.linux.stop)
    def test_localized_xdg_directory_is_used(self):
        (self.home/'.config/user-dirs.dirs').write_text('XDG_VIDEOS_DIR="$HOME/Vídeos"\n')
        self.assertEqual(default_recording_folder(),self.home/'Vídeos/Arkham TV')
    def test_custom_xdg_location_can_be_created_later(self):
        (self.home/'.config/user-dirs.dirs').write_text('XDG_VIDEOS_DIR="'+str(self.home/'Mis vídeos')+'"\n')
        self.assertEqual(default_recording_folder(),self.home/'Mis vídeos/Arkham TV')
    def test_snap_uses_real_home_and_existing_spanish_directory(self):
        (self.home/'Vídeos').mkdir()
        with patch.dict(os.environ,{'SNAP_REAL_HOME':str(self.home),'HOME':str(self.home/'snap/arkham-tv/53')}):
            self.assertEqual(default_recording_folder(),self.home/'Vídeos/Arkham TV')
    def test_explicit_recording_location_is_preserved(self):
        data=self.home/'data';data.mkdir();custom=self.home/'Disco externo'
        recordings=Recordings(data,default_recording_folder());recordings.set_folder(str(custom))
        self.assertEqual(Recordings(data,self.home/'Otro default').folder,custom.resolve())
    def test_old_default_migrates_without_moving_existing_recordings(self):
        data=self.home/'data';data.mkdir();old=self.home/'Videos/Arkham TV';old.mkdir(parents=True)
        movie=old/'existing.mp4';movie.write_bytes(b'preserved recording')
        job={'id':'1'*16,'state':'done','folder':str(old),'file':str(movie)}
        (data/'grabaciones.json').write_text(json.dumps({'folder':str(old),'jobs':[job]}))
        new=self.home/'Vídeos/Arkham TV'
        recordings=Recordings(data,new)
        self.assertEqual(recordings.folder,new)
        self.assertEqual(recordings.playable_path('1'*16),movie)
        self.assertEqual(movie.read_bytes(),b'preserved recording')
    def test_explicit_legacy_location_is_not_migrated(self):
        data=self.home/'data';data.mkdir();old=self.home/'Videos/Arkham TV'
        recordings=Recordings(data,old);recordings.set_folder(str(old))
        self.assertEqual(Recordings(data,self.home/'Vídeos/Arkham TV').folder,old.resolve())
    def test_shell_text_in_config_is_never_executed(self):
        marker=self.home/'unexpected'
        (self.home/'.config/user-dirs.dirs').write_text('XDG_VIDEOS_DIR="$(touch '+str(marker)+')"\n')
        default_recording_folder();self.assertFalse(marker.exists())

if __name__=='__main__':unittest.main()
