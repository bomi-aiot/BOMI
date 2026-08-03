#!/usr/bin/env bash
set -Eeuo pipefail

readonly BOMI_SOURCE_DIR="${BOMI_SOURCE_DIR:-$(git rev-parse --show-toplevel)}"
readonly BOMI_ENV_FILE="${BOMI_ENV_FILE:-/home/ubuntu/bomi/secrets/production.env}"
readonly BOMI_RELEASE_BRANCH="${BOMI_RELEASE_BRANCH:-be-main}"
source "$BOMI_SOURCE_DIR/scripts/deploy/deploy-common.sh"

initialize_deploy
verify_release_commit "$BOMI_RELEASE_BRANCH"
deploy_log "Deploying Backend commit $GIT_SHA from $BOMI_RELEASE_BRANCH"
set_env_value BACKEND_IMAGE_TAG "$GIT_SHA"
# compose config 보다 먼저 본다. 여기서 잡으면 변수 이름이 들어간 메시지가 나오고,
# compose 에 맡기면 "undefined volume https" 같은 원인 불명 오류가 나온다.
require_absolute_path POSTGRES_DATA_DIR
require_absolute_path QDRANT_DATA_DIR
compose config --quiet
compose up -d --wait --wait-timeout 60 postgres
compose build backend
compose up -d --wait --wait-timeout 120 backend
verify_container_health bomi-postgres
# Qdrant 는 backend 의 depends_on 으로 함께 뜬다(compose up 이 의존성을 시작한다).
# 그래도 여기서 따로 확인한다 — 확인하지 않으면 Qdrant 가 불건강할 때 "backend 가
# healthy 가 되지 않았다"로만 실패하고, 원인이 색인 서버라는 사실이 로그에 없다.
verify_container_health bomi-qdrant
verify_container_health bomi-backend
curl --fail --silent --show-error --retry 5 --retry-delay 2 \
  "https://$BOMI_DOMAIN/api/health" >/dev/null
deploy_log "Backend deployment completed successfully: $GIT_SHA"
