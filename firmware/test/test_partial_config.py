"""Compile the partial configuration contracts, never upload or open a device."""
import configparser
import os
from pathlib import Path
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
COMMON = ['NASEEM_PARTIAL_TEST=1', 'NASEEM_ENABLE_SGP30=1',
          'NASEEM_I2C_SDA_PIN=18', 'NASEEM_I2C_SCL_PIN=19']  # arbitrary fixtures
FIXTURE = COMMON + ['NASEEM_SENSOR_COMPILE_FIXTURE=1']


def compile_config(definitions, assertions=''):
    return subprocess.run([os.environ.get('CXX', 'g++'), '-std=c++11', '-fsyntax-only',
                           '-x', 'c++', '-I' + str(ROOT / 'firmware/include'),
                           *['-D' + item for item in definitions], '-'],
                          input='#include "display_config.h"\n' + assertions,
                          text=True, capture_output=True)


class PartialConfigurationTests(unittest.TestCase):
    def test_separate_fixture_and_verified_paths(self):
        for dust in (False, True):
            pins = ['NASEEM_ENABLE_PMS7003=1', 'NASEEM_PMS_RX_PIN=25', 'NASEEM_PMS_TX_PIN=26'] if dust else []
            for approval in ('NASEEM_SENSOR_COMPILE_FIXTURE=1', 'NASEEM_VERIFIED_WIRING=1'):
                with self.subTest(dust=dust, approval=approval):
                    result = compile_config(COMMON + pins + [approval])
                    self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotEqual(compile_config(COMMON + pins).returncode, 0)
            self.assertNotEqual(compile_config(FIXTURE + pins + ['NASEEM_VERIFIED_WIRING=1']).returncode, 0)

    def test_partial_cannot_inherit_pin_defaults(self):
        for flag in ('NASEEM_SENSOR_COMPILE_FIXTURE=1', 'NASEEM_VERIFIED_WIRING=1'):
            for missing in ('NASEEM_I2C_SDA_PIN=', 'NASEEM_I2C_SCL_PIN='):
                definitions = [x for x in COMMON if not x.startswith(missing)] + [flag]
                self.assertNotEqual(compile_config(definitions).returncode, 0)
            for pin in ('NASEEM_PMS_RX_PIN=25', 'NASEEM_PMS_TX_PIN=26'):
                self.assertNotEqual(compile_config(COMMON + [flag, 'NASEEM_ENABLE_PMS7003=1', pin]).returncode, 0)

    def test_partial_rejects_unrelated_enabled_devices(self):
        for definition in ('NASEEM_ENABLE_BME280=1', 'NASEEM_ENABLE_ILI9341=1', 'NASEEM_ENABLE_MQ7=1'):
            with self.subTest(definition=definition):
                self.assertNotEqual(compile_config(FIXTURE + [definition]).returncode, 0)
        no_sgp = [x for x in FIXTURE if x != 'NASEEM_ENABLE_SGP30=1']
        self.assertNotEqual(compile_config(no_sgp).returncode, 0)
        self.assertNotEqual(compile_config(['NASEEM_SENSOR_COMPILE_FIXTURE=1']).returncode, 0)

    def test_pin_conflicts_and_unsupported_pins_rejected(self):
        for bad_sda in (19, 0, 6, 12, 16, 34, -1, 99):
            definitions = [x for x in FIXTURE if not x.startswith('NASEEM_I2C_SDA_PIN=')]
            self.assertNotEqual(compile_config(definitions + [f'NASEEM_I2C_SDA_PIN={bad_sda}']).returncode, 0)
        for rx, tx in ((25, 25), (18, 26), (25, 19), (34, 26), (25, 6)):
            self.assertNotEqual(compile_config(FIXTURE + ['NASEEM_ENABLE_PMS7003=1',
                                f'NASEEM_PMS_RX_PIN={rx}', f'NASEEM_PMS_TX_PIN={tx}']).returncode, 0)

    def test_unsupported_arduino_target_rejected(self):
        self.assertNotEqual(compile_config(FIXTURE + ['ARDUINO=10819']).returncode, 0)
        result = compile_config(FIXTURE + ['ARDUINO=10819', 'CONFIG_IDF_TARGET_ESP32=1'])
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_boolean_flags_and_unimplemented_mq7(self):
        for name in ('NASEEM_SENSOR_COMPILE_FIXTURE', 'NASEEM_PARTIAL_TEST', 'NASEEM_ENABLE_MQ7'):
            self.assertNotEqual(compile_config([name + '=2']).returncode, 0)
        self.assertNotEqual(compile_config(['NASEEM_ENABLE_MQ7=1']).returncode, 0)

    def test_declared_fixture_profiles_keep_upload_guard_and_disabled_channels(self):
        config = configparser.ConfigParser(interpolation=None)
        config.read(ROOT / 'firmware/platformio.ini')
        def resolve(section, key):
            value = config[section][key]
            return re.sub(r'\$\{([^}]+)\}', lambda match: resolve(*match[1].rsplit('.', 1)), value)
        for name, dust in (('esp32-sgp30-compile-check', 0), ('esp32-sgp30-pms7003-compile-check', 1)):
            env = config['env:' + name]
            self.assertEqual(env['extra_scripts'], 'pre:../scripts/block_fixture_upload.py')
            self.assertEqual(env['extends'], 'env:esp32-scaffold')
            flags = resolve('env:' + name, 'build_flags').split()
            definitions = [flag[2:] for flag in flags if flag.startswith('-D')]
            assertions = '\n'.join(f'static_assert({key} == {value}, "{key}");' for key, value in {
                'NASEEM_SENSOR_COMPILE_FIXTURE': 1, 'NASEEM_VERIFIED_WIRING': 0,
                'NASEEM_PARTIAL_TEST': 1, 'NASEEM_ENABLE_SGP30': 1,
                'NASEEM_ENABLE_PMS7003': dust, 'NASEEM_ENABLE_BME280': 0,
                'NASEEM_ENABLE_ILI9341': 0, 'NASEEM_ENABLE_MQ7': 0}.items())
            result = compile_config(definitions, assertions)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn('BME280', resolve('env:' + name, 'lib_deps'))
            self.assertNotIn('ILI9341', resolve('env:' + name, 'lib_deps'))
        shared = config['partial_sgp30']['build_flags']
        self.assertNotIn('_PIN=', shared)
        self.assertNotIn('VERIFIED_WIRING=', shared)
        self.assertNotIn('COMPILE_FIXTURE=', shared)


if __name__ == '__main__':
    unittest.main()
