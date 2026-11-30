import io
import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from native.diagnostics import report

class DiagnosticPrivacy(unittest.TestCase):
    def test_report_is_read_only_and_excludes_recording_and_transcript_content(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'assets').mkdir();(root/'assets/version.txt').write_text('1.12.1\n')
            data=root/'profile';data.mkdir();(data/'ia-local').mkdir()
            recording={'folder':str(root/'My videos'),'jobs':[{'id':'1'*16,'state':'done','title':'PRIVATE_TITLE','file':str(root/'PRIVATE_FILE.mp4')}]}
            path=data/'grabaciones.json';path.write_text(json.dumps(recording));before=path.read_bytes()
            (data/'ia-local/diagnostico.json').write_text(json.dumps({'date':'test','engine':'whisper-cli','stage':'exit','returncode':-4,'text':'PRIVATE_TRANSCRIPT'}))
            with patch('native.recordings.platform.system',return_value='Linux'):
                result=report(root,data,{'ready':True})
            self.assertEqual(path.read_bytes(),before)
            text=json.dumps(result)
            self.assertNotIn('PRIVATE',text)
            self.assertEqual(result['lastEngineError']['returncode'],-4)
            self.assertEqual(result['recordingFolder'],str(root/'My videos'))

    def test_live_video_diagnostic_only_keeps_technical_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'assets').mkdir();(root/'assets/version.txt').write_text('1.12.13\n')
            data=root/'profile';data.mkdir();(data/'port').write_text('8858')
            payload={'stream':{'videoMode':'copy','videoCodec':'h264','ready':True,'videoFallback':None,
                'channel':'PRIVATE_CHANNEL','transcript':'PRIVATE_TRANSCRIPT'}}
            with patch('native.diagnostics.urlopen',return_value=io.BytesIO(json.dumps(payload).encode())) as request:
                result=report(root,data,{'ready':True})
            request.assert_called_once_with('http://127.0.0.1:8858/api/status',timeout=1)
            self.assertEqual(result['liveVideo'],{'mode':'copy','codec':'h264','ready':True,'fallback':None})
            self.assertNotIn('PRIVATE',json.dumps(result))

if __name__=='__main__':unittest.main()
