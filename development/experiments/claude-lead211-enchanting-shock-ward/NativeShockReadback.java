import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.mojang.serialization.JsonOps;
import com.mojang.serialization.Lifecycle;
import dev.shadowsoffire.apothic_attributes.ALConfig;
import dev.shadowsoffire.apothic_attributes.api.ALCombatRules;
import dev.shadowsoffire.apothic_attributes.repack.evalex.Expression;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.stream.Stream;
import java.util.zip.ZipFile;
import net.minecraft.SharedConstants;
import net.minecraft.advancements.Advancement;
import net.minecraft.core.Holder;
import net.minecraft.core.HolderLookup;
import net.minecraft.core.MappedRegistry;
import net.minecraft.core.Registry;
import net.minecraft.core.RegistryAccess;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.RegistryOps;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.Bootstrap;
import net.minecraft.tags.TagKey;
import net.minecraft.util.RandomSource;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.damagesource.DamageType;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.crafting.CraftingInput;
import net.minecraft.world.item.crafting.Recipe;
import net.minecraft.world.item.crafting.ShapedRecipe;
import net.minecraft.world.item.enchantment.Enchantment;
import net.minecraft.world.item.enchantment.EnchantmentEffectComponents;
import net.minecraft.world.item.enchantment.EnchantmentHelper;
import net.minecraft.world.level.storage.loot.predicates.DamageSourceCondition;
import net.neoforged.fml.loading.LoadingModList;
import org.atm10expanded.anvils.AnvilTier;
import org.atm10expanded.anvils.ProgressiveAnvils;
import plus.dragons.createenchantmentindustry.common.processing.enchanter.CEIEnchantmentHelper;

/**
 * Detached readback of the Shock Ward datapack against the real Minecraft 1.21.1 codecs, the selected
 * Apothic Attributes protection formula, Progressive Anvils and the CEI printing quote.
 * args: pack zip, vanilla data jar, JSON object {damage id: original provider damage_type JSON} for the
 * resolved warded set plus every bypass-tagged member of that set (written by build.py from the pinned JARs).
 */
public final class NativeShockReadback {
    private static final String DATA = "data/atmxshockward/";
    private static final ResourceLocation WARD = id("atmxshockward:shock_ward");
    private static final ResourceLocation RECIPE = id("atmxshockward:shock_ward_book");
    private static int checks;

    public static void main(String[] args) throws Exception {
        LoadingModList.of(List.of(), List.of(), List.of(), List.of(), Map.of());
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        var vanilla = RegistryAccess.fromRegistryOfRegistries(BuiltInRegistries.REGISTRY);
        var modded = JsonParser.parseString(Files.readString(Path.of(args[2]))).getAsJsonObject();
        var bypassing = modded.remove("__bypasses_enchantments__").getAsJsonArray().asList().stream()
            .map(JsonElement::getAsString).toList();
        try (var pack = new ZipFile(Path.of(args[0]).toFile());
             var assets = new ZipFile(Path.of(args[1]).toFile())) {
            var ops = RegistryOps.create(JsonOps.INSTANCE, vanilla);
            var ward = Enchantment.DIRECT_CODEC.parse(ops, json(pack, DATA + "enchantment/shock_ward.json")).getOrThrow();
            var legs = new ItemStack(Items.NETHERITE_LEGGINGS);
            check(ward.isSupportedItem(legs) && !ward.isPrimaryItem(legs), "Netherite Leggings anvil support without a table item");
            check(!ward.isSupportedItem(new ItemStack(Items.DIAMOND_LEGGINGS))
                && !ward.isSupportedItem(new ItemStack(Items.NETHERITE_CHESTPLATE))
                && !ward.isSupportedItem(new ItemStack(Items.ENCHANTED_BOOK)), "different base items excluded");
            check(ward.matchingSlot(EquipmentSlot.LEGS) && !ward.matchingSlot(EquipmentSlot.MAINHAND)
                && !ward.matchingSlot(EquipmentSlot.CHEST) && !ward.matchingSlot(EquipmentSlot.FEET), "equipped legs only");
            check(ward.getMaxLevel() == 1 && ward.getMinCost(1) == 15, "one rank, fifteen native min cost");
            check(ward.exclusiveSet().size() == 0, "no exclusive set of its own");
            verifyDamage(ward, assets, modded, bypassing);
            verifyCraft(ward, vanilla, assets, pack);
        }
        System.out.println("PASS " + checks + " detached native Shock Ward assertions");
    }

