# New machine setup

Arch on one UEFI disk: LUKS2, Btrfs, `linux` + `linux-lts` UKIs, NetworkManager,
Canopa on niri. Run the Bash blocks at the prompt named in each section.
Every option is listed in [options.md](options.md).

## 1. Live USB

On an existing machine, download, verify and write the ISO. `dd` wipes `$usb`.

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
At the live prompt:

```bash
bash
keymap=us                                 # fr for AZERTY
loadkeys "$keymap"
cat /sys/firmware/efi/fw_platform_size    # 64
iwctl station wlan0 connect "SSID"        # skip on Ethernet
timedatectl set-ntp true
```

## 2. Disk (live USB)

Wipes `$disk`.

```bash
lsblk -d -o PATH,SIZE,MODEL,SERIAL
disk=/dev/nvme0n1
sfdisk --wipe always --wipe-partitions always "$disk" <<'EOF'
label: gpt
size=4GiB, type=uefi, name=ARCH-EFI
type=linux, name=ARCH-LUKS
EOF
udevadm settle
esp=/dev/disk/by-partlabel/ARCH-EFI
luks=/dev/disk/by-partlabel/ARCH-LUKS

mkfs.fat -F 32 -n ARCH_EFI "$esp"
cryptsetup luksFormat --type luks2 "$luks"
cryptsetup open "$luks" root
mkfs.btrfs -L arch-root /dev/mapper/root

mount -o subvolid=5 /dev/mapper/root /mnt
for sv in @ @home @snapshots @var_log @swap; do btrfs subvolume create "/mnt/$sv"; done
umount /mnt
mount -o noatime,compress=zstd,subvol=@ /dev/mapper/root /mnt
mount --mkdir -o noatime,subvol=@home /dev/mapper/root /mnt/home
mount --mkdir -o noatime,subvol=@snapshots /dev/mapper/root /mnt/.snapshots
mount --mkdir -o noatime,subvol=@var_log /dev/mapper/root /mnt/var/log
mount --mkdir -o noatime,subvol=@swap /dev/mapper/root /mnt/swap
mount --mkdir -o umask=0077 "$esp" /mnt/efi
```

## 3. Base system (live USB)

Use `amd-ucode` on AMD.

```bash
pacstrap -K /mnt base linux linux-lts linux-firmware intel-ucode sof-firmware wireless-regdb \
    btrfs-progs cryptsetup dosfstools mkinitcpio systemd-ukify efibootmgr \
    networkmanager plymouth git chezmoi curl sudo python openssh base-devel \
    reflector pacman-contrib fwupd sbctl sbsigntools avahi nss-mdns
genfstab -U /mnt > /mnt/etc/fstab

# Optional 4 GiB disk swap (zram alone is fine)
btrfs filesystem mkswapfile --size 4G /mnt/swap/swapfile
echo '/swap/swapfile none swap defaults 0 0' >> /mnt/etc/fstab

export disk esp luks keymap
arch-chroot /mnt /bin/bash
```

## 4. System config (chroot)

```bash
hostname=xps9315 username=kevinard
ln -sf /usr/share/zoneinfo/Europe/Paris /etc/localtime
hwclock --systohc
echo "$hostname" > /etc/hostname
printf '127.0.1.1\t%s\n' "$hostname" >> /etc/hosts
echo "KEYMAP=$keymap" > /etc/vconsole.conf
passwd                                    # root recovery password
useradd -m -U -G wheel "$username" && passwd "$username"

repo=/home/$username/.local/share/chezmoi
runuser -u "$username" -- git clone https://github.com/kevinard/dotfiles.git "$repo"
p=$repo/provision/arch/etc

install -m0644 "$p/locale.gen" "$p/locale.conf" /etc/ && locale-gen
visudo -cf "$p/sudoers.d/local" && install -Dm0440 "$p/sudoers.d/local" /etc/sudoers.d/local

install -Dm0644 "$p/NetworkManager/conf.d/90-desktop.conf" /etc/NetworkManager/conf.d/90-desktop.conf
install -Dm0644 "$p/systemd/resolved.conf.d/90-desktop.conf" /etc/systemd/resolved.conf.d/90-desktop.conf
install -Dm0755 "$p/NetworkManager/dispatcher.d/90-dns-fallback" /etc/NetworkManager/dispatcher.d/90-dns-fallback
install -Dm0644 "$p/xdg/reflector/reflector.conf" /etc/xdg/reflector/reflector.conf
sed -i '/^hosts:/{/mdns_minimal/!s/ resolve / mdns_minimal [NOTFOUND=return] resolve /}' /etc/nsswitch.conf
systemctl enable NetworkManager NetworkManager-dispatcher systemd-resolved \
    systemd-timesyncd avahi-daemon paccache.timer reflector.timer
```

## 5. UKIs and boot entries (chroot)

Swap `i915` for `amdgpu` in `/etc/mkinitcpio.conf` on AMD.

