#!/bin/bash
# Installs kevinard/skills (agent skills, global AGENTS.md, rust-disk-gc).
# It is a private development checkout, so chezmoi only clones it once and
# never pulls; after that its install.sh relinks any new skills on each apply.
set -euo pipefail
repo="$HOME/projects/skills"

if [[ ! -d $repo/.git ]]; then
    # The repo is private: wait for `gh auth login` instead of failing the apply.
    if ! command -v gh >/dev/null || ! gh auth status >/dev/null 2>&1; then
        echo "skills: run 'gh auth login', then 'chezmoi apply' to install $repo" >&2
        exit 0
    fi
    GIT_TERMINAL_PROMPT=0 git clone -q https://github.com/kevinard/skills.git "$repo"
    "$repo/install.sh" --tstack
else
    "$repo/install.sh"
fi
