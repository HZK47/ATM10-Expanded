package dev.atmx.disenchantguard;

import dev.atmx.exceptional.ExceptionalEnchantments;
import net.minecraft.world.item.ItemStack;
import net.neoforged.fml.common.Mod;

/**
 * Applies the existing Industrial Foregoing extraction policy to the Dis-Enchanting Table.
 *
 * <p>ExceptionalEnchantments.restrictsExtraction is the predicate the packaged Enchantment
 * Extractor guard already uses: any rank above the enchantment's original maximum, or any
 * allowlisted Transcendent pair, stays on its item. Reusing it keeps one extraction rule
 * for both providers and makes this companion inherit any later allowlist change.
 */
@Mod("atmxdisenchantguard")
public final class DisenchantingRankGuard {
    public static boolean holdsDonor(ItemStack donor) {
        return donor != null && !donor.isEmpty() && ExceptionalEnchantments.restrictsExtraction(donor);
    }
}
