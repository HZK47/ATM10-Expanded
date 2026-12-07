package org.atm10expanded.anvils;

import com.google.gson.Gson;
import com.google.gson.reflect.TypeToken;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.Set;
import net.minecraft.core.Holder;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.enchantment.Enchantment;
import net.minecraft.world.level.block.AnvilBlock;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.registries.DeferredRegister;

@Mod(ProgressiveAnvils.ID)
public final class ProgressiveAnvils {
    public static final String ID = "atm10anvils";

    private static final DeferredRegister.Blocks BLOCKS = DeferredRegister.createBlocks(ID);
    private static final DeferredRegister.Items ITEMS = DeferredRegister.createItems(ID);
    private static final Set<String> PROTECTIONS = Set.of(
        "minecraft:protection", "minecraft:fire_protection",
        "minecraft:blast_protection", "minecraft:projectile_protection"
    );
    private static final Map<String, Integer> ORIGINAL = readOriginalLevels();

    static {
        register("allthemodium_anvil", AnvilTier.ALLTHEMODIUM);
        register("vibranium_anvil", AnvilTier.VIBRANIUM);
        register("unobtainium_anvil", AnvilTier.UNOBTAINIUM);
        register("stellar_anvil", AnvilTier.STELLAR);
        register("transcendent_anvil", AnvilTier.TRANSCENDENT);
    }

    public ProgressiveAnvils(IEventBus bus) {
        BLOCKS.register(bus);
        ITEMS.register(bus);
    }

    private static void register(String name, AnvilTier tier) {
        var block = BLOCKS.register(name, () -> new TieredAnvil(tier));
        ITEMS.register(name, () -> new BlockItem(block.get(), new Item.Properties()));
    }

    private static Map<String, Integer> readOriginalLevels() {
        var data = ProgressiveAnvils.class.getResourceAsStream("/atm10anvils/original_enchantment_maxima.json");
        if (data == null) {
            throw new IllegalStateException("Missing original enchantment maxima");
        }
        try (var reader = new InputStreamReader(data, StandardCharsets.UTF_8)) {
            return Map.copyOf(new Gson().fromJson(reader, new TypeToken<Map<String, Integer>>() {}));
        } catch (Exception error) {
            throw new IllegalStateException("Could not read original enchantment maxima", error);
        }
    }

    public static int originalMaximum(Holder<Enchantment> enchantment) {
        return ORIGINAL.getOrDefault(name(enchantment), enchantment.value().getMaxLevel());
    }

    private static String name(Holder<Enchantment> enchantment) {
        return enchantment.unwrapKey().map(key -> key.location()).map(ResourceLocation::toString).orElse("");
    }

    public static boolean permitsExceptionalPair(Holder<Enchantment> first, Holder<Enchantment> second) {
        String a = name(first);
        String b = name(second);
        return !a.equals(b) && (PROTECTIONS.contains(a) && PROTECTIONS.contains(b)
            || a.equals("minecraft:density") && b.equals("minecraft:breach")
            || a.equals("minecraft:breach") && b.equals("minecraft:density"));
    }

    public static final class TieredAnvil extends AnvilBlock {
        private final AnvilTier tier;

        private TieredAnvil(AnvilTier tier) {
            super(BlockBehaviour.Properties.ofFullCopy(Blocks.ANVIL));
            this.tier = tier;
        }

        public AnvilTier tier() {
            return tier;
        }
    }
}
