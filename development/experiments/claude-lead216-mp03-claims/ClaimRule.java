package dev.atmx.radiationclaims;

import java.util.UUID;

/**
 * The claim rule for Mekanism world radiation, kept free of Minecraft types so a plain JVM fixture can check it.
 *
 * <p>A radiation source is left out of the reading at a queried position when that position's chunk is claimed
 * by a team and the source's chunk is not claimed by the same team (wilderness counts as no team). Readings in
 * wilderness, and readings inside a claim from that claim's own sources, are unchanged.
 */
public final class ClaimRule {
    private ClaimRule() {}

    /**
     * @param sourceTeam team owning the source's chunk, or null for wilderness
     * @param queriedTeam team owning the queried position's chunk, or null for wilderness
     */
    public static boolean excludes(UUID sourceTeam, UUID queriedTeam) {
        return queriedTeam != null && !queriedTeam.equals(sourceTeam);
    }
}
