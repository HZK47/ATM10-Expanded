package atm10expanded.hnn;

import dev.shadowsoffire.hostilenetworks.Hostile;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.tags.TagKey;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.MobSpawnType;
import net.neoforged.bus.api.EventPriority;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.common.util.FakePlayer;
import net.neoforged.neoforge.event.entity.player.PlayerInteractEvent.EntityInteractSpecific;

@Mod("atmxhnn")
public final class WildlifeAttunement {
    private static final TagKey<EntityType<?>> WILDLIFE = TagKey.create(
        Registries.ENTITY_TYPE, ResourceLocation.fromNamespaceAndPath("atm10expanded", "hnn_wildlife")
    );

    public WildlifeAttunement() {
        // HNN completes the same event at normal priority.
        NeoForge.EVENT_BUS.addListener(EventPriority.HIGH, WildlifeAttunement::checkDiscovery);
    }

    private static void checkDiscovery(EntityInteractSpecific event) {
        if (!(event.getEntity() instanceof ServerPlayer player)
            || !event.getItemStack().is(Hostile.Items.BLANK_DATA_MODEL)
            || !event.getTarget().getType().is(WILDLIFE)) {
            return;
        }

        boolean connected = !(player instanceof FakePlayer)
            && player.server.getPlayerList().getPlayer(player.getUUID()) == player;
        if (connected && isNaturalSpecimen(event.getTarget())) {
            return;
        }

        event.setCancellationResult(InteractionResult.FAIL);
        event.setCanceled(true);
        if (connected) {
            player.sendSystemMessage(Component.translatable("atmxhnn.discovery_required"));
        }
    }

    public static boolean isNaturalSpecimen(Entity entity) {
        if (!(entity instanceof Mob mob) || !mob.isAlive()) {
            return false;
        }
        MobSpawnType spawnType = mob.getSpawnType();
        return spawnType == MobSpawnType.NATURAL || spawnType == MobSpawnType.CHUNK_GENERATION;
    }
}