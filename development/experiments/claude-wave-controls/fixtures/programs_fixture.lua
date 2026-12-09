-- Runs the packaged CraftOS programs against a local double of the atmx_machine API.
-- Arguments: module source, watch source, mode source, guard source. Returns the number of passed cases.
local moduleSource, watchSource, modeSource, guardSource = ...
local passed = 0
local labels = {}

-- A double that enforces the server's documented rules: one call per second of sleep, 8 mode changes,
-- supported modes only, and the native meaning of each mode for can_function.
local function newMachine(options)
    local machine = {
        mode = options.mode or "disabled", powered = options.powered or false,
        energy = options.energy or { 50 }, capacity = 100, step = 0, calls = 0, changes = 0,
        slept = true, modes = options.modes or { "disabled", "high", "low", "pulse" },
        failAt = options.failAt, history = {},
    }
    function machine.canFunction()
        if machine.mode == "disabled" then return true end
        if machine.mode == "high" then return machine.powered end
        if machine.mode == "low" then return not machine.powered end
        return false
    end
    function machine.reading()
        local energy = machine.energy[math.min(machine.step, #machine.energy)] or machine.energy[#machine.energy]
        local value = {
            block = "mekanism:enrichment_chamber", redstone_mode = machine.mode, redstone_modes = machine.modes,
            powered = machine.powered, can_function = machine.canFunction(), active = machine.canFunction(),
            energy_j = tostring(energy), energy_capacity_j = tostring(machine.capacity),
            grant_ticks_left = 1200 - machine.calls * 21, grant_operations_left = 60 - machine.calls,
            grant_mode_changes_left = 8 - machine.changes,
        }
        if options.corrupt then value.energy_j = 5 end
        return value
    end
    function machine.enter()
        assert(machine.slept, "two API calls without a one-second sleep")
        machine.slept = false
        machine.calls = machine.calls + 1
        if machine.failAt and machine.calls >= machine.failAt then
            error("Machine control closed. Arm it from your chat and keep this terminal open.", 0)
        end
    end
    machine.api = {
        read = function()
            machine.enter()
            machine.step = machine.step + 1
            return machine.reading()
        end,
        setRedstoneMode = function(mode)
            machine.enter()
            local supported = false
            for _, name in ipairs(machine.modes) do supported = supported or name == mode end
            if not supported then error("This machine does not support redstone mode " .. tostring(mode) .. ".", 0) end
            if mode ~= machine.mode then
                assert(machine.changes < 8, "mode change quota exceeded")
                machine.changes = machine.changes + 1
                machine.mode = mode
                machine.history[#machine.history + 1] = mode
            end
            return machine.reading()
        end,
    }
    return machine
end

local function run(source, name, machine, args, terminateAfter)
    local lines = {}
    local sleeps = 0
    local module
    local environment = setmetatable({
        print = function(...)
            local parts = {}
            for i = 1, select("#", ...) do parts[i] = tostring((select(i, ...))) end
            lines[#lines + 1] = table.concat(parts, " ")
        end,
        sleep = function(seconds)
            assert(seconds >= 1.05, "sleep shorter than the server spacing")
            sleeps = sleeps + 1
            if terminateAfter and sleeps > terminateAfter then
                terminateAfter = nil
                error("Terminated", 0)
            end
            if machine then machine.slept = true end
        end,
        require = function(path)
            assert(path == "atmx.machine", path)
            return module
        end,
        atmx_machine = machine and machine.api or nil,
    }, { __index = _ENV })
    -- The module reads the global atmx_machine, so give it the same environment.
    module = assert(load(moduleSource, "@atmx/machine.lua", "t", environment))()
    local chunk = assert(load(source, "@" .. name, "t", environment))
    local ok, failure = pcall(chunk, table.unpack(args))
    assert(ok, tostring(failure))
    return lines
end

local function contains(lines, text)
    for _, line in ipairs(lines) do
        if line:find(text, 1, true) then return true end
    end
    return false
end

local function case(label, body)
    body()
    passed = passed + 1
    labels[#labels + 1] = "PASS " .. label
end

-- atmx_machine_watch
case("watch prints one checked sample by default", function()
    local machine = newMachine({ energy = { 40 } })
    local lines = run(watchSource, "watch", machine, {})
    assert(#lines == 1 and lines[1]:find("1/1 mekanism:enrichment_chamber mode disabled", 1, true), lines[1])
    assert(lines[1]:find("40 / 100 J (40%)", 1, true) and machine.calls == 1)
end)
case("watch spaces repeated samples", function()
    local machine = newMachine({ energy = { 10, 20, 30 } })
    local lines = run(watchSource, "watch", machine, { "3" })
    assert(#lines == 3 and machine.calls == 3 and lines[3]:find("(30%)", 1, true))
end)
case("watch rejects bad counts without calling", function()
    for _, bad in ipairs({ { "0" }, { "51" }, { "2.5" }, { "x" }, { "1", "2" } }) do
        local machine = newMachine({})
        local lines = run(watchSource, "watch", machine, bad)
        assert(lines[1] == "Usage: atmx_machine_watch [samples 1-50]" and machine.calls == 0)
    end
end)
case("watch reports a missing API", function()
    local lines = run(watchSource, "watch", nil, {})
    assert(lines[1] == "Machine control unavailable.")
end)
case("watch holds on a closed grant", function()
    local machine = newMachine({ failAt = 2 })
    local lines = run(watchSource, "watch", machine, { "5" })
    assert(#lines == 2 and lines[2]:find("HOLD Machine control closed", 1, true))
end)
case("watch holds on a malformed reading", function()
    local machine = newMachine({ corrupt = true })
    local lines = run(watchSource, "watch", machine, {})
    assert(lines[1] == "HOLD invalid machine response")
end)

-- atmx_machine_mode
case("mode sets a supported native mode", function()
    local machine = newMachine({})
    local lines = run(modeSource, "mode", machine, { "high" })
    assert(machine.mode == "high" and lines[1]:find("SET mekanism:enrichment_chamber mode high", 1, true))
    assert(lines[1]:find("held", 1, true))
end)
case("mode rejects unknown values locally", function()
    for _, bad in ipairs({ {}, { "on" }, { "HIGH" }, { "high", "low" } }) do
        local machine = newMachine({})
        local lines = run(modeSource, "mode", machine, bad)
        assert(lines[1] == "Usage: atmx_machine_mode <disabled|high|low|pulse>" and machine.calls == 0)
    end
end)
case("mode reports a server refusal", function()
    local machine = newMachine({ modes = { "disabled", "high", "low" } })
    local lines = run(modeSource, "mode", machine, { "pulse" })
    assert(lines[1] == "HOLD This machine does not support redstone mode pulse." and machine.mode == "disabled")
end)

-- atmx_machine_guard
case("guard holds with HIGH when unpowered and restores the start mode", function()
    local machine = newMachine({ energy = { 50, 10, 20, 90, 95 } })
    local lines = run(guardSource, "guard", machine, { "15", "80", "5" })
    assert(table.concat(machine.history, ",") == "high,disabled", table.concat(machine.history, ","))
    assert(contains(lines, "HOLD at 10%") and contains(lines, "RELEASE at 90%") and machine.mode == "disabled")
    assert(machine.calls == 7 and machine.changes == 2)
end)
case("guard holds with LOW while a signal is present", function()
    local machine = newMachine({ powered = true, energy = { 5 } })
    run(guardSource, "guard", machine, { "15", "80", "2" })
    assert(table.concat(machine.history, ",") == "low,disabled" and machine.mode == "disabled")
end)
case("guard restores the start mode when terminated while holding", function()
    local machine = newMachine({ energy = { 5 } })
    local lines = run(guardSource, "guard", machine, { "15", "80", "25" }, 3)
    assert(table.concat(machine.history, ",") == "high,disabled" and contains(lines, "Restored mode disabled."))
    assert(contains(lines, "Stopped: Terminated"))
end)
case("guard leaves the machine held and says so when the grant closes", function()
    local machine = newMachine({ energy = { 5 }, failAt = 4 })
    local lines = run(guardSource, "guard", machine, { "15", "80", "25" })
    assert(machine.mode == "high" and contains(lines, "Machine left HELD. Restore mode disabled from its GUI."))
end)
case("guard keeps a non-default start mode", function()
    local machine = newMachine({ mode = "low", energy = { 50, 5, 95 } })
    run(guardSource, "guard", machine, { "15", "80", "3" })
    assert(table.concat(machine.history, ",") == "high,low" and machine.mode == "low")
end)
case("guard stays within the per-grant mode-change quota", function()
    local machine = newMachine({ energy = { 5, 95, 5, 95, 5, 95, 5, 95, 5, 95, 5, 95 } })
    run(guardSource, "guard", machine, { "15", "80", "25" })
    assert(machine.changes == 8 and machine.calls <= 60 and machine.mode == "disabled", machine.changes .. " " .. machine.calls)
end)
case("guard rejects bad thresholds without calling", function()
    for _, bad in ipairs({ { "80", "15" }, { "0", "50" }, { "10", "101" }, { "10" }, { "10", "50", "26" },
                           { "10", "50", "1", "2" }, { "x", "50" } }) do
        local machine = newMachine({})
        local lines = run(guardSource, "guard", machine, bad)
        assert(lines[1]:find("^Usage: atmx_machine_guard") and machine.calls == 0)
    end
end)

return passed, table.concat(labels, "; ")