    private static void verifyDamage(Enchantment ward, ZipFile assets, JsonObject modded, List<String> bypassing) throws Exception {
        var effects = ward.effects().get(EnchantmentEffectComponents.DAMAGE_PROTECTION);
        check(effects != null && effects.size() == 1, "one native protection effect");
        var effect = effects.getFirst();
        var predicate = ((DamageSourceCondition) effect.requirements().orElseThrow()).predicate().orElseThrow();
        var types = new MappedRegistry<DamageType>(Registries.DAMAGE_TYPE, Lifecycle.stable());
        var lightning = damage(types, assets, "lightning_bolt");
        var fall = damage(types, assets, "fall");
        var melee = damage(types, assets, "player_attack");
        var voidDamage = damage(types, assets, "out_of_world");
        var ordinary = damage(types, assets, "mob_attack");
        var sonic = damage(types, assets, "sonic_boom");
        var hunger = damage(types, assets, "starve");
        var magic = damage(types, assets, "magic");
        var fire = damage(types, assets, "on_fire");
        var warded = new ArrayList<Holder<DamageType>>();
        var guarded = new ArrayList<Holder<DamageType>>();
        warded.add(lightning);
        for (var row : modded.entrySet()) {
            var type = DamageType.DIRECT_CODEC.parse(JsonOps.INSTANCE, row.getValue()).getOrThrow();
            var holder = Registry.registerForHolder(types, id(row.getKey()), type);
            (bypassing.contains(row.getKey()) ? guarded : warded).add(holder);
        }
        check(warded.size() >= 12, "original lightning plus the modded electric identities decoded: " + warded.size());
        var allowed = tag("atmxshockward:warded_shock");
        var effectsBypass = tag("minecraft:bypasses_effects");
        var enchantmentBypass = tag("minecraft:bypasses_enchantments");
        var invulnerabilityBypass = tag("minecraft:bypasses_invulnerability");
        types.freeze();
        var everyWarded = new ArrayList<Holder<DamageType>>(warded);
        everyWarded.addAll(guarded);
        var enchantmentBypasses = new ArrayList<Holder<DamageType>>(guarded);
        enchantmentBypasses.add(sonic);
        types.bindTags(Map.of(allowed, everyWarded, effectsBypass, List.of(hunger),
            enchantmentBypass, enchantmentBypasses, invulnerabilityBypass, List.of(voidDamage)));
        check(warded.stream().allMatch(holder -> predicate.matches(null, null, new DamageSource(holder))),
            "every resolved electric identity admitted");
        check(guarded.stream().noneMatch(holder -> predicate.matches(null, null, new DamageSource(holder))),
            "a lightning-tagged type that bypasses enchantments stays unprotected");
        check(Stream.of(fall, melee, voidDamage, ordinary, sonic, hunger, magic, fire)
            .noneMatch(holder -> predicate.matches(null, null, new DamageSource(holder))), "all unrelated hits excluded");
        var widened = new ArrayList<Holder<DamageType>>(everyWarded);
        widened.addAll(List.of(sonic, hunger, voidDamage));
        types.bindTags(Map.of(allowed, widened, effectsBypass, List.of(hunger),
            enchantmentBypass, enchantmentBypasses, invulnerabilityBypass, List.of(voidDamage)));
        check(Stream.of(sonic, hunger, voidDamage)
            .noneMatch(holder -> predicate.matches(null, null, new DamageSource(holder))), "widened tag cannot admit bypass types");
        var bolt = new DamageSource(lightning);
        check(predicate.matches(null, null, bolt), "lightning still allowed after unrelated tag entries");
        float points = effect.effect().process(1, RandomSource.create(13), 0);
        check(points == 6.0F, "exactly six native protection points");
        // The real configured expression is proven independently against the selected native class by build.py.
        var field = ALConfig.class.getDeclaredField("protExpr");
        field.setAccessible(true);
        field.set(null, Optional.of(new Expression("1 - min(0.025 * protPoints, 0.85)")));
        near(ALCombatRules.getDamageAfterProtection(null, bolt, 5, points), 4.25F, "15% of a natural 5 HP bolt");
        near(ALCombatRules.getDamageAfterProtection(null, bolt, 20, 32 + points), 3.0F, "positive shared cap");
        near(ALCombatRules.getDamageAfterProtection(null, bolt, 20, 34 + points), 3.0F, "no further stacking above cap");
    }

