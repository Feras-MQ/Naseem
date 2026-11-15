"""Execute the actual fixture guard with inert SCons target context; no uploads."""
from pathlib import Path
import runpy
import sys
import types
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/block_fixture_upload.py'

class FixtureUploadGuardTests(unittest.TestCase):
    def execute(self, targets):
        class FixtureError(Exception):
            pass
        package = types.ModuleType('SCons')
        script = types.ModuleType('SCons.Script')
        errors = types.ModuleType('SCons.Errors')
        script.COMMAND_LINE_TARGETS = targets
        errors.UserError = FixtureError
        with patch.dict(sys.modules, {'SCons': package, 'SCons.Script': script, 'SCons.Errors': errors}):
            try:
                runpy.run_path(str(SCRIPT))
            except FixtureError:
                return False
        return True

    def test_upload_and_program_targets_always_rejected(self):
        for target in ('upload', 'uploadfs', 'uploadfsota', 'program', 'upload-custom'):
            with self.subTest(target=target):
                self.assertFalse(self.execute([target]))
                self.assertFalse(self.execute(['buildprog', target]))

    def test_build_targets_allowed(self):
        for targets in ([], ['buildprog'], ['clean'], ['size']):
            with self.subTest(targets=targets):
                self.assertTrue(self.execute(targets))


if __name__ == '__main__':
    unittest.main()
