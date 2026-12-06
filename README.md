# Dotfiles

Arch Linux, Canopa on niri, chezmoi.

- [New machine setup](docs/setup.md): from live USB to desktop
- [Options](docs/options.md): config keys, system files and shortcuts

## Installed machine

User dotfiles and packages (`home/`):

```sh
chezmoi init --apply https://github.com/kevinard/dotfiles.git
```

System configuration and services (`system/` -> `/`):

```sh
cd ~/.local/share/chezmoi
./apply-system        # preview diff
./apply-system apply  # apply via sudo chezmoi
```

Update later with `chezmoi update` and `./apply-system apply`.
