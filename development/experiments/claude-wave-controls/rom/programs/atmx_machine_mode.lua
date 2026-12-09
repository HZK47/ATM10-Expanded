-- Set the native redstone control mode of the armed Mekanism machine behind this computer.
-- Usage: atmx_machine_mode <disabled|high|low|pulse>
local common = require("atmx.machine")
local mode = ...
if select("#", ...) ~= 1 or (mode ~= "disabled" and mode ~= "high" and mode ~= "low" and mode ~= "pulse") then
    print("Usage: atmx_machine_mode <disabled|high|low|pulse>")
    return
end
if not common.available() then
    print("Machine control unavailable.")
    return
end

local values, problem = common.call("setRedstoneMode", mode)
if not values then
    print("HOLD " .. problem)
    return
end
if values.redstone_mode ~= mode then
    print("HOLD machine reports mode " .. values.redstone_mode .. "; inspect its GUI")
    return
end
print("SET " .. common.describe(values))
