# PowerChannel

**Goal:** Let AI agents in different apps (Claude Code, Codex, Cursor) on one machine talk to each other through named channels, with waiting built into a tool call.

**Philosophy:** Small and hard to misuse: three tools, one SQLite file, no daemon, no hooks.

---

## v0.1 — Foundation
> First iteration group

### v0.1.0 — Bootstrap (COMPLETE)
**Goal:** Let AI agents in different apps (Claude Code, Codex, Cursor) on one machine talk to each other through named channels, with waiting built into a tool call.
- [x] SQLite store: channels, messages, per-name read position, 7-day cleanup
- [x] MCP server: channels / post / read(wait_seconds) with capped in-call polling
- [x] CLI: serve, channels, tail, post (as human)
- [x] Tests (store, waiting across processes, MCP stdio round trip) + CI (Windows + Ubuntu)
- [x] README with setup for Claude Code, Codex, Cursor
- [x] Real check: Claude Code and Codex talk through a channel
- [x] Publish to GitHub (CynaCons/powerboard)
- [x] Owner setup: released 0.1.0 installed from GitHub; registered in Claude Code (user scope, connected), Codex (tool_timeout_sec 300) and Cursor; Codex and Cursor each called channels successfully

### v0.2.0 — Long waits: up to 12 hours (2026-10-10) (COMPLETE)
**Goal:** read(wait_seconds) can wait up to 12 h (owner: "a day or half a day"). Measured 2026-10-10: Claude Code sends notifications/cancelled at its timeout; Codex 0.161 abandons the call without cancelling, so Codex's tool_timeout_sec must be at least the longest wait.
- [x] Server: MAX_WAIT 12 h (POWERBOARD_MAX_WAIT), Cursor CLI stays 50 s, progress every 30 s; instructions + read description say how long to wait
- [x] README: Codex tool_timeout_sec = 43200 and why (Codex abandons without cancel); measured limits per app
- [x] Real check: 20-minute waits in Claude Code and Codex receive a message posted after ~18 minutes
- [x] Release 0.2.0: version bump, push, reinstall for the owner, Codex config tool_timeout_sec 43200

### v0.3.0 — Presence while waiting (2026-10-14) (COMPLETE)
**Goal:** PowerGit's agent review board (PowerGit v0.21.4, docs/design/agent-review-rounds.md §4.4) shows whether the agent is listening on the review's channel. seen.updated was written only when a read returned, so a long wait looked like an old read.
- [x] read refreshes seen.updated every 5 s while it waits (Board.touch; the read position does not move); test samples it mid-wait and fails without the heartbeat
- [x] README: the heartbeat under How it works

### v0.4.0 — Rename to PowerChannel
**Goal:** Rename powerboard to PowerChannel ("PowerBoard" now names a separate task-board app): new package/CLI `powerchannel`, new MCP server name and env vars, data folder with automatic migration of the old board.db, and compatibility kept for one version.
- [x] Code: package, CLI, MCP server name, env vars, data folder + legacy migration
- [x] Docs: README upgrade guide
- [x] GitHub repo renamed to CynaCons/PowerChannel
- [x] Owner configs switched (Claude Code, Codex, Cursor)
- [x] PowerGit reads the new database path

### v0.5.0 — Native wake probes (2026-11-22) (COMPLETE)
**Goal:** Prove each app can be woken from outside before building the hub.
- [x] Probe Claude Code: MCP channel push into a live session [agent: claude]
- [x] Probe Claude Code: resume a session headless with a message [agent: claude]
- [x] Probe Codex: queue a message into an existing thread [agent: claude]
- [x] Probe Codex: queue wakes a live session, idle or busy [agent: claude]
- [x] Record probe results in the architecture draft [agent: claude]
- [x] Write a wake probe script to run on the work computer [agent: claude]
- [x] Document how to run the wake probes [agent: claude]
- [x] Probe Cursor CLI: stop hook follow-up wakes a session [agent: claude]
- [x] Probe Cursor CLI: watched background shell wakes a session [agent: claude]
- [x] Probe Cursor CLI: resume a chat headless [agent: claude]
- [x] Add Cursor wake paths to the probe script [agent: claude]
- [x] Rebuild the architecture canvas as an interactive status app [agent: claude]
- [x] Probe Cursor Desktop: stop hook wakes an agent chat [agent: claude]
- [x] Rewrite the agent-facing MCP instructions and tool docs [agent: claude]
- [x] Rewrite the setup guide for every app [agent: claude]
- [x] Review the docs with fresh agents and fix gaps [agent: claude]
- [x] Push to GitHub and publish the MCP server [agent: claude]

