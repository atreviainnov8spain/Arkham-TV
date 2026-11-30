import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import app
from native import solohd
from native.transport import Transport


class SoloHDTests(unittest.TestCase):
    def test_frontend_selection_by_usb_identity(self):
        with patch('app.subprocess.check_output', return_value=(
                '+-o A835\n"idVendor" = 1994\n"idProduct" = 43061\n'
                '+-o soloHD\n"idVendor" = 8256\n"idProduct" = 33384\n')):
            self.assertEqual(app.mac_usb(), solohd.DEVICE)
        with patch('app.subprocess.check_output', return_value='+-o A835\n"idVendor" = 1994\n"idProduct" = 43061'):
            self.assertEqual(app.mac_usb(), '07ca:a835')

    def test_two_cable_multiplexes_never_share_capture_by_uhf_zero(self):
        t = Transport.__new__(Transport)
        t.frequency, t.cable = 330000000, True
        ch = {'uhf': 0, 'frequency': t.frequency, 'system': 'DVB-C','symbolRate': 6875000}
        self.assertTrue(t.matches(ch))
        self.assertFalse(t.matches({**ch,'frequency':338000000}))
        self.assertEqual(solohd.parse_mux(solohd.mux_spec(ch)), (0,330000000,'DVB-C',6875000))
        with self.assertRaises(ValueError):
            solohd.parse_mux('0:330000000:DVB-C:0')

    def test_cable_scan_keeps_other_frequencies_and_terrestrial_services(self):
        with tempfile.TemporaryDirectory() as temp:
            tv = app.TV(Path(temp))
            def service(freq, uhf, system):
                return {'id':f'{freq}-100','sid':100,'frequency':freq,'uhf':uhf,'system':system,'name':'Channel'}
            channels = [service(338000000,0,'DVB-C'),service(522000000,27,'DVB-T')]
            tv.channels = {c['id']: c for c in channels}
            with patch.object(tv,'require_hardware',return_value={'soloHD':True}), patch('app.subprocess.Popen') as popen:
                cable=service(330000000,0,'DVB-C')
                tv.start_scan(cable=cable)
                self.assertIn('0:330000000:DVB-C:6900000',popen.call_args.args[0])
                tv.job['output'].write_text(json.dumps([cable]))
                tv.job['process'].poll.return_value=0
                tv.finish_scan()
            self.assertEqual(set(tv.channels),{c['id'] for c in [*channels,cable]})
