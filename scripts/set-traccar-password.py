#!/usr/bin/env python3
"""Safely set TRACCAR_PASSWORD in the local .env file.

Works in any shell, including fish. The password is read with getpass,
so it is not echoed and does not appear on the command line.
"""
import getpass
from pathlib import Path

env_path = Path(__file__).resolve().parent.parent / ".env"
if not env_path.exists():
    raise SystemExit(f"{env_path} not found; copy .env.example to .env first")

password = getpass.getpass("Traccar admin password: ")
if not password:
    raise SystemExit("empty password, aborting")

lines = env_path.read_text().splitlines()
found = False
output = []
for line in lines:
    if line.startswith("TRACCAR_PASSWORD="):
        output.append("TRACCAR_PASSWORD=" + password)
        found = True
    else:
        output.append(line)
if not found:
    output.append("TRACCAR_PASSWORD=" + password)

env_path.write_text("\n".join(output) + "\n")
print(f"Updated {env_path}")
