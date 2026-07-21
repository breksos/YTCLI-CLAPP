"""App identity in ONE place.

The three that must agree (Clapp v1): ID == clatch.json `id`; CLI ==
`connector.cli` == the bin/<cli> name; SIGNALS == the names in
`connector.signals`. `clatch validate` checks the manifest; nothing checks
that this file matches it — keep them in lockstep when renaming.
"""

ID = "com.brks.yta"
CLI = "yta"
NAME = "YTA"
PROTOCOL_VERSION = 1

# yta is headless: no GUI, no user actions, therefore no signals to declare.
SIGNALS: tuple[str, ...] = ()
