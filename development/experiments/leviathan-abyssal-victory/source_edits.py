"""Narrow change to the versioned trial command, native drops and phase retained byte-for-byte in source."""


def status_only(source):
    old = '''            .requires(source -> direct(source) != null)
            .then(Commands.literal("arm")'''
    new = '''            .requires(source -> direct(source) != null)
            .then(Commands.literal("status").executes(context -> status(context.getSource())))
            .then(Commands.literal("arm")'''
    marker = '''    private static int arm(CommandSourceStack source, BlockPos requestedAltar) {'''
    status = '''    private static int status(CommandSourceStack source) {
        var player = direct(source);
        if (player == null) return fail(source, "Only a connected Survival player can check a personal trial.");
        boolean completed = TrialCompletion.refresh(player);
        source.sendSuccess(() -> Component.literal(completed
            ? "Your personal Abyssal Trial victory is recorded."
            : "Your personal Abyssal Trial victory has not been recorded."), false);
        return 1;
    }

'''
    if source.count(old) != 1 or source.count(marker) != 1:
        raise ValueError("Expected the exact frozen native trial command")
    return source.replace(old, new).replace(marker, status + marker)
