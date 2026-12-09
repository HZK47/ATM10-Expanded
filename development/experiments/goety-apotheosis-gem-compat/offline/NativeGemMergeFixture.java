import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.mojang.serialization.JsonOps;
import com.mojang.serialization.Lifecycle;
import dev.shadowsoffire.apotheosis.Apoth;
import dev.shadowsoffire.apotheosis.loot.LootCategory;
import dev.shadowsoffire.apotheosis.socket.gem.Gem;
import dev.shadowsoffire.apotheosis.socket.gem.bonus.GemBonus;
import dev.shadowsoffire.apothic_attributes.api.ALObjects.EquipmentSlotGroups;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import net.minecraft.SharedConstants;
import net.minecraft.core.HolderLookup;
import net.minecraft.core.MappedRegistry;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.data.registries.VanillaRegistries;
import net.minecraft.resources.RegistryOps;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.effect.MobEffect;
import net.minecraft.world.effect.MobEffectCategory;
import net.minecraft.world.entity.ai.attributes.Attribute;
import net.minecraft.world.entity.ai.attributes.RangedAttribute;
import net.minecraft.world.item.enchantment.Enchantment;
import net.minecraft.world.level.storage.loot.predicates.LootItemConditionType;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.fml.ModList;
import net.neoforged.fml.loading.FMLLoader;
import net.neoforged.fml.loading.FMLPaths;
import net.neoforged.fml.loading.LoadingModList;
import net.neoforged.neoforge.registries.NeoForgeRegistries;
import net.neoforged.neoforge.registries.holdersets.AnyHolderSet;
import net.neoforged.neoforge.registries.holdersets.HolderSetType;
import net.neoforged.neoforge.registries.holdersets.NotHolderSet;

@SuppressWarnings({"deprecation", "removal"})
final class NativeGemMergeFixture {
    private static final ResourceLocation WAND = id("goety_apotheosis:dark_wand");
    private static final ResourceLocation FUTURE = id("atmx_fixture:future_category");
    private static final String ENDER = "the_end/endersurge.json";

    public static void main(String[] args) throws Exception {
        var folder = Path.of(args[0]);
        var documents = new ArrayList<JsonObject>();
        JsonObject endersurge = null;
        try (var files = Files.walk(folder)) {
            for (var file : files.filter(path -> path.getFileName().toString().endsWith(".json")).sorted().toList()) {
                var document = JsonParser.parseString(Files.readString(file)).getAsJsonObject();
                documents.add(document);
                if (folder.relativize(file).toString().replace('\\', '/').equals(ENDER)) endersurge = document;
            }
        }
        require(documents.size() == 21 && endersurge != null, "Expected 21 exact gem definitions including Endersurge");
        bootstrapDetached();
        var categories = registerCategories();
        var lookup = provider(categories, documents);
        var ops = RegistryOps.create(JsonOps.INSTANCE, lookup);
        GemBonus.initCodecs();

        int bonusCount = 0;
        for (var document : documents) {
            var gem = decode(ops, document);
            var wand = gem.getBonus(categories.get(WAND));
            require(wand != null && wand.getTypeKey().equals(id("apotheosis:attribute"))
                && wand.getGemClass().types().size() == 1
                && wand.getGemClass().types().iterator().next().value() == categories.get(WAND),
                "Every merged gem exposes exactly one Dark Wand attribute bonus");
            bonusCount += gem.getBonuses().size();
        }
        var end = decode(ops, endersurge);
        var allExceptWand = end.getBonuses().getFirst();
        require(allExceptWand.getGemClass().types() instanceof NotHolderSet<?>,
            "Endersurge uses the actual NeoForge complement holder set");
        for (var category : categories) {
            var selected = end.getBonus(category);
            if (category == categories.get(WAND)) {
                require(selected != allExceptWand && selected.getTypeKey().equals(id("apotheosis:attribute")),
                    "Dark Wand receives its distinct attribute slot");
            } else {
                require(selected == allExceptWand && selected.getTypeKey().equals(id("apotheosis:enchantment")),
                    "Every other known or newly registered category still gets native Sharpness");
            }
        }
        require(end.getBonus(categories.get(FUTURE)) == allExceptWand, "An unrelated future category is retained");

        var overlapping = endersurge.deepCopy();
        overlapping.getAsJsonArray("bonuses").get(0).getAsJsonObject().getAsJsonObject("gem_class")
            .add("types", JsonParser.parseString("{\"type\":\"neoforge:any\"}"));
        boolean rejected = false;
        try {
            decode(ops, overlapping);
        } catch (RuntimeException error) {
            require(error.toString().contains("categories overlap"), "Native negative control: " + error);
            rejected = true;
        }
        require(rejected, "Native Gem validation accepted overlapping ANY and Dark Wand categories");
        System.out.println("PASS native Gem.CODEC decoded 21 merged gems and " + bonusCount
            + " bonuses; Endersurge excludes only Dark Wand; native overlap rejection confirmed");
    }

    private static Gem decode(RegistryOps<JsonElement> ops, JsonObject json) {
        return Gem.CODEC.parse(ops, json).getOrThrow();
    }

    private static void bootstrapDetached() throws Exception {
        var dist = FMLLoader.class.getDeclaredField("dist");
        require(dist.trySetAccessible(), "Detached loader distribution");
        dist.set(null, Dist.DEDICATED_SERVER);
        FMLPaths.loadAbsolutePaths(Path.of(".").toAbsolutePath().normalize());
        LoadingModList.of(List.of(), List.of(), List.of(), List.of(), Map.of());
        var mods = ModList.of(List.of(), List.of());
        var loaded = ModList.class.getDeclaredMethod("setLoadedMods", List.class);
        require(loaded.trySetAccessible(), "Detached loaded-mod list");
        loaded.invoke(mods, List.of());
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();

        var sets = (MappedRegistry<HolderSetType>) NeoForgeRegistries.HOLDER_SET_TYPES;
        sets.unfreeze();
        Registry.register(sets, id("neoforge:any"), new AnyHolderSet.Type());
        Registry.register(sets, id("neoforge:not"), new NotHolderSet.Type());
        sets.freeze();
    }

