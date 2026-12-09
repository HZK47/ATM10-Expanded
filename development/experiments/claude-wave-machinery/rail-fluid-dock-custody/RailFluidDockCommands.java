package dev.atmx.railfluidcustody;

import com.mojang.brigadier.context.CommandContext;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.commands.arguments.coordinates.BlockPosArgument;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.RegisterCommandsEvent;
import net.neoforged.neoforge.event.server.ServerStoppedEvent;

/**
 * /atmxrailfluiddock book <station x y z> <fluid port x y z>
 * /atmxrailfluiddock revoke <fluid port x y z>
 *
 * Only the player entity itself can run these. Console, RCON, command blocks and /execute
 * impersonation fail the `source.source == owner` check.
 */
@Mod(value = "atmxrailfluidcustody", dist = Dist.DEDICATED_SERVER)
public final class RailFluidDockCommands {
    public RailFluidDockCommands() {
        NeoForge.EVENT_BUS.addListener(RailFluidDockCommands::register);
        NeoForge.EVENT_BUS.addListener(RailFluidDockCommands::stop);
    }

    private static void register(RegisterCommandsEvent event) {
        event.getDispatcher().register(Commands.literal("atmxrailfluiddock")
            .requires(source -> source.getEntity() instanceof ServerPlayer)
            .then(Commands.literal("book").then(Commands.argument("station", BlockPosArgument.blockPos())
                .then(Commands.argument("port", BlockPosArgument.blockPos()).executes(context -> execute(context, true)))))
            .then(Commands.literal("revoke").then(Commands.argument("port", BlockPosArgument.blockPos())
                .executes(context -> execute(context, false)))));
    }

    private static int execute(CommandContext<CommandSourceStack> context, boolean booking) {
        var source = context.getSource();
        if (!(source.getEntity() instanceof ServerPlayer owner) || source.source != owner || owner.serverLevel() != source.getLevel()) {
            return 0;
        }
        var level = owner.serverLevel();
        var port = RailFluidDockBooking.ordinaryPort(level, BlockPosArgument.getBlockPos(context, "port"));
        boolean success = false;
        if (port != null) {
            if (booking) {
                var station = RailFluidDockBooking.ordinaryStation(level, BlockPosArgument.getBlockPos(context, "station"));
                success = station != null && RailFluidDockBooking.book(owner, station, port);
            } else {
                success = RailFluidDockBooking.revoke(owner, port);
            }
        }
        if (success) {
            source.sendSuccess(() -> Component.literal(booking
                ? "Booked this claimed fluid dock for your stopped train for 1,200 server ticks while you remain in reach."
                : "Revoked the fluid dock booking."), false);
            return 1;
        }
        source.sendFailure(Component.literal(booking
            ? "Stand within reach of the claimed fluid dock and Station in the same chunk with your stopped train."
            : "You have no reachable fluid dock booking to revoke."));
        return 0;
    }

    private static void stop(ServerStoppedEvent event) {
        RailFluidDockBooking.clear();
    }
}
