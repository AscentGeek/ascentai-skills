# Scheduled runs per platform — where they run and what must stay on

> Copy of lm-search-volume-tracker `references/platform-schedules.md` (researched 2026-12-27). In this skill read «regular mode» as
> «monthly check» and the prompt template as this skill's `schedule-prompt-template.md`. Fix the original first when the table changes.

Basis for regular mode «Storage» and «Register the schedule». On 2026-12-27 the official docs were researched three separate times
(Claude, Codex and Antigravity agents) and compared. **Only what all three agree on is stated as fact.** If any one found "no
official source", the item is marked `[확인 안 됨]` (not confirmed). Items seen in tests carry a date.
When the docs change, fix this file first and then the table in SKILL.md.

## One-line rule

**Local-folder storage (B) and local runs need the computer on (awake) and the app running at the scheduled time, on every
platform. To run while the computer is off, use Drive storage (D) + a cloud schedule.**

## Table

| Schedule type | Runs on | App closed · computer off/asleep | Missed runs | Skill | Storage | When approval is «Always ask» |
|---|---|---|---|---|---|---|
| Claude desktop schedule — no folder | cloud [1][2] | still runs [1][2] | `[확인 안 됨]` | skills uploaded and enabled on the claude.ai account. A skill only in Mac `~/.claude/skills/` cannot be used [6] — passed the 12/24 test | connectors (Drive etc.) · Claude account files. No local folder [1][2] | waits for an answer or ends without that tool [1][2] |
| Claude desktop schedule — with a folder | this computer. Choosing a folder turns on «Require this computer» (visible when the organisation has Computer access on) [1] | runs only with the app open and the computer awake. Moving it to the cloud still needs the computer [1] | `[확인 안 됨]` | account skills `[확인 안 됨 — inferred]` | the chosen local folder [1] | same as above [1] |
| Claude desktop Code tab local schedule | this computer [4] | app running · computer awake. Runs during sleep are skipped [4] | on app start or wake, catches up only the most recent one within the last 7 days [4] | `~/.claude/skills/` [6] | local folder (or worktree) [4] | stops at the permission prompt [4] |
| Claude cloud schedule (web, formerly routines) | cloud [5] | still runs [5] | `[확인 안 됨]` | `.claude/skills/` committed to the repository [5]. Account skills `[확인 안 됨 — one study found no source]` [6] | no local folder (fresh clone each time). Connectors · pushing to the repository [5] | stops and waits on an ask rule. Connector tools the organisation set to `ask` may be skipped [5] |
| ChatGPT web schedule (Scheduled tasks) | cloud [8][10] | still runs [8] | `[확인 안 됨]` | a skill installed only on the Mac cannot be used — confirmed in the 12/24 test, matches the docs [9][13]. Workspace skills (Business · Enterprise · Edu · Healthcare) and plugin-bundled skills are possible per the docs [9][12] `[예약 실행에서 확인 안 됨]` (not tested in a scheduled run) | no local folder. Reads and writes through connected apps (Drive etc.). A schedule inside a project cannot read that project's files either [8] | paused until reviewed [8] |
| ChatGPT desktop schedule — local project (formerly Codex automations) | this computer (local project folder or worktree) [7] | needs the computer on, the ChatGPT desktop app running and the project on disk [7]. Behaviour during sleep `[확인 안 됨]` (setting: Prevent sleep while running [11]) | `[확인 안 됨]` | local skills (`.agents/skills`, `~/.agents/skills`), `$skill-name` in the prompt [7][9] | local folder (within the sandbox write scope) [7] | never asks (`approval_policy = "never"`). Actions that need approval fail [7] |
| Antigravity app local automation (`/automation`) | this computer, inside the app [14][15] | needs the computer on and connected. Prevent sleep; closing the window → Keep in menu bar [14][18]. App fully quit `[확인 안 됨 — docs say only "runs inside the app"]` | `[확인 안 됨]` | local skills (`<work folder>/.agents/skills`, `~/.gemini/config/skills`, `~/.agents/skills`) [17] | local folder (grant `write_file` in advance) [14] | does not stop — auto-denies. Record permissions with a test run beforehand [14] |
| Antigravity web cloud automation (Remote Agents) | cloud. Google AI Pro · Ultra · some business plans [14][16] | still runs [14][16] | `[확인 안 됨]` | personal skills uploaded to the repository `.agents/skills` or Plugins › Skills. Local-only skills cannot be used [16][17]. In scheduled runs `[확인 안 됨]` | GitHub · Google Drive · uploaded files. No local folder [16] | default preset does not ask (Turbo) [16]. With Request Review `[확인 안 됨]` |

## Tests (2026-12-23–28, lm-search-volume-tracker regular runs)

