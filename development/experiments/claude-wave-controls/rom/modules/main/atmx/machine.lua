-- Shared response checks for the atmx_machine programs. Load with require("atmx.machine").
local common = {}

local modes = { disabled = true, high = true, low = true, pulse = true }

function common.available()
    return type(atmx_machine) == "table" and type(atmx_machine.read) == "function"
        and type(atmx_machine.setRedstoneMode) == "function"
end

local function decimal(value)
    return type(value) == "string" and #value <= 19 and value:match("^%d+$") ~= nil
end

local function whole(value, limit)
    return type(value) == "number" and value >= 0 and value <= limit and value % 1 == 0
end

-- Returns the reading when every field has the documented type and range, otherwise nil.
function common.valid(values)
    if type(values) ~= "table" or type(values.block) ~= "string" or not modes[values.redstone_mode]
            or type(values.redstone_modes) ~= "table" or type(values.powered) ~= "boolean"
            or type(values.can_function) ~= "boolean" or type(values.active) ~= "boolean"
            or not decimal(values.energy_j) or not decimal(values.energy_capacity_j)
            or not whole(values.grant_ticks_left, 1200) or not whole(values.grant_operations_left, 60)
            or not whole(values.grant_mode_changes_left, 8) then
        return nil
    end
    for _, mode in ipairs(values.redstone_modes) do
        if not modes[mode] then return nil end
    end
    return values
end

-- Whole percent, rounded down. Uses the decimal strings so a full buffer reads exactly 100.
function common.fill(values)
    local stored, capacity = tonumber(values.energy_j), tonumber(values.energy_capacity_j)
    if not stored or not capacity or capacity <= 0 then return 0 end
    return math.min(100, math.floor(stored * 100 / capacity))
end

function common.describe(values)
    return ("%s mode %s (%s), %s, energy %s / %s J (%d%%)"):format(values.block, values.redstone_mode,
        values.powered and "signal on" or "signal off", values.can_function and "may run" or "held",
        values.energy_j, values.energy_capacity_j, common.fill(values))
end

-- One API call through pcall. Returns the checked reading, or nil and a message.
function common.call(name, ...)
    local ok, values = pcall(atmx_machine[name], ...)
    if not ok then return nil, tostring(values) end
    values = common.valid(values)
    if not values then return nil, "invalid machine response" end
    return values
end

return common
