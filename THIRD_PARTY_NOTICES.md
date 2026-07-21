# Third-Party Notices

## clapp-template (Clatch)

`src/yta/clatch/bootstrap.py` and `src/yta/clatch/control_pipe.py` are Python
ports of `Bootstrap.swift` and `ControlPipe.swift` from the **clapp-template**
project (the Clatch app template), licensed under the **Apache License,
Version 2.0**. The wired/standalone decision table in
`src/yta/clatch/runner.py` follows its `main.swift`.

    Copyright the clapp-template authors (github.com/arfium/clatch)
    Licensed under the Apache License, Version 2.0;
    http://www.apache.org/licenses/LICENSE-2.0

## Runtime dependencies (bundled into packaged `dist/` binaries)

- **yt-dlp** — released into the public domain (Unlicense).
- **Typer / Click / Rich** — MIT License.
- **Python** — PSF License.
- **PyInstaller bootloader** — GPL 2.0 with a special exception permitting
  bundled applications under any license.

The packaging scripts copy this file into `dist/` so the notices travel with
the installed app.
