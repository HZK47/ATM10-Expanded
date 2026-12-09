package dev.atmx.leviathantrial;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;
import java.util.UUID;

/** An exclusive publication hold. Even an incomplete or foreign entry permanently holds that encounter. */
final class TrialEncounterJournal {
    private final Path directory;
    private final Path path;
    private final byte[] witness;

    TrialEncounterJournal(Path directory, TrialState trial, UUID finisher, TrialPhase.Variant variant) {
        this.directory = directory;
        path = directory.resolve("atmx-abyssal-trial-" + trial.boss() + ".journal");
        witness = ("ATMX-ABYSSAL-TRIAL-HOLD-1|" + trial.boss() + "|" + trial.payer() + "|" + trial.team()
            + "|" + trial.altar().asLong() + "|" + trial.city().toLong() + "|" + trial.claimedAt()
            + "|" + finisher + "|" + variant.name() + "\n").getBytes(StandardCharsets.US_ASCII);
    }

    boolean acquire() throws IOException {
        if (!Files.isDirectory(directory, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("The native world data directory is unavailable");
        }
        try (var journal = FileChannel.open(path, StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE,
                LinkOption.NOFOLLOW_LINKS)) {
            var bytes = ByteBuffer.wrap(witness);
            while (bytes.hasRemaining()) journal.write(bytes);
            journal.force(true);
        } catch (FileAlreadyExistsException alreadyHeld) {
            return false;
        }
        try (var journal = FileChannel.open(path, StandardOpenOption.READ, LinkOption.NOFOLLOW_LINKS)) {
            var saved = ByteBuffer.allocate(witness.length);
            while (saved.hasRemaining() && journal.read(saved) >= 0) {
                // The local journal is small and the read must show every expected byte.
            }
            if (saved.hasRemaining() || journal.size() != witness.length || !Arrays.equals(witness, saved.array())) {
                throw new IOException("The Abyssal Trial publication hold did not read back exactly");
            }
        }
        return true;
    }
}
