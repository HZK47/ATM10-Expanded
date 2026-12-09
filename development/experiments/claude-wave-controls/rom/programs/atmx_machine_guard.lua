-- Bounded control loop: hold the armed machine while its own energy buffer is low, release it once the
-- buffer has recovered, and restore the starting mode when the loop ends.
-- Usage: atmx_machine_guard <hold_below_percent> <release_at_percent> [checks 1-25]
local common = require("atmx.machine")
local args = { ... }
local low = #args >= 2 and #args <= 3 and tonumber(args[1]) or nil
local high = low and tonumber(args[2]) or nil
local checks = high and tonumber(args[3] or "25") or nil
if not low or not high or not checks
        or low % 1 ~= 0 or high % 1 ~= 0 or checks % 1 ~= 0
        or low < 1 or high > 100 or low >= high or checks < 1 or checks > 25 then
    print("Usage: atmx_machine_guard <hold_below_percent> <release_at_percent> [checks 1-25]")
    return
end
if not common.available() then
    print("Machine control unavailable.")
    return
end

local start, problem = common.call("read")
if not start then
    print("HOLD " .. problem)
    return
end
local original = start.redstone_mode
local holding = false

-- With the signal on, LOW holds the machine; with it off, HIGH holds it.
local function holdMode(values)
    return values.powered and "low" or "high"
end

local function supports(values, mode)
    for _, name in ipairs(values.redstone_modes) do
        if name == mode then return true end
    end
    return false
end

local function step(values)
    local fill = common.fill(values)
    if not holding and fill < low and values.can_function then
        local mode = holdMode(values)
        if not supports(values, mode) then error("machine cannot hold with mode " .. mode, 0) end
        -- Keep one mode change in reserve so a hold can always be released or restored.
        if values.grant_mode_changes_left < 2 then error("too few mode changes left to hold and restore", 0) end
        sleep(1.05)
        local changed, why = common.call("setRedstoneMode", mode)
        if not changed then error(why, 0) end
        if changed.can_function then error("machine still allowed to run after mode " .. mode, 0) end
        holding = true
        print(("HOLD at %d%%: %s"):format(fill, common.describe(changed)))
    elseif holding and fill >= high then
        sleep(1.05)
        local changed, why = common.call("setRedstoneMode", original)
        if not changed then error(why, 0) end
        holding = false
        print(("RELEASE at %d%%: %s"):format(fill, common.describe(changed)))
    else
        print(("%s at %d%%"):format(holding and "held" or "running", fill))
    end
end

print(("Guarding %s: hold below %d%%, release at %d%%"):format(start.block, low, high))
local ok, failure = pcall(function()
    step(start)
    for _ = 2, checks do
        sleep(1.05)
        local values, why = common.call("read")
        if not values then error(why, 0) end
        step(values)
    end
end)

-- Safe shutdown: put back the mode the player had. If that is impossible, leave the machine held and say so.
if holding then
    sleep(1.05)
    local restored = common.call("setRedstoneMode", original)
    if restored and restored.redstone_mode == original then
        print("Restored mode " .. original .. ".")
    else
        print("Machine left HELD. Restore mode " .. original .. " from its GUI.")
    end
end
if not ok then print("Stopped: " .. tostring(failure)) end
