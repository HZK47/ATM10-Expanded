package dev.atmx.spawnadmission;

import dev.atmx.progression.DiscoveryRecords;
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.damagesource.DamageTypes;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.monster.Spider;
import net.minecraft.world.level.Level;

public final class NaturalSpiderDiscovery {
    public static final ResourceLocation MILESTONE = ResourceLocation.fromNamespaceAndPath(
        "atm10expanded", "creatures/naturally_discovered_spider");
    private static final ResourceLocation WITNESS = ResourceLocation.withDefaultNamespace("spider");
    private static final Set<Spider> NATURAL = Collections.newSetFromMap(new IdentityHashMap<>());

    private NaturalSpiderDiscovery() {}

    public static void observeNaturalInsertion(Entity entity) {
        if (entity instanceof Spider spider && spider.getClass() == Spider.class
                && spider.getType() == EntityType.SPIDER && spider.level() instanceof ServerLevel level
                && level.dimension().equals(Level.OVERWORLD) && level.getServer().isSameThread()
                && level.getEntity(spider.getUUID()) == spider && !SpawnAdmission.hasManagedOrigin(spider)) {
            NATURAL.add(spider);
        }
    }

    public static void committedDeath(Entity entity, DamageSource damage) {
        if (!(entity instanceof Spider spider) || spider.getClass() != Spider.class
                || spider.getType() != EntityType.SPIDER || !(spider.level() instanceof ServerLevel level)
                || !level.getServer().isSameThread() || !NATURAL.remove(spider)
                || !level.dimension().equals(Level.OVERWORLD) || SpawnAdmission.hasManagedOrigin(spider)
                || !(damage.getDirectEntity() instanceof ServerPlayer player) || damage.getEntity() != player
                || !damage.is(DamageTypes.PLAYER_ATTACK) || !isConnectedSurvival(player, level)) {
            return;
        }
        DiscoveryRecords.recordPlayerWitness(player, DiscoveryRecords.Subject.player(player), MILESTONE,
            DiscoveryRecords.Origin.NATURAL_DISCOVERY, WITNESS);
    }

    /** The same connected-Survival witness rule as the Skeleton route; one owning implementation. */
    static boolean isConnectedSurvival(ServerPlayer player, ServerLevel level) {
        return NaturalSkeletonDiscovery.isConnectedSurvival(player, level);
    }

    static void forget(Entity entity) {
        if (entity instanceof Spider spider) NATURAL.remove(spider);
    }

    static void clear() {
        NATURAL.clear();
    }

    public static boolean hasPersonalDiscovery(ServerPlayer player) {
        return DiscoveryRecords.find(player.serverLevel(), DiscoveryRecords.Subject.player(player), MILESTONE,
            DiscoveryRecords.Origin.NATURAL_DISCOVERY).filter(receipt -> WITNESS.equals(receipt.witness())).isPresent();
    }
}
