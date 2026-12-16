import click

from .._shared import body, command, required

send = command(
    "inbox.send",
    "Send MESSAGE to a seat, lane, PR, issue or fleet. Use a key for a persistent instruction.",
    "--as d d1 inbox send note7 --target lane/platform --subject followup --body-file -",
    click.argument("message"),
    required(
        "target", "Audience such as seat/o, lane/platform, pr/7, issue/42 or fleet."
    ),
    required("subject", "Short subject ID."),
    click.option(
        "--body-file", type=click.File("rb"), help="UTF-8 message file or - for stdin."
    ),
    click.option("--key", help="Persistent key for this audience."),
    click.option("--replace", help="Current message ID to replace under the same key."),
    click.option(
        "--notify-ack", is_flag=True, help="Notify the sender on acknowledgment."
    ),
    prepare=body,
)
