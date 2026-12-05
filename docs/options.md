# Options

## Commands

| Command | Does |
| --- | --- |
| `./setup` | Create config if missing, install packages, apply dotfiles, enable Canopa Greeter if no display manager |
| `./setup --preview` | Same, but only show the diff |
| `./setup --customize` | Ask every question on first install; open `chezmoi edit-config` afterwards |
| `./setup --reconfigure` | Regenerate the config from saved answers (drops hand-added sections) |
| `./setup --skip-desktop-build` | Apply without Canopa checks, greeter setup or scheduler build |
| `./setup --config PATH` | Use another chezmoi config (default `~/.config/chezmoi/chezmoi.toml`) |
| `./setup login [--apply]` | Preview / switch the login screen to Canopa Greeter (greetd) |
| `./setup system [--apply] [--snapshots]` | Preview / install zram, oomd, 10 s NM wait; `--snapshots` adds paired Btrfs/UKI snapshots |
| `./setup scheduler [--apply]` | Preview / enable or disable System76 Scheduler per `processScheduler` |
| `./setup ssh` | Save the connected Solo's resident SSH keys to `~/.ssh` |
| `./setup auth` | Enroll both Solos for PAM into `~/.local/state/dotfiles/u2f_mappings` |
| `./setup check` | Read-only machine report |
| `./setup plan` | Print the install sequence |
| `scripts/check-dotfiles` | Render all test profiles offline |

`--reconfigure`, `--skip-desktop-build` and `--config` combine with `./setup` and
`--preview`. Root stages back up replaced files under `/var/backups/dotfiles-*`.

## Config

`chezmoi edit-config`, under `[data]`, then `./setup`.

| Key | Values | Default | Effect |
| --- | --- | --- | --- |
| `email` | string | asked | Git identity |
| `fullname` | string | asked | Git identity |
| `gpgsign` | key ID or `no` | `no` | Git commit signing key |
| `themeFlavour` | `mocha` `macchiato` `frappe` `latte` | `mocha` | Catppuccin flavour everywhere; `latte` switches GTK to light |
| `themeColor` | `rosewater` `flamingo` `pink` `mauve` `red` `maroon` `peach` `yellow` `green` `teal` `sky` `sapphire` `blue` `lavender` | `lavender` | Accent color |
| `hasBattery` | `true` `false` | detected | Battery alert timer |
| `cpuVendor` | `intel` `amd` `none` | detected | Microcode; `intel` adds and enables `thermald` on battery machines |
| `gpuVendor` | `intel` `amd` `nvidia` `none` | detected, asked if hybrid | Driver packages; `nvidia` is `nvidia-open` (Turing+), older cards use `none` |
| `powerManager` | `tlp` `native` `none` | `tlp` with battery, else `none` | `tlp` installs and enables TLP and its power-profiles API (`tlp-pd`); `native` installs power-profiles-daemon |
| `machineProfile` | `none` `xps9315` `z170hd3p` | detected | Hardware-specific packages and system config (`xps9315`: SOF audio, IPU6 libcamera, fingerprint, Thunderbolt, thermald tuning; `z170hd3p`: `nvidia-580xx-dkms` + NVDEC VA-API, `it87` Super I/O sensors, Wi-Fi powersave off, Keychron `hidraw` access) |
| `processScheduler` | `true` `false` | `false` | System76 Scheduler + niri focus helper; also run `./setup scheduler --apply` |
| `projectPaths` | list of paths | `["~/projects"]` | Roots for the `p` launcher keyword |

## Machine-local files

Created once, never overwritten by `./setup`:

| File | For |
| --- | --- |
| `~/.config/canopa/config.kdl` | Canopa shell |
| `~/.config/canopa/niri.kdl` | niri entry point: Canopa defaults, `~/.config/niri/` extras, then Settings files |
| `~/.config/canopa/niri-custom.kdl` | Extra niri/device settings |
| `~/.config/canopa/niri-displays.kdl`, `niri-input.kdl` | Owned by Canopa Settings |
| `~/.config/canopa/display-profiles.kdl` | Dock layouts, matched on hotplug |
| `~/.config/canopa/stasis.rune` | Idle lock / suspend timings |

Not managed at all:

| File | For |
| --- | --- |
| `~/.ssh/config.d/*` | Extra SSH hosts, read before the managed defaults |
| `/etc/canopa/greeter.kdl` | Login screen appearance |
| `/etc/u2f_mappings` | Solo PAM registrations |

## Root files

`provision/arch/` holds root config installed by hand ([setup.md](setup.md)) or
by `./setup system`, `./setup scheduler` and `./setup login`. `hardware/` holds
machine-profile files (installed by `./setup system` when `machineProfile` matches)
plus unused Intel and NVIDIA examples.

## Desktop

| Shortcut | |
| --- | --- |
| Super+D | Applications (`clip`, `emoji`, `symbol`, `p NAME`, calculator) |
| Super+Space | Quick settings |
| Super+E | Files |
| Super+Ctrl+Comma | Settings |
| Super+Ctrl+A / B / D | Audio / Bluetooth / Displays |
| Super+Ctrl+Period | Do Not Disturb |
| Super+Alt+L | Lock |
| Super+Ctrl+Shift+P | Recover laptop display |
| Brightness keys | Focused display; Shift all displays, Alt 1% steps |
| Volume keys | Canopa OSD, 5%; Alt 1%; Shift+Mute cycles outputs |
| T3 Code | Launcher and taskbar entry when the AppImage is in `~/Applications` |