    private static void verifyCraft(Enchantment ward, RegistryAccess vanilla, ZipFile assets, ZipFile pack) throws Exception {
        var registry = new MappedRegistry<Enchantment>(Registries.ENCHANTMENT, Lifecycle.stable());
        var holder = Registry.registerForHolder(registry, WARD, ward);
        check(CEIEnchantmentHelper.getEnchantmentCost(holder, 1) == 37, "native CEI rank-I XP quote");
        var initial = HolderLookup.Provider.create(Stream.concat(vanilla.registries().map(row -> row.value().asLookup()),
            Stream.of(registry.asLookup())));
        var ops = RegistryOps.create(JsonOps.INSTANCE, initial);
        for (String name : List.of("protection", "blast_protection", "mending", "unbreaking")) {
            var stock = json(assets, "data/minecraft/enchantment/" + name + ".json").getAsJsonObject();
            // Bind the stock tag-based selectors to the proven Leggings member. Their exclusive sets are tags that
            // build.py proves never reach the ward, and native effects do not take part in compatibility.
            stock.addProperty("supported_items", "minecraft:netherite_leggings");
            stock.remove("primary_items");
            stock.remove("effects");
            stock.remove("exclusive_set");
            var nativeEnchant = Enchantment.DIRECT_CODEC.parse(ops, stock).getOrThrow();
            var vanillaHolder = Registry.registerForHolder(registry, id("minecraft:" + name), nativeEnchant);
            check(Enchantment.areCompatible(holder, vanillaHolder)
                && !ProgressiveAnvils.permitsExceptionalPair(holder, vanillaHolder), name + " remains ordinarily compatible");
        }
        registry.freeze();
        check(ProgressiveAnvils.originalMaximum(holder) == 1 && AnvilTier.IRON.allowsChange(0, 1, 1, 1, 1),
            "existing iron tier admits the earned original rank");
        check(!AnvilTier.IRON.allowsChange(1, 1, 2, 1, 1), "no production of rank II");

        var recipe = (ShapedRecipe) Recipe.CODEC.parse(ops, json(pack, DATA + "recipe/shock_ward_book.json")).getOrThrow();
        var e = ItemStack.EMPTY;
        var rod = new ItemStack(Items.LIGHTNING_ROD);
        var trident = new ItemStack(Items.TRIDENT);
        var book = new ItemStack(Items.BOOK);
        var scrap = new ItemStack(Items.NETHERITE_SCRAP);
        var exact = CraftingInput.of(3, 3, List.of(e, rod, e, trident, book, scrap, e, rod.copy(), e));
        var missing = CraftingInput.of(3, 3, List.of(e, rod, e, trident, book, scrap, e, e, e));
        var stick = CraftingInput.of(3, 3, List.of(e, rod, e, new ItemStack(Items.STICK), book, scrap, e, rod.copy(), e));
        var copper = CraftingInput.of(3, 3, List.of(e, rod, e, trident, book, new ItemStack(Items.COPPER_INGOT), e, rod.copy(), e));
        check(recipe.matches(exact, null), "native five-item recipe matches");
        check(!recipe.matches(missing, null) && !recipe.matches(stick, null) && !recipe.matches(copper, null),
            "missing or substituted material refused");
        var remainder = recipe.getRemainingItems(exact);
        check(remainder.stream().allMatch(ItemStack::isEmpty), "every recipe material is consumed");
        var result = recipe.assemble(exact, initial);
        var stored = EnchantmentHelper.getEnchantmentsForCrafting(result);
        check(result.is(Items.ENCHANTED_BOOK) && result.getCount() == 1 && stored.keySet().size() == 1
            && stored.getLevel(holder) == 1, "one original rank-I book from the paid recipe");
        var advancement = Advancement.CODEC.parse(ops,
            json(pack, DATA + "advancement/recipes/equipment/shock_ward_book.json")).getOrThrow();
        check(advancement.rewards().recipes().equals(List.of(RECIPE)), "advancement awards only recipe knowledge");
    }

    private static Holder<DamageType> damage(MappedRegistry<DamageType> registry, ZipFile assets, String type) throws Exception {
        var raw = json(assets, "data/minecraft/damage_type/" + type + ".json");
        return Registry.registerForHolder(registry, id("minecraft:" + type), DamageType.DIRECT_CODEC.parse(JsonOps.INSTANCE, raw).getOrThrow());
    }

    private static TagKey<DamageType> tag(String name) {
        return TagKey.create(Registries.DAMAGE_TYPE, id(name));
    }

    private static ResourceLocation id(String name) {
        return ResourceLocation.parse(name);
    }

    private static JsonElement json(ZipFile source, String member) throws Exception {
        try (var input = new InputStreamReader(source.getInputStream(source.getEntry(member)), StandardCharsets.UTF_8)) {
            return JsonParser.parseReader(input);
        }
    }

    private static void near(float actual, float expected, String note) {
        check(Float.isFinite(actual) && Math.abs(expected - actual) < 0.0001F, note + ": " + actual);
    }

    private static void check(boolean result, String note) {
        if (!result) throw new AssertionError(note);
        checks++;
    }
}
