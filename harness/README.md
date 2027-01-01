# harness

**An agent is a model plus a harness; the harness is everything that isn't the model.** This repo never tested ER 2 by itself. Each result above is a result for the agent, meaning ER 2 together with the text, tools, loop and limits we put around it. This folder names those parts once, so the step READMEs and the code comments (`# HARNESS / Controls: ...`) can refer to them. The vocabulary follows two harness-engineering articles: Thoughtworks (Context, Tools, Environment, State, Feedback, Controls) and LangChain's "Anatomy of an agent harness". We added three things a physical agent needs (below). This folder isn't a step, so it has no number; it describes how all the steps fit together.

![Agent harness diagram](RSC_agent_harness.png)

| Group | Part | Meaning | In this repo (step 4, option B) |
|---|---|---|---|
| What the model is given | **Context** | Everything the model reads before deciding | System instruction, task prompt, tool descriptions; latest images only |
| | **Feedback** | What comes back after it acts | Tool results (measured numbers, never verdicts), fresh frames, the marked image showing where its point landed |
| What the model can do | **Tools: Perception** | Tools that sense and return measurements | `point_at(camera, target)` |
| | **Tools: Action** | Tools that move the plant | `hover_above_point`, `align_to_point` |
| | **Tools: Report** | Tools that state a conclusion | `task_complete` |
| The harness's own machinery | **Loop** | Calls the model repeatedly and routes its choices | Turn sequence, one re-prompt, history trimming, retries |
| | **State** | What the harness remembers | Call counters, point IDs, conversation history, run logs |
| | **Controls** | Limits the model cannot override | 1 mm deadband, 40 mm cap, 0.39 rad joint gate, point-ID check, call and turn limits, watchdogs |
| Outside the agent | **Environment (plant)** | The system acted on | Isaac Sim, Franka arm, cameras, ROS 2 |
| | **Evaluation** | Truth the agent never sees; grades the whole agent | Sim ground truth, claim-vs-truth scoring, mock tests, replay test |

**Where each step worked:**
- [0_foundation](../0_foundation/): the Environment, and the motion chain later wrapped as an Action tool.
- [1_can_er2_judge](../1_can_er2_judge/): Context. Telling ER 2 how the camera is mounted changed its judgment.
- [2_er2_in_control](../2_er2_in_control/): the first loop, with Action and Report tools. The spec works in the task prompt, not in a docstring. Evaluation showed the Report carried no information.
- [3_redesign_the_cell](../3_redesign_the_cell/): the Environment changed (wrist camera, light), and Perception was measured.
- [4_how_you_ask](../4_how_you_ask/): Controls set from measurement, and a Perception tool redesigned around how ER 2 answers best (`point_at`), with point IDs in State.
- [5_out_of_reach](../5_out_of_reach/): Controls and Evaluation. ER 2 took a refusal from the reachability gate at its word, so Evaluation has to grade the refusal as well as the claim.
- [6_multi_step](../6_multi_step/): Context, State and Evaluation. ER 2 tracked two goals from its conversation history alone. A mandatory order written in the Context was broken 1 run in 3, so a rule that must hold belongs in Controls, and Evaluation needs a rule check beside the claim check.

## What a physical agent adds

1. **The plant has physics.** Actions take time, are continuous, can't be undone and can cause damage. So the Controls are heavier than a software agent's, and each one is set from measured normal behavior, the way an interlock or trip point would be.
2. **The model is also an instrument.** ER 2's points have a resolution (the 0–1000 grid, 0.16–0.28 mm at the cube top in the wrist view), a bias (the side-face pull) and a dropout rate (empty answers). We characterized them the way we would characterize a sensor, before trusting them in a loop.
3. **A truth channel stays outside the agent.** Evaluation is kept separate from Feedback, so the agent never grades itself. Placement rule: *would this signal exist on the real robot?* If yes, it may go inside the agent, as Feedback or as a check in Controls (for example, finger width after a grasp). If no, because only the simulator knows it (the cube's true position), it belongs to Evaluation. It is the calibration bench's reference standard, never wired into the loop.

## How you ask is part of the agent

The same model, shown the same frames, pointed to within 1.2 mm with a plain pointing prompt and 28 mm off when it gave the point as function-call arguments (see [4_how_you_ask](../4_how_you_ask/)). The model's measured behavior, and therefore the agent's, depends partly on how you ask. So model and harness are evaluated together. The method in this repo: find the edge of the model's competence by measurement, then design the harness around it. ER 2 measures where the cube is; our code does the geometry, enforces the limits, and decides when the task is done.

## Built by hand

The loop is our own Python around the `google-genai` client: no agent framework, and the SDK's automatic function calling turned off. That keeps every turn visible and logged, and lets each control sit exactly where we can test it. Here is the point-ID interlock from `stage6a4e_er2_point_loop.py`, a Control that turns a model error into a harmless status:

```python
def resolve_point(ctx, args_in, camera):
    """HARNESS / Controls: the point-ID interlock. Returns (point, reason): point None means
    invalid_point -- unknown ID (ER 2 cannot invent coordinates), wrong camera for this
    tool (D5), or found before the arm last moved (D4)."""
    pid = str(args_in.get("point_id", "")).strip().upper()
    p = ctx.points.get(pid)
    if p is None:
        return None, f"unknown point ID {pid!r}"
    if p["camera"] != camera:
        return None, f"{pid} is a {p['camera']} point; this tool takes {camera} points"
    if p["motion_count"] != ctx.motion_count:
        return None, f"{pid} found before the arm last moved (motion {p['motion_count']} -> {ctx.motion_count})"
    return p, ""
```

An invalid ID causes no motion and does not count against ER 2's call limits. ER 2 is told only that the point is unknown, from the wrong camera, or out of date. In the five option B runs it never triggered.
