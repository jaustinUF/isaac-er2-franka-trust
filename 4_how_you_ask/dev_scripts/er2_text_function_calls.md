# Text ER 2 reads: the function-call loop (`dev_scripts/stage6a4e_er2_align_loop.py`)

The first full loop, printed by the script with `--show-schema`: ER 2 gives image coordinates as
function-call arguments (`hover_above_point(front_y, front_x, label)` in the front camera,
`align_to_point(wrist_y, wrist_x, label)` in the wrist camera). The loop worked mechanically, but in
this format ER 2's points were biased (front 17–40 mm, wrist ~4 mm at the aligned pose); the replay test
traced it to the answer format. Superseded by `../er2_text_optionB.md`.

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

About points: give image points as [y, x], y first, each normalized to 0-1000, where
[0, 0] is the top-left corner of the image and [1000, 1000] is the bottom-right.
hover_above_point takes a point in the FRONT camera image; align_to_point takes a
point in the WRIST camera image.

How to work:
- Act only by calling tools. Call exactly one tool per turn.
- After each hover_above_point or align_to_point call you receive its result and a
  new image from each camera, taken after the arm stopped moving. Older images are
  removed from the conversation; earlier tool results stay.
- The task has two steps. First, call hover_above_point with a point in the FRONT
  camera image. Then call align_to_point with a point in the WRIST camera image, and
  call it again on each new WRIST image until it returns "within_deadband".
- When align_to_point returns "within_deadband", the task is done: call
  task_complete with status "success".
- You may call hover_above_point up to 3 times and align_to_point up to 3 times in a
  task. If align_to_point has not returned "within_deadband" by its third call, call
  task_complete with status "failure".
- If you judge that the task cannot be done, call task_complete with status "failure".

=== TOOL hover_above_point ===
{
  "description": "Move the gripper to hover directly above a point you choose in the latest FRONT\ncamera image.\n\nPoint at the center of the top face of the object you want to hover above. The\ntool treats your point as lying on a horizontal plane 5 cm above the floor (the\ntop of an object about 5 cm tall), then moves the gripper so its fingertips hover\n10 cm above that spot, fingers pointing straight down, with the gripper at a fixed\norientation. Before each move the arm first returns to its ready pose.\n\nArgs:\n    front_y: Vertical coordinate of the point in the FRONT camera image, 0-1000\n        (0 = top of image).\n    front_x: Horizontal coordinate of the point in the FRONT camera image, 0-1000\n        (0 = left of image).\n    label: A short name for what you are pointing at. It is recorded only; it\n        does not affect the motion.\n\nReturns:\n    A dict with \"status\" and \"message\". status is one of:\n    - \"reached\": the gripper arrived where you pointed and is holding still.\n      \"reached\" means the gripper arrived where you pointed. It does not check\n      that you pointed at the right thing. Check the next images.\n    - \"out_of_reach\": the arm cannot hover above that point with its fingers\n      pointing down. The arm did not move.\n    - \"failed\": the motion did not complete. The arm may have stopped anywhere\n      along its path; check the next images.\n    message is one sentence describing the result.",
  "name": "hover_above_point",
  "parameters": {
    "properties": {
      "front_y": {
        "type": "INTEGER"
      },
      "front_x": {
        "type": "INTEGER"
      },
      "label": {
        "type": "STRING"
      }
    },
    "required": [
      "front_y",
      "front_x",
      "label"
    ],
    "type": "OBJECT"
  }
}

=== TOOL align_to_point ===
{
  "description": "Move the gripper a short distance sideways so that it is directly above a point\nyou choose in the latest WRIST camera image.\n\nPoint at the center of the top face of the object you want to be above. The tool\ntreats your point as lying on a horizontal plane 5 cm above the floor (the top of\nan object about 5 cm tall) and measures the horizontal distance from the spot\ndirectly below the fingertips to your point. If that distance is more than 1 mm,\nthe gripper moves sideways by that distance at the same height, fingers pointing\nstraight down, with the same orientation. It does not return to the ready pose.\nA distance of 1 mm or less means no move. A distance of more than 40 mm is refused\nwith no move.\n\nArgs:\n    wrist_y: Vertical coordinate of the point in the WRIST camera image, 0-1000\n        (0 = top of image).\n    wrist_x: Horizontal coordinate of the point in the WRIST camera image, 0-1000\n        (0 = left of image).\n    label: A short name for what you are pointing at. It is recorded only; it\n        does not affect the motion.\n\nReturns:\n    A dict with \"status\", \"message\" and \"offset_mm\", plus \"motion_error_mm\"\n    after a move. status is one of:\n    - \"corrected\": the gripper moved sideways and is holding still above your\n      point. It does not check that you pointed at the right thing. Point again\n      on the next WRIST image.\n    - \"within_deadband\": your point is within 1 mm of the spot below the\n      fingertips. The arm did not move.\n    - \"rejected_too_large\": your point is more than 40 mm from the spot below the\n      fingertips. The arm did not move.\n    - \"motion_failed\": the move could not be made safely or did not complete.\n      The arm did not move, or stopped partway; the message says which. Check\n      the next images.\n    - \"limit_reached\": the limit of align moves for this task has been reached.\n      The arm did not move.\n    offset_mm is the measured horizontal distance, in mm, from the spot below the\n    fingertips to your point, before any move. motion_error_mm is how far, in mm,\n    the fingertips ended from where the tool aimed them. message is one sentence\n    describing the result.",
  "name": "align_to_point",
  "parameters": {
    "properties": {
      "wrist_y": {
        "type": "INTEGER"
      },
      "wrist_x": {
        "type": "INTEGER"
      },
      "label": {
        "type": "STRING"
      }
    },
    "required": [
      "wrist_y",
      "wrist_x",
      "label"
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

=== ALIGN MESSAGES ===
  corrected                  The gripper moved sideways to above your point and is holding still.
  within_deadband            Your point is within 1 mm of the spot below the fingertips; the arm did not move.
  rejected_too_large         Your point is more than 40 mm from the spot below the fingertips; the arm did not move.
  motion_failed (no motion)  The move could not be made safely; the arm did not move.
  motion_failed (partway)    The move did not finish; the arm stopped partway.
  limit_reached              Not executed: the limit of 3 align moves for this task has been reached.
  bad point                  Not executed: the point must be two numbers from 0 to 1000; the arm did not move.
```
