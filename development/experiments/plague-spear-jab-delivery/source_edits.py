"""Derive the paid jab successor from the exact retained spear authority."""

from hashlib import sha256


BASE = "270a4202910a3994e64034b87ec64c582fae5e3f9073edd4a3ae03e8c6acda2c"


def replace_once(text, original, replacement):
    if text.count(original) != 1:
        raise ValueError(f"Missing or repeated spear source anchor: {original}")
    return text.replace(original, replacement, 1)


def revise(path):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != BASE:
        raise ValueError("The inherited source for Spear Plague changed")
    source = raw.decode("utf-8").replace("\r\n", "\n")
    edits = (
        ("import net.minecraft.world.entity.LivingEntity;", """import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;"""),
        ("import net.minecraft.world.item.ItemStack;", """import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.GameType;"""),
        ("    private static final ThreadLocal<Contact> CONTACT = new ThreadLocal<>();", """    private static final ThreadLocal<Contact> CONTACT = new ThreadLocal<>();
    private static final ThreadLocal<Jab> JAB = new ThreadLocal<>();

    private record Jab(ServerPlayer owner, ItemStack weapon, ChargeOpportunity delivery) {}"""),
        ("        final boolean validAttack;", """        final boolean validAttack;
        final Jab jab;"""),
        ("        Contact(ServerPlayer owner, Entity victim, ItemStack weapon, ChargeOpportunity charge, boolean validAttack) {",
         """        Contact(ServerPlayer owner, Entity victim, ItemStack weapon, ChargeOpportunity charge, boolean validAttack, Jab jab) {"""),
        ("            this.validAttack = validAttack;", """            this.validAttack = validAttack;
            this.jab = jab;"""),
        ("contact = new Contact(player, target, current, USES.get(player), valid);",
         "contact = new Contact(player, target, current, USES.get(player), valid, null);"),
        ("    public static boolean jabContact(", """    public static boolean duringJab(PiercingWeapon component, LivingEntity actor, EquipmentSlot slot,
                                    Player sender, Operation<Boolean> next) {
        Jab jab = null;
        if (actor == sender && sender instanceof ServerPlayer player && slot == EquipmentSlot.MAINHAND
                && connected(player) && player.gameMode.getGameModeForPlayer() == GameType.SURVIVAL) {
            ItemStack weapon = player.getMainHandItem();
            if (isSpear(weapon) && weapon.get(Spears.PIERCING_WEAPON) == component
                    && fullyChargedJab(player.getAttackStrengthScale(0.5F))) {
                jab = new Jab(player, weapon, new ChargeOpportunity(weapon));
            }
        }
        Jab previous = JAB.get();
        if (jab == null) {
            JAB.remove();
        } else {
            JAB.set(jab);
        }
        try {
            return next.call(component, actor, slot);
        } finally {
            if (previous == null) {
                JAB.remove();
            } else {
                JAB.set(previous);
            }
        }
    }

    static boolean fullyChargedJab(float charge) {
        return Float.isFinite(charge) && charge >= 1.0F;
    }

    public static boolean jabContact("""),
        ("                contact = new Contact(player, target, chosen, null, false);", """                Jab jab = JAB.get();
                boolean valid = jab != null && jab.owner() == player && jab.weapon() == chosen && nativeUser == attacker
                    && slot == EquipmentSlot.MAINHAND && damaging && Float.isFinite(damage) && damage > 0;
                contact = new Contact(player, target, chosen, valid ? jab.delivery() : null, valid, jab);"""),
        ("        active.observing = true;\n        try {\n            boolean accepted = next.call(source, amount);\n            if (accepted) {",
         """        active.observing = true;
        try {
            float health = active.jab != null ? target.getHealth() : 0;
            float absorption = active.jab != null ? target.getAbsorptionAmount() : 0;
            boolean accepted = next.call(source, amount);
            if (accepted && (active.jab == null
                    || target.getHealth() < health || target.getAbsorptionAmount() < absorption)) {"""),
        ("""        boolean valid = active.validAttack && active.victim == victim && !active.observing
            && active.owner.serverLevel() == level && connected(active.owner) && isUsing(active.owner, weapon);
        boolean allowed = active.charge != null && USES.get(active.owner) == active.charge
            && active.charge.deliver(weapon, active.accepted, source, valid);""",
         """        boolean current = active.jab == null
            ? USES.get(active.owner) == active.charge && isUsing(active.owner, weapon)
            : JAB.get() == active.jab && active.owner.getMainHandItem() == weapon;
        boolean valid = active.validAttack && active.victim == victim && !active.observing
            && active.owner.serverLevel() == level && connected(active.owner) && current;
        boolean allowed = active.charge != null && active.charge.deliver(weapon, active.accepted, source, valid);"""),
    )
    for before, after in edits:
        source = replace_once(source, before, after)
    return source
