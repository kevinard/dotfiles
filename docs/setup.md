# New machine setup

Arch on one UEFI disk: LUKS2, Btrfs, `linux` + `linux-lts` UKIs, NetworkManager,
Canopa on niri. Every config key is listed in [options.md](options.md).

## 1. Live USB

On an existing machine, download, verify and write the Arch ISO (`dd` wipes `$usb`):

```bash
mirror=https://geo.mirror.pkgbuild.com/iso/latest
curl -fLO "$mirror/archlinux-x86_64.iso" -fLO "$mirror/archlinux-x86_64.iso.sig"
gpg --auto-key-locate clear,wkd --locate-external-key pierre@archlinux.org
gpg --verify archlinux-x86_64.iso.sig archlinux-x86_64.iso
lsblk -d -o PATH,SIZE,MODEL,TRAN
usb=/dev/sdX
sudo dd if=archlinux-x86_64.iso of="$usb" bs=4M status=progress conv=fsync
```

Disable Secure Boot in firmware (XPS: F2 setup, F12 boot menu) and boot the USB.
Connect to Wi-Fi if not on Ethernet (`iwctl station wlan0 connect "SSID"`), then run the interactive installer:

```bash
curl -fsSL https://raw.githubusercontent.com/kevinard/dotfiles/master/install-arch -o install-arch
bash install-arch
```

`install-arch` prompts for target disk (with confirmation), keymap, hostname,
username and LUKS passphrase, partitions and formats the disk, installs the
base system, clones this repository, detects microcode/KMS via
`scripts/detect-hardware`, builds both UKIs and creates the UEFI boot entries. Remove the USB drive and `reboot` when it finishes.

## 2. First boot

Unlock LUKS, log in, and join Wi-Fi with `nmcli --ask device wifi connect "SSID"`.
Boot **Arch Linux LTS Fallback** once from the firmware boot menu to verify it works.

Install the matching `canopa`, `canopa-compositor`, `canopa-login` and `canopa-oo7`
packages (from the Canopa checkout, `docs/installation.md` there) with `sudo pacman -U`.

Apply user dotfiles, packages and user services (`chezmoi init` auto-detects
hardware defaults; press Enter to accept them):

```bash
chezmoi init --apply
```

Preview and apply `/etc` and system services (zram, oomd, Canopa greeter,
hardware profile drop-ins):

```bash
cd ~/.local/share/chezmoi
./apply-system
./apply-system apply
reboot
```

Sign in to **Canopa** and run `desktop-health` to check the session.

To unlock the `oo7` keyring with the login password, add these lines to
`/etc/pam.d/greetd` after the existing lines of each phase (keyring password
must match the login password):

```pam
auth       include    canopa-oo7
session    include    canopa-oo7
```

## 3. Accounts

```bash
cd ~/.local/share/chezmoi
./scripts/save-ssh-keys    # once per Solo (PIN once per machine)
ssh -T git@github.com
```

Sign into KeePassXC, VPN and backups, then restore data.

## 4. Boot protection

Update firmware first: `fwupdmgr refresh && fwupdmgr get-updates`.

Enable Secure Boot with auto-signing on every `mkinitcpio` run:

```bash
sudo sbctl create-keys
sudo tee /etc/kernel/uki.conf >/dev/null <<'EOF'
[UKI]
SecureBootPrivateKey=/var/lib/sbctl/keys/db/db.key
SecureBootCertificate=/var/lib/sbctl/keys/db/db.pem
EOF
sudo mkinitcpio -P
sudo sbctl verify /efi/EFI/Linux/arch-linux.efi /efi/EFI/Linux/arch-linux-lts-fallback.efi
```

Back up `/var/lib/sbctl`. Enter Setup Mode in firmware (XPS: Boot Configuration,
Expert Key Management), enroll keys, then enable Secure Boot and boot both entries:

```bash
sudo sbctl enroll-keys --microsoft --firmware-builtin
```

Create a LUKS recovery key and store it off the machine:

```bash
sudo systemd-cryptenroll --recovery-key /dev/disk/by-partlabel/ARCH-LUKS
```

## 5. Optional stages

Edit `~/.config/chezmoi/chezmoi.toml` with `chezmoi edit-config`, then run
`chezmoi apply` and `./apply-system apply`:

- **Paired Btrfs/UKI snapshots**: set `snapshots = true`, apply, reboot.
- **Process scheduler**: set `processScheduler = true`, apply, reboot.

### Solo login and sudo

Keep a root shell open (`sudo -i`) and back up `/etc/pam.d/{sudo,login,greetd}`
first. `./apply-system apply` already installs `/etc/pam.d/solo-auth` (inert
until included). Enroll both Solos as your user:

```bash
./scripts/enroll-login-keys
sudo install -o root -g root -m0600 ~/.local/state/dotfiles/u2f_mappings /etc/u2f_mappings
```

Add `auth include solo-auth` above the existing `auth` lines of `/etc/pam.d/sudo`.
Test with `sudo -k; sudo -v` (each Solo works, no Solo fails), then add the same
line to `/etc/pam.d/login` and `/etc/pam.d/greetd` and test a TTY login. Root
keeps password-only login for recovery.

## Recovery

- **Desktop broken**: TTY, `canopa-session` or `niri-session`.
- **Kernel broken**: boot **Arch Linux LTS Fallback**.
- **Bad upgrade** (with `snapshots = true`): from live USB, open LUKS, mount
  `subvolid=5`, move `@` aside, `btrfs subvolume snapshot @snapshots/N/snapshot @`,
  mount it at `/mnt/root` with `.snapshots` and `efi`, then run
  `python3 /mnt/root/usr/local/libexec/dotfiles-snapshot restore-uki N --snapshots /mnt/root/.snapshots --esp /mnt/root/efi`.
  List checkpoints with `sudo /usr/local/libexec/dotfiles-snapshot list`.
- **PAM locked out**: log in as root on a TTY and remove `auth include solo-auth`.
