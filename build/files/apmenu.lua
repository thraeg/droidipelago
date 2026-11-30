-- In-game menu for BizHawk on a handheld, driven entirely by the controller.
--
-- BizHawk's own menus need a mouse and, under DroidDeck's game mode, only open once per launch. This script
-- draws a small menu over the game instead. It runs next to the Archipelago connector script and does not
-- touch it.
--
--   Right stick click (R3)  open / close the menu (the game pauses while it is open)
--   D-pad or left stick     up / down: move      left / right: change the save state slot
--   A                       choose          B   back / close
--
-- Keyboard equivalents, for testing on a PC: F2 opens, arrow keys move, Enter chooses, Escape closes.

local OPEN_KEYS = { "X1 RightThumb", "F2" }
local UP_KEYS = { "X1 DpadUp", "X1 LStickUp", "Up" }
local DOWN_KEYS = { "X1 DpadDown", "X1 LStickDown", "Down" }
local LEFT_KEYS = { "X1 DpadLeft", "X1 LStickLeft", "Left" }
local RIGHT_KEYS = { "X1 DpadRight", "X1 LStickRight", "Right" }
local OK_KEYS = { "X1 A", "Enter" }
local BACK_KEYS = { "X1 B", "Escape" }

local LOGS = os.getenv("AP_LOGS")           -- set by the launcher; used for the status line
local SLOTS = 9                             -- save state slots 1..9
local slot = 1                              -- slot used by Save state / Load state

local open = false
local was_paused = false
local pause_note = false                    -- the small "Paused" label is on screen
local cursor = 1
local confirm = nil                         -- index of an item waiting for a second press
local note = ""                             -- one-line feedback under the menu
local held = {}

local function any(inp, keys)
    for _, k in ipairs(keys) do
        if inp[k] then return true end
    end
    return false
end

-- true once per press, not while the button stays down
local function pressed(inp, name, keys)
    local down = any(inp, keys)
    local hit = down and not held[name]
    held[name] = down
    return hit
end

