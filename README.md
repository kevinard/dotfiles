# Dotfiles

Arch, Canopa on niri, chezmoi.

- [New machine setup](docs/setup.md): from live USB to desktop
- [Options](docs/options.md): every command, config key and override file

On an installed system:

```sh
git clone https://github.com/kevinard/dotfiles.git ~/.local/share/chezmoi
cd ~/.local/share/chezmoi && ./setup
```

Update with `git pull --ff-only && ./setup`.
