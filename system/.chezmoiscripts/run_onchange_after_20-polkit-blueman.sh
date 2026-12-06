#!/bin/bash
# Install the blueman polkit rule without altering /etc/polkit-1/rules.d's 0750 root:polkitd mode.
set -euo pipefail

if [[ ! -d /etc/polkit-1/rules.d ]]; then
    exit 0
fi

install -m 0644 /dev/stdin /etc/polkit-1/rules.d/51-blueman.rules <<'EOF'
/* Allow users in wheel group to use blueman features requiring root without authentication */
polkit.addRule(function(action, subject) {
    if ((action.id == "org.blueman.network.setup" ||
         action.id == "org.blueman.dhcp.client" ||
         action.id == "org.blueman.rfkill.setstate" ||
         action.id == "org.blueman.pppd.pppconnect") &&
        subject.local && subject.active && subject.isInGroup("wheel")) {

        return polkit.Result.YES;
    }
});
EOF
