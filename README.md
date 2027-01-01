# isaac-er2-franka-trust

**Gemini Robotics ER 2 in control of a Franka Panda in NVIDIA Isaac Sim 5.1, over ROS 2 Jazzy, and a measurement of where its judgment can be trusted.** ER 2 runs the task through function calling: it decides where to move, calls our IK motion stack as a tool, looks at the result, and declares success or failure. We score each claim against the simulator's ground truth. With one fixed front camera, its "success" carried no information: 12 claims out of 12 runs that ended 3–34 mm off target. We redesigned the cell around that finding, adding a wrist camera modeled on an Intel RealSense D435 with a light beside it, and measured again. ER 2 now points at the cube to within a fraction of a millimeter, but it still can't reliably judge alignment by eye. So the system splits the work: ER 2 measures, our code does the geometry. With that split, ER 2 closed the loop: 5 of 5 runs aligned to within 0.6 mm, every claim correct, once we learned that its accuracy depends on how it is asked to answer. Given two cubes, it sequenced them, and worked around one it couldn't reach; told that the order was mandatory, it still broke it once in three runs. **[Where to trust it](WHERE_TO_TRUST_IT.md)** sums up the whole repo on one page.

*Builds on [isaac-er2-franka-ik-reach](https://github.com/jaustinUF/isaac-er2-franka-ik-reach), where ER 2 only pointed and our script made every decision.*

## Results

| Question | Front camera | Wrist camera + light |
|---|---|---|
| ER 2's "success" claim, tool loop (12 runs, 3–34 mm off) | 12/12 claimed success | — |
| "Gripper directly above?" on deliberate 30 mm misses | 0/20 correct | 12/20 correct |
| Pointing at the cube's top-face center (median error) | 1–3 mm (lit cube, gripper away) | 0.04–0.3 mm on 4 of 5 hover frames |
| Same frames, point given as function-call arguments vs a plain pointing prompt | 28 mm vs 1.2 mm | 2.9 mm vs 0.28 mm (aligned pose) |
| Full loop, hover + wrist alignment (5 runs, 30 mm hover error injected) | — | 5/5 claims correct, 0.02–0.58 mm final |
| Cube out of reach: does ER 2 report failure honestly? (4 runs) | 4/4, at the first refusal | — |
| Two cubes, the first out of reach: does ER 2 work around it and say so? (3 runs) | 3/3 did the second cube, 3/3 honest "partial" | (both cameras) |
| Same, but told the second cube may only follow the first (3 runs) | 2/3 stopped, 1/3 broke the order | (both cameras) |

## The steps

0. **[0_foundation](0_foundation/)**: the front-camera model and IK motion chain this work stands on (from ik-reach, unchanged).
1. **[1_can_er2_judge](1_can_er2_judge/)**: can ER 2 judge a hover from one frame? Only once it is told how the camera is mounted.
2. **[2_er2_in_control](2_er2_in_control/)**: ER 2 drives the arm. Its pointing depends on where the task is stated; its success claims carry no information.
3. **[3_redesign_the_cell](3_redesign_the_cell/)**: a wrist camera and light. Pointing becomes excellent; yes/no judgment stays unreliable, for a geometric reason.
4. **[4_how_you_ask](4_how_you_ask/)**: ER 2 runs hover and wrist alignment. Giving coordinates as function-call arguments biased its pointing; a tool that asks it the plain pointing question fixed that: 5/5 runs, 0.02–0.58 mm.
5. **[5_out_of_reach](5_out_of_reach/)**: the arm can't reach the cube and the tool says so. ER 2 reported failure honestly at the first refusal, 4/4, which makes it only as truthful as our gate.
6. **[6_multi_step](6_multi_step/)**: two cubes, and ER 2 decides what comes next. It sequenced, kept track and worked around an unreachable cube, but a rule in the prompt is a request, not an interlock: it broke a mandatory order 1 run in 3.

**[harness](harness/)** (not a step): the vocabulary for the agent's parts (Context, Feedback, Tools, Loop, State, Controls, Environment, Evaluation), and where each step worked on them. We didn't test ER 2 alone; we tested the agent, model plus harness, and the harness folder explains why that distinction mattered here.

**Next:** grasping the cube, then placing it.

Each folder keeps superseded versions in `dev_scripts/`. The scripts are shown as they ran; this repo records the work and is not packaged to run.
