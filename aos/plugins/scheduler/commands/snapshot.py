from aos.plugins.commands._shared import command

snapshot = command(
    "scheduler.snapshot",
    "Read the current observation generation and tracked PRs.",
    "scheduler snapshot",
)
