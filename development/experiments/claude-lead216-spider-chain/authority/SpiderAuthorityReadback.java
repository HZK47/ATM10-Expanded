package dev.atmx.spawnadmission;

import java.lang.reflect.Modifier;
import java.util.UUID;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.monster.Spider;
import net.minecraft.world.level.block.entity.BlockEntity;

final class SpiderAuthorityReadback {
    public static void main(String[] args) throws Exception {
        java.util.List<?> empty = java.util.List.of();
        net.neoforged.fml.loading.LoadingModList.of(java.util.List.of(), java.util.List.of(), java.util.List.of(), java.util.List.of(), java.util.Map.of());
        var mods = net.neoforged.fml.ModList.of(java.util.List.of(), java.util.List.of());
        var finish = net.neoforged.fml.ModList.class.getDeclaredMethod("setLoadedMods", java.util.List.class);
        finish.setAccessible(true);
        finish.invoke(mods, empty);
        net.minecraft.SharedConstants.tryDetectVersion();
        net.minecraft.server.Bootstrap.bootStrap();

        var attempt = new UUID(9L, 2L);
        var owner = new UUID(8L, 3L);
        var team = new UUID(2L, 1L);
        String overworld = "minecraft:overworld";
        long site = 1532L;
        var before = new CompoundTag();
        before.putInt("version", 1);
        before.putUUID("source", attempt);
        before.putUUID("owner", owner);
        before.putUUID("team", team);
        before.putString("dimension", overworld);
        before.putString("kind", "HNN");
        before.putLong("position", site);
        var entity = new CompoundTag();
        entity.put("atmx_physical_spawn_origin", before);
        require(SpawnAdmission.matchesHnnOrigin(entity.copy(), attempt, owner, team, site, overworld),
            "The Spider route reads the unchanged version-one HNN origin");
        before.putString("kind", "INDUSTRIAL");
        require(!SpawnAdmission.matchesHnnOrigin(entity, attempt, owner, team, site, overworld), "Duplicator has independent authority");

        // Supported public API for the paid producer; no private member is reached by the caller.
        var reserve = SpawnAdmission.class.getMethod("reserveSpider", ServerPlayer.class, BlockEntity.class,
            UUID.class, UUID.class, Spider.class);
        var managed = SpawnAdmission.class.getMethod("isManagedHnnSpider", Entity.class);
        var matches = SpawnAdmission.class.getMethod("matchesMaterializedSpider", Entity.class, UUID.class, UUID.class,
            UUID.class, long.class);
        for (var method : new java.lang.reflect.Method[] {reserve, managed, matches}) {
            require(Modifier.isPublic(method.getModifiers()) && Modifier.isStatic(method.getModifiers()), "Public static " + method);
        }
        require(reserve.getReturnType() == SpawnAdmission.class.getMethod("reserveSkeleton", ServerPlayer.class,
            BlockEntity.class, UUID.class, UUID.class, net.minecraft.world.entity.monster.Skeleton.class).getReturnType(),
            "Spider and Skeleton permits share the same permit type");
        require(SpawnAdmission.reserveSpider(null, null, attempt, team, null) == null, "Absent Spider is refused before any reservation");
        require(!SpawnAdmission.isManagedHnnSpider(null) && !SpawnAdmission.matchesMaterializedSpider(null, attempt, owner, team, site),
            "Absent entity is never managed");
        require(NaturalSpiderDiscovery.MILESTONE.toString().equals("atm10expanded:creatures/naturally_discovered_spider"),
            "Exact independent personal Spider receipt");
        require(NaturalSkeletonDiscovery.MILESTONE.toString().equals("atm10expanded:creatures/naturally_discovered_skeleton"),
            "Skeleton receipt unchanged");
        System.out.println("PASS public Spider permit API, unchanged HNN origin schema, independent Spider and Skeleton receipts");
    }

    private static void require(boolean valid, String reason) {
        if (!valid) throw new AssertionError(reason);
    }
}
