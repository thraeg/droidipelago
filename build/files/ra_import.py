"""Carry a player's own RetroArch settings over from another install (typically Android RetroArch).

usage: ra_import.py <their retroarch.cfg> <output .cfg>      exit 0 = something was written

Only settings on the list below are taken. Everything else is left out on purpose:
  - paths and directories point at places that do not exist here,
  - drivers (video, audio, input, menu) differ between Android and Linux,
  - controller button and axis numbers differ between Android's and SDL2's controller drivers, so copied
    button bindings would press the wrong buttons,
  - accounts, tokens and network settings have no business being copied,
  - a few settings (network commands, the menu button) are needed by the launcher as it sets them.
The output is given to RetroArch with --appendconfig, so it overrides the launcher's defaults.
"""
import re
import sys

ALLOW = [
    # picture
    r"video_smooth", r"video_scale_integer(_.*)?", r"aspect_ratio_index", r"video_aspect_ratio(_auto)?",
    r"video_crop_overscan", r"video_rotation", r"video_black_frame_insertion", r"video_shader_enable",
    r"video_font_enable", r"video_font_size", r"video_msg_bgcolor_.*", r"video_message_color",
    r"custom_viewport_.*", r"fps_show", r"framecount_show", r"memory_show", r"statistics_show",
    # sound
    r"audio_volume", r"audio_mute_enable", r"audio_mixer_volume", r"audio_fastforward_mute",
    # speed, rewind, run-ahead
    r"rewind_enable", r"rewind_granularity", r"rewind_buffer_size(_step)?", r"fastforward_ratio",
    r"fastforward_frameskip", r"slowmotion_ratio", r"run_ahead_.*", r"video_frame_delay(_auto)?",
    # save states
    r"savestate_auto_index", r"savestate_auto_save", r"savestate_auto_load", r"savestate_thumbnail_enable",
    r"savestate_max_keep", r"autosave_interval", r"block_sram_overwrite",
    # controls that do not depend on button numbers
    r"input_player\d+_analog_dpad_mode", r"input_analog_deadzone", r"input_analog_sensitivity",
    r"input_axis_threshold", r"input_turbo_.*", r"input_hold_fast_forward_.*", r"input_duty_cycle",
    r"menu_swap_ok_cancel_buttons", r"input_menu_toggle_gamepad_combo_hold",
    # menu and notifications
    r"rgui_.*", r"menu_scale_factor", r"menu_show_advanced_settings", r"menu_pause_libretro",
    r"menu_savestate_resume", r"menu_insert_disk_resume", r"menu_timedate_.*", r"menu_battery_level_enable",
    r"menu_core_enable", r"menu_scroll_.*", r"notification_show_.*", r"video_gpu_screenshot",
    r"quick_menu_show_.*", r"user_language", r"pause_on_disconnect",
]
# Path-valued settings can hide behind an allowed name pattern.
DENY = re.compile(r"(_path|_dir|_directory|_driver|_btn|_axis|_mbtn|_key|password|token|username)$")
ALLOWED = re.compile(r"^(" + "|".join(ALLOW) + r")$")

src, out = sys.argv[1], sys.argv[2]
kept, skipped = [], 0
try:
    lines = open(src, encoding="utf-8", errors="replace").read().splitlines()
except OSError as e:
    print(f"== RetroArch settings: cannot read {src}: {e}")
    sys.exit(1)
for line in lines:
    m = re.match(r'^\s*([A-Za-z0-9_]+)\s*=\s*"?(.*?)"?\s*$', line)
    if not m:
        continue
    key, value = m.group(1), m.group(2)
    if ALLOWED.match(key) and not DENY.search(key) and "/" not in value and "\\" not in value:
        kept.append(f'{key} = "{value}"')
    else:
        skipped += 1
if not kept:
    print(f"== RetroArch settings: nothing usable in {src}")
    sys.exit(1)
with open(out, "w", encoding="utf-8") as f:
    f.write("\n".join(kept) + "\n")
print(f"== RetroArch settings: took {len(kept)} from {src} (left out {skipped}: paths, drivers, button numbers, accounts)")
