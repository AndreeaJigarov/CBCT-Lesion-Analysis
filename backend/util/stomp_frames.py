"""Minimal STOMP 1.2 frame building/parsing (protocol helpers only)."""


def build_frame(command, headers=None, body=""):
    lines = [command] + [f"{k}:{v}" for k, v in (headers or {}).items()]
    return "\n".join(lines) + "\n\n" + body + "\0"


def parse_frame(raw):
    raw = raw.lstrip("\n")                      # ignore heartbeats
    head, _, body = raw.partition("\n\n")
    lines = head.split("\n")
    headers = {}
    for line in lines[1:]:
        k, _, v = line.partition(":")
        headers.setdefault(k, v)
    return lines[0].strip(), headers, body.rstrip("\0")