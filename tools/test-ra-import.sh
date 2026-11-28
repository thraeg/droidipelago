#!/bin/bash
# Run as root in WSL. Super Metroid through RetroArch in the clean chroot, with a sample Android
# retroarch.cfg dropped in Droidipelago/retroarch, to check what is imported and that the game still starts.
. "$(dirname "$0")/env.sh"
R=$APBUILD; H=$H
SFC=$(find "$R/roms-in" /tmp/roms "$R" -maxdepth 2 -iname "*metroid*.sfc" 2>/dev/null | head -1)
[ -n "$SFC" ] || { echo "no Super Metroid ROM found"; exit 1; }
cat > /tmp/android-retroarch.cfg <<'EOF'
video_driver = "vulkan"
input_joypad_driver = "android"
audio_driver = "opensles"
libretro_directory = "/data/user/0/com.retroarch.aarch64/cores"
savefile_directory = "/storage/emulated/0/RetroArch/saves"
video_shader = "/storage/emulated/0/RetroArch/shaders/crt.glslp"
input_overlay = "/storage/emulated/0/RetroArch/overlays/gamepads/neo-retropad/neo-retropad.cfg"
input_player1_a_btn = "97"
input_menu_toggle_btn = "110"
input_menu_toggle_gamepad_combo = "4"
network_cmd_enable = "false"
cheevos_username = "someone"
cheevos_token = "abc123"
video_smooth = "true"
video_scale_integer = "true"
aspect_ratio_index = "22"
audio_volume = "-3.000000"
rewind_enable = "true"
fastforward_ratio = "4.000000"
savestate_auto_index = "true"
fps_show = "true"
rgui_menu_color_theme = "8"
EOF
export RACFG=/tmp/android-retroarch.cfg TIMEOUT=120
bash "$H/build/09-test-generic.sh" "$PATCH_SM" "$SFC" 1500 | grep -v "^$" | sed -n 1,9p
bash "$H/tools/chk-generic.sh" 2>/dev/null | sed -n '/^---- \/opt/,$p'
D=$(ls -d /opt/apchroot/clean/root/.local/share/archipelago-android/P4*/)
grep -h "NetCMD\|Loading content\|\[Core\]: Geometry\|Config.*append\|appended" "$D/logs/retroarch.log" | head -6
grep -h "has joined\|SNES Device\|Connected" "$D/logs/client.log" | head -4