    private static Registry<LootCategory> registerCategories() {
        var registry = (MappedRegistry<LootCategory>) Apoth.BuiltInRegs.LOOT_CATEGORY;
        registry.unfreeze();
        Map.ofEntries(
            Map.entry("bow", Apoth.LootCategories.BOW), Map.entry("breaker", Apoth.LootCategories.BREAKER),
            Map.entry("helmet", Apoth.LootCategories.HELMET), Map.entry("chestplate", Apoth.LootCategories.CHESTPLATE),
            Map.entry("leggings", Apoth.LootCategories.LEGGINGS), Map.entry("boots", Apoth.LootCategories.BOOTS),
            Map.entry("shield", Apoth.LootCategories.SHIELD), Map.entry("trident", Apoth.LootCategories.TRIDENT),
            Map.entry("melee_weapon", Apoth.LootCategories.MELEE_WEAPON), Map.entry("shears", Apoth.LootCategories.SHEARS),
            Map.entry("none", Apoth.LootCategories.NONE)
        ).forEach((name, category) -> Registry.register(registry, id("apotheosis:" + name), category));
        Registry.register(registry, WAND, new LootCategory(stack -> false, EquipmentSlotGroups.MAINHAND));
        Registry.register(registry, FUTURE, new LootCategory(stack -> false, EquipmentSlotGroups.MAINHAND));
        registry.freeze();
        return registry;
    }

    private static HolderLookup.Provider provider(Registry<LootCategory> categories, List<JsonObject> documents) {
        // Exact publisher JSON supplies these nonvanilla IDs, checked before this JVM runs.
        // Their balances are inspected as JSON while this detached registry supplies only holder identities.
        var attributeIds = new HashSet<ResourceLocation>();
        var effectIds = new HashSet<ResourceLocation>();
        for (var document : documents) {
            collect(document, "attribute", attributeIds);
            collect(document, "mob_effect", effectIds);
        }
        var attributes = (MappedRegistry<Attribute>) BuiltInRegistries.ATTRIBUTE;
        attributes.unfreeze();
        addMissing(attributes, id("neoforge:swim_speed"), new RangedAttribute("fixture", 1, 0, 2));
        attributeIds.stream().sorted().filter(name -> !name.getNamespace().equals("minecraft"))
            .forEach(name -> addMissing(attributes, name, new RangedAttribute("fixture", 1, 0, 2)));
        for (var name : List.of("overheal", "ghost_health", "current_hp_damage")) {
            addMissing(attributes, id("apothic_attributes:" + name), new RangedAttribute("fixture", 1, 0, 2));
        }
        attributes.freeze();

        var lootConditions = (MappedRegistry<LootItemConditionType>) BuiltInRegistries.LOOT_CONDITION_TYPE;
        lootConditions.unfreeze();
        Registry.register(lootConditions, id("apotheosis:matches_block"), Apoth.LootConditions.MATCHES_BLOCK);
        lootConditions.freeze();

        var effects = (MappedRegistry<MobEffect>) BuiltInRegistries.MOB_EFFECT;
        effects.unfreeze();
        effectIds.stream().sorted().filter(name -> !name.getNamespace().equals("minecraft"))
            .forEach(name -> addMissing(effects, name, new MobEffect(MobEffectCategory.HARMFUL, 0) {}));
        effects.freeze();

        var vanilla = VanillaRegistries.createLookup();
        var enchantments = new MappedRegistry<Enchantment>(Registries.ENCHANTMENT, Lifecycle.stable());
        vanilla.lookupOrThrow(Registries.ENCHANTMENT).listElements().forEach(holder ->
            Registry.register(enchantments, holder.key(), holder.value()));
        var base = vanilla.lookupOrThrow(Registries.ENCHANTMENT).listElements()
            .filter(holder -> holder.key().location().equals(id("minecraft:protection"))).findFirst().orElseThrow().value();
        Registry.register(enchantments, id("apothic_enchanting:berserkers_fury"),
            new Enchantment(net.minecraft.network.chat.Component.literal("Detached Berserker's Fury holder"),
                base.definition(), base.exclusiveSet(), base.effects()));
        enchantments.freeze();

        var registries = new ArrayList<HolderLookup.RegistryLookup<?>>();
        vanilla.listRegistries().filter(key -> !key.equals(Registries.ENCHANTMENT)).forEach(key ->
            registries.add(vanilla.lookupOrThrow(key)));
        registries.add(enchantments.asLookup());
        registries.add(categories.asLookup());
        return HolderLookup.Provider.create(registries.stream());
    }

    private static <T> void addMissing(Registry<T> registry, ResourceLocation name, T value) {
        if (!registry.containsKey(name)) Registry.register(registry, name, value);
    }

    private static void collect(JsonElement element, String key, Set<ResourceLocation> values) {
        if (element.isJsonObject()) {
            for (var field : element.getAsJsonObject().entrySet()) {
                if (field.getKey().equals(key) && field.getValue().isJsonPrimitive()) {
                    values.add(id(field.getValue().getAsString()));
                }
                collect(field.getValue(), key, values);
            }
        } else if (element.isJsonArray()) {
            for (var value : element.getAsJsonArray()) collect(value, key, values);
        }
    }

    private static ResourceLocation id(String value) {
        return ResourceLocation.parse(value);
    }

    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }
}
