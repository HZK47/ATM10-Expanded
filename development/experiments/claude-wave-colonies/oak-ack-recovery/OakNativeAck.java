package dev.atmx.colonyrequest.settlement;

import com.minecolonies.api.colony.savedata.IServerColonySaveData;
import com.minecolonies.api.colony.savedata.ServerColonySaveData;
import com.minecolonies.core.colony.buildings.workerbuildings.PostBox;
import com.minecolonies.core.colony.requestsystem.resolvers.StandardPlayerRequestResolver;
import com.minecolonies.api.colony.requestsystem.token.StandardToken;
import dev.atmx.colonyrequest.OakNativeAckSaved;
import dev.atmx.colonyrequest.settlement.DeliveryReceipt.Payment;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.LinkedHashSet;
import java.util.concurrent.CompletableFuture;
import java.util.function.Predicate;
import net.minecraft.Util;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.NbtAccounter;
import net.minecraft.nbt.NbtIo;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.storage.LevelResource;

final class OakNativeAck {
    private static final int MAX_COMPRESSED_BYTES = 16 * 1024 * 1024;
    private static final long MAX_NBT_BYTES = 64L * 1024 * 1024;

    private OakNativeAck() {}

    static boolean supports(ServerLevel level, PostBox postbox) {
        return level.dimension().equals(Level.OVERWORLD) && postbox.getClass() == PostBox.class
            && postbox instanceof OakPostBoxAckAccess;
    }

    /** Called immediately after the one authorized native RESOLVED operation. */
    static boolean recordCompletion(ServerLevel level, PostBox postbox, Payment payment) {
        if (!supports(level, postbox) || !originalRequestAbsent(postbox, payment)
                || !(postbox.getColony().getRequestManager().getPlayerResolver() instanceof StandardPlayerRequestResolver resolver)
                || !(resolver.getId() instanceof StandardToken id) || !payment.stone().resolver().equals(id.getIdentifier())
                || !(IServerColonySaveData.getSaveData(level) instanceof ServerColonySaveData save)) return false;

        var request = new StandardToken(payment.request());
        var assigned = new LinkedHashSet<>(resolver.getAllAssignedRequests());
        if (assigned.remove(request)) resolver.setAllAssignedRequests(assigned);

        var access = (OakPostBoxAckAccess) postbox;
        var witness = witness(payment);
        access.atmx$recordOakAcknowledgment(witness);
        if (!access.atmx$matchesOakAcknowledgment(witness)) return false;

        postbox.getColony().markDirty();
        save.setDirty();
        return true;
    }

    static boolean currentCompletion(ServerLevel level, PostBox postbox, Payment payment) {
        if (!supports(level, postbox) || !originalRequestAbsent(postbox, payment)) return false;
        var resolver = postbox.getColony().getRequestManager().getPlayerResolver();
        return resolver != null && resolver.getId() instanceof StandardToken id
            && payment.stone().resolver().equals(id.getIdentifier())
            && !resolver.getAllAssignedRequests().contains(new StandardToken(payment.request()))
            && ((OakPostBoxAckAccess) postbox).atmx$matchesOakAcknowledgment(witness(payment));
    }

    /**
     * Live half of interrupted-acknowledgment recovery: the exact Overworld PostBox does not carry this payment's
     * witness. The caller separately requires the exact original request to be live, open and assigned.
     */
    static boolean awaitingRetry(ServerLevel level, PostBox postbox, Payment payment) {
        return supports(level, postbox)
            && !((OakPostBoxAckAccess) postbox).atmx$matchesOakAcknowledgment(witness(payment));
    }

    private static boolean originalRequestAbsent(PostBox postbox, Payment payment) {
        var manager = postbox.getColony().getRequestManager();
        var token = new StandardToken(payment.request());
        return manager.getRequestForToken(token) == null
            && postbox.getOpenRequests(-1).stream().noneMatch(request -> request.getId().equals(token));
    }

    /** The saved colony file shows the exact acknowledgment witness and the request closed in every native store. */
    static CompletableFuture<Boolean> checkSaved(ServerLevel level, Payment payment) throws IOException {
        var expected = witness(payment);
        return readColonyFile(level, saved -> OakNativeAckSaved.matches(saved, payment.stone().colony(),
            payment.postbox(), payment.request(), payment.stone().resolver(), expected));
    }

    /** The saved colony file still shows the exact request open, owned only by the player resolver, with no witness. */
    static CompletableFuture<Boolean> checkSavedOpen(ServerLevel level, Payment payment) throws IOException {
        var expected = witness(payment);
        return readColonyFile(level, saved -> OakNativeAckSaved.open(saved, payment.stone().colony(),
            payment.postbox(), payment.request(), payment.stone().resolver(), expected));
    }

    private static CompletableFuture<Boolean> readColonyFile(ServerLevel level, Predicate<CompoundTag> proof)
            throws IOException {
        if (!level.dimension().equals(Level.OVERWORLD)) return CompletableFuture.completedFuture(false);
        var data = level.getServer().getWorldPath(LevelResource.ROOT).toRealPath().resolve("data");
        if (!Files.isDirectory(data, LinkOption.NOFOLLOW_LINKS)) return CompletableFuture.completedFuture(false);
        var path = data.resolve("minecolonies_colony_manager.dat");
        return CompletableFuture.supplyAsync(() -> proof.test(readSaved(path)), Util.ioPool());
    }

    private static CompoundTag witness(Payment payment) {
        var stamp = payment.stone();
        var result = new CompoundTag();
        result.putInt("schema", 1);
        result.putString("item", DeliveryReceipt.OAK_PLANKS_ITEM);
        result.putString("dimension", payment.dimension().toString());
        result.putInt("colony", stamp.colony());
        result.putInt("count", payment.count());
        result.putLong("postbox", payment.postbox().asLong());
        result.putLong("payer", payment.payer().asLong());
        result.putUUID("stock_witness", payment.witness());
        result.putUUID("request", payment.request());
        result.putUUID("owner", payment.owner());
        result.putUUID("team", stamp.team());
        result.putUUID("requester", stamp.requester());
        result.putUUID("resolver", stamp.resolver());
        return result;
    }

    private static CompoundTag readSaved(Path path) {
        if (!Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS)) return null;
        try (var input = Files.newInputStream(path, LinkOption.NOFOLLOW_LINKS)) {
            var bytes = input.readNBytes(MAX_COMPRESSED_BYTES + 1);
            if (bytes.length == 0 || bytes.length > MAX_COMPRESSED_BYTES) return null;
            return NbtIo.readCompressed(new ByteArrayInputStream(bytes), NbtAccounter.create(MAX_NBT_BYTES));
        } catch (IOException | RuntimeException failure) {
            return null;
        }
    }
}
