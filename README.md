# GitLab MR 원본 기록 아카이브

원본: `lab.ssafy.com/s15-webmobile3-sub1/S15P11E102` (프로젝트 ID 1373900)
대상: `github.com/bomi-aiot/BOMI`

이 브랜치(`archive/gitlab-migration`)는 코드 브랜치와 이력을 공유하지 않는 고아 브랜치다.
원본 코드 브랜치에는 아무 파일도 추가하지 않았다.

## 구성

| 경로 | 내용 |
|---|---|
| `merge_requests/NNNN/list.json` | MR 목록 API 응답 항목 |
| `merge_requests/NNNN/detail.json` | MR 상세 API 응답 |
| `merge_requests/NNNN/discussions.json` | 모든 discussion·note (시스템 기록·스레드 답글 포함) |
| `merge_requests/NNNN/versions.json`, `versions/<id>.json` | diff 버전 목록과 버전별 상세 diff |
| `merge_requests/NNNN/approvals.json` | 승인 내역 |
| `merge_requests/NNNN/award_emoji.json`, `note_award_emoji/<note_id>.json` | MR·note 반응 |
| `merge_requests/NNNN/commits.json` | MR 커밋 목록 |
| `merge_requests/NNNN/status.json` | 엔드포인트별 수집 결과(HTTP 코드·건수·페이지) |
| `uploads/<secret>/<file>` | MR 본문·댓글이 참조한 첨부파일 |
| `meta/uploads.json` | 첨부 원본 경로 → 로컬 파일·SHA-256·크기·참조 위치 |
| `meta/sha_inventory.json` | MR이 참조한 모든 커밋 SHA와 참조 위치·복구 경로 |
| `meta/branch_plan.json` | MR별 원본 base/start/head/merge SHA ↔ 이관 브랜치·PR 재현 방식 |
| `meta/source_refs.json` | 원본 브랜치·태그 SHA, 이관 전 GitHub 브랜치 SHA |
| `meta/pr_map.json` | 원본 MR 번호 → GitHub PR 번호·URL (PR 생성 후 추가) |

## 이관 방식

- 각 MR은 `chore(infra)/gitlab-mr-NNN-base` ← `chore(infra)/gitlab-mr-NNN-head` 로 GitHub PR을 만들었다.
  head는 원본 diff head SHA, base는 원본 `start_sha`(merge-base가 원본 `base_sha`와 일치함을 확인).
- 일반 병합 MR: PR 생성 후 base 브랜치를 원본 `merge_commit_sha`로 fast-forward해 GitHub가 Merged로 인식하게 했다.
  원본 병합 커밋을 그대로 쓴다.
- squash 병합 MR: 원본 merge commit이 원본 head를 포함하지 않으므로, **트리는 원본 merge commit과 같고
  부모가 [원본 merge commit, 원본 head]인 이관 전용 커밋**(작성자 `gitlab-migration`)을 만들어 base를
  fast-forward했다. 파일 내용 차이는 없다. `branch_plan.json`의 `synthetic_merge_commit` 참고.
- 병합 없이 닫힌 MR: PR 생성 후 닫았다.
- 원본 diff가 비어 있던 MR(!2·!274·!286)은 원본 head와 같은 트리의 이관용 빈 커밋을 head로 썼다(`placeholder_commit`).
- GitLab이 큰 diff를 잘라 저장한 MR은 저장된 파일이 재현 diff에 모두 포함되는지 확인했다(`gitlab_diff_truncated`).
- 브랜치에서 닿지 않는 과거 커밋(이전 diff 버전 head, 삭제된 브랜치, 코드 댓글 위치)은 GitLab에서 SHA로 직접
  가져와 이 브랜치 커밋의 추가 부모로 연결해 GitHub에서 도달 가능하게 했다. 원본 SHA는 재작성하지 않았다.

## GitHub 표시상 차이

- PR 작성자·생성 시각은 이관 계정·이관 시점이다. 원래 작성자·시각·리뷰어·승인은 PR 본문과 JSON에 보존했다.
  GitHub 네이티브 리뷰·승인으로 옮긴 것이 아니다.
- 리뷰 댓글은 PR 본문의 접이식 영역에 원래 작성자·시각과 함께 옮겼다(note ID 마커 포함). 코드 줄 댓글도
  본문에 파일·줄·SHA를 표기했으며, GitHub의 인라인 리뷰 댓글은 아니다.
- 표시용 본문에서는 GitHub 알림·오링크를 막기 위해 `@멘션`과 `#번호` 앞에 폭 없는 공백을 넣었다. 원문은 JSON에 그대로 있다.
- squash 병합 PR의 GitHub merge commit은 위의 이관 전용 커밋이다. 원본 SHA는 PR 본문 표에 있다.
- GitHub `main`은 이관 전부터 GitHub에서 추가된 README 커밋을 포함하고 있어 그대로 두었다. 원본 GitLab `main`
  (`ba9f943`)은 GitHub `main`의 조상이다.
