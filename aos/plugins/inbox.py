"""Local mailbox. Transport acknowledgments never consume a domain message."""

from aos.core.api import Name, Operation, Refused, Wire


class Send(Wire):
    target: Name
    subject: Name
    message: Name


class MessageRef(Wire):
    message: Name


def send(ctx, p):
    target = ctx.get("seat/" + p.target)
    if not target or not target["active"]:
        raise Refused("inbox.inactive_recipient")
    sender = ctx.get("seat/" + ctx.actor.seat)
    if sender["parent"] != p.target and target["parent"] != ctx.actor.seat:
        raise Refused("inbox.outside_assignment")
    key = "inbox/" + p.message
    if ctx.get(key):
        raise Refused("inbox.message_exists")
    ctx.put(key, {"target": p.target, "sender": ctx.actor.seat, "subject": p.subject})
    ctx.notify("seat/" + p.target, "inbox.unread", key)
    return {"message": p.message}


def read(ctx, p):
    key = "inbox/" + p.message
    row = ctx.get(key)
    if not row or row.get("target") != ctx.actor.seat:
        raise Refused("inbox.wrong_recipient")
    ctx.put(key, {"read": True})
    return {"message": p.message}


roles = ("director", "owner", "coordinator", "implementer", "reviewer", "merger")
operations = (
    Operation("inbox.send", Send, send, roles, "inbox.message.created", MessageRef),
    Operation("inbox.read", MessageRef, read, roles, "inbox.message.read", MessageRef),
)
