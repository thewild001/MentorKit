# Local capability catalog

This directory is reserved for project-local capability descriptors. OpenCode's read-only discovery bridge reads only explicitly configured JSON files from `capabilities/`.

- The Python implementation lives separately in `../capabilities/`.
- The catalog is created by the OpenCode installer when configuring the MCP bridge.
- MentorKit does not ship executable adapters or invent descriptors here.
- Keep descriptors declarative; trusted entrypoints remain host-owned and configured separately.
