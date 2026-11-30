# 스킬 개발 스타터 키트

압축을 풀고 아래 순서로 시작합니다.

0. 제안을 올릴 거라면 `one-pager-guide.md` 로 **원페이저**를 먼저 씁니다
   (`templates/one-pager-template.md` 뼈대 · 절을 바꾸거나 빼도 됩니다)
1. `skill-authoring-guide.md` 를 읽습니다 — **LLM 에게 통째로 줘도 됩니다**
2. SaaS 인지 DaaS 인지 정합니다 (가이드 1장)
3. 자기 쪽 템플릿을 복사해 `<...>` 빈칸만 채웁니다
   - SaaS → `templates/SKILL.md.saas.template`
   - DaaS → `templates/SKILL.md.daas.template`
4. 폴더를 만들어 압축하고, 사내 요청 관리에 올립니다

```
lm-<이름>/
  SKILL.md            ← 템플릿을 채운 것
  references/*.md     ← 분석 절차
  scripts/*.py        ← 실행 코드 (+ mcp_cache.py)
```

## 들어 있는 것

| 파일 | 용도 |
| --- | --- |
| `one-pager-guide.md` | 원페이저 작성법 · 제안할 때 올리는 문서 |
| `templates/one-pager-template.md` | 원페이저 뼈대 (여덟 절) |
| `skill-authoring-guide.md` | 가이드 정본 · 지켜야 할 규칙 전부 |
| `templates/SKILL.md.saas.template` | SaaS 스킬 뼈대 (MCP 도구) |
| `templates/SKILL.md.daas.template` | DaaS 스킬 뼈대 (REST + LM-API-KEY) |
| `templates/skill.yaml.template` | 사내 리포에 넣어 빌드할 때만 필요 |
| `scripts/mcp_cache.py` | SaaS 세션 캐시 · 자기 스킬 `scripts/` 에 넣습니다 |
| `flow-diagram-prompt.md` | 제출용 분석 흐름도를 만드는 프롬프트 |
| `brand-tokens.css` | 산출물이 화면이면 쓰는 브랜드 색·글꼴 |

**DaaS 를 만든다면** `daas_call.py` · `log_event.py` · `api/logging.py` 는 기존 DaaS
스킬에서 그대로 가져다 씁니다 (직접 만들지 않습니다). 가이드 7-B 절 참고.

템플릿은 빈칸인 채로도 검수 구조 검사를 통과하도록 맞춰 두었습니다.
빈칸이 **아닌** 문구는 그대로 두세요 — 검수가 그 표현을 찾습니다.
