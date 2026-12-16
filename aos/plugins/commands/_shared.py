"""Thin front ends. All authorization, validation and writes stay in the authority."""

import re
import sys

import click

from aos.core.context import deliver

NUMBER = click.IntRange(1, 2**63 - 1)


def call(workspace, operation, *, intent_round=None, **params):
    with workspace.authority() as authority:
        deliver(authority.call(operation, params, round=intent_round))


def command(operation, summary, example, *fields, prepare=None):
    """Register explicitly listed Click fields and submit exactly one typed request."""
    _, verb = operation.split(".")

    def invoke(workspace, **params):
        if prepare is not None:
            prepare(params)
        call(workspace, operation, **params)

    callback = click.pass_obj(invoke)
    if operation in ("control.hold", "control.release"):
        callback = click.option(
            "--round",
            "intent_round",
            help="Name a deliberate new hold cycle. Reuse the same value for retries.",
        )(callback)
    for field in reversed(fields):
        callback = field(callback)
    return click.command(
        verb,
        context_settings={"allow_extra_args": True} if prepare is claim else None,
        help=f"{summary}\n\n\\b\nExample\n  aos {example}",
    )(callback)


def number(name, help, **kwargs):
    return click.option("--" + name, type=NUMBER, help=help, **kwargs)


def required(name, help, **kwargs):
    return click.option("--" + name, required=True, help=help, **kwargs)


def scope(*, seat=False):
    fields = [
        number("pr", "Pull request number."),
        number("issue", "Issue number."),
        click.option("--lane", help="Lane identifier."),
    ]
    if seat:
        fields.append(click.option("--seat", help="Logical seat ID."))
    return fields


def routing(*, mandatory=False):
    return [
        click.option(
            "--route",
            required=mandatory,
            help="Verified receiver address. Required in an enrolled checkout.",
        ),
        click.option(
            "--routing-verified",
            is_flag=True,
            required=mandatory,
            help="Confirm the destination was checked in the harness.",
        ),
    ]


def claim(params):
    """Never put the private handoff claim on argv or include it in errors."""
    if click.get_current_context().args or sys.stdin.isatty():
        raise click.UsageError("Pipe the private claim on stdin.")
    raw = sys.stdin.buffer.read(67)
    if not re.fullmatch(rb"[0-9a-f]{64}(?:\r?\n)?", raw):
        raise click.UsageError(
            "Expected one private 64-character hexadecimal claim on stdin."
        )
    params["claim"] = raw.strip().decode("ascii")


def receivers(params):
    for key in ("lost", "survivors"):
        pairs = params[key]
        params[key] = dict(pairs)
        if len(params[key]) != len(pairs):
            raise click.UsageError("Name each child seat once.")
    if params["lost"].keys() & params["survivors"].keys():
        raise click.UsageError("A surviving child cannot also be lost.")


def body(params):
    source = params.pop("body_file")
    if source:
        raw = source.read(16385)
        try:
            text = raw.decode()
        except UnicodeDecodeError as exc:
            raise click.UsageError("Use a UTF-8 message body.") from exc
        if not 0 < len(raw) <= 16384:
            raise click.UsageError(
                "Provide a nonempty message of at most 16384 UTF-8 bytes."
            )
        params["body"] = text
