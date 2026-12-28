# 플랫폼별 예약 실행 — 어디서 도나, 무엇이 켜져 있어야 하나

> 사본: lm-search-volume-tracker `references/platform-schedules.md`(2026-12-27 조사). 이 스킬에서는 «정기 모드»를 «월간 점검»으로,
> 예약 지시문 틀을 이 스킬의 `schedule-prompt-template.md`로 읽는다. 표를 고칠 때는 정본을 먼저 고친다.

월간 등록 «저장 위치»·«예약 등록»의 근거. 2026-12-27에 공식 문서를 세 번 따로 조사(Claude·Codex·Antigravity 에이전트)해 맞춰 봤다.
**세 조사가 모두 같은 것만 단정한다.** 한 곳이라도 "공식 근거 없음"이면 `[확인 안 됨]`으로 적는다. 시험으로 본 것은 날짜를 붙였다.
문서가 바뀌면 이 파일을 먼저 고치고 SKILL.md 표를 맞춘다.

## 규칙 한 줄

**로컬 폴더 저장(B)·로컬 실행은 어느 플랫폼이든 예약 시간에 컴퓨터가 켜져(깨어) 있고 앱이 실행 중이어야 한다.
컴퓨터가 꺼져도 돌게 하려면 드라이브 저장(D) + 클라우드 예약.**

## 표

| 예약 방식 | 도는 곳 | 앱 종료·컴퓨터 꺼짐/잠자기 | 놓친 실행 | 스킬 | 저장 | 승인이 «항상 묻기»면 |
|---|---|---|---|---|---|---|
| Claude 데스크톱 예약 — 폴더 지정 안 함 | 클라우드 [1][2] | 그래도 돈다 [1][2] | `[확인 안 됨]` | claude.ai 계정에 올려 켠 스킬. Mac `~/.claude/skills/`만 있으면 못 씀 [6] — 12/24 시험 통과 | 커넥터(드라이브 등)·Claude 계정 파일. 로컬 폴더 없음 [1][2] | 답을 기다리거나 그 도구 없이 끝난다 [1][2] |
| Claude 데스크톱 예약 — 폴더 지정 | 이 컴퓨터. 폴더를 고르면 «Require this computer»가 자동으로 켜진다(조직에 Computer access가 켜져 있을 때 보임) [1] | 앱이 열려 있고 컴퓨터가 깨어 있어야 돈다. 클라우드로 옮겨도 컴퓨터 필요 [1] | `[확인 안 됨]` | 계정 스킬 `[확인 안 됨 — 추론]` | 지정한 로컬 폴더 [1] | 위와 같음 [1] |
| Claude 데스크톱 Code 탭 로컬 예약 | 이 컴퓨터 [4] | 앱 실행·컴퓨터 깨어 있음 필요. 잠자기 중 회차는 건너뜀 [4] | 앱 시작·깨어날 때 최근 7일 중 가장 최근 1회만 따라잡는다 [4] | `~/.claude/skills/` [6] | 로컬 폴더(또는 worktree) [4] | 권한 프롬프트에서 멈춘다 [4] |
| Claude 클라우드 예약(웹, 옛 routines) | 클라우드 [5] | 그래도 돈다 [5] | `[확인 안 됨]` | 저장소에 커밋한 `.claude/skills/` [5]. 계정 스킬 `[확인 안 됨 — 조사 1곳 근거 없음]` [6] | 로컬 폴더 없음(매번 저장소 새로 복제). 커넥터·저장소 push [5] | ask 규칙에 걸리면 멈추고 기다린다. 조직이 `ask`로 정한 커넥터 도구는 그 도구 없이 진행할 수 있다 [5] |
| ChatGPT 웹 예약(Scheduled tasks) | 클라우드 [8][10] | 그래도 돈다 [8] | `[확인 안 됨]` | Mac에만 설치한 스킬은 못 씀 — 12/24 시험 확인, 문서와 일치 [9][13]. 워크스페이스 스킬(Business·Enterprise·Edu·Healthcare)·플러그인 번들 스킬은 문서상 가능 [9][12] `[예약 실행에서 확인 안 됨]` | 로컬 폴더 없음. 연결 앱(드라이브 등)으로 읽고 쓴다. 프로젝트 안 예약은 그 프로젝트 파일도 못 읽음 [8] | 검토할 때까지 일시정지 [8] |
| ChatGPT 데스크톱 예약 — 로컬 프로젝트(옛 Codex automations) | 이 컴퓨터(로컬 프로젝트 폴더 또는 worktree) [7] | 컴퓨터 켜짐·ChatGPT 데스크톱 앱 실행·프로젝트가 디스크에 있어야 돈다 [7]. 잠자기 중 동작 `[확인 안 됨]`(설정에 Prevent sleep while running [11]) | `[확인 안 됨]` | 로컬 스킬(`.agents/skills`, `~/.agents/skills`), 지시문에서 `$skill-name` [7][9] | 로컬 폴더(샌드박스 쓰기 범위 안) [7] | 묻지 않는다(`approval_policy = "never"`). 승인이 필요한 동작은 실패 [7] |
| Antigravity 앱 로컬 자동화(`/automation`) | 이 컴퓨터, 앱 안 [14][15] | 컴퓨터 켜짐·연결 필요. Prevent sleep, 창을 닫으면 Keep in menu bar [14][18]. 앱 완전 종료 시 `[확인 안 됨 — 문서는 "앱 안에서 실행"까지]` | `[확인 안 됨]` | 로컬 스킬(`<작업폴더>/.agents/skills`, `~/.gemini/config/skills`, `~/.agents/skills`) [17] | 로컬 폴더(`write_file` 권한을 미리 줘야 함) [14] | 멈추지 않고 자동 거절 — 시험 실행으로 권한을 미리 기록 [14] |
| Antigravity 웹 클라우드 자동화(Remote Agents) | 클라우드. Google AI Pro·Ultra·일부 업무 요금제 [14][16] | 그래도 돈다 [14][16] | `[확인 안 됨]` | 저장소 `.agents/skills`·Plugins › Skills에 올린 개인 스킬. 로컬에만 있으면 못 씀 [16][17]. 예약 실행에서 `[확인 안 됨]` | GitHub·Google Drive·업로드 파일. 로컬 폴더 없음 [16] | 기본 프리셋은 묻지 않음(Turbo) [16]. Request Review일 때 `[확인 안 됨]` |

