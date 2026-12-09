-- Print bounded readings from the armed Mekanism machine behind this computer.
-- Usage: atmx_machine_watch [samples 1-50]
local common = require("atmx.machine")
local raw = (...)
local count = raw == nil and 1 or tonumber(raw)
if select("#", ...) > 1 or not count or count < 1 or count > 50 or count % 1 ~= 0 then
    print("Usage: atmx_machine_watch [samples 1-50]")
    return
end
if not common.available() then
    print("Machine control unavailable.")
    return
end

for index = 1, count do
    local values, problem = common.call("read")
    if not values then
        print("HOLD " .. problem)
        return
    end
    print(("%d/%d %s"):format(index, count, common.describe(values)))
    if values.grant_operations_left == 0 then
        print("Grant has no operations left.")
        return
    end
    if index < count then sleep(1.05) end
end
