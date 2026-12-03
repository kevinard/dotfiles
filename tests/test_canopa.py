"""Exercise Canopa migration and install boundaries without changing the host."""
from contextlib import redirect_stdout
import importlib.machinery
import importlib.util
import io
import json
import os
from pathlib import Path
import runpy
import shutil
import stat
import struct
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]


def load(name):
    loader = importlib.machinery.SourceFileLoader(name.replace('-', '_'), str(REPO / 'scripts' / name))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


class CanopaInstall(unittest.TestCase):
    def setUp(self):
        self.installer = load('install-canopa')
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.state = self.root / 'state'
        self.state.mkdir()

    def test_local_binary_migration_retains_unrelated_tools_and_original_symlink(self):
        local = self.root / 'bin'
        local.mkdir()
        (local / 'canopa').write_text('old binary')
        (local / 'canopa-shell').symlink_to('/missing/development-binary')
        (local / 'my-tool').write_text('keep')
        with redirect_stdout(io.StringIO()):
            self.installer.retire_companions(self.state, local)
            self.installer.retire_companions(self.state, local)
        backups = list(self.state.glob('companions-*'))
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / 'canopa').read_text(), 'old binary')
        self.assertEqual(os.readlink(backups[0] / 'canopa-shell'), '/missing/development-binary')
        self.assertEqual((local / 'my-tool').read_text(), 'keep')
        self.assertFalse((local / 'canopa').exists())

    def test_complete_packages_skip_compiler_but_missing_binary_or_changed_package_does_not(self):
        system = self.root / 'usr'
        for name in (*self.installer.PROGRAMS, 'stasis', '../lib/canopa/niri'):
            binary = system / 'bin' / name
            binary.parent.mkdir(parents=True, exist_ok=True)
            binary.write_text('test binary')
            binary.chmod(0o755)
        versions = 'canopa 0.1.0-1\ncanopa-compositor 0.1.0-1\ncanopa-login 0.1.0-1\nstasis 1.7.0-1'
        (self.state / 'dotfiles-installed-packages').write_text(
            self.installer.REVISION + '\n' + self.installer.STASIS_REVISION + '\n' + versions + '\n')
        with patch.object(self.installer, 'package_versions', return_value=versions), \
                patch.object(self.installer, 'run') as commands:
            self.assertTrue(self.installer.installed(self.state, self.root / 'config.kdl', system))
            commands.assert_called_once_with([system / 'bin/canopa', 'config', 'check', '--file', self.root / 'config.kdl'])
            (system / 'bin/canopa-polkit').unlink()
            self.assertFalse(self.installer.installed(self.state, self.root / 'config.kdl', system))
        with patch.object(self.installer, 'package_versions', return_value='changed'):
            (system / 'bin/canopa-polkit').write_text('restored binary')
            (system / 'bin/canopa-polkit').chmod(0o755)
            self.assertFalse(self.installer.installed(self.state, self.root / 'config.kdl', system))

    def test_build_only_and_failed_build_never_install_or_migrate(self):
        config = self.root / 'config/canopa/config.kdl'
        config.parent.mkdir(parents=True)
        config.write_text('schema-version 1\n')
        environment = {'XDG_CONFIG_HOME': str(self.root / 'config'),
                       'XDG_STATE_HOME': str(self.root / 'state'),
                       'XDG_CACHE_HOME': str(self.root / 'cache')}
        for failed in (False, True):
            with self.subTest(failed=failed), patch.dict(os.environ, environment), \
                    patch.object(self.installer.os, 'geteuid', return_value=1000), \
                    patch.object(self.installer.platform, 'freedesktop_os_release', return_value={'ID': 'arch'}), \
                    patch.object(self.installer.platform, 'machine', return_value='x86_64'), \
                    patch.object(self.installer, 'build_canopa', side_effect=RuntimeError('failed') if failed else None,
                                 return_value=([self.root / 'canopa.pkg'], '1.95.0')), \
                    patch.object(self.installer, 'build_stasis', return_value=[self.root / 'stasis.pkg']), \
                    patch.object(self.installer, 'run') as commands, \
                    patch.object(self.installer, 'retire_companions') as retire, redirect_stdout(io.StringIO()):
                if failed:
                    with self.assertRaisesRegex(RuntimeError, 'failed'):
                        self.installer.main(['--build-only'])
                else:
                    self.installer.main(['--build-only'])
                commands.assert_not_called()
                retire.assert_not_called()
        self.assertFalse((self.state / 'canopa/dotfiles-installed-packages').exists())

    def test_install_failure_or_active_desktop_preserves_local_binaries_and_unit_overrides(self):
        for mode in ('active', 'transaction-fails', 'success'):
            with self.subTest(mode=mode):
                root = self.root / mode
                config = root / 'config/canopa/config.kdl'
                config.parent.mkdir(parents=True)
                config.write_text('schema-version 1\n')
                binary = root / '.local/bin/canopa'
                binary.parent.mkdir(parents=True)
                binary.write_text('previous binary')
                unit = root / 'config/systemd/user/canopa-shell.service'
                unit.parent.mkdir(parents=True)
                unit.write_text('previous unit')
                environment = {'XDG_CONFIG_HOME': str(root / 'config'), 'GNUPGHOME': str(root / 'gnupg'),
                               'XDG_STATE_HOME': str(root / 'state'), 'XDG_CACHE_HOME': str(root / 'cache')}

                def execute(argv, **kwargs):
                    if argv[0] == 'sudo' and mode == 'transaction-fails':
                        raise subprocess.CalledProcessError(1, argv)
                    return subprocess.CompletedProcess(argv, 0)

                with patch.dict(os.environ, environment), \
                        patch.object(self.installer.Path, 'home', return_value=root), \
                        patch.object(self.installer.os, 'geteuid', return_value=1000), \
                        patch.object(self.installer.platform, 'freedesktop_os_release', return_value={'ID': 'arch'}), \
                        patch.object(self.installer.platform, 'machine', return_value='x86_64'), \
                        patch.object(self.installer, 'installed', return_value=False), \
                        patch.object(self.installer, 'build_canopa', return_value=([root / 'canopa.pkg'], '1.95.0')), \
                        patch.object(self.installer, 'build_stasis', return_value=[root / 'stasis.pkg']), \
                        patch.object(self.installer, 'package_versions', return_value='installed packages'), \
                        patch.object(self.installer.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0 if mode == 'active' else 3)), \
                        patch.object(self.installer, 'run', side_effect=execute) as commands, redirect_stdout(io.StringIO()):
                    if mode == 'success':
                        self.installer.main([])
                    else:
                        with self.assertRaises((RuntimeError, subprocess.CalledProcessError)):
                            self.installer.main([])
                state = root / 'state/canopa'
                if mode == 'success':
                    self.assertFalse(binary.exists())
                    self.assertFalse(unit.exists())
                    self.assertEqual(next(state.glob('companions-*/canopa')).read_text(), 'previous binary')
                    self.assertEqual(next(state.glob('units-*/canopa-shell.service')).read_text(), 'previous unit')
                    self.assertTrue((state / 'dotfiles-installed-packages').exists())
                    self.assertEqual(commands.call_args_list[-1].args[0], ['systemctl', '--user', 'daemon-reload'])
                else:
                    self.assertEqual(binary.read_text(), 'previous binary')
                    self.assertEqual(unit.read_text(), 'previous unit')
                    self.assertFalse((state / 'dotfiles-installed-packages').exists())
                    self.assertFalse((root / 'gnupg').exists())


