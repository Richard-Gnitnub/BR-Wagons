#!/usr/bin/env bash
set -euo pipefail

# Install the same FreeCAD/OCCT/KDE runtime used for the delivered R13 model.
app=app/org.freecad.FreeCAD/x86_64/stable
platform=runtime/org.kde.Platform/x86_64/6.11

sudo apt-get update -q
sudo apt-get install -y --no-install-recommends flatpak
sudo flatpak remote-add --system --if-not-exists flathub https://flathub.org/repo/flathub.flatpakrepo
sudo flatpak install --system --noninteractive --assumeyes --no-related --no-deps flathub "$platform" "$app"
sudo flatpak update --system --noninteractive --assumeyes --no-related --no-deps \
    --commit=2c059c881e5059ea801dc963cc970b83d775de03b98e9f570b31790e1f92ab5d "$platform"
sudo flatpak update --system --noninteractive --assumeyes --no-related --no-deps \
    --commit=b7e0947f142c4e263d2cf950a7decb5a96f7243b0bf5adc9fda60d8e8d1eb811 "$app"
