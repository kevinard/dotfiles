# Canopa desktop

The dotfiles use the installed Canopa desktop and compositor.
Run `./setup --preview` and then `./setup` to apply the dotfiles. Setup checks the
configuration and the user units that start the shell. On a machine without a
display manager, it also configures Canopa Greeter for the next boot.

If you already built Arch packages, install the matching `canopa` and
`canopa-compositor` package files together with `sudo pacman -U`. Include the
matching `canopa-login` package for Canopa Greeter and `canopa-oo7` if you use it.
Build from a Canopa checkout that includes the first-login fix in
[`8ede03f8`](https://github.com/kevinard/canopa/commit/8ede03f811f8230642ef5569f5dae2ec4a8e9a33).
Follow `docs/installation.md` in that checkout to build or update the packages.
Keep the previous matching packages for rollback.

The installation includes Shell, Notify, Files, Settings, the Wi-Fi/audio/media
providers, wallpaper, lockscreen, the logind lock listener, idle supervisor,
polkit dialogs, GnuPG pinentry, the appearance portal and the optional greeter.
Canopa's compatible Niri lives at `/usr/lib/canopa/niri`; `/usr/bin/niri` and its
ordinary login entry remain available. System packages own the executables,
services, launcher entries, file-manager activation, portal registration and
`/etc/pam.d/canopa-lock`. That lock policy includes Arch's existing `system-auth`;
it does not enroll a token or change login/sudo authentication.

## Session and controls

The shell uses Canopa's spine layout, native icons and quick settings, with the
chosen Catppuccin accent and Inter typography. Super+D opens applications,
Super+Space opens Quick settings, Super+E opens Files, and Super+Ctrl+Comma opens
Settings. Super+Alt+L locks. Navigation, brightness and audio shortcuts are in
the shared Niri bindings. Quick settings includes the wallpaper
picker, Files, Settings, keep-awake, media, sound, Wi-Fi, notification center and
session controls. Logout, reboot and shutdown require a menu confirmation.
Directories open in Canopa Files. Bluetooth opens Blueman. The Applications
launcher supports `clip`, `emoji`, `symbol`, calculations and `p` for projects (see [desktop controls](desktop.md)).
Files has a **Create symlink** custom action.

`config.kdl` is only seeded when missing. To add the projects extension to an
existing one, replace the `Applications` menu's source with:

```kdl
source "launcher" {
    extension "Projects" keyword="p" { argv "/home/YOU/.local/bin/launcher-projects"; }
}
```

The packaged target starts its companions after compositor readiness. A compositor
wrapper reads the managed `.profile` and imports the desktop environment into
D-Bus/systemd, including helper paths and the managed SSH agent socket. A dotfiles
drop-in adds battery alerts when applicable and the optional
scheduler. Desktop daemons use `session.slice`; Canopa launches applications through
Niri into application scopes. Native polkit and pinentry windows float and are
excluded from captures. Exactly one shell, notification daemon, polkit agent and
idle controller should run in a session.

Setup seeds `config.kdl`, `niri.kdl`, the display, input and custom includes, and
`stasis.rune` only when they are missing. Settings owns the saved display and
input preferences. The seeded `display-profiles.kdl` carries the former Kanshi dock
layouts and switches to a matching one automatically on hotplug. Its monitor names
were converted from Kanshi's; check them against `canopa-settings outputs`. The dotfiles' initial `niri.kdl` includes the shared Niri
layout, animations, bindings, rules and startup applications. Additional device
options belong in `niri-custom.kdl`. `~/.config/niri/config.kdl` reuses the input,
display and custom includes for a plain niri recovery session.

Stasis is optional. See `docs/idle.md` in the Canopa checkout if you want automatic
idle locking and suspend. The initial policy locks after
five minutes on AC, powers displays off one minute later, and suspends ten minutes
later. Battery waits are two minutes, 30 seconds and five minutes. These waits are
sequential. Change them in Settings. Canopa starts its own Stasis supervisor.
Manual locking is available with or without Stasis.

The dotfiles set `pinentry-program ~/.local/bin/desktop-pinentry` in
`~/.config/gnupg/gpg-agent.conf`: Canopa pinentry in a graphical session,
`pinentry-curses` over SSH or on a TTY. On an existing install with `~/.gnupg`, stop
GnuPG with `gpgconf --kill all` and move that directory to `~/.config/gnupg`
before applying the dotfiles. Log in again to pick up `GNUPGHOME`.

```sh
gpgconf --reload gpg-agent
gpg-connect-agent updatestartuptty /bye
```

The managed OpenSSH agent remains independent of GnuPG and token enrollment.
In a Canopa session, OpenSSH uses Canopa pinentry for graphical prompts,
including the Solo PIN when saving resident keys with `./setup ssh`, key-file
passphrases and touch reminders. Open a new terminal after applying the dotfiles. An
existing SSH agent picks up the setting when it next starts.

oo7 is the Secret Service in Canopa. Setup installs it, enables
`oo7-daemon.service` and turns off KeePassXC's Secret Service integration, so apps
using libsecret no longer open KeePassXC. `canopa-oo7` unlocks the keyring at login.
Secrets that apps saved to KeePassXC this way are not migrated. Those apps ask
you to sign in again.

## Existing portal overrides

Canopa's packages provide portal routing, including the optional oo7 Secret portal.
A legacy `~/.config/xdg-desktop-portal/canopa-portals.conf` still takes precedence
if it exists. Review it and move it aside to use the installed routing. Keep a
backup of any custom choices and log out of all sessions for the account so the
portal restarts with the new routing.

## Login screen

The `canopa-login` package supplies a dedicated unprivileged greeter account,
administrator-owned presentation and a greetd example.
`./setup` selects greetd if there is no configured display manager. Preview the
configuration before replacing an existing login screen.

```sh
./setup login
./setup login --apply
```

The apply step validates `/etc/canopa/greeter.kdl`, backs up the previous greetd
configuration, display-manager link and default boot target under
`/var/backups/dotfiles-canopa-login/`, then enables greetd and sets
`graphical.target` for the next boot. Reboot to activate it. Greetd uses the
distribution PAM policy. Edit `/etc/canopa/greeter.kdl` as administrator for
login-screen appearance.

To restore an earlier manager, use a TTY, restore the saved greetd config if
needed, disable greetd, and enable the manager recorded in
`previous-display-manager` with `systemctl enable --force NAME.service`. If
setup changed the boot target, restore the target recorded in
`previous-boot-target` with `systemctl set-default TARGET`. Reboot.
If no manager was previously configured, disable greetd and use TTY login.

## Validation and recovery

Run `desktop-health` inside Canopa, inspect
`journalctl --user -u canopa-compositor -u canopa-shell -u canopa-lock`, and run
`canopa config check` and `canopa-settings check`. Test multi-monitor lock/unlock,
external `loginctl lock-session`, suspend/resume, dock hotplug, authorization,
a GnuPG prompt, file opening and portal screencasting on the actual machine.

For a session configuration failure, preserve the affected include and restore
it from the source or a known working copy. `canopa-settings init-session` recreates
missing preference files without replacing existing ones. The plain Niri session
(no shell, notifications or idle policy) and a TTY remain recovery routes. A crashed locker does not unlock a session.
For package rollback, retain/install the previous matching Canopa desktop and
compositor packages with `pacman -U`; restore compatible state/configuration from
backups as necessary.

The offline dotfiles suite validates rendered profiles and migration boundaries.
It does not install packages, change display managers, authenticate host users,
or establish physical suspend/VT behavior.
