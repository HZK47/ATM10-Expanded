package dev.atmx.leviathantrial;

import com.github.L_Ender.cataclysm.entity.AnimationMonster.BossMonsters.The_Leviathan.The_Leviathan_Entity;
import com.github.L_Ender.cataclysm.init.ModItems;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.storage.loot.LootParams;
import net.minecraft.world.level.storage.loot.LootTable;
import net.minecraft.world.level.storage.loot.parameters.LootContextParamSets;
import net.minecraft.world.level.storage.loot.parameters.LootContextParams;

final class DeepTrialLoot {
    private static final ResourceKey<LootTable> TABLE = ResourceKey.create(Registries.LOOT_TABLE,
        ResourceLocation.fromNamespaceAndPath("cataclysm", "entities/the_leviathan"));

    private DeepTrialLoot() {}

    static List<ItemStack> roll(ServerLevel level, The_Leviathan_Entity boss, DamageSource source,
                                ServerPlayer finisher) {
        if (!TABLE.equals(boss.getLootTable())) return List.of();
        var table = level.getServer().reloadableRegistries().getLootTable(TABLE);
        var params = new LootParams.Builder(level)
            .withParameter(LootContextParams.THIS_ENTITY, boss)
            .withParameter(LootContextParams.ORIGIN, boss.position())
            .withParameter(LootContextParams.DAMAGE_SOURCE, source)
            .withOptionalParameter(LootContextParams.ATTACKING_ENTITY, source.getEntity())
            .withOptionalParameter(LootContextParams.DIRECT_ATTACKING_ENTITY, source.getDirectEntity())
            .withParameter(LootContextParams.LAST_DAMAGE_PLAYER, finisher)
            .withLuck(finisher.getLuck())
            .create(LootContextParamSets.ENTITY);
        var nativeItems = Set.<Item>of(ModItems.TIDAL_CLAWS.get(), ModItems.ABYSSAL_EGG.get(),
            ModItems.MUSIC_DISC_THE_LEVIATHAN.get());
        var drops = new ArrayList<ItemStack>(nativeItems.size() + 1);
        // An overlong modified table needs only one extra stack to invalidate this bonus.
        table.getRandomItemsRaw(params, stack -> {
            if (!stack.isEmpty() && drops.size() <= nativeItems.size()) drops.add(stack);
        });
        return bounded(drops, nativeItems);
    }

    static List<ItemStack> bounded(List<ItemStack> drops, Set<Item> allowed) {
        var seen = new HashSet<Item>();
        for (var stack : drops) {
            if (stack.getCount() != 1 || !allowed.contains(stack.getItem()) || !seen.add(stack.getItem())) {
                return List.of();
            }
        }
        return List.copyOf(drops);
    }
}
