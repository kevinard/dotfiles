# Options

## Commands

| Command | Does |
| --- | --- |
| `chezmoi init --apply` | Create config (auto-detecting hardware defaults), install packages, apply `home/` |
| `chezmoi diff` / `chezmoi apply` | Preview / apply user dotfiles, packages and user services |
| `chezmoi edit-config` | Edit `~/.config/chezmoi/chezmoi.toml` |
| `./apply-system` | Preview `/etc` and `/usr/local` changes (`sudo chezmoi --source system --destination / diff`) |
| `./apply-system apply` | Apply `system/` files and enable system services |
| `./scripts/save-ssh-keys` | Save the connected Solo's resident SSH keys to `~/.ssh` |
| `./scripts/enroll-login-keys` | Enroll both Solos for PAM into `~/.local/state/dotfiles/u2f_mappings` |
| `./scripts/check-dotfiles` | Render `home/` and `system/` across test profiles offline and run unit tests |

## Config

Edit with `chezmoi edit-config` under `[data]`, then run `chezmoi apply` and `./apply-system apply`.

| Key | Values | Default | Effect |
| --- | --- | --- | --- |
| `email` | string | asked | Git identity |
| `fullname` | string | asked | Git identity |
| `gpgsign` | key ID or `no` | `no` | Git commit signing key |
| `themeFlavour` | `mocha` `macchiato` `frappe` `latte` | `mocha` | Catppuccin flavour everywhere; `latte` switches GTK to light |
| `themeColor` | Catppuccin accent name | `lavender` | Accent color |
| `hasBattery` | `true` `false` | detected | Battery alert timer |
| `cpuVendor` | `intel` `amd` `none` | detected | Microcode; `intel` adds and enables `thermald` on battery machines |
| `gpuVendor` | `intel` `amd` `nvidia` `none` | detected | Driver packages; `nvidia` is `nvidia-open` (Turing+), older cards default to `none` |
| `powerManager` | `tlp` `native` `none` | `tlp` with battery, else `none` | `tlp` installs `/etc/tlp.conf` and enables `tlp` + `tlp-pd`; `native` enables `power-profiles-daemon` |
| `machineProfile` | `none` `xps9315` `z170hd3p` `t460` | detected | Hardware-specific packages and `/etc` drop-ins (`xps9315`: SOF audio, IPU6 camera, fingerprint, Thunderbolt, thermald; `z170hd3p`: `nvidia-580xx-dkms` + NVDEC, `it87` sensors, Wi-Fi powersave off, Keychron `hidraw`, USB root-hub wakeup; `t460`: RMI4 SMBus touchpad, Skylake HuC-only `i915`, TLP battery thresholds, `fwupd` refresh timer, Cargo `jobs = 1`) |
| `processScheduler` | `true` `false` | `false` | System76 Scheduler (`/etc/system76-scheduler/`) + `system76-scheduler-niri` helper |
| `snapshots` | `true` `false` | `false` | Paired Btrfs/UKI pre-pacman snapshots via Snapper |
| `canopaGreeter` | `true` `false` | `true` | Canopa `greetd` login screen + Plymouth handoff drop-ins |
| `projectPaths` | list of paths | `["~/projects"]` | Roots for the `p` launcher keyword |

## Machine-local files

Created once by chezmoi (`create_`), never overwritten on reapply:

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
