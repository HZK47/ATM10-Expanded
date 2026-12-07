// Common planner, distinct native payers, and breeding through the original cow AI.
const PlanEntityTicks = Java.loadClass('atm10expanded.activity.ScopedEntityTicks')
const PlanMachineTicks = Java.loadClass('atm10expanded.activity.ScopedMachineTicks')
const PlanNative = Java.loadClass('atm10expanded.activity.NativeLeaseExperiment')
const PlanPowered = Java.loadClass('atm10expanded.activity.PoweredResidency')
const PlanPermission = Java.loadClass('atm10expanded.activity.PoweredResidency$Permission')
const PlanLimits = Java.loadClass('atm10expanded.activity.AdmissionPlanner$Limits')
const PlanLease = Java.loadClass('atm10expanded.activity.NativeRegionLease')
const PlanPolicy = Java.loadClass('atm10expanded.activity.LiveResidencyPolicy')
const PlanPos = Java.loadClass('net.minecraft.core.BlockPos')
const PlanChunk = Java.loadClass('net.minecraft.world.level.ChunkPos')
const PlanCow = Java.loadClass('net.minecraft.world.entity.animal.Cow')
const PlanItem = Java.loadClass('net.minecraft.world.entity.item.ItemEntity')
const PlanBox = Java.loadClass('net.minecraft.world.phys.AABB')
const PlanStack = Java.loadClass('net.minecraft.world.item.ItemStack')
const PlanItems = Java.loadClass('net.minecraft.world.item.Items')
const PlanRegistry = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
const PlanNbt = Java.loadClass('net.minecraft.nbt.CompoundTag')
const PlanUuid = Java.loadClass('java.util.UUID')
const PlanArray = Java.loadClass('java.util.ArrayList')
const PlanSet = Java.loadClass('java.util.HashSet')
const planChunk = new PlanChunk(96, 0)
const planHopperPos = new PlanPos(1540, 200, 4)
const planOwner = PlanUuid.fromString('12340000-0000-4000-8000-000000000103')
const planMarker = new PlanPos(1547, 200, 4)
const planPen = new PlanBox(1545, 199, 9, 1550, 203, 14)
let planPhase = 'setup'
let planTicks = 0
let planMachine = null
let planEntity = null
let planHopper = null
let planItem = null
let planTeam = null
let planCoordinator = null
let planLease = null
let planCells = null
let planSelection = null
let planInitialAge = 0
let planFinalItems = 0

function planCheck(condition, message) {
    if (!condition) throw new Error(message)
}
function planTick(budget, machinery, online) {
    planMachine.getEnergyContainer().setEnergy(machinery ? 12500 : 250)
    planEntity.getEnergyContainer().setEnergy(budget)
    var permissions = new PlanArray()
    permissions.add(new PlanPermission(planMachine, true, online, planSelection, machinery, false))
    permissions.add(new PlanPermission(planEntity, true, online, planSelection, false, true))
    var result = planCoordinator.tick(permissions, new PlanSet())
    var data = 0
    var quoted = 0
    var charges = result.chargedJoules().values().iterator()
    var decisions = result.plan().decisions().iterator()
    while (charges.hasNext()) data += Number(charges.next())
    while (decisions.hasNext()) quoted += decisions.next().quotedFePerTick()
    planCheck(data === (online ? 250 : 0) && (online ? result.plan().requested().size() === 1 :
              result.plan().requested().isEmpty()), 'Expected one shared data charge and one requested cell')
    return quoted
}
function planLivestock(level) {
    return level.getEntitiesOfClass(PlanCow, planPen)
}
function planPaid(level) {
    var entities = PlanEntityTicks.lastReceipt(level)
    var machines = PlanMachineTicks.lastReceipt(level)
    planCheck(entities !== null && entities.tick() === level.getServer().getTickCount() &&
              String(entities.result()) === 'ADMITTED' && entities.chargedJoules() === 124750,
              'Expected one marginal 49,900 FE entity debit, got ' + entities)
    planCheck(machines !== null && machines.tick() === entities.tick() &&
              String(machines.result()) === 'ADMITTED' && machines.chargedJoules() === 12250,
              'Expected one marginal 4,900 FE machinery debit, got ' + machines)
    planCheck(planMachine.getEnergyContainer().getEnergy() === 0 && planEntity.getEnergyContainer().getEnergy() === 0,
              'The native buffers do not match the combined receipts')
}

