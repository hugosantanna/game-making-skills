# The plan file

One `plan.json` describes one job. `plan.py check` explains anything missing.

```json
{
  "title": "Garden gate",
  "goal": "A gate the player can open and close",
  "project": "C:/path/to/the/game",
  "choices": "<the user's own words>",
  "steps": [
    {
      "id": "draw",
      "does": "Draw the gate from every side",
      "skill": "create-prop-reference",
      "agent": "<the user's answer>",
      "model": "<exact ID from the host>",
      "effort": "<the user's answer>",
      "needs": [],
      "gives": "Measured drawings",
      "stop": "Do you like this design?"
    },
    {
      "id": "model",
      "does": "Build the gate in Blender",
      "skill": "create-3d-prop",
      "agent": "<the user's answer>",
      "model": "<exact ID from the host>",
      "effort": "<the user's answer>",
      "needs": ["draw"],
      "gives": "Editable model and pictures"
    }
  ]
}
```

- `project` is the game folder. `check` looks there for the project's own skills, and every change of status is written to its `PROJECT-SCOPE.md`.
- `choices` holds the user's own words about who and what effort. It is required.
- `agent` is exactly `Claude` or `Codex` for those two, so `check` can tell whether the agent has the skill.
- `does` and `gives` are read by the user in the flowchart. Keep them short and plain.
- `skill` is `null` when no skill covers the step.
- `stop` is the question the user answers before anything after this step begins. Leave it out when there is none.
- `needs` lists the steps whose results this one uses.

## Marking progress

```sh
python scripts/plan.py mark JOB/plan.json draw working
python scripts/plan.py mark JOB/plan.json draw needs-you --files JOB/gate.png
python scripts/plan.py mark JOB/plan.json draw done --files JOB/gate.png --reply "Yes, that one"
python scripts/plan.py mark JOB/plan.json draw waiting --note "User wants a wider gate"
```

The states are `waiting`, `working`, `needs-you`, `done`, `failed` and `skipped`. A step cannot start before the ones it needs. Finishing one takes a real file or a note, and the user's reply when it has a stop. Skipping takes the user's reply. Moving a step back to `waiting` also resets every step that used its result. Each call redraws the flowchart and prints what can start next.
