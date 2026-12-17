"""One adapter for the utilities whose own argument parsers ship in skills."""

import click

from .. import run


def forward(skill, filename, description):
    @click.command(
        context_settings={"ignore_unknown_options": True},
        help=description
        + "\n\nUses the installed tool and preserves its output and exit status. "
        "Put -- before tool-specific options. Requires an unbound operator and the optional legacy script bundle. The Markdown-only candidate omits it.\n\nExample\n  Forward -- --help for the tool's options.",
    )
    @click.argument("args", nargs=-1, type=click.UNPROCESSED)
    @click.pass_context
    def tool(ctx, args):
        workspace = ctx.obj
        if not workspace.managed or workspace.receiver:
            raise click.UsageError("use --operator from the installed checkout")
        ctx.exit(run(ctx.find_root().params["repo_root"], skill, filename, args))

    return tool


@click.group()
def session():
    """Analyze local sessions with the installed reporting skill.

    Example
      aos --operator session doc-reads -- --help
    """


@click.group()
def skills():
    """Run the installed bundle's update and verification tools.

    Example
      aos --operator skills update -- check
    """


for stem in (
    "analyze_aos_calls",
    "analyze_bash_tools",
    "analyze_echo_calls",
    "analyze_fleet",
    "analyze_sed_calls",
    "analyze_transcripts",
    "analyze_wallclock",
    "compact_payback",
    "cost_whatif",
    "doc_reads",
    "test-broker-usage",
):
    name = stem.replace("_", "-")
    session.add_command(
        forward(
            "pr-session-analyze",
            stem + ".py",
            "Run " + name + " on local session data.",
        ),
        name,
    )
for name, filename, description in (
    ("update", "aos-skills-update.py", "Plan, apply or verify a tagged skill update."),
    (
        "test",
        "test-skills.sh",
        "Exercise the installed skills in a scratch repository.",
    ),
    (
        "migrate",
        "aos-skills-migrate.py",
        "Inspect or apply a documented skill migration.",
    ),
):
    skills.add_command(forward("pr-protocol", filename, description), name)
report = forward("pr-report", "pr-report.py", "Generate or list private PR reports.")
report.name = "report"
commands = (report, session, skills)
