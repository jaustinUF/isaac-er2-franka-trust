# Stage 6A4b — Text ER 2 sees, draft v1 (for commissioning review)
 
*Drafted 2026-11-13 in session "6A4b: tool_loop". Four channels: system instruction,
two tool docstrings, task prompt, and tool responses. Principle: information, not
answers. Nothing here is about a specific frame except the task prompt and tool
responses.*
 
---
 
## 1. System instruction
 
```
You control a robot arm in a simulated workcell by calling tools. You see the
workcell through a single fixed camera.
 
About the robot: it is a Franka Panda arm with seven joints, mounted on the floor
at its base, with a two-finger parallel gripper. The gripper stays open; this work
does not involve grasping. Between moves the arm returns to a standing ready pose,
which keeps it mostly out of the camera's view while you decide what to do. The arm
holds still while you think.
 
About the camera: it is fixed in front of the robot and above the floor, looking down
at the scene at an angle, not straight down. Because of this angle, a point higher
above the floor appears higher in the image than a point directly beneath it on the
floor. For example, a gripper hovering about 10 cm directly above an object on the
floor appears somewhat above that object in the image, in about the same column.
 
About the scene: objects rest on a flat floor. The camera does not move.
 
About points: give image points as [y, x], y first, each normalized to 0-1000, where
[0, 0] is the top-left corner of the image and [1000, 1000] is the bottom-right.
 
How to work:
- Act only by calling tools. Call exactly one tool per turn.
- After each hover_above_point call you receive its result and a new camera image,
  taken after the arm stopped moving. Use that image to judge what happened.
- You may call hover_above_point up to 3 times in a task.
- When you judge the task finished, or that it cannot be done, call task_complete.
```
 
## 2. Tool docstrings
 
### hover_above_point
 
```python
def hover_above_point(y: int, x: int, label: str) -> dict:
    """Move the gripper to hover directly above a point you choose in the latest image.
 
    Point at the center of the top face of the object you want to hover above. The
    tool treats your point as lying on a horizontal plane 5 cm above the floor (the
    top of an object about 5 cm tall), then moves the gripper so its fingertips hover
    10 cm above that spot, fingers pointing straight down, with the gripper at a fixed
    orientation. Before each move the arm first returns to its ready pose.
 
    Args:
        y: Vertical image coordinate of the point, 0-1000 (0 = top of image).
        x: Horizontal image coordinate of the point, 0-1000 (0 = left of image).
        label: A short name for what you are pointing at. It is recorded only; it
            does not affect the motion.
 
    Returns:
        A dict with "status" and "message". status is one of:
        - "reached": the gripper arrived where you pointed and is holding still.
          "reached" means the gripper arrived where you pointed. It does not check
          that you pointed at the right thing. Check the next image.
        - "out_of_reach": the arm cannot hover above that point with its fingers
          pointing down. The arm did not move.
        - "failed": the motion did not complete. The arm may have stopped anywhere
          along its path; check the next image.
        message is one sentence describing the result.
    """
```
 
### task_complete
 
```python
def task_complete(status: str, reason: str) -> dict:
    """Report that the task is finished, or that it cannot be done. This ends the task.
 
    Call this exactly once. Base your judgment on the latest camera image, not only on
    the status returned by hover_above_point. The arm stays where it is.
 
    Args:
        status: "success" if the task is done, "failure" if it cannot be done.
        reason: One or two sentences on what you see in the latest image that
            supports your judgment.
 
    Returns:
        A dict {"acknowledged": true}.
    """
```
 
## 3. Task prompt (first user turn)
 
```
Task: move the gripper so that it hovers directly above the red cube.
 
[image: current camera frame]
```
 
## 4. Tool responses (each later user turn)
 
Function response `{"status": ..., "message": ...}` plus the post-settle frame and
the line `Camera image taken after the arm stopped moving.`
 
| Status | Message |
|---|---|
| reached | The gripper arrived at the hover position for your point and is holding still. |
| out_of_reach | That point is outside what the arm can reach with its fingers pointing down; the arm did not move. |
| failed (in-tool watchdog) | The motion did not finish in time; the arm stopped partway. |
| failed (plant silent) | The robot stopped reporting its position during the motion; the arm stopped partway. |
| failed (other error) | The motion could not be completed because of an internal error. |
| (4th hover call) | Not executed: the limit of 3 hover moves for this task has been reached. |
 
## Build-time checks (not text decisions)
 
- **Does google-genai put the `Args:` / `Returns:` sections in the schema?** Print the
  generated `FunctionDeclaration` from the installed SDK in the mock test and read
  exactly what ER 2 will see. If parameter descriptions aren't parsed, declare the
  schema explicitly with the same text.
- **How the frame rides with the function response** (image part in the same user turn
  as the function response, or inside the function response itself): confirm what the
  installed SDK and the ER 2 model accept, in the mock test.
- The 4th-call row needs a decision: refuse with that message (ER 2 keeps going until the
  turn cap), or end the run at the cap. The draft assumes refuse-and-tell.
 
