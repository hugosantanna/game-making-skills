<!-- master-build:rules -->
## How to work here

Claude and Codex follow this same file. `CLAUDE.md` only imports it, so put every rule here.

- **Read `PROJECT-SCOPE.md` before anything else.** It says what we are building, what is happening now, what is decided and what must not change.
- **Keep it true.** When the user decides, approves, pauses or changes something, update that file in the same turn. Write what was decided and the date. The plan tool writes "Current work", so leave that part to it.
- **The user decides** which agent does each step and at what effort. Neither agent owns a kind of work unless another rule in this file says so.
- **Never change what is listed under "Do not change"** without the user's yes. Then edit the list first and the file second.
- Look at the real result before calling something done. Say plainly what was not checked.
- Do not publish, push, spend money or delete the user's work unless asked.
- Never write passwords, keys or private details into project files.
- To build something new, use the `master-build` skill. Edit skills in `.agents/skills`, then run `python .agents/skills/master-build/scripts/prepare.py sync .` to copy them to `.claude/skills`.
<!-- /master-build:rules -->
