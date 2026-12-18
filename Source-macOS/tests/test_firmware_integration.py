from pathlib import Path
import sys
import shutil
import subprocess
import tempfile
import unittest


class FirmwareIntegrationTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('clang++') or shutil.which('g++'),'Requires a host C++ compiler')
    def test_actual_sketch_with_simulated_io(self):
        folder=Path(__file__).parent/'firmware_harness'
        compiler=shutil.which('clang++') or shutil.which('g++')
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/('firmware-test.exe' if sys.platform=='win32' else 'firmware-test')
            build=subprocess.run([compiler,'-std=c++11','-I',str(folder),str(folder/'test_firmware.cpp'),
                                  '-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            test=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(test.returncode,0,test.stdout+test.stderr)
            self.assertIn('FIRMWARE_INTEGRATION_PASS',test.stdout)


if __name__=='__main__':unittest.main()