## 실제 시험 (2026-12-23~28, lm-search-volume-tracker 정기 갱신)

Claude 데스크톱 예약(폴더 없음=클라우드)+드라이브 · Claude 데스크톱 예약(폴더 지정)+로컬 폴더 · ChatGPT 웹 예약+드라이브(짧은 지시문 실패 → 완결 지시문 통과) ·
ChatGPT 데스크톱 로컬 프로젝트+로컬 폴더 · Antigravity 앱+로컬 폴더 · Antigravity 앱+드라이브(Google Drive 플러그인, 실행은 이 컴퓨터) — 모두 통과.
Antigravity 앱이 꺼진 동안의 예약 시각은 따라 실행되지 않았다(관찰, 공식 근거 없음). 이 스킬의 T7(2026-12-28): 로컬 Claude Code에서 serp 30건 순차, 12건에서 끊고 같은 실행 ID로 재개 — 통과(5분 23초, 3.0크레딧). 플랫폼 예약 시험(Claude 예약·ChatGPT 웹·Antigravity)은 owner 시험 전이다.

## 이 스킬에 주는 뜻

- **예약 지시문은 항상 완결 지시문**(`schedule-prompt-template.md`). ChatGPT 웹 예약은 Mac 설치 스킬이 없다(12/24 짧은 지시문 실패, 12/27 완결 지시문 재시험 통과). 다른 플랫폼도 예약 환경에 스킬이 있다는 보장이 없다.
- **승인**: 어느 플랫폼이든 ListeningMind·드라이브 커넥터는 «항상 허용»으로 둔다. «항상 묻기»면 Claude는 대기하거나 도구 없이 끝나고, ChatGPT 웹은 일시정지하고, 로컬 실행(ChatGPT 데스크톱·Antigravity 앱)은 자동 거절·실패한다.
- **로컬(B)을 고르면**: "그 시간에 컴퓨터와 앱이 켜져 있어야 해요"라고 알린다. 놓친 회차를 따라잡는 것은 Claude Code 탭 로컬 예약(최근 7일 중 1회)만 문서로 확인됐다.

