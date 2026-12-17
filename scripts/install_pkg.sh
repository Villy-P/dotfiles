#!/bin/bash
set -euo pipefail

sudo pacman -S --needed - < ~/dotfiles/packages/homelab/pacman.txt
yay -S --needed --noconfirm $(cat ~/dotfiles/packages/homelab/aur.txt | grep -Ev "yay")
