from aos.plugins.commands._shared import command

from ._fields import assignment

release = command(
    "scheduler.release",
    "Release reservations after child execution and external work are reconciled.",
    "--as d d1 scheduler release o --request task7",
    *assignment(),
)