## 근거 (모두 2026-12-27 조회)

날짜: claude.com·code.claude.com·antigravity.google은 문서에 날짜가 없어 서버 `Last-Modified`(사이트 배포 시각일 수 있음)를 적었다. OpenAI 도움말은 "Updated: N days ago"를 환산했다.

| # | URL | 제목 · 날짜 |
|---|---|---|
| 1 | https://claude.com/docs/cowork/scheduled-tasks | Schedule recurring tasks (Cowork) · Last-Modified 2026-12-27 |
| 2 | https://support.claude.com/en/articles/13854387-schedule-recurring-tasks-in-claude-cowork | Schedule recurring tasks in Claude Cowork · lastUpdated 2026-12-15 |
| 3 | https://claude.com/docs/third-party/claude-desktop/scheduled-tasks | Scheduled tasks in Claude Desktop on 3P · Last-Modified 2026-12-27 (3P 배포용 — 이 표에서는 쓰지 않음) |
| 4 | https://code.claude.com/docs/en/desktop-scheduled-tasks | Schedule recurring tasks in Claude Code Desktop · Last-Modified 2026-12-26 |
| 5 | https://code.claude.com/docs/en/routines | Automate work with scheduled tasks · Last-Modified 2026-12-26 |
| 6 | https://code.claude.com/docs/en/skills | Extend Claude with skills · Last-Modified 2026-12-26 |
| 7 | https://learn.chatgpt.com/docs/automations.md (옛 developers.openai.com/codex/app/automations, 308 리다이렉트) | Scheduled tasks · 날짜 표시 없음 |
| 8 | https://help.openai.com/en/articles/10291617-scheduled-tasks-in-chatgpt | Scheduled tasks in ChatGPT · 약 2026-12-12 |
| 9 | https://learn.chatgpt.com/docs/build-skills.md | Build skills · 날짜 표시 없음 |
| 10 | https://learn.chatgpt.com/docs/enterprise/chatgpt-work-overview.md | ChatGPT task overview · 날짜 표시 없음 |
| 11 | https://learn.chatgpt.com/docs/app/settings.md | ChatGPT desktop app settings · 날짜 표시 없음 |
| 12 | https://help.openai.com/en/articles/20001066-skills-in-chatgpt | Skills in ChatGPT · 약 2026-12-01 |
| 13 | https://learn.chatgpt.com/docs/enterprise/skills.md | Skill controls · 날짜 표시 없음 |
| 14 | https://antigravity.google/docs/commands/automation | Automation command (/automation) · Last-Modified 2026-12-26 |
| 15 | https://antigravity.google/docs/sidecars | Sidecars · Last-Modified 2026-12-26 |
| 16 | https://antigravity.google/docs/remote-agents | Remote Agents · Last-Modified 2026-12-26 |
| 17 | https://antigravity.google/docs/skills | Agent skills · Last-Modified 2026-12-26 |
| 18 | https://antigravity.google/docs/settings | Settings · Last-Modified 2026-12-26 |

## `[확인 안 됨]`으로 둔 까닭

- 놓친 실행 따라잡기: 세 조사 모두 Claude Code 탭 로컬 예약 [4] 밖에는 공식 근거를 찾지 못했다. Claude 탭 폴더 작업의 따라잡기는 3P 문서 [3]에만 있다.
- Claude 클라우드 예약(웹)의 계정 스킬: 두 조사는 [6]으로 확인, 한 조사는 "근거 없음". 저장소 커밋 스킬은 셋 다 확인.
- Claude 폴더 지정 예약의 스킬: 계정 스킬을 쓴다는 것은 [6]의 "Cowork 세션은 계정 스킬"에서 미룬 추론.
- ChatGPT 웹 예약의 워크스페이스·플러그인 스킬: 문서상 가능하나 예약 실행으로 시험하지 않았다. 개인 요금제 범위도 문서끼리 모호.
- ChatGPT 데스크톱 로컬 예약의 잠자기 중 동작, Antigravity 앱 완전 종료 시 동작: 문서에 직접 문장이 없다(설정 안내로 미룬 추론).
