# Scope note: is the dashboard/website/database/alerts part of "the project"?

You asked me to flag it if you looked like you were drifting from the actual project. Here is the honest answer.

## What the VLSID contest actually asks for

Your proposal and the organizers' emails ask for: a working RA6E2-based I-V tracer, a report in their template, and an
8-to-10-minute video. A "simple dashboard (MQTT client or Node-RED)" is listed in your own proposal's **stretch ideas**
(Section 13 of the project instructions), explicitly *after* the core levels, and only "once Level 4 works". It is not
a required deliverable, and no judging criterion mentions it.

## So is this scope creep?

A little, and I want to say so plainly rather than quietly go along with it:

* **Not creep:** an MQTT viewer is a reasonable stretch item, it directly demonstrates the report-by-exception
  claim on camera, and it took time away from nothing you needed right now (the chip work is blocked on your
  friend's side, so this was otherwise-idle time well spent).
* **Creep, if it keeps growing:** a "website" and a "database" are bigger words than this project needs. What I
  built is one SQLite file and one small local web page, on purpose, so it stays a side tool. If the next ask is
  user accounts, a cloud deployment, a mobile app, or a second day spent polishing it, that *is* drifting, and I
  will say so again then.
* **Real risk:** every hour spent here is an hour not spent on the chip file, the real sweep, and your own
  understanding, and **those are graded**, this dashboard is not. With the kit's software still at zero and the
  deadline on 21 Dec, the dashboard must stay a 10-to-15-minute feature in the demo video, not the centerpiece.

## My recommendation

Use it for exactly one thing in the video: showing the live label change and the message arriving, for about
15 seconds. Do not spend report space describing its architecture beyond one sentence ("a small local dashboard
subscribes to the same MQTT broker"). Everything else — understanding, the chip file, real data, the report,
the core video content — outranks it.
