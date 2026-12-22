"""Exercise the installer in disposable homes without a user bus or remote."""

import os
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Ownership(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = h = Path(tmp.name)
        self.units = h / '.config/systemd/user'
        self.drop = self.units / 'omarchy-rclone.timer.d/schedule.conf'
        self.plugin = h / '.config/omarchy/plugins/community.rclone'
        self.log = h / 'calls'
        self.log.touch()
        self.env = dict(HOME=str(h), PATH=f'{h}/bin:/usr/bin', TMPDIR=str(h))
        (h / 'bin').mkdir()
        (h / 'Notes').mkdir()
        for name in ('systemctl', 'omarchy', 'omarchy-shell', 'rclone', 'notify-send'):
            stub = h / 'bin' / name
            stub.write_text("""#!/bin/sh
case "$*" in
  *FragmentPath*) echo "${FRAGMENT:-$HOME/.config/systemd/user/$3}";;
  *ActiveState*) echo inactive;;
  *) echo "${0##*/} $*" >> "$HOME/calls";;
esac
""")
            stub.chmod(0o700)

    def install(self, action, root=ROOT, success=True):
        args = [root / 'install', action]
        if action == 'setup':
            args += [self.home / 'Notes', 'fixture', 'Test']
        proc = sp.run(args, env=self.env, capture_output=True, text=True)
        self.assertEqual(proc.returncode == 0, success, proc)

    def test_unrelated_service(self):
        self.plugin.mkdir(parents=True)
        (self.plugin / 'manifest.json').touch()
        self.units.mkdir(parents=True)
        for src in (ROOT / 'systemd').iterdir():
            shutil.copy(src, self.units)
        self.install('remove', success=False)
        self.assertFalse(self.log.read_text())
        for src in (ROOT / 'systemd').iterdir():
            self.assertEqual(src.read_bytes(), (self.units / src.name).read_bytes())
    def pause(self, success=True, minutes="15"):
        proc = sp.run([self.plugin / 'drive', 'pause', minutes], env=self.env, capture_output=True)
        self.assertEqual(proc.returncode == 0, success, proc)

    def test_schedule_lifecycle(self):
        saved = self.home / '.local/state/omarchy-rclone/schedule.saved'
        saved.parent.mkdir(parents=True)
        saved.write_text('private')
        self.install('setup')
        self.pause()
        schedule = self.drop.read_bytes()
        self.install('remove')
        self.assertFalse(self.drop.exists())
        self.install('resume')
        self.assertEqual(self.drop.read_bytes(), schedule)
        self.assertEqual(saved.read_text(), 'private')

    def test_existing_drop(self):
        self.drop.parent.mkdir(parents=True)
        self.drop.write_text('private')
        self.install('setup', success=False)
        self.assertFalse(self.plugin.exists())
        self.assertEqual(self.drop.read_text(), 'private')

    def test_modified_drop(self):
        self.install('setup')
        self.pause()
        self.drop.write_text('private')
        self.log.write_text('')
        self.pause(success=False, minutes="60")
        self.assertNotIn("systemctl", self.log.read_text())
        self.install('remove')
        self.assertEqual(self.drop.read_text(), 'private')
        self.install('resume', success=False)

    def test_symlink_drop(self):
        self.install('setup')
        target = self.home / 'private'
        target.touch()
        self.drop.parent.mkdir(exist_ok=True)
        self.drop.unlink(missing_ok=True)
        self.drop.symlink_to(target)
        self.pause(success=False, minutes="60")
        self.install('remove')
        self.assertTrue(self.drop.is_symlink())
        self.assertEqual(target.read_bytes(), b'')

    def test_shadowed_unit(self):
        self.install('setup')
        self.env['FRAGMENT'] = '/elsewhere/timer'
        self.log.write_text('')
        self.install('remove', success=False)
        self.assertFalse(self.log.read_text())

    def test_missing_schedule_is_not_recreated(self):
        self.install('setup')
        self.drop.unlink()
        self.pause(success=False)
        self.assertFalse(self.drop.exists())

    def test_modified_timer(self):
        self.install('setup')
        self.log.write_text('')
        unit = self.units / 'omarchy-rclone.timer'
        unit.write_text('private')
        self.install('remove', success=False)
        self.install('start', success=False)
        self.assertEqual(unit.read_text(), 'private')
        self.assertFalse(self.log.read_text())

    def test_unit_symlink(self):
        self.install('setup')
        unit = self.units / 'omarchy-rclone-watch.service'
        target = self.home / 'target'
        unit.rename(target)
        unit.symlink_to(target)
        self.log.write_text('')
        self.install('remove', success=False)
        self.assertTrue(unit.is_symlink())
        self.assertFalse(self.log.read_text())

    def test_native_upgrade(self):
        shutil.copytree(ROOT, self.plugin, ignore=shutil.ignore_patterns('.git', 'dist', 'tests'))
        self.install('setup', self.plugin)
        self.log.write_text('')
        self.install('remove', success=False)
        self.assertFalse(self.log.read_text())
        (self.plugin / 'systemd/omarchy-rclone.timer').write_text('new version')
        self.install('remove', self.plugin)
        self.assertFalse((self.units / 'omarchy-rclone.timer').exists())
        self.assertTrue((self.plugin / 'install').exists())

    def test_bad_override_parent(self):
        self.drop.parent.parent.mkdir(parents=True)
        self.drop.parent.touch()
        self.install('setup', success=False)
        self.assertFalse(self.plugin.exists())
        self.assertFalse((self.units / 'omarchy-rclone.service').exists())

    def test_symlink_override_directory(self):
        self.drop.parent.parent.mkdir(parents=True)
        self.drop.parent.symlink_to(self.home)
        self.install('setup', success=False)
        self.assertFalse((self.home / 'schedule.conf').exists())
        self.assertFalse(self.plugin.exists())

    def test_dangling_unit(self):
        self.units.mkdir(parents=True)
        path = self.units / 'omarchy-rclone-folder@.service'
        path.symlink_to(self.home / 'missing')
        self.install('setup', success=False)
        self.assertTrue(path.is_symlink())
        self.assertFalse(self.plugin.exists())

    def test_replaced_template(self):
        self.install('setup')
        path = self.units / 'omarchy-rclone-folder@.service'
        path.rename(self.home / 'original')
        shutil.copy(self.home / 'original', path)
        self.log.write_text('')
        self.install('remove', success=False)
        self.assertTrue(path.exists())
        self.assertFalse(self.log.read_text())

    def test_missing_receipt(self):
        self.install('setup')
        (self.home / '.local/state/omarchy-rclone/units.json').unlink()
        self.log.write_text('')
        self.install('remove', success=False)
        self.assertTrue(self.drop.exists())
        self.assertFalse(self.log.read_text())

    def test_bad_resume_config(self):
        config = self.home / '.config/omarchy-rclone.json'
        config.parent.mkdir()
        config.write_text('broken')
        self.install('resume', success=False)
        self.assertFalse(self.plugin.exists())
        self.assertFalse((self.home / '.local/bin/omarchy-rclone').is_symlink())


if __name__ == "__main__":
    unittest.main()
