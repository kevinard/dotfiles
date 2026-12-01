#!/bin/sh
# Live-media/chroot/root commands must not run together in an unattended script.
printf '%s\n' 'OS installation: docs/setup.md.' \
  'After first boot, as your user: ./setup.' \
  'This entry point performs no installation or disk changes.'
