import sys
from pathlib import Path
from types import SimpleNamespace
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from native.local_ai import LocalAI, Yielded

class InferencePause(unittest.TestCase):
    def run_engine(self, reason, protected):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);helpers=root/'helpers';helpers.mkdir();(helpers/'engine').symlink_to(sys.executable)
            tv=SimpleNamespace(data=root,recording=None,job=None,lock=threading.RLock())
            ai=LocalAI(tv,helpers);ai.linux=True;ai._linux_priority_reason=lambda:reason[0]
            ai._priority=lambda:bool(reason[0]);start=time.monotonic()
            def pressure():
                time.sleep(.2);reason[0]=protected;time.sleep(1.2);reason[0]=None
            thread=threading.Thread(target=pressure);thread.start()
            try:
                result=ai._run('engine',['-c','import time\nfor i in range(10): time.sleep(.05)\nprint("completed")'],.9,lambda:False)
                self.assertEqual(result.strip(),'completed')
                if protected=='playback':self.assertGreater(time.monotonic()-start,1.2)
            finally:thread.join();ai.close()
    def test_playback_pressure_preserves_inference_and_excludes_wait_from_timeout(self):
        self.run_engine([None],'playback')
    def test_cpu_pressure_does_not_kill_inference_using_that_cpu(self):
        self.run_engine([None],'cpu')

if __name__=='__main__':unittest.main()
