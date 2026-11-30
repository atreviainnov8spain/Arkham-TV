"""Linux uses the DVB frontend, including on machines without IOKit."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from native import dvb_linux
from app import TV


class SoloHDLinuxTests(unittest.TestCase):
    def test_solo_frontend_preferred_with_kernel_delivery_systems(self):
        nodes = tuple(Path('/dev/dvb/adapter1') / name for name in ('frontend0','demux0','dvr0'))
        with patch.object(dvb_linux,'frontends',return_value=[('07ca:a835',nodes),('2040:8268',nodes)]), \
                patch('pathlib.Path.stat'), patch('os.access',return_value=True), \
                patch.object(dvb_linux,'frontend_info',return_value=(['DVB-T','DVB-T2','DVB-C'],'Si2168')):
            info, paths = dvb_linux.select_tuner()
        self.assertEqual(info['name'], 'Hauppauge WinTV-soloHD')
        self.assertTrue(info['soloHD'])
        self.assertIn('DVB-C',info['systems'])
        self.assertEqual(paths,nodes)

    def test_cable_job_reaches_linux_helper_with_operator_parameters(self):
        nodes = tuple(Path('/dev/dvb/adapter0') / name for name in ('frontend0','demux0','dvr0'))
        hardware = {'soloHD':True,'systems':['DVB-T','DVB-T2','DVB-C']}
        with tempfile.TemporaryDirectory() as temp:
            tv=TV(Path(temp))
            with patch.object(tv,'require_hardware',return_value=hardware), patch('sys.platform','linux'), \
                    patch('app.subprocess.Popen') as child:
                tv.start_scan(cable={'uhf':0,'frequency':330000000,'system':'DVB-C','symbolRate':6875000})
                cmd=child.call_args.args[0]
                self.assertEqual(cmd[2:4],['native.dvb_linux','cable'])
            with patch.object(sys,'argv',cmd[2:]), patch.object(dvb_linux,'select_tuner',return_value=(hardware,nodes)), \
                    patch('subprocess.run') as run, patch('signal.signal'), patch('builtins.print'):
                run.return_value.returncode=2
                self.assertEqual(dvb_linux.main(),0)
                self.assertEqual(run.call_args.args[0][-4:],['330000000','5','DVB-C','6875000'])

    def test_legacy_tuner_keeps_original_uhf_command(self):
        nodes = ('/dev/dvb/adapter0/frontend0','/dev/dvb/adapter0/demux0','/dev/dvb/adapter0/dvr0')
        with patch.object(sys,'argv',['dvb','scan','34','34']), \
                patch.object(dvb_linux,'select_tuner',return_value=({'systems':['DVB-T']},nodes)), \
                patch('subprocess.run') as run, patch('signal.signal'), patch('builtins.print'):
            run.return_value.returncode=2
            self.assertEqual(dvb_linux.main(),0)
            self.assertEqual(run.call_args.args[0],[str(dvb_linux.HELPER),*nodes,'34','3'])
