# Judge a blink fix on the whole blink

A fix to the eyelids, or to anything else that moves through a range, is judged on every frame of the motion, not on the end pose.

**What happened.** The Hypnopet's closed lids were bare. The coat builder added a furred lid finish and showed fully closed stills, which looked right, and the reviewer accepted it. In the sprite repair the same finish was applied to every frame where the blink control was at least half closed. On the frames in the middle of a blink, where part of the eye still shows, it came out gray and stippled, worse than the lid it replaced.

**The rule.** Before accepting a fix on a moving part, look at a strip of the whole motion at delivery size: open, each in-between, closed, and back. If the fix only holds at one end, schedule it by what the camera sees in each view (here, zero visible eye pixels in that facing) and leave the in-between frames on the old master.

**Cost of skipping it.** One extra review round and a re-classified repair schedule, caught before the render. Caught after, it would have been a second repair render.
