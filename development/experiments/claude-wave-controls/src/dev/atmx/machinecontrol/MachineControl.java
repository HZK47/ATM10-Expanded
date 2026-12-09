package dev.atmx.machinecontrol;

import dan200.computercraft.api.ComputerCraftAPI;
import dan200.computercraft.api.lua.IComputerSystem;
import dan200.computercraft.api.lua.ILuaAPI;
import dan200.computercraft.api.lua.LuaException;
import dan200.computercraft.api.lua.LuaFunction;
import dan200.computercraft.shared.computer.menu.ComputerMenu;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;
import mekanism.common.tile.interfaces.IRedstoneControl.RedstoneControl;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.commands.arguments.coordinates.BlockPosArgument;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.GameType;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.common.Mod;
import net.neoforged.fml.event.lifecycle.FMLCommonSetupEvent;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.common.util.FakePlayer;
import net.neoforged.neoforge.event.RegisterCommandsEvent;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import net.neoforged.neoforge.event.server.ServerStoppedEvent;

/**
 * Server-only CraftOS API {@code atmx_machine}: read one Mekanism processing machine and set its native
 * redstone control mode, the same setting as the machine GUI's redstone button.
 *
 * Authority: an authenticated Survival player arms a grant for one stationary computer in chat. Every call
 * then re-checks, on the server thread, that the same player still holds that computer's terminal open and
 * that a fresh {@link MachineSite} lookup returns the identical computer, machine and claims. Grants live in
 * memory only; logout, server stop, expiry, quota exhaustion or any failed check closes them.
 */
@Mod(value = MachineControl.MOD_ID, dist = Dist.DEDICATED_SERVER)
public final class MachineControl {
    static final String MOD_ID = "atmxmachinecontrol";
    static final String API_NAME = "atmx_machine";
    /** Stable Lua names for the four native modes. Kept here so a native rename cannot change the interface. */
    private static final Map<String, RedstoneControl> MODES = Map.of(
        "disabled", RedstoneControl.DISABLED, "high", RedstoneControl.HIGH,
        "low", RedstoneControl.LOW, "pulse", RedstoneControl.PULSE);

    private final Map<Integer, Grant> byComputer = new HashMap<>();
    private final Map<UUID, Grant> byPlayer = new HashMap<>();

    public MachineControl(IEventBus modBus) {
        modBus.addListener(this::setup);
        NeoForge.EVENT_BUS.addListener(this::commands);
        NeoForge.EVENT_BUS.addListener(this::logout);
        NeoForge.EVENT_BUS.addListener(this::stopped);
    }

    private void setup(FMLCommonSetupEvent event) {
        event.enqueueWork(() -> ComputerCraftAPI.registerAPIFactory(system -> new MachineApi(this, system)));
    }

    private void commands(RegisterCommandsEvent event) {
        event.getDispatcher().register(Commands.literal("atmxmachine")
            .requires(source -> directPlayer(source) != null)
            .then(Commands.literal("arm")
                .then(Commands.argument("computer", BlockPosArgument.blockPos()).executes(context ->
                    arm(context.getSource(), BlockPosArgument.getBlockPos(context, "computer")))))
            .then(Commands.literal("stop").executes(context -> stop(context.getSource()))));
    }

    private int arm(CommandSourceStack source, BlockPos computerPos) {
        var player = directPlayer(source);
        if (player == null) return fail(source, "Arm machine control yourself in Survival.");
        var site = MachineSite.find(player, computerPos);
        if (site == null) return fail(source,
            "Use your running stationary computer with its back against a Mekanism processing machine you may use, "
                + "both loaded in your team's claim and within six blocks.");
        int tick = player.serverLevel().getServer().getTickCount();
        var existing = byComputer.get(site.host().getID());
        if (existing != null && !existing.player().equals(player.getUUID())) {
            if (existing.budget().admission(tick, false) != OperationBudget.Admission.EXPIRED)
                return fail(source, "This computer already has an active machine control grant.");
            remove(existing);
        }
        remove(byPlayer.get(player.getUUID()));
        var grant = new Grant(player.getUUID(), site, new OperationBudget(tick));
        byComputer.put(site.host().getID(), grant);
        byPlayer.put(grant.player(), grant);
        source.sendSuccess(() -> Component.literal("Machine control armed for 60 seconds on " + site.blockId()
            + ". Open the terminal and run atmx_machine_watch."), false);
        return 1;
    }

    private int stop(CommandSourceStack source) {
        var player = directPlayer(source);
        var grant = player == null ? null : byPlayer.get(player.getUUID());
        if (grant == null) return fail(source, "You have no armed machine control.");
        remove(grant);
        source.sendSuccess(() -> Component.literal("Machine control disarmed. Native machine settings are unchanged."), false);
        return 1;
    }

    private void remove(Grant grant) {
        if (grant == null) return;
        byPlayer.remove(grant.player(), grant);
        byComputer.remove(grant.site().host().getID(), grant);
    }

    private void logout(PlayerEvent.PlayerLoggedOutEvent event) {
        remove(byPlayer.get(event.getEntity().getUUID()));
    }

    private void stopped(ServerStoppedEvent event) {
        byComputer.clear();
        byPlayer.clear();
    }

