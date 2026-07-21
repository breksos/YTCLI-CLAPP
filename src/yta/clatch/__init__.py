"""Clatch integration: identity, bootstrap, and the Clatch<->App control pipe.

This package is the Python port of the clapp-template's transport layer
(Bootstrap.swift + ControlPipe.swift). yta is a *headless* clapp: it has no
GUI, declares no signals, and its `app` mode exists only to satisfy the
Clapp v1 liveness contract (launch -> app.register -> answer app.ping ->
exit on app.shutdown). The agent-facing surface is the yta CLI itself.
"""
