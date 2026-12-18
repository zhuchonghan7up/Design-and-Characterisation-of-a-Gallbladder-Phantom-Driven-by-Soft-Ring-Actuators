"""Regression tests: results computed by the earlier version serve as an independent reference; no hardware needed."""
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from motion import sample, compensate, pressure_text, pressure_value, pwm_for_pressure, PRESSURE_MAX, MotionTrace
from model_data import Assembly
from protocol import DEFAULTS

ROOT=Path(__file__).resolve().parents[1]


class MotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference=json.loads((ROOT/'tests/original_reference.json').read_text(encoding='utf-8'))

    def test_old_version_protocol_parity(self):
        for c in self.reference['cases']:
            with self.subTest(mode=c['mode'],time=c['elapsed']):
                self.assertEqual(sample(c['mode'],c['values'],c['elapsed']),(c['stage'],c['pwm']))

    def test_old_version_compensation_parity(self):
        self.assertEqual([compensate(i) for i in range(121)],self.reference['compensation'])

    def test_updated_pressure_table(self):
        expected = ['0.00','0.00','0.42','0.81','1.59','2.94','5.43','8.31','9.50',
                    '11.25','13.00','17.00','21.00','25.00','30.00','33.00','38.00',
                    '42.00','46.00','50.00','53.00','58.00','63.00','66.00','71.00']
        for channel in range(1,5):
            self.assertEqual([pressure_text(i,channel) for i in range(0,121,5)],expected)
            for target in (None,-1,float('nan'),121,125,130,150):
                self.assertEqual(pressure_text(target,channel),'—')
        self.assertEqual(pressure_text(12),'0.58')
        self.assertEqual(pressure_text(42),'10.20')
        self.assertEqual(pressure_text(57),'18.60')

    def test_pressure_to_pwm_inverse(self):
        # Every PWM above the dead band (0–5 = 0 kPa) maps back to itself.
        for target in range(5,121):
            if pressure_value(target) > 0:
                self.assertEqual(pwm_for_pressure(pressure_value(target)),target)
        self.assertEqual(pwm_for_pressure(0),0)
        self.assertEqual(pwm_for_pressure(9.5),40)
        self.assertEqual(pwm_for_pressure(35),77)
        self.assertEqual(pwm_for_pressure(PRESSURE_MAX),120)
        for kpa in (None,-0.1,float('nan'),PRESSURE_MAX+0.01):
            self.assertIsNone(pwm_for_pressure(kpa))

    def test_motion_response_and_stale_cap(self):
        t=MotionTrace()
        for now in range(0,1501,50):
            t.accept('S',now,[120]*4,False,now)
        self.assertAlmostEqual(t.levels[0],.95,places=6)
        t.snapshot(10000)
        self.assertEqual(t.elapsed,1750)
        level=t.levels[:]
        t.snapshot(20000)
        self.assertEqual(level,t.levels)
        t.accept('I',0,[0]*4,False,21000)
        self.assertEqual(t.levels,[0]*4)
        self.assertEqual(len(t.points),0)


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model=Assembly(ROOT/'assets/GallbladderDT.glb')

    def test_original_assembly_preserved(self):
        self.assertEqual(len(self.model.parts),169)
        self.assertEqual(sum(len(p.indices)//3 for p in self.model.parts),475668)
        self.assertEqual([sum(p.channel==i for p in self.model.parts) for i in range(4)],[40]*4)

    def test_deformation_changes_mesh_and_resets_exactly(self):
        a=self.model
        for mode in 'PSGN':
            a.deform(mode,[.5,.3,.8,.1])
            self.assertTrue(all(np.isfinite(p.current).all() for p in a.parts))
            self.assertTrue(any(not np.array_equal(p.vertices,p.current) for p in a.parts))
        a.deform('I',[0]*4)
        self.assertTrue(all(np.array_equal(p.vertices,p.current) for p in a.parts))

    def test_connected_vertices_share_deformation(self):
        a=self.model
        a.deform('P',[.7,.5,.3,.2])
        base=np.concatenate([p.vertices for p in a.parts])
        deformed=np.concatenate([p.current for p in a.parts])
        _,inverse=np.unique(base,axis=0,return_inverse=True)
        order=np.argsort(inverse)
        duplicates=inverse[order][1:]==inverse[order][:-1]
        self.assertTrue(np.allclose(deformed[order][1:][duplicates],deformed[order][:-1][duplicates]))


if __name__=='__main__':
    unittest.main()