    /**
     * Checks every authority condition for one call without spending quota. Callers validate their input
     * against the returned live grant, then call {@link #spend}, so rejected input never costs an operation.
     */
    private Grant authorize(IComputerSystem system) throws LuaException {
        var level = system.getLevel();
        var server = level.getServer();
        if (!server.isSameThread()) throw closed();
        var grant = byComputer.get(system.getID());
        if (grant == null) throw closed();
        var host = grant.site().host();
        if (host.getLevel() != level || !host.getPosition().equals(system.getPosition())
                || host.getMainThreadMonitor() != system.getMainThreadMonitor()) throw closed();

        switch (grant.budget().admission(server.getTickCount(), false)) {
            case EXPIRED, EXHAUSTED -> {
                remove(grant);
                throw new LuaException("Machine control grant used up. Arm it again from your chat.");
            }
            case EARLY -> throw new LuaException("Wait one second between machine calls.");
            case ALLOWED -> { }
        }
        var player = server.getPlayerList().getPlayer(grant.player());
        if (!realPlayer(player, level) || !(player.containerMenu instanceof ComputerMenu menu)
                || menu.getComputer() != host || !grant.site().equals(MachineSite.find(player, host.getPosition()))) {
            remove(grant);
            throw closed();
        }
        return grant;
    }

    private static int spend(Grant grant, IComputerSystem system, boolean modeChange) {
        int tick = system.getLevel().getServer().getTickCount();
        grant.budget().take(tick, modeChange);
        return tick;
    }

    private Map<String, Object> read(IComputerSystem system) throws LuaException {
        var grant = authorize(system);
        return reading(grant, spend(grant, system, false));
    }

    private Map<String, Object> setRedstoneMode(IComputerSystem system, String requested) throws LuaException {
        var target = requested == null ? null : MODES.get(requested.toLowerCase(Locale.ROOT));
        if (target == null) throw new LuaException("Mode must be one of disabled, high, low or pulse.");
        var grant = authorize(system);
        var machine = grant.site().machine();
        if (!machine.supportsMode(target))
            throw new LuaException("This machine does not support redstone mode " + requested + ".");
        boolean change = machine.getControlType() != target;
        // Only the separate mode-change quota can still refuse here; reads stay available.
        if (change && grant.budget().admission(system.getLevel().getServer().getTickCount(), true)
                != OperationBudget.Admission.ALLOWED)
            throw new LuaException("No mode changes left on this grant. Arm it again from your chat.");
        int tick = spend(grant, system, change);
        if (change) {
            machine.setControlType(target);
            if (machine.getControlType() != target) {
                remove(grant);
                throw new LuaException("Native mode change was refused. Inspect the machine GUI before arming again.");
            }
        }
        return reading(grant, tick);
    }

    private static Map<String, Object> reading(Grant grant, int tick) throws LuaException {
        var site = grant.site();
        var machine = site.machine();
        var values = new LinkedHashMap<String, Object>();
        values.put("block", site.blockId());
        values.put("redstone_mode", name(machine.getControlType()));
        List<String> supported = new ArrayList<>();
        for (var mode : RedstoneControl.values()) if (machine.supportsMode(mode)) supported.add(name(mode));
        values.put("redstone_modes", supported);
        values.put("powered", machine.isPowered());
        values.put("can_function", machine.canFunction());
        values.put("active", machine.getActive());
        long stored = 0, capacity = 0;
        try {
            for (var container : machine.getEnergyContainers(null)) {
                stored = Math.addExact(stored, container.getEnergy());
                capacity = Math.addExact(capacity, container.getMaxEnergy());
            }
        } catch (ArithmeticException overflow) {
            throw new LuaException("Machine energy exceeds the reported range.");
        }
        // Decimal strings keep every Joule exact; CraftOS converts Java longs to doubles (same convention as
        // the packaged Matrix observer).
        values.put("energy_j", Long.toString(stored));
        values.put("energy_capacity_j", Long.toString(capacity));
        var budget = grant.budget();
        values.put("grant_ticks_left", budget.ticksLeft(tick));
        values.put("grant_operations_left", budget.operationsLeft());
        values.put("grant_mode_changes_left", budget.modeChangesLeft());
        return values;
    }

    private static String name(RedstoneControl mode) {
        for (var entry : MODES.entrySet()) if (entry.getValue() == mode) return entry.getKey();
        return "unknown";
    }

    private static ServerPlayer directPlayer(CommandSourceStack source) {
        return source.getEntity() instanceof ServerPlayer player && source.source == player
            && realPlayer(player, source.getLevel()) ? player : null;
    }

    /** Authenticated, connected, non-fake Survival player in this level on a dedicated server. */
    private static boolean realPlayer(ServerPlayer player, ServerLevel level) {
        var server = level.getServer();
        return player != null && server.isDedicatedServer() && server.usesAuthentication() && server.isSameThread()
            && player.serverLevel() == level && player.isAlive() && !(player instanceof FakePlayer)
            && player.connection != null && !player.hasDisconnected() && player.connection.isAcceptingMessages()
            && player.gameMode.getGameModeForPlayer() == GameType.SURVIVAL
            && server.getPlayerList().getPlayer(player.getUUID()) == player;
    }

    private static int fail(CommandSourceStack source, String message) {
        source.sendFailure(Component.literal(message));
        return 0;
    }

    private static LuaException closed() {
        return new LuaException("Machine control closed. Arm it from your chat and keep this terminal open.");
    }

    private record Grant(UUID player, MachineSite site, OperationBudget budget) {}

    /** The stable guest interface. Both functions run on the server thread and return the same table shape. */
    public static final class MachineApi implements ILuaAPI {
        private final MachineControl control;
        private final IComputerSystem system;

        private MachineApi(MachineControl control, IComputerSystem system) {
            this.control = control;
            this.system = system;
        }

        @Override
        public String[] getNames() {
            return new String[] {API_NAME};
        }

        @LuaFunction(mainThread = true)
        public final Map<String, Object> read() throws LuaException {
            return control.read(system);
        }

        @LuaFunction(mainThread = true)
        public final Map<String, Object> setRedstoneMode(String mode) throws LuaException {
            return control.setRedstoneMode(system, mode);
        }
    }
}
