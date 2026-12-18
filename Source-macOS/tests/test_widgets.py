from PySide6.QtCore import QCoreApplication, QEvent
"""Without a window server, use QT_QPA_PLATFORM=offscreen. This does not claim to test the GPU."""
import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication
from storage import SettingsStore
from window import MainWindow
from protocol import validate


class WidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.store=SettingsStore(QSettings(str(Path(self.tmp.name)/'settings.ini'),QSettings.IniFormat))
        self.window=MainWindow(load_3d=False,store=self.store)

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
        self.app.processEvents()
        self.tmp.cleanup()

    def test_live_only_controls(self):
        from PySide6.QtWidgets import QPushButton, QComboBox
        w=self.window
        self.assertFalse(w.start_button.isEnabled())
        texts=[b.text() for b in w.findChildren(QPushButton)]
        for removed in ('↑','←','⌂','→','↓','Preview Start','Preview Stop'):
            self.assertNotIn(removed,texts)
        self.assertFalse(hasattr(w,'preview_checkbox'))
        self.assertFalse(hasattr(w,'baudrate'))
        self.assertEqual(w.controller.baudrate,9600)

    def test_lock_persists_and_restore_respects_lock(self):
        w=self.window
        w.inputs[0].setValue(70)
        w.lock_checkbox.setChecked(True)
        self.assertTrue(w.locked)
        w.restore()
        self.assertEqual(w.settings['P'][0],70)
        self.assertTrue(all(not x.isEnabled() for x in w.inputs.values()))
        self.assertEqual(self.store.load()[1]['P'][0],70)
        w.lock_checkbox.setChecked(False)
        w.restore()
        self.assertEqual(w.settings['P'][0],77)

    def test_invalid_parameters_and_empty_individual(self):
        w=self.window
        w.settings['P'][0]=121
        with self.assertRaisesRegex(ValueError,'120'):
            validate('P',w.settings['P'],w.mask)
        w.select_mode('N')
        w.tube_checks[0].setChecked(False)
        with self.assertRaisesRegex(ValueError,'Select'):
            w.validated_values()

    def test_edit_does_not_change_active_hardware_values(self):
        w=self.window
        w.accept_state(dict(mode='P',stage=0,targets=[80,0,0,80],
            raw=[108,0,0,108],elapsed=500,mask=15,preview=False))
        w.inputs[0].setValue(70)
        self.assertEqual(w.current['targets'][0],80)
        self.assertEqual(w.settings['P'][0],70)

    def test_pressure_box_follows_and_sets_pwm(self):
        w=self.window
        w.inputs[0].setValue(40)
        self.assertAlmostEqual(w.pressure_inputs[0].value(),9.5)
        w.pressure_inputs[0].setValue(35.0)
        self.assertEqual(w.settings['P'][0],77)
        self.assertEqual(w.inputs[0].value(),77)
        w.inputs[0].setValue(120)
        self.assertEqual(w.settings['P'][0],120)
        self.assertEqual(w.pressure_inputs[0].value(),71.0)
        w.inputs[0].setValue(121)
        self.assertEqual(w.inputs[0].value(),120)
        w.select_mode('N')
        self.assertEqual(sorted(w.pressure_inputs),[1,4,7,10])
        w.pressure_inputs[4].setValue(71.0)
        self.assertEqual(w.settings['N'][4],120)
        w.select_mode('S')
        self.assertEqual(sorted(w.pressure_inputs),[1,2])
        w.mask=0; w.render_fields()
        self.assertFalse(any(b.isEnabled() for b in w.pressure_inputs.values()))

    def test_parse_status_keeps_target_and_raw_distinct(self):
        w=self.window
        c=w.controller
        c.ready=True
        c.on_line('STATE,P,0,80,0,0,80,108,0,0,108,50,15')
        self.assertEqual(w.current['targets'],[80,0,0,80])
        self.assertEqual(w.current['raw'],[108,0,0,108])
        self.assertIn('38.00',w.readouts[0][1].text())
        old=w.current
        c.on_line('STATE,P,0,NaN,0,0,80,108,0,0,108,50,15')
        self.assertIs(w.current,old)

    def test_shared_pressure_labels_use_two_decimals(self):
        w=self.window
        w.accept_state(dict(mode='S',stage=0,targets=[40]*4,raw=[73]*4,
                            elapsed=500,mask=15,preview=False))
        for pwm,pressure in w.readouts:
            self.assertIn('9.50',pressure.text())
            self.assertIn('40',pwm.text())

    def test_mode_selection_does_not_stop_hardware(self):
        w=self.window
        state=dict(mode='P',stage=0,targets=[80,0,0,80],raw=[108,0,0,108],elapsed=500,mask=15,preview=False)
        w.accept_state(state)
        w.select_mode('G')
        self.assertEqual(w.current['mode'],'P')
        self.assertEqual(w.trace.mode,'P')


if __name__=='__main__':
    unittest.main()
