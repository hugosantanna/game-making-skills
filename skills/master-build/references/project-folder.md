# The shared project folder

One set of files that Claude and Codex both follow. Either can take over from the other by reading them.

| File | What it is for |
| --- | --- |
| `PROJECT-SCOPE.md` | What we are building, what is happening now, what is decided, paused or must not change. One page. |
| `AGENTS.md` | The rules. Both agents follow this file. |
| `CLAUDE.md` | One line, `@AGENTS.md`, so Claude loads the same rules. Nothing else goes here. |
| `.agents/skills/` | The skills this project uses. Codex reads them here. Edit them here. |
| `.claude/skills/` | The same skills, copied for Claude. |
| `.agents/hooks/project_hook.py` | One small script for both. It shows the scope when a session starts and stops edits to protected files. |
| `.claude/settings.json`, `.codex/hooks.json` | They tell each app to run that script. |

## Set it up

```sh
python scripts/prepare.py folder PROJECT --name "NAME" --goal "THE USER'S GOAL" --skills SKILL SKILL
```

This only lists what it would add. Add `--write` to do it. It never overwrites a file: existing rules, settings and hooks stay, and new parts go beside them. Running it again adds only what is missing.

- **New or empty folder:** write it straight away. The user asked for the folder to be prepared.
- **Project that already has rules, settings or its own skill copies:** show the list and get a yes first. If it already keeps a scope or memory file, ask which one should be the main one, then link the other. If it keeps pinned skills, leave those out of `--skills`.

`master-build` is always included, so any agent can continue the plan. Add only the skills in the plan.

## Then fill it in

The tool writes the frame. You write the content, from what the user said and what you saw in the project:

1. **Scope.** In scope, out of scope, fixed facts, what must not change, paused work, decisions with dates, open questions, where things are. Write "Not decided yet" where that is true. Never invent.
2. **Rules.** Under "Project rules" in `AGENTS.md`, put the engine, units, folders for each kind of work, naming, required tools, and how to run and test. Add the user's personal rules that apply to this work, because the other agent cannot see them. Leave out private details.
3. **Protected files.** Under "Do not change", one line each: `` - `assets/tom/head.blend` approved face ``. Folders and `*` work. Put the path first, in backticks.

Keep `AGENTS.md` under about 200 lines. Long guides belong in the project's own documents, with a link.

## How it stays true

`plan.py draw` and `plan.py mark` rewrite "Current work" in the scope whenever the plan names this folder in `project`. Every agent updates the other parts when the user decides something. After editing a skill in `.agents/skills`, run `prepare.py sync PROJECT`.

## Limits to tell the user

- The first time, each app may ask to trust the folder and its hooks. Codex skips them until they are approved with `/hooks`, and asks again if they change.
- The protection covers the apps' own editing tools. A shell command, Blender or Unreal can still change a protected file, so the written rule matters too.
- If the same skill is also installed for the user, Claude uses the user's copy and Codex may list both.
- The hooks need Python on the computer. On Mac and Linux run the setup there, so Claude's hook uses `python3`.