ServerEvents.tick(event => {
    if (planPhase === 'failed' || planPhase === 'done') return
    try {
        var level = event.server.overworld()
        var cache = level.getChunkSource()
        if (planPhase === 'setup') {
            if (cache.getChunkNow(96, 0) === null ||
                String(PlanRegistry.BLOCK.getKey(level.getBlockState(planMarker).getBlock())) !== 'minecraft:gold_block') return
            planMachine = level.getBlockEntity(new PlanPos(1544, 200, 4))
            planEntity = level.getBlockEntity(new PlanPos(1545, 200, 6))
            planHopper = level.getBlockEntity(planHopperPos)
            var items = level.getEntitiesOfClass(PlanItem, new PlanBox(1544, 201, 8, 1545, 204, 9))
            planCheck(planMachine !== null && planEntity !== null && planHopper !== null &&
                      items.size() === 1 && planLivestock(level).size() === 3, 'Expected two payers and a stocked pen')
            planItem = items.get(0)
            planMachine.getSecurity().setOwnerUUID(planOwner)
            planEntity.getSecurity().setOwnerUUID(planOwner)
            planTeam = PlanPolicy.ownerTeam(planEntity).orElseThrow().getTeamId()
            planCoordinator = new PlanPowered(event.server, new PlanLimits(25, 9, 4, 0, 3, 10))
            planCoordinator.register(planMachine, String(planTeam))
            planCoordinator.register(planEntity, String(planTeam))
            planLease = new PlanLease(level, 0)
            planCells = new PlanArray()
            planCells.add(planChunk)
            planSelection = new PlanSet()
            planSelection.add(planChunk)
            planPhase = 'idle'
            console.info('ATMX_ENTITY_MIXED_READY staged common planner, eligible item and native livestock')
        }
        if (planLease !== null) planLease.renew(planCells)
        if (planPhase === 'idle') {
            if (!level.getForcedChunks().isEmpty() || ++planTicks < 350) return
            var cows = planLivestock(level).iterator()
            var adults = 0
            while (cows.hasNext()) {
                var animal = cows.next()
                if (!animal.isBaby()) {
                    animal.setInLoveTime(600)
                    adults++
                }
            }
            planCheck(adults === 2, 'Expected two real breeding adults')
            planHopper.setItem(0, new PlanStack(PlanItems.COBBLESTONE, 64))
            planInitialAge = planItem.getAge()
            planCheck(planTick(124749, false, true) === 100, 'Underfunding should buy data residency only')
            planPhase = 'data-only'
        } else if (planPhase === 'data-only') {
            planCheck(PlanEntityTicks.lastReceipt(level) === null && planItem.getAge() === planInitialAge &&
                      planEntity.getEnergyContainer().getEnergy() === 124749, 'Data-only admission advanced an entity')
            console.info('ATMX_ENTITY_MIXED_DATA_ONLY ' + JSON.stringify({dataFe: 100, entityFe: 0, itemAge: 0}))
            planCheck(planTick(124750, true, true) === 54900, 'Expected exact combined 54,900 FE quote')
            planLease.close()
            planLease = null
            planTicks = 0
            planPhase = 'paid'
        } else if (planPhase === 'paid') {
            planPaid(level)
            planCheck(!level.isPositionEntityTicking(planHopperPos) && !level.shouldTickBlocksAt(planHopperPos) &&
                      planItem.getAge() - planInitialAge === ++planTicks,
                      'Entity and machinery profiles must use the data lease and advance exactly once')
            if (planTicks < 90) {
                planCheck(planTick(124750, true, true) === 54900, 'Shared quote changed unexpectedly')
                return
            }
            var cows = planLivestock(level).iterator()
            var calves = 0
            while (cows.hasNext()) if (cows.next().isBaby()) calves++
            planFinalItems = planHopper.getItem(0).getCount()
            planCheck(planLivestock(level).size() === 4 && calves === 2 && planFinalItems < 64,
                      'Expected exactly one natural calf produced by the paid native AI, found ' + calves)
            console.info('ATMX_ENTITY_MIXED_PAID ' + JSON.stringify({
                ticks: 90, dataFe: 100, machineryFe: 4900, entityFe: 49900,
                combinedFe: 54900, itemAge: 90, hopperMoved: 64 - planFinalItems, newCalves: 1
            }))
            planLease = new PlanLease(level, 0)
            planLease.renew(planCells)
            planInitialAge = planItem.getAge()
            planCheck(planTick(124750, true, false) === 0, 'Offline trusted planning scheduled activity')
            planCoordinator.close()
            planCoordinator = null
            var mode = new PlanNbt()
            mode.putString('mode', 'entities')
            mode.putUUID('owner', planOwner)
            mode.putUUID('team', planTeam)
            planEntity.getPersistentData().put('atmx_chunk_activity', mode)
            planEntity.setChanged()
            PlanNative.observe(planEntity)
            planTicks = 0
            planPhase = 'owned-offline'
        } else if (planPhase === 'owned-offline') {
            planCheck(planItem.getAge() === planInitialAge && planHopper.getItem(0).getCount() === planFinalItems &&
                      planEntity.getEnergyContainer().getEnergy() === 124750, 'Offline owner accrued a fee or extra ticks')
            if (++planTicks < 16) return
            var status = String(PlanNative.status(planEntity))
            planCheck(status.includes('Compatible entities') && status.includes('OFFLINE'),
                      'Native owner policy did not deny the offline controller: ' + status)
            console.info('ATMX_ENTITY_MIXED_OFFLINE ' + JSON.stringify({ticks: 16, joules: 0, itemAge: 0, status: status}))
            planLease.close()
            planLease = null
            planTicks = 0
            planPhase = 'release'
        } else if (planPhase === 'release') {
            if (cache.getChunkNow(96, 0) === null) {
                console.info('ATMX_ENTITY_MIXED_PASS shared tariffs, native breeding and real offline owner policy')
                planPhase = 'done'
            } else if (++planTicks > 130) throw new Error('The shared paid data footprint remained resident')
        }
    } catch (error) {
        planPhase = 'failed'
        console.error('ATMX_ENTITY_MIXED_FAIL ' + error)
        if (planLease !== null) planLease.close()
        if (planCoordinator !== null) planCoordinator.close()
    }
})
