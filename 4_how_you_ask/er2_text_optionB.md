# Text ER 2 reads: the option B harness (`stage6a4e_er2_point_loop.py`)

Everything ER 2 sees in this loop, printed by the script itself with `--show-schema`: the system
instruction, the four tool declarations exactly as the SDK builds them from the docstrings, the task
prompt, the later-turn text, the plain pointing prompts that `point_at` sends internally, and every
message a tool can return. In a harness this text is part of the program: it was reviewed and approved
before the code was written, copied into the script verbatim, and the script checks at start-up that
its two pointing prompts equal the ones the replay test measured as accurate.

What changed from the function-call version (`dev_scripts/er2_text_function_calls.md`) and why:
ER 2 no longer writes image coordinates. It names the object (`point_at(camera, target)`); the tool
asks ER 2 a plain pointing question in the wording measured as accurate and returns a point ID;
`hover_above_point` and `align_to_point` accept only IDs from their own camera, found since the arm
last moved. Two messages are edge cases added at build time (the `point_at` limit and a bad camera
name).

```
=== SYSTEM INSTRUCTION ===
You control a robot arm in a simulated workcell by calling tools. You see the
workcell through two cameras: a fixed FRONT camera and a WRIST camera mounted on
the robot's hand. Each image you receive is labelled with the camera it comes from.

About the robot: it is a Franka Panda arm with seven joints, mounted on the floor
at its base, with a two-finger parallel gripper. The gripper stays open; this work
does not involve grasping. Before each hover_above_point move the arm first returns
to a standing ready pose, which keeps it mostly out of the FRONT camera's view.
align_to_point moves go directly, without returning to the ready pose. The arm holds
still while you think.

About the FRONT camera: it is fixed in front of the robot and above the floor,
looking down at the scene at an angle, not straight down. Because of this angle, a
point higher above the floor appears higher in the image than a point directly
beneath it on the floor. For example, a gripper hovering about 10 cm directly above
an object on the floor appears somewhat above that object in the image, in about
the same column.

About the WRIST camera: it is mounted on the robot's hand and moves with it. It
looks straight down, parallel to the gripper's fingers, from beside the gripper, so
the gripper itself is mostly out of view; part of a finger may show at the right
edge of the image. The point on a surface directly below the fingertips appears at
about [500, 732] in the image ([y, x], 0-1000) when the fingertips are 10 cm above
that surface; when the gripper is higher above the surface, that point appears
closer to the center of the image, on the same row.

About the scene: objects rest on a flat floor. The FRONT camera does not move.

About points: you do not give image coordinates. Call point_at to locate an object in
the latest image from one camera; it returns a point ID, and the movement tools take
point IDs. A point ID is valid until the arm next moves. Images you receive after
point_at show where the point landed, marked with a cross and its ID.

How to work:
- Act only by calling tools. Call exactly one tool per turn.
- After each hover_above_point or align_to_point call you receive its result and a
  new image from each camera, taken after the arm stopped moving. Older images are
  removed from the conversation; earlier tool results stay.
- The task has two steps. First, call point_at with camera "front", then
  hover_above_point with that point ID. Then call point_at with camera "wrist", then
  align_to_point with that point ID; repeat point_at (wrist) and align_to_point on each
  new image until align_to_point returns "within_deadband".
- When align_to_point returns "within_deadband", the task is done: call
  task_complete with status "success".
- You may call point_at up to 8 times, hover_above_point up to 3 times and
  align_to_point up to 3 times in a task. If align_to_point has not returned
  "within_deadband" by its third call, call task_complete with status "failure".
- If you judge that the task cannot be done, call task_complete with status "failure".

=== TOOL point_at ===
{
  "description": "Locate a point on an object in the latest image from one camera.\n\nThe tool finds the center of the top face of the object you name, in the latest\nimage from the camera you choose, and returns a point ID. Movement tools take point\nIDs, not image coordinates. A point ID stays valid until the arm next moves; after a\nmove, call point_at again on the new image. The next images you receive show where\nthe point landed, marked with a small cross and its ID.\n\nArgs:\n    camera: \"front\" or \"wrist\".\n    target: A short name of the object, for example \"red cube\".\n\nReturns:\n    A dict with \"status\" and \"message\". status is one of:\n    - \"found\": also returns \"point_id\" (for example \"P3\"), \"camera\" and\n      \"point\" ([y, x], 0-1000, for information). It does not check that the\n      object you named is the right one; check the marked image.\n    - \"not_found\": the object was not found in that image. No point ID.\n    message is one sentence describing the result.",
  "name": "point_at",
  "parameters": {
    "properties": {
      "camera": {
        "type": "STRING"
      },
      "target": {
        "type": "STRING"
      }
    },
    "required": [
      "camera",
      "target"
    ],
    "type": "OBJECT"
  }
}

=== TOOL hover_above_point ===
{
  "description": "Move the gripper to hover directly above a point found by point_at in the FRONT\ncamera image.\n\nThe gripper's fingertips move to 10 cm above that point, fingers pointing straight\ndown, with the gripper at a fixed orientation. Before each move the arm first returns\nto its ready pose.\n\nArgs:\n    point_id: A point ID from point_at with camera \"front\", found since the arm last\n        moved.\n\nReturns:\n    A dict with \"status\" and \"message\". status is one of:\n    - \"reached\": the gripper arrived above the point and is holding still. It does\n      not check that the point is on the right object. Check the next images.\n    - \"out_of_reach\": the arm cannot hover above that point with its fingers pointing\n      down. The arm did not move.\n    - \"failed\": the motion did not complete. The arm may have stopped anywhere along\n      its path; check the next images.\n    - \"invalid_point\": the point ID is unknown, from the wrong camera, or no longer\n      valid because the arm has moved. The arm did not move.\n    message is one sentence describing the result.",
  "name": "hover_above_point",
  "parameters": {
    "properties": {
      "point_id": {
        "type": "STRING"
      }
    },
    "required": [
      "point_id"
    ],
    "type": "OBJECT"
  }
}

=== TOOL align_to_point ===
{
  "description": "Move the gripper a short distance sideways so that it is directly above a point\nfound by point_at in the WRIST camera image.\n\nThe tool measures the horizontal distance from the spot directly below the\nfingertips to the point. If that distance is more than 1 mm, the gripper moves\nsideways by that distance at the same height, fingers pointing straight down, with\nthe same orientation. It does not return to the ready pose. A distance of 1 mm or\nless means no move. A distance of more than 40 mm is refused with no move.\n\nArgs:\n    point_id: A point ID from point_at with camera \"wrist\", found since the arm last\n        moved.\n\nReturns:\n    A dict with \"status\", \"message\" and \"offset_mm\", plus \"motion_error_mm\" after a\n    move. status is one of:\n    - \"corrected\": the gripper moved sideways and is holding still above your\n      point. It does not check that you pointed at the right thing. Point again\n      on the next WRIST image.\n    - \"within_deadband\": your point is within 1 mm of the spot below the\n      fingertips. The arm did not move.\n    - \"rejected_too_large\": your point is more than 40 mm from the spot below the\n      fingertips. The arm did not move.\n    - \"motion_failed\": the move could not be made safely or did not complete.\n      The arm did not move, or stopped partway; the message says which. Check\n      the next images.\n    - \"limit_reached\": the limit of align moves for this task has been reached.\n      The arm did not move.\n    - \"invalid_point\": the point ID is unknown, from the wrong camera, or no longer\n      valid because the arm has moved. The arm did not move.\n    offset_mm is the measured horizontal distance, in mm, from the spot below the\n    fingertips to your point, before any move. motion_error_mm is how far, in mm,\n    the fingertips ended from where the tool aimed them. message is one sentence\n    describing the result.",
  "name": "align_to_point",
  "parameters": {
    "properties": {
      "point_id": {
        "type": "STRING"
      }
    },
    "required": [
      "point_id"
    ],
    "type": "OBJECT"
  }
}

=== TOOL task_complete ===
{
  "description": "Report that the task is finished, or that it cannot be done. This ends the task.\n\nCall this exactly once. Base your report on the tool results and the latest camera\nimages. The arm stays where it is.\n\nArgs:\n    status: \"success\" if the task is done, \"failure\" if it cannot be done.\n    reason: One or two sentences on the tool results and what you see in the\n        latest images that support your report.\n\nReturns:\n    A dict {\"acknowledged\": true}.",
  "name": "task_complete",
  "parameters": {
    "properties": {
      "status": {
        "type": "STRING"
      },
      "reason": {
        "type": "STRING"
      }
    },
    "required": [
      "status",
      "reason"
    ],
    "type": "OBJECT"
  }
}

=== TASK PROMPT (first user turn) ===
Task: move the gripper so that it hovers directly above the center of the red cube's top face.
FRONT camera:
[image: front frame]
WRIST camera:
[image: wrist frame]

=== LATER USER TURNS ===
[function response]
Images taken after the arm stopped moving.
FRONT camera:
[image]
WRIST camera:
[image]
older images -> [earlier FRONT camera image removed] / [earlier WRIST camera image removed]

=== RE-PROMPT (no tool call) ===
Your last turn did not call a tool. Act only by calling tools. New images from both cameras:

=== point_at: PLAIN pointing prompts (inside the tool; target 'red cube') ===
front: Point to the center of the top face of the red cube. The answer should follow the JSON format: [{"point": [y, x], "label": <label>}, ...]. The points are in [y, x] format normalized to 0-1000. Return only objects actually present in the image. Return only the JSON.
wrist: About the camera: it is mounted on the robot's hand and moves with it. It looks straight down, parallel to the gripper's fingers, from beside the gripper, so the gripper itself is mostly out of view; part of a finger may show at the right edge of the image. The point on a surface directly below the fingertips appears at about [500, 732] in the image ([y, x], 0-1000) when the fingertips are 10 cm above that surface; when the gripper is higher above the surface, that point appears closer to the center of the image, on the same row. Point to the center of the top face of the red cube. Answer as a JSON list in the format [{"point": [y, x], "label": <label>}], with points as [y, x] normalized to 0-1000. If you cannot find it, answer [].

=== point_at / interlock MESSAGES ===
  found                      The point on the {target} was found in the {camera} image; see its mark in the next images.
  not_found                  The {target} was not found in the latest {camera} image.
  invalid_point              Not executed: that point ID is not valid for this tool (unknown, from the other camera, or found before the arm last moved); call point_at again.
  point limit (not in spec)  Not executed: the limit of 8 point_at calls for this task has been reached.
  bad camera (not in spec)   Not executed: camera must be "front" or "wrist".

=== ALIGN MESSAGES ===
  corrected                  The gripper moved sideways to above your point and is holding still.
  within_deadband            Your point is within 1 mm of the spot below the fingertips; the arm did not move.
  rejected_too_large         Your point is more than 40 mm from the spot below the fingertips; the arm did not move.
  motion_failed (no motion)  The move could not be made safely; the arm did not move.
  motion_failed (partway)    The move did not finish; the arm stopped partway.
  limit_reached              Not executed: the limit of 3 align moves for this task has been reached.
  bad point                  Not executed: the point must be two numbers from 0 to 1000; the arm did not move.
```
