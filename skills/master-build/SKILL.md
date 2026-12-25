---
name: master-build
description: Start here to build something for a game. Interviews the user, studies the project, picks the right skills in the right order, asks who does each step and at what effort, prepares a project folder that Claude and Codex share, draws a flowchart and starts the work. Also use it to set up or repair a project folder. Use when the user wants to build or make something and has not picked a skill, asks which skills to use, or wants several skills run as one job. Skip it when the user names one skill or asks a question.
---

# Master Build

Ask the opening question, study the project, ask what is still open, then plan, ask who and what effort, prepare the folder, draw and start. Talk in plain words. The user should never need to know a skill's name.

In this skill the user always names who does each step (part 4). The rule below about nobody being named applies only after the user says "you choose" or "do it all yourself".

## Production roles

**The user decides who does each step.** Claude or Codex can do any of it: 2D references, storyboards and drawings, modeling, rigging and animation through Blender CLI, engine work in Unreal Engine or Three.js, and review. Follow the user's choice. If they name nobody, the agent they asked does the work itself. Never refuse or hand off a step because of an agent's name. Where this skill, its references or its generated files say Codex, Astra, Claude or Opus, read it as whoever the user chose for that step.

When the user asks for a handoff, use the agent and model they name. In T3 that is `delegate_task` with the matching provider and model from its catalog. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. If the chosen agent or a needed tool such as an image generator is unavailable, say so and ask. Never substitute another agent without asking. A reference or review request alone does not authorize a build.

## 1. Interview

Ask this first, on its own, as plain text without suggested answers, and wait:

> **What do you want to build today?**

If the user already said what they want when starting this skill, repeat it in one line and go on. Then do part 2, because the project often holds the answers. After that, ask only what would change the plan and cannot be found, at most three questions in one message. Useful ones are:

- What will the player see or do with it, and how close does the camera get?
- Is there a photo, drawing or real place it must match?
- Where should this stop: drawings, a finished model, or working in the game?

Use the host's question card for these if it has one. Offer real choices and leave room for a free answer.

## 2. Study the project

Use the project the user names, or the current folder if it clearly is the game. A skills folder, scratch folder or empty folder is not. If unsure, look at the host's project list and ask which one.

Read `PROJECT-SCOPE.md` first if there is one. Then read the project's instructions (`AGENTS.md`, `CLAUDE.md`) and its notes on current work. Then run the scan from this skill's folder. It only reads.

```sh
python scripts/plan.py scan PROJECT
```

It reports the engine, instruction files, finished packs, asset counts and every installed skill, with which agent has it. Open what matters.

**Then search the project for the thing itself**, by every name it could have and in every language the project uses. The scan counts files and cannot tell you that a cup is already on the table. Look at what you find. A file name does not prove that the work is good or approved. Note what is already finished, what the user approved and must not change, what the user has paused, and any project rule about who does what.

Tell the user what you found that changes the plan. Never restart paused work without asking.

If there is no project yet, ask where the work should go.

## 3. Pick the skills

Read [the routes](references/routes.md) and the description of each skill you may use. Then:

- Choose the fewest skills that reach the goal. Leave out steps the user did not ask for and offer them in one line.
- Start at the first step whose result does not exist yet. Finished work becomes an input.
- Put steps side by side only when neither needs the other's result and they do not edit the same files.
- If no skill covers a part, make it a plain step and say that no skill covers it. If `find-right-tool` is installed, follow it for every step its description covers, and put the chosen tool in the brief. When choosing needs a real test, make that test the start of the step it serves. Tools the user requires in their own rules always apply.
- Look for questions the chosen skills must ask the user, such as style or a real object to copy. An agent working on a handed-over step may not reach the user. Ask those together with part 4 and put the answers in the brief.
- Offer a separate reviewer as an extra step when the result matters and the maker would otherwise check its own work.
- Add a stop where the user must choose or approve. Keep every approval the chosen skills or the project require. Add no others.

