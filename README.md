# isaac-er2-franka-trust

**Gemini Robotics ER 2 in control of a Franka Panda in NVIDIA Isaac Sim 5.1, over ROS 2 Jazzy, and a measurement of where its judgment can be trusted.** ER 2 runs the task through function calling: it decides where to move, calls our IK motion stack as a tool, looks at the result, and declares success or failure. We score each claim against the simulator's ground truth. With one fixed front camera, its "success" carried no information: 12 claims out of 12 runs that ended 3–34 mm off target. We redesigned the cell around that finding, adding a wrist camera modeled on an Intel RealSense D435 with a light beside it, and measured again. ER 2 now points at the cube to within a fraction of a millimeter, but it still can't reliably judge alignment by eye. So the system splits the work: ER 2 measures, our code does the geometry.

*Builds on [isaac-er2-franka-ik-reach](https://github.com/jaustinUF/isaac-er2-franka-ik-reach), where ER 2 only pointed and our script made every decision.*

## Results

| Question | Front camera | Wrist camera + light |
|---|---|---|
| ER 2's "success" claim, tool loop (12 runs, 3–34 mm off) | 12/12 claimed success | — |
| "Gripper directly above?" on deliberate 30 mm misses | 0/20 correct | 12/20 correct |
| Pointing at the cube's top-face center (median error) | 1–3 mm (lit cube, gripper away) | 0.04–0.3 mm on 4 of 5 hover frames |

## The steps

0. **[0_foundation](0_foundation/)**: the front-camera model and IK motion chain this work stands on (from ik-reach, unchanged).
1. **[1_can_er2_judge](1_can_er2_judge/)**: can ER 2 judge a hover from one frame? Only once it is told how the camera is mounted.
2. **[2_er2_in_control](2_er2_in_control/)**: ER 2 drives the arm. Its pointing depends on where the task is stated; its success claims carry no information.
3. **[3_redesign_the_cell](3_redesign_the_cell/)**: a wrist camera and light. Pointing becomes excellent; yes/no judgment stays unreliable, for a geometric reason.

**Next:** pick-and-place, with ER 2 pointing in the wrist view and our code computing the correction.

Each folder keeps superseded versions in `dev_scripts/`. The scripts are shown as they ran; this repo records the work and is not packaged to run.
