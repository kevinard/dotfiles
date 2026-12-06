"""Focused tests for Canopa session helpers, askpass, framebuffer fill and Settings boundaries."""
import importlib.machinery
import importlib.util
import io
import os
from pathlib import Path
import runpy
import shutil
import struct
import subprocess
import tempfile
from types import SimpleNamespace
import unittest

REPO = Path(__file__).resolve().parents[1]


class FramebufferHelper(unittest.TestCase):
    def test_fill_framebuffer_helper_encodes_geometry_and_skips_missing_device(self):
        loader = importlib.machinery.SourceFileLoader(
            'dotfiles_fill_fb', str(REPO / 'system/usr/local/libexec/executable_dotfiles-fill-fb')
        )
        spec = importlib.util.spec_from_loader(loader.name, loader)
        helper = importlib.util.module_from_spec(spec)
        loader.exec_module(helper)

        self.assertEqual(helper.parse_color('#10191d'), (0x10, 0x19, 0x1D))
        with self.assertRaises(ValueError):
            helper.parse_color('xyz')

        var_buf = bytearray(helper.VAR_SCREENINFO_SIZE)
        fix_buf = bytearray(helper.FIX_SCREENINFO_SIZE)
        struct.pack_into('=4I', var_buf, 0, 2, 2, 2, 2)
        struct.pack_into('=I', var_buf, 24, 32)
        struct.pack_into('=3I', var_buf, 32, 16, 8, 0)  # red
        struct.pack_into('=3I', var_buf, 44, 8, 8, 0)   # green
        struct.pack_into('=3I', var_buf, 56, 0, 8, 0)   # blue
        struct.pack_into('=3I', var_buf, 68, 24, 8, 0)  # transp
        # 2 pixels * 4 bytes = 8, plus 4 bytes of row stride padding -> 12 bytes/row * 2 rows = 24 bytes
        struct.pack_into('=I', fix_buf, 24, 24)
        struct.pack_into('=I', fix_buf, 48, 12)
        geometry = helper.decode_geometry(var_buf, fix_buf)
        expected_row = b'\x1d\x19\x10\xff' * 2 + b'\x00' * 4
        self.assertEqual(helper.render_buffer((0x10, 0x19, 0x1D), geometry, byteorder='little'), expected_row * 2)

        with tempfile.TemporaryDirectory() as temporary:
            self.assertEqual(helper.main(['10191d', '--device', str(Path(temporary) / 'missing-fb')]), 0)


class CanopaAskpass(unittest.TestCase):
    def test_assuan_data_is_decoded_only_on_success(self):
        helper = REPO / 'home/dot_local/bin/executable_canopa-ssh-askpass'
        exchange = runpy.run_path(str(helper))['exchange']
        data = b'D 12%25\nS STATUS ignored\nD 34\n'
        pinentry = SimpleNamespace(stdin=io.BytesIO(), stdout=io.BytesIO(data + b'OK\n'))
        self.assertEqual(exchange(pinentry, b'GETPIN'), b'12%34')
        self.assertEqual(pinentry.stdin.getvalue(), b'GETPIN\n')

        pinentry.stdout = io.BytesIO(data + b'ERR 1 cancelled\n')
        with self.assertRaises(RuntimeError):
            exchange(pinentry, b'GETPIN')


class CanopaPreferences(unittest.TestCase):
    def test_reapply_preserves_settings_owned_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, destination = root / 'source', root / 'home'
            destination.mkdir()
            shutil.copytree(REPO / 'home/dot_config/canopa', source)
            shutil.copytree(REPO / 'home/.chezmoitemplates', source / '.chezmoitemplates')
            shutil.copytree(REPO / 'home/.chezmoidata', source / '.chezmoidata')
            names = ('config.kdl', 'niri.kdl', 'niri-input.kdl', 'niri-displays.kdl', 'niri-custom.kdl', 'stasis.rune')
            for name in names:
                (destination / name).write_text('custom Settings preference\n')
            config = root / 'config.json'
            config.write_text('{"data":{"themeFlavour":"mocha","themeColor":"lavender"}}')
            command = ['chezmoi', '--source', str(source), '--destination', str(destination),
                       '--config', str(config), '--cache', str(root / 'cache'),
                       '--persistent-state', str(root / 'state'), 'apply']
            subprocess.run(command, check=True, capture_output=True, text=True)
            for name in names:
                self.assertEqual((destination / name).read_text(), 'custom Settings preference\n')

    def test_login_environment_reaches_activation_and_the_compositor(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            home = root / 'home with spaces'
            home.mkdir()
            binary_dir = root / 'bin'
            binary_dir.mkdir()
            (home / '.profile').write_text('export PATH="$HOME/.local/bin:$PATH"\nexport SSH_AUTH_SOCK="$HOME/managed-agent.socket"\n')
            activation = binary_dir / 'dbus-update-activation-environment'
            activation.write_text('#!/bin/sh\nprintf "%s\\n" "$PATH" "$SSH_AUTH_SOCK" "$@" > "$HOME/activation"\n')
            activation.chmod(0o755)
            app = binary_dir / 'compositor'
            app.write_text('#!/bin/sh\nprintf "%s\\n" "$PATH" "$SSH_AUTH_SOCK" "$@"\n')
            app.chmod(0o755)
            environment = os.environ | {'HOME': str(home), 'PATH': str(binary_dir) + ':/usr/bin:/bin'}
            result = subprocess.run(['/bin/sh', str(REPO / 'home/dot_local/bin/executable_desktop-session'),
                                     str(app), 'literal $(no-command) argument'], env=environment,
                                    text=True, capture_output=True, check=True)
            self.assertTrue(result.stdout.startswith(str(home / '.local/bin') + ':'))
            self.assertIn(str(home / 'managed-agent.socket'), result.stdout)
            self.assertIn('literal $(no-command) argument', result.stdout)
            self.assertIn('--systemd\nPATH\n', (home / 'activation').read_text())


if __name__ == '__main__':
    unittest.main()
