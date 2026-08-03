#!/usr/bin/env bash

compose() {
  docker compose --env-file "$BOMI_ENV_FILE" -f "$BOMI_COMPOSE_FILE" "$@"
}

deploy_log() {
  printf '[deploy] %s\n' "$*"
}

deploy_fail() {
  printf '[deploy] ERROR: %s\n' "$*" >&2
  exit 1
}

read_env_value() {
  local key="$1"
  awk -F= -v key="$key" '$1 == key { sub(/^[^=]*=/, ""); print; exit }' "$BOMI_ENV_FILE"
}

set_env_value() {
  local key="$1" value="$2" temporary_file
  temporary_file="$(mktemp "${BOMI_ENV_FILE}.tmp.XXXXXX")"
  chmod 600 "$temporary_file"
  awk -F= -v key="$key" -v value="$value" '
    BEGIN { updated = 0 }
    $1 == key { print key "=" value; updated = 1; next }
    { print }
    END { if (!updated) print key "=" value }
  ' "$BOMI_ENV_FILE" > "$temporary_file"
  mv "$temporary_file" "$BOMI_ENV_FILE"
}

verify_release_commit() {
  local release_branch="$1" head_commit release_commit
  head_commit="$(git rev-parse HEAD)"
  release_commit="$(git rev-parse "refs/remotes/origin/$release_branch")" \
    || deploy_fail "origin/$release_branch is not available"
  [[ "$head_commit" == "$release_commit" ]] \
    || deploy_fail "HEAD is not the latest origin/$release_branch commit"
}

initialize_deploy() {
  command -v git >/dev/null 2>&1 || deploy_fail 'git is not installed'
  command -v docker >/dev/null 2>&1 || deploy_fail 'docker is not installed'
  command -v curl >/dev/null 2>&1 || deploy_fail 'curl is not installed'
  [[ -d "$BOMI_SOURCE_DIR/.git" ]] || deploy_fail "Git repository not found: $BOMI_SOURCE_DIR"
  [[ -r "$BOMI_ENV_FILE" ]] || deploy_fail "Environment file not readable: $BOMI_ENV_FILE"
  cd "$BOMI_SOURCE_DIR"
  [[ -z "$(git status --porcelain)" ]] || deploy_fail 'Git working tree is not clean'
  BOMI_COMPOSE_FILE="$BOMI_SOURCE_DIR/infra/compose.prod.yml"
  [[ -r "$BOMI_COMPOSE_FILE" ]] || deploy_fail "Compose file not readable: $BOMI_COMPOSE_FILE"
  GIT_SHA="$(git rev-parse --short=12 HEAD)"
  BOMI_DOMAIN="$(read_env_value BOMI_DOMAIN)"
  [[ -n "$BOMI_DOMAIN" ]] || deploy_fail 'BOMI_DOMAIN is missing'
}

# 호스트 디렉터리 경로여야 하는 환경변수를 검증한다. (S15P11E102-218)
#
# 왜 필요한가
#   QDRANT_DATA_DIR 에 Qdrant Cloud URL 이 들어간 채로 배포가 돌았다. compose 의
#   볼륨 짧은 문법은 콜론으로 필드를 쪼개므로 "https://host:/qdrant/storage" 의 첫
#   조각이 'https' 가 되고, Compose 는 그것을 '이름 있는 볼륨'으로 해석한다.
#   그래서 나온 오류가 이것이다.
#
#     service "qdrant" refers to undefined volume https: invalid compose project
#
#   이 메시지로는 원인을 알 수 없다. QDRANT_DATA_DIR 이 언급되지도 않는다.
#   변수 이름이 '어디에 데이터를 두는가'인데 '어디에 Qdrant 가 있는가'로 읽힐 수
#   있다는 것이 실제 문제였고, 그 오해는 다음 사람도 한 번 더 한다.
require_absolute_path() {
  local key="$1" value
  value="$(read_env_value "$key")"
  [[ -n "$value" ]] || deploy_fail "$key is missing from $BOMI_ENV_FILE"
  if [[ "$value" != /* ]]; then
    deploy_fail "$key must be an absolute host directory path, not '$value'.
    이 변수는 '컨테이너의 데이터를 호스트의 어디에 둘 것인가'입니다.
    'Qdrant 서버가 어디에 있는가'가 아닙니다 — 그것은 QDRANT_HOST 입니다.
    예: $key=/home/ubuntu/bomi/data/qdrant"
  fi
}

verify_container_health() {
  local container="$1" health
  health="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$container")"
  [[ "$health" == healthy ]] || deploy_fail "$container is not healthy (state: $health)"
}
