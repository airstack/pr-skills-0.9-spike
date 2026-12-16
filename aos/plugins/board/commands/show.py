import click

from aos.core.context import emit

from ..github import GitHub, verify
from ..github import header as board_header


@click.command()
@click.option("--repo", required=True, help="GitHub OWNER/REPOSITORY.")
@click.option(
    "--header",
    is_flag=True,
    help="Print the required board header without contacting GitHub.",
)
@click.pass_obj
def show(workspace, repo, header):
    """Verify that the unique active board belongs to this fleet.

    Example
      aos board show --repo example/project --header
    """
    with workspace.authority() as authority:
        if header:
            emit({"header": board_header(authority.state)})
        else:
            workspace.verify_repository(repo)
            emit({"board": verify(GitHub(repo).active(), authority.state)})
