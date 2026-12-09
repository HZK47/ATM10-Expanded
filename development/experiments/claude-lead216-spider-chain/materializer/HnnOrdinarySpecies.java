package dev.atmx.hnnmaterializer;

import dev.atmx.defectivematerialization.ZombieOutcome;
import dev.atmx.defectivematerialization.ZombieOutcome.Tier;
import dev.atmx.defectivespider.DefectiveSpider;
import dev.atmx.defectivespider.SpiderOutcome;
import dev.atmx.spawnadmission.NaturalSkeletonDiscovery;
import dev.atmx.spawnadmission.NaturalSpiderDiscovery;
import dev.atmx.spawnadmission.NaturalZombieDiscovery;
import dev.atmx.spawnadmission.SpawnAdmission;
import dev.shadowsoffire.hostilenetworks.Hostile;
import dev.shadowsoffire.hostilenetworks.data.EntityDataModel;
import dev.shadowsoffire.hostilenetworks.data.ModelTierRegistry;
import dev.shadowsoffire.hostilenetworks.item.DataModelItem;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.UUID;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.monster.Skeleton;
import net.minecraft.world.entity.monster.Spider;
import net.minecraft.world.entity.monster.Zombie;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.entity.BlockEntity;

enum HnnOrdinarySpecies {
    ZOMBIE("zombie", EntityType.ZOMBIE),
    SKELETON("skeleton", EntityType.SKELETON),
    SPIDER("spider", EntityType.SPIDER);

    final String path;
    final ResourceLocation model;
    final EntityType<? extends Mob> entity;
    final String selected;
    final String debit;

    HnnOrdinarySpecies(String path, EntityType<? extends Mob> entity) {
        this.path = path;
        this.model = ResourceLocation.fromNamespaceAndPath("hostilenetworks", path);
        this.entity = entity;
        this.selected = "atmx_hnn_" + path + "_production_selected";
        this.debit = "atmx_hnn_" + path + "_production_debit_v1";
    }

    /** Every other route that may hold the one open attempt of a chamber. */
    List<HnnOrdinarySpecies> others() {
        return java.util.Arrays.stream(values()).filter(species -> species != this).toList();
    }

    boolean discovered(ServerPlayer owner) {
        return switch (this) {
            case ZOMBIE -> NaturalZombieDiscovery.hasPersonalDiscovery(owner);
            case SKELETON -> NaturalSkeletonDiscovery.hasPersonalDiscovery(owner);
            case SPIDER -> NaturalSpiderDiscovery.hasPersonalDiscovery(owner);
        };
    }

    boolean ownsModel(EntityDataModel candidate) {
        return candidate.entity() == entity;
    }

    Optional<Tier> paidTier(ItemStack modelStack) {
        if (this == ZOMBIE) return ZombieOutcome.tierOf(modelStack);
        if (this == SPIDER) return SpiderOutcome.tierOf(modelStack);
        if (modelStack == null || modelStack.getCount() != 1 || !modelStack.is(Hostile.Items.DATA_MODEL.value())) {
            return Optional.empty();
        }
        var holder = DataModelItem.getStoredModel(modelStack);
        int data = DataModelItem.getData(modelStack);
        if (!holder.is(model) || !holder.isBound() || data < 0
                || !(holder.get() instanceof EntityDataModel definition) || !ownsModel(definition)) {
            return Optional.empty();
        }
        var nativeTier = ModelTierRegistry.getByData(definition, data);
        if (nativeTier == null || !nativeTier.asHolder().isBound() || nativeTier.asHolder().get() != nativeTier) {
            return Optional.empty();
        }
        for (Tier tier : Tier.values()) {
            var id = ResourceLocation.fromNamespaceAndPath("hostilenetworks", tier.name().toLowerCase(Locale.ROOT));
            if (nativeTier.asHolder().is(id)) return Optional.of(tier);
        }
        return Optional.empty();
    }

    SpawnAdmission.MaterializationPermit reserve(ServerPlayer owner, BlockEntity site, UUID attempt, UUID team, Mob mob) {
        return switch (this) {
            case ZOMBIE -> mob instanceof Zombie zombie ? SpawnAdmission.reserveZombie(owner, site, attempt, team, zombie) : null;
            case SKELETON -> mob instanceof Skeleton skeleton ? SpawnAdmission.reserveSkeleton(owner, site, attempt, team, skeleton) : null;
            case SPIDER -> mob instanceof Spider spider ? SpawnAdmission.reserveSpider(owner, site, attempt, team, spider) : null;
        };
    }

    boolean matches(Entity mob, AttemptJournal.Receipt paid) {
        return switch (this) {
            case ZOMBIE -> SpawnAdmission.matchesMaterializedZombie(mob, paid.attempt(), paid.owner(), paid.team(), paid.position());
            case SKELETON -> SpawnAdmission.matchesMaterializedSkeleton(mob, paid.attempt(), paid.owner(), paid.team(), paid.position());
            case SPIDER -> SpawnAdmission.matchesMaterializedSpider(mob, paid.attempt(), paid.owner(), paid.team(), paid.position());
        };
    }

    boolean markDefective(Mob mob, AttemptJournal.Receipt paid, ZombieOutcome.Decision decision) {
        return switch (this) {
            case ZOMBIE -> mob instanceof Zombie zombie
                && dev.atmx.defectivematerialization.DefectiveZombie.mark(zombie, paid.attempt(), paid.owner(), decision);
            case SKELETON -> mob instanceof Skeleton skeleton && DefectiveSkeleton.mark(skeleton, paid, decision);
            case SPIDER -> mob instanceof Spider spider && DefectiveSpider.mark(spider, paid.attempt(), paid.owner(), decision);
        };
    }

    boolean matchesDefective(Entity mob, AttemptJournal.Receipt paid, ZombieOutcome.Decision decision) {
        return switch (this) {
            case ZOMBIE -> mob instanceof Zombie zombie
                && dev.atmx.defectivematerialization.DefectiveZombie.hasMatchingMark(zombie, paid.attempt(), paid.owner(), decision);
            case SKELETON -> mob instanceof Skeleton skeleton && DefectiveSkeleton.matches(skeleton, paid, decision);
            case SPIDER -> mob instanceof Spider spider
                && DefectiveSpider.hasMatchingMark(spider, paid.attempt(), paid.owner(), decision);
        };
    }

    /** Spider.finalizeSpawn may add a 1/100 Skeleton rider; an unpaid second entity is never published. */
    boolean withoutUnpaidPassengers(Mob mob) {
        return this != SPIDER || mob instanceof Spider spider && SpiderOutcome.withoutUnpaidRider(spider);
    }
}