Claude desktop schedule (no folder = cloud) + Drive · Claude desktop schedule (folder) + local folder · ChatGPT web schedule + Drive (short
prompt failed → complete prompt passed) · ChatGPT desktop local project + local folder · Antigravity app + local folder · Antigravity app +
Drive (Google Drive plugin; still runs on this computer) — all passed. Antigravity app runs missed while the app was off were not caught up
(observed, no official source). This skill's own T7 (2026-12-28): local Claude Code, 30 sequential serp calls, cut after 12 and resumed under the same run ID — passed
(5 min 23 s, 3.0 credits). Platform schedule tests of this skill (Claude schedule · ChatGPT web · Antigravity) are still to be done by the owner.

## What it means for this skill

- **The scheduled prompt is always the complete prompt** (`schedule-prompt-template.md`). A ChatGPT web schedule has no Mac-installed
  skill (12/24 short prompt failed; 12/27 complete prompt passed the re-test). No other platform guarantees the skill either.
- **Approvals**: on every platform keep the ListeningMind and Drive connectors on «Always allow». With «Always ask», Claude waits or ends
  without the tool, ChatGPT web pauses, and local runs (ChatGPT desktop · Antigravity app) auto-deny and fail.
- **When local (B) is chosen**: say "the computer and the app must be on at that time". Catching up a missed run is documented only
  for the Claude Code tab local schedule (one run within the last 7 days).

## Sources (all read 2026-12-27)

Dates: claude.com · code.claude.com · antigravity.google show no date on the page, so the server `Last-Modified` (may be the site
deploy time) is given. OpenAI help pages' "Updated: N days ago" was converted.

| # | URL | Title · date |
|---|---|---|
| 1 | https://claude.com/docs/cowork/scheduled-tasks | Schedule recurring tasks (Cowork) · Last-Modified 2026-12-27 |
| 2 | https://support.claude.com/en/articles/13854387-schedule-recurring-tasks-in-claude-cowork | Schedule recurring tasks in Claude Cowork · lastUpdated 2026-12-15 |
| 3 | https://claude.com/docs/third-party/claude-desktop/scheduled-tasks | Scheduled tasks in Claude Desktop on 3P · Last-Modified 2026-12-27 (for 3P deployments — not used in this table) |
| 4 | https://code.claude.com/docs/en/desktop-scheduled-tasks | Schedule recurring tasks in Claude Code Desktop · Last-Modified 2026-12-26 |
| 5 | https://code.claude.com/docs/en/routines | Automate work with scheduled tasks · Last-Modified 2026-12-26 |
| 6 | https://code.claude.com/docs/en/skills | Extend Claude with skills · Last-Modified 2026-12-26 |
| 7 | https://learn.chatgpt.com/docs/automations.md (formerly developers.openai.com/codex/app/automations, 308 redirect) | Scheduled tasks · no date shown |
| 8 | https://help.openai.com/en/articles/10291617-scheduled-tasks-in-chatgpt | Scheduled tasks in ChatGPT · about 2026-12-12 |
| 9 | https://learn.chatgpt.com/docs/build-skills.md | Build skills · no date shown |
| 10 | https://learn.chatgpt.com/docs/enterprise/chatgpt-work-overview.md | ChatGPT task overview · no date shown |
| 11 | https://learn.chatgpt.com/docs/app/settings.md | ChatGPT desktop app settings · no date shown |
| 12 | https://help.openai.com/en/articles/20001066-skills-in-chatgpt | Skills in ChatGPT · about 2026-12-01 |
| 13 | https://learn.chatgpt.com/docs/enterprise/skills.md | Skill controls · no date shown |
| 14 | https://antigravity.google/docs/commands/automation | Automation command (/automation) · Last-Modified 2026-12-26 |
| 15 | https://antigravity.google/docs/sidecars | Sidecars · Last-Modified 2026-12-26 |
| 16 | https://antigravity.google/docs/remote-agents | Remote Agents · Last-Modified 2026-12-26 |
| 17 | https://antigravity.google/docs/skills | Agent skills · Last-Modified 2026-12-26 |
| 18 | https://antigravity.google/docs/settings | Settings · Last-Modified 2026-12-26 |

## Why some items are `[확인 안 됨]`

- Catching up missed runs: all three studies found an official source only for the Claude Code tab local schedule [4]. Catch-up for
  Claude-tab folder tasks appears only in the 3P doc [3].
- Account skills in a Claude cloud schedule (web): two studies confirmed via [6], one found no source. Repository-committed skills
  were confirmed by all three.
- Skills in a Claude schedule with a folder: "uses account skills" is inferred from [6]'s "Cowork sessions use account skills".
- Workspace and plugin skills in a ChatGPT web schedule: possible per the docs but not tested in a scheduled run. The scope for
  personal plans is ambiguous between documents.
- ChatGPT desktop local schedules during sleep, and the Antigravity app when fully quit: no direct sentence in the docs (inferred from
  settings pages).
