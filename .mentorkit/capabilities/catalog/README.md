# Project capability catalog

Place one declarative capability descriptor per JSON file in this directory.

This catalog is intentionally separate from `../runtime/`, which contains MentorKit's Python implementation. Descriptors declare identity, purpose, typed inputs, dependencies, permissions, effects and a trusted adapter/key reference; they do not contain executable code or grant permission to execute.

The OpenCode MCP bridge reads this directory only when it is explicitly configured through `MENTORKIT_CAPABILITY_CATALOG`. It does not scan `.mentorkit/skills/`, agent-native skill directories, or arbitrary repository files.

A descriptor's presence does not authorize it. Discovery, selection and resolution remain read-only. Any future effectful adapter requires a separate trusted-host design and Security Gate authorization.