PACKAGED_GREETD = """# Packaged Canopa greetd config
[terminal]
vt = 1

[default_session]
command = "dbus-run-session /usr/bin/canopa-greeter session --compositor niri"
user = "canopa-greeter"
"""

PACKAGED_SESSION = """[Desktop Entry]
Name=Canopa
Comment[fr]=Environnement de bureau Canopa
Exec=/usr/bin/canopa-session
TryExec=/usr/lib/canopa/niri
Type=Application
DesktopNames=canopa;niri;
"""


class CanopaLogin(unittest.TestCase):
    def test_wrappers_route_stdout_to_journal_and_are_idempotent(self):
        provision = load('provision-canopa-login')
        wrapped_greetd = provision.wrap_greeter_config(PACKAGED_GREETD)
        self.assertIn(
            'command = "/usr/bin/systemd-cat -t canopa-greeter -- dbus-run-session '
            '/usr/bin/canopa-greeter session --compositor niri"\n',
            wrapped_greetd,
        )
        self.assertEqual(len(wrapped_greetd.splitlines()), len(PACKAGED_GREETD.splitlines()))
        self.assertEqual(provision.wrap_greeter_config(wrapped_greetd), wrapped_greetd)

        wrapped_session = provision.wrap_session_desktop(PACKAGED_SESSION)
        self.assertIn('Comment[fr]=Environnement de bureau Canopa\n', wrapped_session)
        self.assertIn(
            'Exec=/usr/bin/systemd-cat -t canopa-session -- /usr/bin/canopa-session\n',
            wrapped_session,
        )
        self.assertEqual(provision.wrap_session_desktop(wrapped_session), wrapped_session)

        with self.assertRaises(ValueError):
            provision.wrap_greeter_config('[terminal]\nvt = 1\n')
        with self.assertRaises(ValueError):
            provision.wrap_session_desktop('[Desktop Entry]\nName=Canopa\n')

    def test_preview_does_not_write_configuration_or_select_a_display_manager(self):
        provision = load('provision-canopa-login')
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'packaged.toml'
            destination = root / 'greetd.toml'
            session_source = root / 'packaged-canopa.desktop'
            session_destination = root / 'local-canopa.desktop'
            plymouth_destination = root / '90-retain-splash.conf'
            greetd_dropin_destination = root / '90-handoff-backdrop.conf'
            fill_fb_destination = root / 'dotfiles-fill-fb'
            source.write_text(PACKAGED_GREETD)
            destination.write_text('existing login\n')
            session_source.write_text(PACKAGED_SESSION)
            with patch.object(provision, 'SOURCE', source), \
                    patch.object(provision, 'DESTINATION', destination), \
                    patch.object(provision, 'SESSION_SOURCE', session_source), \
                    patch.object(provision, 'SESSION_DESTINATION', session_destination), \
                    patch.object(provision, 'PLYMOUTH_DROPIN_DESTINATION', plymouth_destination), \
                    patch.object(provision, 'GREETD_DROPIN_DESTINATION', greetd_dropin_destination), \
                    patch.object(provision, 'FILL_FB_DESTINATION', fill_fb_destination), \
                    patch.object(provision.subprocess, 'run') as commands, redirect_stdout(io.StringIO()):
                provision.main([])
            commands.assert_not_called()
            self.assertEqual(destination.read_text(), 'existing login\n')
            self.assertFalse(session_destination.exists())
            self.assertFalse(plymouth_destination.exists())
            self.assertFalse(greetd_dropin_destination.exists())
            self.assertFalse(fill_fb_destination.exists())

    def test_apply_validates_first_backs_up_manager_and_does_not_restart_it(self):
        provision = load('provision-canopa-login')
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'packaged.toml'
            destination = root / 'etc/greetd/config.toml'
            session_source = root / 'packaged-canopa.desktop'
            session_destination = root / 'usr/local/share/wayland-sessions/canopa.desktop'
            plymouth_destination = root / 'etc/systemd/system/plymouth-quit.service.d/90-retain-splash.conf'
            greetd_dropin_destination = root / 'etc/systemd/system/greetd.service.d/90-handoff-backdrop.conf'
            fill_fb_destination = root / 'usr/local/libexec/dotfiles-fill-fb'
            source.write_text(PACKAGED_GREETD)
            destination.parent.mkdir(parents=True)
            destination.write_text('existing login\n')
            session_source.write_text(PACKAGED_SESSION)
            manager = root / 'etc/systemd/system/display-manager.service'
            manager.parent.mkdir(parents=True)
            manager.symlink_to('/usr/lib/systemd/system/sddm.service')
            (root / 'etc/arch-release').touch()

            def isolated_path(value):
                return root / str(value).lstrip('/') if str(value).startswith(('/etc/', '/var/')) else Path(value)

            def execute(argv, **kwargs):
                if argv[:2] == ['systemctl', 'get-default']:
                    return subprocess.CompletedProcess(argv, 0, stdout='graphical.target\n')
                if argv[:2] == ['systemctl', 'is-enabled']:
                    return subprocess.CompletedProcess(argv, 0, stdout='enabled\n')
                return subprocess.CompletedProcess(argv, 0, stdout='')

            with patch.object(provision, 'SOURCE', source), \
                    patch.object(provision, 'DESTINATION', destination), \
                    patch.object(provision, 'SESSION_SOURCE', session_source), \
                    patch.object(provision, 'SESSION_DESTINATION', session_destination), \
                    patch.object(provision, 'PLYMOUTH_DROPIN_DESTINATION', plymouth_destination), \
                    patch.object(provision, 'GREETD_DROPIN_DESTINATION', greetd_dropin_destination), \
                    patch.object(provision, 'FILL_FB_DESTINATION', fill_fb_destination), \
                    patch.object(provision, 'Path', side_effect=isolated_path), \
                    patch.object(provision.os, 'geteuid', return_value=0), \
                    patch.object(provision.subprocess, 'run', side_effect=execute) as commands, \
                    redirect_stdout(io.StringIO()):
                provision.main(['--apply'])
            self.assertIn('/usr/bin/systemd-cat -t canopa-greeter -- ', destination.read_text())
            self.assertIn(
                'Exec=/usr/bin/systemd-cat -t canopa-session -- /usr/bin/canopa-session\n',
                session_destination.read_text(),
            )
            self.assertIn('plymouth quit --retain-splash', plymouth_destination.read_text())
            self.assertIn('/usr/local/libexec/dotfiles-fill-fb 10191d', greetd_dropin_destination.read_text())
            self.assertEqual(stat.S_IMODE(fill_fb_destination.stat().st_mode), 0o755)
            self.assertEqual(stat.S_IMODE(greetd_dropin_destination.stat().st_mode), 0o644)
            backups = list((root / 'var/backups/dotfiles-canopa-login').iterdir())
            self.assertEqual((backups[0] / 'config.toml').read_text(), 'existing login\n')
            self.assertEqual((backups[0] / 'previous-display-manager').read_text(), '/usr/lib/systemd/system/sddm.service\n')
            self.assertEqual((backups[0] / 'previous-getty-tty1').read_text(), 'enabled\n')
            self.assertEqual([call.args[0] for call in commands.call_args_list], [
                ['/usr/bin/canopa-greeter', '--canopa-config', '/etc/canopa/greeter.kdl', 'check-config'],
                ['systemctl', 'get-default'],
                ['systemctl', 'is-enabled', 'getty@tty1.service'],
                ['systemctl', 'daemon-reload'],
                ['systemctl', 'disable', 'getty@tty1.service'],
                ['systemctl', 'disable', 'sddm.service'],
                ['systemctl', 'enable', '--force', 'greetd.service']])

    def test_automatic_apply_keeps_an_existing_display_manager_without_sudo(self):
        provision = load('provision-canopa-login')
        loaded = subprocess.CompletedProcess([], 0, stdout='loaded\n')
        with patch.object(provision.subprocess, 'run', return_value=loaded) as commands, redirect_stdout(io.StringIO()):
            provision.main(['--apply', '--if-unconfigured'])
        self.assertEqual(commands.call_count, 1)
        self.assertEqual(commands.call_args.args[0][-1], 'display-manager.service')

    def test_automatic_apply_sets_graphical_boot_and_rolls_back_on_enable_failure(self):
        provision = load('provision-canopa-login')
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'packaged.toml'
            destination = root / 'etc/greetd/config.toml'
            session_source = root / 'packaged-canopa.desktop'
            session_destination = root / 'usr/local/share/wayland-sessions/canopa.desktop'
            plymouth_destination = root / 'etc/systemd/system/plymouth-quit.service.d/90-retain-splash.conf'
            greetd_dropin_destination = root / 'etc/systemd/system/greetd.service.d/90-handoff-backdrop.conf'
            fill_fb_destination = root / 'usr/local/libexec/dotfiles-fill-fb'
            source.write_text(PACKAGED_GREETD)
            session_source.write_text(PACKAGED_SESSION)
            destination.parent.mkdir(parents=True)
            (root / 'etc/arch-release').touch()

            def isolated_path(value):
                return root / str(value).lstrip('/') if str(value).startswith(('/etc/', '/var/')) else Path(value)

            for fail, session_argv in (
                (True, ['/usr/bin/canopa-session']),
                (False, ['/usr/bin/systemd-cat', '-t', 'canopa-session', '--', '/usr/bin/canopa-session']),
            ):
                with self.subTest(enable_fails=fail):
                    def execute(argv, **kwargs):
                        if argv[1] == 'show':
                            return subprocess.CompletedProcess(argv, 0, stdout='not-found\n')
                        if argv[1] == 'list-sessions':
                            return subprocess.CompletedProcess(argv, 0, stdout=json.dumps([{'argv': session_argv}]))
                        if argv[1] == 'get-default':
                            return subprocess.CompletedProcess(argv, 0, stdout='multi-user.target\n')
                        if argv[1] == 'is-enabled':
                            return subprocess.CompletedProcess(argv, 0, stdout='enabled\n')
                        if argv[1] == 'enable' and argv[-1] == 'greetd.service' and fail:
                            raise subprocess.CalledProcessError(1, argv)
                        return subprocess.CompletedProcess(argv, 0)

                    with patch.object(provision, 'SOURCE', source), \
                            patch.object(provision, 'DESTINATION', destination), \
                            patch.object(provision, 'SESSION_SOURCE', session_source), \
                            patch.object(provision, 'SESSION_DESTINATION', session_destination), \
                            patch.object(provision, 'PLYMOUTH_DROPIN_DESTINATION', plymouth_destination), \
                            patch.object(provision, 'GREETD_DROPIN_DESTINATION', greetd_dropin_destination), \
                            patch.object(provision, 'FILL_FB_DESTINATION', fill_fb_destination), \
                            patch.object(provision, 'Path', side_effect=isolated_path), \
                            patch.object(provision.os, 'geteuid', return_value=0), \
                            patch.object(provision.subprocess, 'run', side_effect=execute) as commands, \
                            redirect_stdout(io.StringIO()):
                        if fail:
                            with self.assertRaises(subprocess.CalledProcessError):
                                provision.main(['--apply', '--if-unconfigured'])
                        else:
                            provision.main(['--apply', '--if-unconfigured'])
                    boot_commands = [
                        ['systemctl', 'daemon-reload'],
                        ['systemctl', 'set-default', 'graphical.target'],
                        ['systemctl', 'disable', 'getty@tty1.service'],
                        ['systemctl', 'enable', 'greetd.service'],
                    ]
                    if fail:
                        boot_commands.extend([
                            ['systemctl', 'enable', 'getty@tty1.service'],
                            ['systemctl', 'daemon-reload'],
                            ['systemctl', 'set-default', 'multi-user.target'],
                        ])
                        self.assertFalse(destination.exists())
                        self.assertFalse(session_destination.exists())
                        self.assertFalse(plymouth_destination.exists())
                        self.assertFalse(greetd_dropin_destination.exists())
                        self.assertFalse(fill_fb_destination.exists())
                    else:
                        self.assertIn('/usr/bin/systemd-cat -t canopa-greeter -- ', destination.read_text())
                        self.assertTrue(session_destination.is_file())
                        self.assertTrue(plymouth_destination.is_file())
                        self.assertTrue(greetd_dropin_destination.is_file())
                        self.assertTrue(fill_fb_destination.is_file())
                    self.assertEqual([call.args[0] for call in commands.call_args_list[5:]], boot_commands)

    def test_fill_framebuffer_helper_encodes_geometry_and_skips_missing_device(self):
        loader = importlib.machinery.SourceFileLoader(
            'dotfiles_fill_fb', str(REPO / 'provision/arch/libexec/dotfiles-fill-fb')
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
