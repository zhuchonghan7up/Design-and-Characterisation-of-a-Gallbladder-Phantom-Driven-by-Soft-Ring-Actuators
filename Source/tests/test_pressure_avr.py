"""Compile the actual pressure conversion with AVR 16-bit integers (no hardware)."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


class PressureAvrTests(unittest.TestCase):
    def test_pressure_conversion_with_avr_integer_width(self):
        found=shutil.which('avr-g++')
        if not found:
            # Toolchain bundled with the Arduino IDE: %LOCALAPPDATA%\Arduino15 on Windows, ~/Library/Arduino15 on the Mac.
            tools='packages/arduino/tools/avr-gcc'
            roots=[Path(os.environ.get('LOCALAPPDATA',''))/'Arduino15',Path.home()/'Library/Arduino15']
            candidates=sorted(p for root in roots for p in (root/tools).glob('*/bin/avr-g++*'))
            found=str(candidates[-1]) if candidates else None
        if not found:self.skipTest('Requires Arduino AVR toolchain')
        header=Path(__file__).resolve().parents[1]/'firmware/PumpControlMega/SensorCore.h'
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'probe.cpp';asm=Path(tmp)/'probe.s'
            # Copy the header to a temporary folder and include it by relative name: avr-g++ on Windows cannot open a non-ASCII path written in #include.
            shutil.copy(header,tmp)
            src.write_text('#include "SensorCore.h"\n'
                'static_assert(sizeof(int)==2,"AVR int must be 16-bit");\n'
                'extern "C" int32_t pressure97(){SensorCore s;s.pressureSample(97,100);return s.pressurePa;}\n'
                'extern "C" bool valid97(){SensorCore s;s.pressureSample(97,100);return s.pressureValid;}\n'
                'extern "C" int32_t pressure512(){SensorCore s;s.pressureSample(512,100);return s.pressurePa;}\n',encoding='utf-8')
            subprocess.run([found,'-mmcu=atmega2560','-Os','-std=gnu++11','-S',str(src),'-o',str(asm)],
                           check=True,capture_output=True,text=True)
            code=asm.read_text(encoding='utf-8')
            def read_result(name,registers,signed=False):
                body=code.split(name+':',1)[1].split('.size',1)[0]
                self.assertNotIn('call',body)
                values={int(reg):int(a or b)&255 for reg,a,b in
                    re.findall(r'ldi\s+r(\d+),\s*(?:lo8\((-?\d+)\)|(-?\d+))',body)}
                n=sum(values[reg]<<(8*i) for i,reg in enumerate(registers))
                if signed and n&(1<<(8*len(registers)-1)):n-=1<<(8*len(registers))
                return n
            self.assertEqual(read_result('pressure97',[22,23,24,25],True),-65)
            self.assertEqual(read_result('valid97',[24]),1)
            self.assertEqual(read_result('pressure512',[22,23,24,25],True),5006)