local function archipelago_status()
    if not LOGS then return nil end
    local f = io.open(LOGS .. "/client.log", "r")
    if not f then return nil end
    local size = f:seek("end")
    f:seek("set", math.max(0, size - 6000))
    local text = f:read("*a") or ""
    f:close()
    -- Two facts are worth showing: whether the room connection is up, and the latest item event.
    local room, event = nil, nil
    for line in text:gmatch("[^\r\n]+") do
        line = line:gsub("\27%[[%d;]*m", "")
        if line:find("Error") or line:find("xception") or line:find("^%s") or line:find("^Traceback") then
            -- part of an error report from the client, not something to show the player
        elseif line:find("has joined") or line == "Connected" then
            room = "connected to the room"
        elseif line:find("Lost connection to the multiworld server") or line:find("Connection refused by the server")
            or line:find("no active multiworld server connection") then
            room = "not connected to the room (retrying)"
        elseif line:find("^Received ") or line:find(" sent ") or line:find(" found ") or line:find("^New Check") then
            event = line
        end
    end
    if event and #event > 60 then event = event:sub(1, 57) .. "..." end
    -- The launcher's status helper (ap_status.py) follows the whole log and names the room's address, so
    -- its line is preferred; the guess above is kept for a runtime without it.
    local sf = io.open(LOGS .. "/status.txt", "r")
    if sf then
        local s = sf:read("*l")
        sf:close()
        -- ("Archipelago: connected (host:port)": shortened to fit the menu's width)
        if s and s ~= "" then room = s:gsub(" to the room", "") end
    end
    return room, event
end

local function clear()
    gui.use_surface("client")
    gui.clearGraphics()
    pause_note = false
end

-- Close the menu. keep_paused: nil = put the emulator back the way it was when the menu opened.
local function close_menu(keep_paused)
    open = false
    confirm = nil
    clear()
    if keep_paused == nil then keep_paused = was_paused end
    if keep_paused then
        gui.drawText(12, 8, "Paused  -  R3: menu   L3: unpause", 0xFFFFE080, 0xC0000000, 14)
        pause_note = true
    else
        client.unpause()
    end
end

local items = {
    { label = "Resume game", run = function() close_menu(false) end },
    { label = "Pause emulation", run = function() close_menu(true) end },
    { label = "Save state", slots = true, run = function()
        savestate.saveslot(slot)
        note = "Saved to slot " .. slot .. "."
    end },
    { label = "Load state", slots = true, ask = "Press A again to load slot ", run = function()
        savestate.loadslot(slot)
        note = "Loaded slot " .. slot .. "."
    end },
    { label = "Reboot core", ask = "Press A again to restart the game", run = function()
        client.reboot_core()
        close_menu(false)
    end },
    { label = "Quit game", ask = "Press A again to quit", run = function()
        client.exit()
    end },
}

local function draw()
    gui.use_surface("client")
    gui.clearGraphics()
    pause_note = false
    local w, h = client.screenwidth(), client.screenheight()
    local bw, line = math.min(w - 40, 480), 34
    local bh = 74 + #items * line + 78
    local x, y = math.floor((w - bw) / 2), math.floor((h - bh) / 2)
    gui.drawRectangle(x, y, bw, bh, 0xFFE0E0E0, 0xE8101820)
    gui.drawText(x + 20, y + 14, "Droidipelago", 0xFFFFD060, 0x00000000, 22)
    gui.drawText(x + bw - 20, y + 20, "R3 / B: close", 0xFFA0A8B0, 0x00000000, 12, nil, nil, "right")
    for i, item in ipairs(items) do
        local iy = y + 58 + (i - 1) * line
        if i == cursor then
            gui.drawRectangle(x + 12, iy - 4, bw - 24, line - 4, 0xFF60A0FF, 0xFF204878)
        end
        local label = item.label
        if confirm == i then
            label = item.ask
            if item.slots then label = label .. slot end
        end
        gui.drawText(x + 26, iy, label, (confirm == i) and 0xFFFFE080 or 0xFFFFFFFF, 0x00000000, 18)
        if item.slots and confirm ~= i then
            local color = (i == cursor) and 0xFFFFE080 or 0xFFA0A8B0
            gui.drawText(x + bw - 26, iy, "< slot " .. slot .. " >", color, 0x00000000, 18, nil, nil, "right")
        end
    end
    local fy = y + 58 + #items * line + 6
    local room, event = archipelago_status()
    local ok = room and room:find("^connected")
    gui.drawText(x + 20, fy, "Archipelago: " .. (room or "status unknown"), ok and 0xFF90D0A0 or 0xFFFFA060, 0x00000000, 12)
    if event then
        gui.drawText(x + 20, fy + 18, event, 0xFFB0B8C0, 0x00000000, 11)
    end
    if note ~= "" then
        gui.drawText(x + 20, fy + 38, note, 0xFFFFE080, 0x00000000, 13)
    elseif items[cursor].slots then
        gui.drawText(x + 20, fy + 38, "Left / right: choose the slot", 0xFFA0A8B0, 0x00000000, 13)
    end
end

print("In-game menu ready: click the right stick (R3) to open it.")

-- Testing aids: AP_MENU_AUTOOPEN=<frame> opens the menu by itself once the game reaches that frame, and
-- AP_MENU_AUTOKEYS="down,down,right,ok" then presses those, one every half second.
local auto_open = tonumber(os.getenv("AP_MENU_AUTOOPEN") or "")
local auto_keys = {}
for k in (os.getenv("AP_MENU_AUTOKEYS") or ""):gmatch("[^,]+") do auto_keys[#auto_keys + 1] = k end
local auto_at, auto_i = nil, 1

while true do
    local inp = input.get()
    local want_open = pressed(inp, "open", OPEN_KEYS)
    if auto_open and not open and emu.framecount() >= auto_open then
        auto_open = nil
        want_open = true
        auto_at = os.clock() + 0.5
    end
    local hit = {
        back = pressed(inp, "back", BACK_KEYS), up = pressed(inp, "up", UP_KEYS), down = pressed(inp, "down", DOWN_KEYS),
        left = pressed(inp, "left", LEFT_KEYS), right = pressed(inp, "right", RIGHT_KEYS), ok = pressed(inp, "ok", OK_KEYS),
    }
    if auto_at and open and os.clock() >= auto_at and auto_keys[auto_i] then
        hit[auto_keys[auto_i]] = true
        auto_i = auto_i + 1
        auto_at = os.clock() + 0.5
    end
    if want_open then
        if open then
            close_menu()
        else
            open = true
            cursor = 1
            confirm = nil
            note = ""
            was_paused = client.ispaused()
            client.pause()
        end
    elseif open then
        local item = items[cursor]
        if hit.back then
            if confirm then confirm = nil else close_menu() end
        elseif hit.up then
            cursor = (cursor - 2) % #items + 1
            confirm = nil
            note = ""
        elseif hit.down then
            cursor = cursor % #items + 1
            confirm = nil
            note = ""
        elseif (hit.left or hit.right) and item.slots then
            slot = (slot - 1 + (hit.right and 1 or -1)) % SLOTS + 1
            confirm = nil
            note = ""
        elseif hit.ok then
            if item.ask and confirm ~= cursor then
                confirm = cursor
            else
                confirm = nil
                item.run()
            end
        end
    elseif pause_note and not client.ispaused() then
        clear()                                 -- unpaused with L3: take the "Paused" label away
    end
    if open then draw() end
    emu.yield()
end