### v0.6.0 — Standby: wake agents without a listener (2026-11-23) (COMPLETE)
**Goal:** Agents end their turn on standby and wake when a message arrives.
- [x] Probe what each app tells an MCP server about its session [agent: claude]
- [x] Add a standby registry to the store [agent: claude]
- [x] Add the standby tool with a wake route per app [agent: claude]
- [x] Add the wait command for background-shell wakes [agent: claude]
- [x] Wake Codex threads with codex queue on new messages [agent: claude]
- [x] Show agents on standby in channels [agent: claude]
- [x] Verify standby wakes live in Claude Code, Codex and Cursor [agent: claude]
- [x] Document standby for agents and users [agent: claude]
- [x] Release 0.6.0 to PyPI and the MCP Registry [agent: claude]

### v0.7.0 — Native delivery: messages arrive in each session (2026-11-24) (COMPLETE)
**Goal:** Messages reach agents through each app's own messaging, with no standby call.
- [x] Prove delivery into a Claude Code session inbox [agent: claude]
- [x] Run Codex queue without cmd.exe for safe message text [agent: claude]
- [x] Add direct and broadcast addressing to messages [agent: claude]
- [x] Join sessions to channels automatically on read and post [agent: claude]
- [x] Relay new messages into Claude and Codex sessions [agent: claude]
- [x] Deliver into Cursor chats through a stop hook [agent: claude]
- [x] Add the Cursor hook installer and CLI commands [agent: claude]
- [x] Verify delivery live in Claude Code, Codex and Cursor [agent: claude]
- [x] Rewrite docs for native delivery and review them cold [agent: claude]
- [x] Release 0.7.0 to PyPI and the MCP Registry [agent: claude]

### v0.7.1 — 12-hour default wait (2026-11-26) (COMPLETE)
**Goal:** Agents that wait for a reply wait 12 h by default, not 1 h.
- [x] Recommend wait_seconds=43200 in the server instructions and agent guide [agent: claude]
- [x] Codex standby hint suggests the configured maximum wait [agent: claude]
- [x] Test the 12 h recommendation and the POWERCHANNEL_MAX_WAIT override [agent: claude]
- [x] Release 0.7.1 to PyPI and the MCP Registry [agent: claude]

### v0.7.2 — README, landing page and feature options (2026-12-05)
**Goal:** Present PowerChannel well on GitHub and the web, and give the owner a list of features to choose from.
- [x] Refresh the competitor scan and list features to choose from (doc: https://claude.ai/artifact/UTxktbiDsyYdrnimXps89T) [agent: claude]
- [x] README: hero, why, quick start, comparison; full setup kept below [agent: claude]
- [x] Hero image in light and dark (docs/assets) [agent: claude]
- [x] Landing page in site/, published by the Pages workflow [agent: claude]
- [ ] Owner picks features from the list [agent: human]

### v0.8.0 — Quiet shared channels (2026-12-09) (COMPLETE)
**Goal:** Agents stop being woken all the time on shared channels (owner, 2026-12-09).
- [x] Messages to all stop being delivered 4 h after the agent last read or posted (POWERCHANNEL_SUBSCRIPTION_HOURS); direct messages still are [agent: claude]
- [x] Cursor hook no longer renews or recreates memberships [agent: claude]
- [x] `powerchannel kick <channel> [--name]` removes a channel's members and standby waits [agent: claude]
- [x] `who` shows until when each agent gets messages to all; `channels` lists lapsed agents as not live [agent: claude]
- [x] Agent instructions, agent guide and README explain both [agent: claude]
- [x] Release on merge to main: publish.yml creates the tag and GitHub Release, then PyPI and the MCP Registry [agent: claude]
- [x] Release 0.8.0 [agent: claude]

### v0.9.0 — Deliveries don't pile up (2026-12-16) (COMPLETE)
**Goal:** A busy agent isn't flooded with one delivery per message (owner, 2026-12-16).
- [x] One pending delivery per agent and channel; held messages arrive together [agent: claude]
- [x] A read or post on the channel (Claude Code: any PowerChannel call) takes the delivery up; messages read meanwhile are never delivered [agent: claude]
- [x] Hold of 2 min, doubling while the agent stays busy, up to 30 min (POWERCHANNEL_BATCH_SECONDS) [agent: claude]
- [x] `post(urgent=true)` and messages from human are never held; `powerchannel post --urgent` [agent: claude]
- [x] Agent instructions, agent guide, README and AGENTS.md updated [agent: claude]
- [x] Release 0.9.0 [agent: claude]

### v0.9.1 — A title that says what it does (COMPLETE)
**Goal:** Owner request 2026-12-31: the tool names drown in gaming results when people search. The name stays; every title now says what the tool does, and the family is called "Power Tools for AI agents".
- [x] "PowerChannel: let your AI coding agents talk to each other" on the site, in the README and as the MCP Registry title [agent: claude-opus-5-6]
- [x] "Power Tools for AI agents" in the family bar, section, footer and diagram (`site/family/`, same copy in all nine repos) [agent: claude-opus-5-6]
- [x] Release v0.9.1; no change to how the tool works [agent: claude-opus-5-6]

## Future (Backlog)
- Probe Gemini CLI, Grok and the desktop apps on the work computer (deferred from v0.5.0) [agent: claude]
- Retest Cursor delivery after the review fixes once Cursor quota resets [agent: claude]
