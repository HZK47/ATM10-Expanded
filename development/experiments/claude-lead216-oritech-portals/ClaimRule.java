package dev.atmx.oritechportalclaims;

import java.util.UUID;

/**
 * The FTB Chunks piston rule, kept free of Minecraft types so a plain JVM fixture can check it.
 *
 * <p>FTB Chunks 2101.1.24 {@code PistonHelper.prevent} blocks a piston move when the target chunk is
 * claimed, the source chunk is not the same claim, the two owning teams differ (an unclaimed source
 * counts as no team), and the target team's block-edit mode is not public. The Oritech Particle Accelerator
 * has no owner, so its collision portals follow the same rule as vanilla pistons.
 */
public final class ClaimRule {
    private ClaimRule() {}

    /**
     * @param sourceTeam team owning the machine's chunk, or null for wilderness
     * @param targetTeam team owning the changed block's chunk, or null for wilderness
     * @param targetEditPublic whether the target team allows block edits by everyone
     */
    public static boolean prevents(UUID sourceTeam, UUID targetTeam, boolean targetEditPublic) {
        if (targetTeam == null || targetEditPublic) {
            return false;
        }
        return !targetTeam.equals(sourceTeam);
    }
}
