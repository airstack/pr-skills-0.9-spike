from aos.plugins.commands._shared import command

from ._fields import assignment, subjects

expand = command(
    "scheduler.expand",
    "Add one or more issues to an existing assignment.",
    "--as d d1 scheduler expand o --request task7 --issue 43",
    *assignment(),
    *subjects(include_pr=False, require_issue=True),
)
