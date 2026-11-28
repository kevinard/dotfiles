# Root-owned Arch reference configuration

The [device lifecycle reference](../../docs/reference/setup.md) coordinates the OS runbook,
post-install helper, hardware credentials, recovery tests and device retirement.

These files are outside chezmoi's home source root. They are examples for explicit
provisioning, not a tree to copy wholesale into `/etc`. Review each file against the
machine. The installation runbook describes the boot-related subset; networking,
DNS, display manager, printer and font policies are independent choices.

The optional process scheduler has its own opt-in setting and root stage:
set `[data].processScheduler = true`, apply home configuration, then preview
`./setup scheduler` and apply with `./setup scheduler --apply`. It backs up
Arch's two packaged scheduler configuration files and enables
`com.system76.Scheduler.service` for the next boot. It does not apply the other
root examples. See [scheduler activation and rollback](../../docs/desktop.md#optional-process-scheduler).

The desktop memory/boot/snapshot subset has an explicit installer:
`./setup system --snapshots` previews it and `./setup system --apply --snapshots`
installs it. Apply home dotfiles and log in again first; reboot after provisioning.
It backs up replaced files, bounds the NetworkManager online wait, checks the Btrfs/ESP
layout, and pairs root snapshots
with their UKIs. See [desktop controls and recovery](../../docs/desktop.md) for
the policies and restore steps.

Generated `fstab`, hostnames, MAC addresses, LUKS UUIDs and boot entries belong to
the machine. No generic fstab is checked in. `mkinitcpio.conf` defaults to automatic
GPU discovery. `hardware/` retains optional Intel/NVIDIA examples; choose the actual
driver package and kernel first. An override needs a measured symptom and a retest
procedure before deployment. The old generic GPU blacklist has been removed.

The sudoers example now requires authentication for all wheel commands. Validate
an installed candidate with `visudo -cf PATH` before replacing the live policy.
The `pam.d/solo-auth` reference adds either enrolled Solo as a second factor, with
root-password recovery. Follow [hardware authentication](../../docs/hardware-auth.md)
to enroll both tokens outside Git and test recovery before explicitly activating
it in individual services. No home apply edits PAM or deploys enrollment mappings.
The custom udisks/storage-group rule was removed: use the distribution's active-seat
policy. The Blueman exception checks active/local status as well as wheel membership.
DDC access uses `uaccess`; no root process invokes a program under a user's home.

The power example targets TLP 1.10 or newer, with automatic AC/battery profiles. It
is an alternative to power-profiles-daemon. Suspend state and PCIe/USB/Wi-Fi power
workarounds are left to kernel/TLP defaults rather than forced across machines.
Review `tlp-stat -c` and measure sleep drain, resume, docks and wireless stability.
The NetworkManager, link and sysctl examples are optional host policies too.

For machines provisioned by the old recipe, these live files may still exist even
though their source was removed:

```text
/etc/polkit-1/rules.d/50-udisks.rules
/etc/udev/rules.d/99-monitor-hotplug.rules
/etc/udev/rules.d/pci_pm.rules
/etc/udev/rules.d/81-wifi-powersave.rules
/etc/udev/rules.d/50-usb_power_save.rules
/etc/systemd/sleep.conf.d/freeze.conf
/etc/modprobe.d/iwlwifi.conf
/etc/systemd/network/20-wired.network
/etc/systemd/network/25-wireless.network
/etc/systemd/system/systemd-networkd-wait-online.service.d/wait-for-only-one-interface.conf
```

The networkd files only matter while systemd-networkd is enabled; see the
[NetworkManager switch](../../docs/arch-install.md#4-configure-the-system-inside-the-chroot).

Compare their contents with the old Git revision, back them up, and remove only
copies of those obsolete rules. Reload udev rules/polkit as appropriate and reboot
for kernel/module/suspend changes. Also review the old sudoers NOPASSWD line,
rfkill masks, `nowatchdog`, ASPM and USB kernel arguments, and storage membership.
No home apply performs this root migration automatically.
