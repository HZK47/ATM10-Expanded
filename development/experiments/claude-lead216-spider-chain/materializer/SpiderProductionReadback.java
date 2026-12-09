package dev.atmx.hnnmaterializer;

import dev.atmx.defectivematerialization.ZombieOutcome;
import dev.atmx.defectivematerialization.ZombieOutcome.Mode;
import dev.atmx.defectivematerialization.ZombieOutcome.Tier;
import dev.atmx.hnnmaterializer.AttemptJournal.Phase;
import dev.atmx.hnnmaterializer.AttemptJournal.Receipt;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import net.minecraft.SharedConstants;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.level.ChunkPos;
import net.neoforged.fml.ModList;
import net.neoforged.fml.loading.LoadingModList;

final class SpiderProductionReadback {
    public static void main(String[] args) throws Exception {
        LoadingModList.of(List.of(), List.of(), List.of(), List.of(), Map.of());
        var mods = ModList.of(List.of(), List.of());
        var finish = ModList.class.getDeclaredMethod("setLoadedMods", List.class);
        finish.setAccessible(true);
        finish.invoke(mods, List.of());
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();

        var kind = HnnOrdinarySpecies.SPIDER;
        require(kind.model.toString().equals("hostilenetworks:spider") && kind.entity == net.minecraft.world.entity.EntityType.SPIDER
            && kind.selected.equals("atmx_hnn_spider_production_selected") && kind.debit.equals("atmx_hnn_spider_production_debit_v1"),
            "Exact Spider route names");
        require(kind.others().equals(List.of(HnnOrdinarySpecies.ZOMBIE, HnnOrdinarySpecies.SKELETON))
            && HnnOrdinarySpecies.ZOMBIE.others().equals(List.of(HnnOrdinarySpecies.SKELETON, HnnOrdinarySpecies.SPIDER))
            && HnnOrdinarySpecies.SKELETON.others().equals(List.of(HnnOrdinarySpecies.ZOMBIE, HnnOrdinarySpecies.SPIDER)),
            "One open attempt per chamber across all three routes");
        require(HnnOrdinarySpecies.ZOMBIE.selected.equals("atmx_hnn_zombie_production_selected")
            && HnnOrdinarySpecies.SKELETON.debit.equals("atmx_hnn_skeleton_production_debit_v1"), "Existing saved names unchanged");
        require(HnnOrdinarySpecies.ZOMBIE.withoutUnpaidPassengers(null) && HnnOrdinarySpecies.SKELETON.withoutUnpaidPassengers(null)
            && !kind.withoutUnpaidPassengers(null), "Rider check applies to the Spider route only and refuses an absent Spider");

        var world = Files.createDirectory(Path.of(args[0]).resolve("spider"));
        Files.createDirectory(world.resolve("data"));
        var pos = new BlockPos(-17, 72, 29);
        var owner = new UUID(1, 2);
        var team = new UUID(3, 4);
        var session = new UUID(5, 6);
        var prepared = Receipt.prepare(owner, team, pos.asLong());
        var debit = prepared.startDebit(session, "BASIC");
        var scoped = new AttemptJournal(world, pos.asLong(), prepared.attempt(), kind);
        scoped.append(null, prepared);
        scoped.append(prepared, debit);
        require(Files.exists(world.resolve("data").resolve("atmx-hnn-spider-production-" + pos.asLong() + "-" + prepared.attempt() + ".journal"))
            || Files.list(world.resolve("data")).anyMatch(p -> p.getFileName().toString().startsWith("atmx-hnn-spider-production-")),
            "Spider journal prefix");
        require(new AttemptJournal(world, pos.asLong(), prepared.attempt()).read() == null
            && new AttemptJournal(world, pos.asLong(), prepared.attempt(), HnnOrdinarySpecies.SKELETON).read() == null,
            "A Spider receipt cannot be opened through the Zombie or Skeleton journal");
        var committed = saved(pos, debit, kind);
        require(SavedProductionDebit.matches(committed, debit, kind)
                && !SavedProductionDebit.matches(committed, debit)
                && !SavedProductionDebit.matches(committed, debit, HnnOrdinarySpecies.SKELETON)
                && !SavedProductionDebit.matches(saved(pos, debit, HnnOrdinarySpecies.SKELETON), debit, kind),
                "Exact saved paid species and cross-species refusal");
        scoped.append(debit, debit.confirmPayment());
        var paid = scoped.read();
        var intent = paid.beginPublication("BASIC,INDUSTRIAL,4000,INDUSTRIAL_SCRAP");
        scoped.append(paid, intent);
        scoped.append(intent, intent.next(Phase.DELIVERED));
        try {
            scoped.append(paid, intent);
            throw new AssertionError("Stale publication admitted");
        } catch (IOException expected) {
            require(scoped.read().phase() == Phase.DELIVERED, "Exact once-only native journal");
        }
        System.out.println("PASS exact typed Spider route names, journal and saved debit separation, three-route open-attempt rule");
    }

    private static CompoundTag saved(BlockPos pos, Receipt debit, HnnOrdinarySpecies species) {
        var chunk = new ChunkPos(pos);
        var data = new CompoundTag();
        data.putUUID(species.selected, debit.attempt());
        var marker = new CompoundTag();
        marker.putUUID("attempt", debit.attempt());
        marker.putUUID("owner", debit.owner());
        marker.putUUID("team", debit.team());
        marker.putUUID("session", debit.debitSession());
        marker.putLong("position", debit.position());
        marker.putString("model", species.model.toString());
        marker.putInt("matrix_count", 1);
        marker.putInt("prediction_count", 1);
        marker.putInt("fe_debit", ZombieCustody.ENERGY_FE);
        data.put(species.debit, marker);
        var chamber = new CompoundTag();
        chamber.putString("id", "hostilenetworks:sim_chamber");
        chamber.putInt("x", pos.getX());
        chamber.putInt("y", pos.getY());
        chamber.putInt("z", pos.getZ());
        chamber.put("NeoForgeData", data);
        var tiles = new ListTag();
        tiles.add(chamber);
        var saved = new CompoundTag();
        saved.putInt("xPos", chunk.x);
        saved.putInt("zPos", chunk.z);
        saved.put("block_entities", tiles);
        return saved;
    }

    private static void require(boolean condition, String explanation) {
        if (!condition) throw new AssertionError(explanation);
    }
}
