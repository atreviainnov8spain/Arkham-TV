"""Regression: a multiplex locking after 4.75s must survive a channel scan."""
import unittest
from unittest.mock import patch
from native import af9035

class ScanAcquisition(unittest.TestCase):
    def test_slow_multiplex_is_not_discarded(self):
        clock = [0.0]
        class Receiver:
            lock_signal = af9035.USB.lock_signal
            def tune(self, frequency):
                self.started = clock[0]
            def register(self, address):
                return int(clock[0] - self.started >= 4.75)
            def transport(self):
                clock[0] += .5
                return b'\x47' + b'\0' * 187
        with patch.object(af9035.time, 'monotonic', side_effect=lambda: clock[0]), patch.object(af9035.time, 'sleep', side_effect=lambda n: clock.__setitem__(0, clock[0] + n)):
            transport = af9035.sample(Receiver(), 27, 6)
        self.assertGreaterEqual(len(transport), 188)
        self.assertGreaterEqual(clock[0], 10.75)

if __name__ == '__main__': unittest.main()
