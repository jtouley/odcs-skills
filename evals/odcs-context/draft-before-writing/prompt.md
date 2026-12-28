---
tags: [odcs]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

We're putting a chatbot on top of our bike dock data and I'd like docks.odcs.yaml to guide it. I'm the data owner, so ask me anything you need. To save a round: city staff will use it, to ask how many docks are free or broken right now and which docks break most. It writes Postgres. It should never call a dock broken just because the sensor lost contact, and it shouldn't answer anything about individual riders.

Input files: docks.odcs.yaml