Show the steps as a short numbered list: what happens, and what the user gets.

## 4. Ask who, then what effort

**These are the user's choices. Never fill them in, and never start with one missing.** Read the live list of agents, models and effort levels from the host. In T3 that is `orchestrator_capabilities`. Do not rely on names from memory.

1. **Who?** Group the steps by kind of work, such as drawings, Blender, engine and review. Ask who does each group. You may ask both questions in one message. Offer the agents and models that can run now, and "the same for everything".
2. **What effort?** Ask for each group, using the exact levels the chosen model offers. Say once that higher effort is slower and uses more.

List options without steering. Do state facts that limit a choice: a project rule, a missing image generator, or a skill that agent does not have. If the choice breaks a project rule, name the rule and ask which one wins. If the user says "you choose", choose, say what you chose, and record that they asked you to.

## 5. Prepare the folder

The project must work the same for Claude and Codex. Follow [the project folder guide](references/project-folder.md):

```sh
python scripts/prepare.py folder PROJECT --name "NAME" --goal "GOAL" --skills SKILL SKILL
```

It lists what is missing: `AGENTS.md`, `CLAUDE.md`, `PROJECT-SCOPE.md`, the plan's skills for both agents, and one shared hook. In a new or empty folder add `--write` at once. In a project that already has rules or settings, show the list and get a yes first. It never overwrites.

Then fill in the scope and the project rules from what the user said and what you found. Leave "Not decided yet" where that is true. If the folder is already prepared, only bring the scope up to date.

## 6. Draw the flowchart and start

Set `project` in the plan to the project folder, so each step also appears in `PROJECT-SCOPE.md`. Make a job folder where the project keeps generated work, outside this skill. It holds the plan and flowchart. Results go where the project keeps that kind of file. Write `plan.json` using [the plan format](references/plan.md), then:

```sh
python scripts/plan.py check JOB/plan.json
python scripts/plan.py draw JOB/plan.json
```

`draw` writes `flow.html` and `flow.mmd`. Look at the picture, then show it to the user. In T3 pass `flow.html` to `html_preview`, then `html_render`. Elsewhere show the Mermaid text or link the page.

**Then start right away.** The user has already said what, who and how hard, so do not ask for permission again. Stop only at the stops in the flowchart, or if something would go beyond what they asked, such as spending money, publishing or replacing approved work.

For each step that is ready:

1. Run `plan.py mark JOB/plan.json STEP working`.
2. If the step belongs to you at your current model and effort, read that skill's `SKILL.md` and do it. Otherwise hand it over with exactly the chosen model and effort. In T3 use `delegate_task`. Give the provider in `target.providerInstanceId`, the game in `target.projectId` when this thread belongs to another project, and the effort in `target.options` under the option name the catalog gives, which differs between providers. Without a way to reach that agent, give the user a complete brief to paste, and mark the step `needs-you`.
3. Put in every brief: "Read `PROJECT-SCOPE.md` and `AGENTS.md` first", the goal, this step's job, the path to its `SKILL.md` and any part of it that does not apply, the user's answers, the chosen tool, the inputs, what is approved and frozen, project rules, the output folder, what to return, and what to check.
4. When work comes back, open the files and look at them. If you made the result yourself, call it a self-check and never a review. Send faults back to the same agent. Run `plan.py mark ... done --files RESULT --note "What was checked"`.
5. At a stop, show the real result, mark the step `needs-you`, ask, and wait. Record the answer with `--reply`.

Only the agent running this skill edits the plan. When the user decides, approves or pauses something, write it in `PROJECT-SCOPE.md` in the same turn. Redraw and show the flowchart at each stop and at the end. If a step fails twice, or the plan proves wrong, say what happened and propose the change. Changing who does a step, or its effort, is always the user's call.

## Finish

Bring `PROJECT-SCOPE.md` up to date. Show the result first. Then say what was made and where it is, what was checked, what was not, and who did each step. Offer the steps you left out in one line.
