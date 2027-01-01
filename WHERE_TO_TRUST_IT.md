# Where to trust it

What seven folders of measurements say about ER 2 as the decision-maker for a robot arm: what we would rely on, what needs a check around it, and what belongs in code. Everything here is from one simulated cell, one task family and mostly three to five runs per condition.

**Dependable in our runs**

| What | Evidence |
|---|---|
| Pointing at a named object, asked plainly | Within 4 mm in the front camera near the cell's center, under 0.6 mm in the wrist camera on most points ([3](3_redesign_the_cell/), [4](4_how_you_ask/), [6](6_multi_step/)) |
| Using the tools in a sensible sequence | It never used a stale or wrong-camera point ID in steps 4 to 6 |
| Reporting honestly what the tools told it | Every claim matched the truth in all 17 runs of the final harness ([4](4_how_you_ask/), [5](5_out_of_reach/), [6](6_multi_step/)) |
| Planning two goals and tracking which is done | 1 of 1 baseline run; 3 of 3 sensible replans ([6](6_multi_step/)) |

**Useful, with a check around it**

| What | Why | The check |
|---|---|---|
| Any single point | Now and then one is pulled 4–8 mm toward a visible side face, or comes back empty | Point again after every move; retry once; cap the correction |
| Front-camera points far from the center | At x = 0.90 m, outward every time, 14 mm on average | Don't decide reach from one point near the boundary |
| "Can't be done" | ER 2 believes the tool, so a wrong refusal becomes a confident, honest, wrong report | Grade the refusal as well as the claim |

**Not dependable: put it in code**

| What | Evidence | Where it went |
|---|---|---|
| Judging alignment by eye | 12 of 12 claimed success at 3–34 mm off ([2](2_er2_in_control/)); 12 of 20 correct on 30 mm misses even with a wrist camera ([3](3_redesign_the_cell/)) | Our code measures the offset |
| Writing coordinates into a function call | 28 mm error, against 1.2 mm when asked plainly ([4](4_how_you_ask/)) | `point_at` returns a point ID |
| Keeping a rule because the prompt says so | Broke a stated order 1 time in 3, and didn't mention it ([6](6_multi_step/)) | Not built yet: a permissive in the harness |

**The pattern.** ER 2 is a good sensor, a capable planner and a poor referee. Its reports are only as good as what the tools tell it: with no measurement to read, its "success" meant nothing; with numbers computed from its own biased points, two reports in step 4's first loop were wrong; in the final harness all 17 were right. So the harness supplies the measurements and the limits, ER 2 supplies the perception and the choices, and something outside both checks the result.
