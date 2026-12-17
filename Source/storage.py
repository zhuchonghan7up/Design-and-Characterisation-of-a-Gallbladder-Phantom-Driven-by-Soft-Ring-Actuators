"""User settings are saved in Qt's system settings location, never inside the app bundle, and are not shared with older versions."""
import json
import math
from PySide6.QtCore import QSettings
from protocol import DEFAULTS, validate
from dataclasses import asdict
from sensors import SensorSettings


class SettingsStore:
    TARGET_HOLD_KEYS = {'G': 'progressive_hold', 'N': 'individual_hold'}

    def __init__(self, settings=None):
        self.store = settings if settings is not None else QSettings('PhantomLab','GallbladderNativePython')

    def load(self):
        defaults = {k:list(v) for k,v in DEFAULTS.items()}
        data = self.store.value('parameters','')
        if not data:
            return 'P',defaults,False
        try:
            d = json.loads(data)
            if d['selected'] not in DEFAULTS or type(d['locked']) is not bool:
                raise ValueError('Invalid saved settings')
            params = {k:validate(k,d['settings'][k],15) for k in DEFAULTS}
            if params['S'][0]!=params['S'][1]:
                raise ValueError('Tonic start must equal minimum')
            return d['selected'],params,d['locked']
        except (ValueError,TypeError,KeyError):
            return 'P',defaults,False

    def save(self,selected,settings,locked):
        params = {k:validate(k,v,15) for k,v in settings.items()}
        self.store.setValue('parameters',json.dumps(dict(selected=selected,settings=params,locked=locked)))
        self.store.sync()
        if self.store.status()!=QSettings.NoError:
            raise OSError('Could not save parameters')

    def labels(self):
        try:
            d = json.loads(self.store.value('labels','[null,null,null,null]'))
            if len(d)!=4:
                raise ValueError('Four labels required')
            result = []
            for point in d:
                if point is None:
                    result.append(None)
                elif isinstance(point, list) and len(point)==2 and all(math.isfinite(float(x)) for x in point):
                    result.append([max(0,min(1,float(x))) for x in point])
                else:
                    raise ValueError('Invalid label position')
            return result
        except (ValueError,TypeError):
            return [None]*4

    def save_labels(self,labels):
        self.store.setValue('labels',json.dumps(labels))

    def sensor_settings(self):
        try:return SensorSettings.load(json.loads(self.store.value('sensors','{}')))
        except (ValueError,TypeError):return SensorSettings()

    def save_sensor_settings(self,settings):
        settings.validate()
        self.store.setValue('sensors',json.dumps(asdict(settings)))
        self.store.sync()
        if self.store.status()!=QSettings.NoError:raise OSError('Could not save sensor settings.')

    def language(self):
        code = self.store.value('language', 'en')
        return code if code in ('en', 'zh') else 'en'

    def save_language(self, code):
        if code not in ('en', 'zh'):
            raise ValueError('Unsupported language')
        self.store.setValue('language', code)
        self.store.sync()

    def tonic_hold(self):
        return self.store.value('tonic_hold', False, type=bool)

    def save_tonic_hold(self, enabled):
        self.store.setValue('tonic_hold', bool(enabled))
        self.store.sync()

    def target_hold(self, mode):
        return self.store.value(self.TARGET_HOLD_KEYS[mode], False, type=bool)

    def save_target_hold(self, mode, enabled):
        self.store.setValue(self.TARGET_HOLD_KEYS[mode], bool(enabled))
        self.store.sync()

    def peristaltic_hold(self):
        return self.store.value('peristaltic_hold', False, type=bool)

    def save_peristaltic_hold(self, enabled):
        self.store.setValue('peristaltic_hold', bool(enabled))
        self.store.sync()