```bash
install -m0644 "$p/mkinitcpio.conf" "$p/mkinitcpio-fallback.conf" /etc/
install -m0644 "$p/mkinitcpio.d/"{linux,linux-lts}.preset /etc/mkinitcpio.d/
args="rd.luks.name=$(cryptsetup luksUUID "$luks")=root root=/dev/mapper/root rootfstype=btrfs rootflags=subvol=@ rw"
echo "$args plymouth.enable=0" > /etc/kernel/cmdline        # LTS fallback, text prompt
echo "$args quiet splash vt.global_cursor_default=0 fbcon=vc:2-6" > /etc/kernel/cmdline-linux # primary, Plymouth
mkdir -p /efi/EFI/Linux && mkinitcpio -P

part=$(lsblk -dno PARTN "$esp")
efibootmgr -c -d "$disk" -p "$part" -L 'Arch Linux LTS Fallback' -l '\EFI\Linux\arch-linux-lts-fallback.efi'
efibootmgr -c -d "$disk" -p "$part" -L 'Arch Linux' -l '\EFI\Linux\arch-linux.efi'
exit
```

Back at the live prompt:

```bash
ln -sfn /run/systemd/resolve/stub-resolv.conf /mnt/etc/resolv.conf
umount -R /mnt && cryptsetup close root && reboot
```

## 6. First boot

Unlock, log in, join Wi-Fi with `nmcli --ask device wifi connect "SSID"`.
Boot **Arch Linux LTS Fallback** once from the F12 menu to check it works.

Install the matching `canopa`, `canopa-compositor`, `canopa-login` and
`canopa-oo7` packages (built from the Canopa checkout, `docs/installation.md`
there) with `sudo pacman -U`. Then:

```bash
cd ~/.local/share/chezmoi
./setup                     # asks email and name, detects hardware, installs, applies, sets zsh
reboot                      # greeter is enabled when no display manager exists
```

Sign in to **Canopa**. Run `desktop-health` to check the session.

To unlock the oo7 keyring with the login password, add these lines to
`/etc/pam.d/greetd`, after the existing lines of each phase, then log out and
back in. The keyring password must match the login password.

```pam
auth       include    canopa-oo7
session    include    canopa-oo7
```

## 7. Accounts

```bash
./setup ssh                 # once per Solo, PIN once per machine
ssh -T git@github.com
```

Sign into KeePassXC, VPN and backups. Restore data.

## 8. Boot protection

Firmware updates first: `fwupdmgr refresh && fwupdmgr get-updates`.

Secure Boot, with auto-signing on every `mkinitcpio` run:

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

Back up `/var/lib/sbctl`. In firmware, enter Setup Mode (XPS: Boot Configuration,
Expert Key Management). Then:

```bash
sudo sbctl enroll-keys --microsoft --firmware-builtin
```

Enable Secure Boot in firmware and boot both entries.

LUKS recovery key (store it off the machine):

```bash
sudo systemd-cryptenroll --recovery-key /dev/disk/by-partlabel/ARCH-LUKS
```

## 9. Optional stages

```bash
./setup system --snapshots              # preview zram, OOM, NM wait, Btrfs/UKI snapshots
./setup system --apply --snapshots      # then reboot
```

Process scheduler: set `processScheduler = true` (`chezmoi edit-config`), then
`./setup`, `./setup scheduler --apply`, reboot.

### Solo login and sudo

Keep a root shell open (`sudo -i`) and back up `/etc/pam.d/{sudo,login,greetd}`
first. Then as your user:

```bash
./setup auth
sudo install -o root -g root -m0600 ~/.local/state/dotfiles/u2f_mappings /etc/u2f_mappings
sudo install -o root -g root -m0644 provision/arch/etc/pam.d/solo-auth /etc/pam.d/solo-auth
```

Add `auth include solo-auth` above the existing `auth` lines of
`/etc/pam.d/sudo`. Test with `sudo -k; sudo -v`: each Solo works, no Solo fails.
Then do the same for `/etc/pam.d/login` and `/etc/pam.d/greetd`, and test a TTY
login. Root logs in with its password only.

## Recovery

- **Desktop broken**: TTY, `canopa-session` or `niri-session`.
- **Kernel broken**: boot **Arch Linux LTS Fallback**.
- **Bad upgrade** (with snapshots): from live USB, open LUKS, mount `subvolid=5`,
  move `@` aside, `btrfs subvolume snapshot @snapshots/N/snapshot @`, mount it at
  `/mnt/root` with `.snapshots` and `efi`, then
  `python3 /mnt/root/usr/local/libexec/dotfiles-snapshot restore-uki N --snapshots /mnt/root/.snapshots --esp /mnt/root/efi`.
  List snapshots with `sudo /usr/local/libexec/dotfiles-snapshot list`.
- **PAM locked out**: log in as root on a TTY, remove the `auth include solo-auth` lines.
- **Greeter**: `./setup login --apply` backs up the old display manager under
  `/var/backups/dotfiles-canopa-login/`.
