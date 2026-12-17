#!/bin/sh
# Usage: lab-management-system-django.sh <DOCKER_USERNAME> <DOCKER_PASSWORD> [VERSION]
#
# 由 .github/workflows/ci.yml 的 deploy job 远程调用:
#   ssh deploy@vps -- cd /home/deploy/lab-management-system-django
#                    && sh lab-management-system-django.sh $DOCKER_USERNAME $DOCKER_PASSWORD $VERSION
#
# VERSION 默认是 latest。tag-based deploy 时显式传 tag 名（v0.1.x-YYYYMMDD）。
# CI 同时 push :latest + :<tag> 两份镜像,回滚只要手动指定旧 tag 再跑一次本脚本。
#
# 与姊妹仓 saas-identity-platform-django.sh 的差异:
#   - lab 家族：端口 X17 段 5213（host=container），域名 lab-django.xiangru.uk
#   - saas OAuth 九键（LAB_SAAS_*，直连 saas IdP）；CORS key 是 LAB_CORS_ALLOWED_ORIGINS
#   - settings 十八键 fail-fast（DJANGO_* 3 + DATABASE_URL + JWT 4 + LAB_SAAS_* 9 +
#     LAB_CORS_ALLOWED_ORIGINS），缺一容器启动即崩
#   - models 全 managed=False（DB-First，schema 归 shared drizzle SSOT）→ 无 migrate 环节
#
# 前置: deploy 用户需在 docker 组中(sudo usermod -aG docker deploy)。
#        django.env 必须由本脚本首启自举生成。

set -eu

USERNAME="${1:-}"
PASSWORD="${2:-}"
VERSION="${3:-latest}"
IMAGE="${USERNAME}/lab-management-system-django:${VERSION}"
BASE="/home/deploy/lab-management-system-django"
CONTAINER_NAME="lab-management-system-django"

NGINX_DOMAIN="${NGINX_DOMAIN:-lab-django.xiangru.uk}"
NGINX_CERT_BASENAME="${NGINX_CERT_BASENAME:-xiangru-uk}"

if [ -z "$USERNAME" ] || [ -z "$PASSWORD" ]; then
  echo "Usage: $0 <DOCKER_USERNAME> <DOCKER_PASSWORD> [VERSION]" >&2
  exit 2
fi

# fail-fast（ADR-0019 同族纪律：prod 身份字段禁兜底——settings 缺任一键
# gunicorn 启动即 RuntimeError，容器起不来探针必红；这里提前到 SSH 期显式报错）
if [ -z "${DJANGO_SECRET_KEY:-}" ] || [ -z "${DATABASE_URL:-}" ] || [ -z "${JWT_SIGNING_KEY:-}" ]; then
  echo "ERROR: DJANGO_SECRET_KEY / DATABASE_URL / JWT_SIGNING_KEY secrets required" >&2
  exit 1
fi

# django.env 自举保护: 缺失时从 SSH env 透传的 secrets 生成（key 集合 = settings
# 全集 = .env.example 十八键）; 首启一次性，后续 deploy 只走存量补键段。
if [ ! -f "$BASE/django.env" ]; then
  echo "→ bootstrapping $BASE/django.env from SSH env secrets"
  umask 077
  {
    printf 'DJANGO_SECRET_KEY=%s\n' "$DJANGO_SECRET_KEY"
    printf 'DJANGO_DEBUG=false\n'
    printf 'DJANGO_ALLOWED_HOSTS=%s,127.0.0.1\n' "$NGINX_DOMAIN"
    printf 'DATABASE_URL=%s\n' "$DATABASE_URL"
    printf 'JWT_SIGNING_KEY=%s\n' "$JWT_SIGNING_KEY"
    printf 'JWT_ISSUER=lab-management-system\n'
    printf 'JWT_TTL_SECONDS=3600\n'
    printf 'JWT_REFRESH_TTL_SECONDS=604800\n'
    # saas IdP 直连（saas-django 尚无 IdP 面，先指 saas-kotlin 全量 IdP——
    # lab-kotlin prod 同款；saas-django IdP 面落位后翻回同栈）
    printf 'LAB_SAAS_BASE_URL=https://saas-kotlin.xiangru.uk\n'
    printf 'LAB_SSO_LOGIN_URL=https://saas-kotlin.xiangru.uk\n'
    printf 'LAB_SAAS_CLIENT_ID=lab-management\n'
    printf 'LAB_SAAS_CLIENT_SECRET=%s\n' "$LAB_SAAS_CLIENT_SECRET"
    printf 'LAB_SAAS_DEFAULT_TENANT_ID=00000000-0000-0000-0000-000000000001\n'
    printf 'LAB_SSO_CALLBACK_REDIRECT=https://%s/login\n' "$NGINX_DOMAIN"
    printf 'LAB_SAAS_SERVICE_USER=%s\n' "${LAB_SAAS_SERVICE_USER:-alice}"
    printf 'LAB_SAAS_SERVICE_PASSWORD=%s\n' "${LAB_SAAS_SERVICE_PASSWORD:-dev123456}"
    printf 'LAB_SAAS_SERVICE_CLIENT_ID=lab-management\n'
    # prod 正典 7 origin（lab-fastapi deploy 同值形状：本域 + lab 四前端 +
    # lab-flutter + saas-react 登录页）
    printf 'LAB_CORS_ALLOWED_ORIGINS=https://%s,https://lab-vue.xiangru.uk,https://lab-react.xiangru.uk,https://lab-nextjs.xiangru.uk,https://saas-react.xiangru.uk,https://lab-angular.xiangru.uk,https://lab-flutter.xiangru.uk\n' "$NGINX_DOMAIN"
  } > "$BASE/django.env"
  chown deploy:deploy "$BASE/django.env" 2>/dev/null || true
  chmod 600 "$BASE/django.env"
fi
if ! grep -q '^DATABASE_URL=' "$BASE/django.env"; then
  echo "ERROR: $BASE/django.env has no DATABASE_URL line" >&2
  exit 1
fi

# 【JWT_SIGNING_KEY 双源 reconcile（2026-12-17 家族密钥单值收口波）】
# 家族契约：JWT 签名密钥全家族单值，真源 = nextjs lab.env（rules v0.1.6 /
# springboot v0.1.60 / aspnetcore v0.2.43 同款 by-construction）。本仓签发密钥
# 若与家族真源不同值，持本仓 token 的消费方（SSO 回跳链 / 浏览器直连扩展面）
# 验签必 401。修法：每次 deploy 强制读 nextjs lab.env 真值改写本仓 env-file
# （容器随后重建即生效；改值后本仓签发的历史 token 全失效，用户重登一次）。
# nextjs lab.env 缺失 = fail fast，禁猜测兜底（ADR-0019）。
# 注：JWT_ISSUER 已随家族正典对齐（2026-12-17 人裁 A 案：django 跟随家族正典
# lab-management-system，废弃原 bootstrap 分叉值 lab-management-django）——
# 密钥单值收口波 live 实证：django 签发 token 因 iss 分叉被 rules issuer 校验拒 401。
NEXTJS_LAB_ENV=/home/deploy/lab-management-system-nextjs/lab.env
if [ ! -f "$NEXTJS_LAB_ENV" ] || ! grep -q '^LAB_JWT_SECRET=..*' "$NEXTJS_LAB_ENV"; then
  echo "ERROR: $NEXTJS_LAB_ENV missing or has no LAB_JWT_SECRET line (家族签发真源; reconcile 禁兜底)" >&2
  exit 1
fi
NEXTJS_JWT_SECRET=$(grep '^LAB_JWT_SECRET=' "$NEXTJS_LAB_ENV" | head -1 | cut -d= -f2-)
LOCAL_JWT_SECRET=$(grep '^JWT_SIGNING_KEY=' "$BASE/django.env" | head -1 | cut -d= -f2-)
if [ "$LOCAL_JWT_SECRET" != "$NEXTJS_JWT_SECRET" ]; then
  echo "→ reconcile JWT_SIGNING_KEY: django.env → nextjs lab.env 真值（签发/验签同源 by construction）"
  umask 077
  if grep -q '^JWT_SIGNING_KEY=' "$BASE/django.env"; then
    sed -i "s#^JWT_SIGNING_KEY=.*#JWT_SIGNING_KEY=${NEXTJS_JWT_SECRET}#" "$BASE/django.env"
  else
    printf 'JWT_SIGNING_KEY=%s\n' "$NEXTJS_JWT_SECRET" >> "$BASE/django.env"
  fi
else
  echo "→ JWT_SIGNING_KEY 已与 nextjs lab.env 同值（reconcile no-op）"
fi

# 【JWT_ISSUER 家族正典 reconcile（2026-12-17 人裁 A 案：django 跟随家族正典）】
# 家族正典 issuer = lab-management-system（rules 验签侧 LAB_JWT_ISSUER 真值）。
# 本仓原 bootstrap 分叉值 lab-management-django 已废弃；存量 env-file 里的旧值
# 在此强制改写（容器随后重建即生效；改 issuer 后本仓签发的历史 token 全失效，
# 用户重登一次）。
CANONICAL_JWT_ISSUER=lab-management-system
LOCAL_JWT_ISSUER=$(grep '^JWT_ISSUER=' "$BASE/django.env" | head -1 | cut -d= -f2-)
if [ "$LOCAL_JWT_ISSUER" != "$CANONICAL_JWT_ISSUER" ]; then
  echo "→ reconcile JWT_ISSUER: django.env '$LOCAL_JWT_ISSUER' → 家族正典 '$CANONICAL_JWT_ISSUER'"
  umask 077
  if grep -q '^JWT_ISSUER=' "$BASE/django.env"; then
    sed -i "s#^JWT_ISSUER=.*#JWT_ISSUER=${CANONICAL_JWT_ISSUER}#" "$BASE/django.env"
  else
    printf 'JWT_ISSUER=%s\n' "$CANONICAL_JWT_ISSUER" >> "$BASE/django.env"
  fi
else
  echo "→ JWT_ISSUER 已为家族正典 $CANONICAL_JWT_ISSUER（reconcile no-op）"
fi

# nginx vhost 重渲染（每次 deploy 都跑,ADR-0018:容器端口变了 vhost 必须跟）。
# 模板每次都从 master 拉最新 —— VPS 本地老模板会渲染出老端口全家族 502（2026-09-03 事故）。
NGINX_SITES_AVAILABLE="/etc/nginx/sites-available"
NGINX_SITES_ENABLED="/etc/nginx/sites-enabled"
NGINX_VHOST_FILE="${NGINX_SITES_AVAILABLE}/${NGINX_DOMAIN}"
NGINX_VHOST_LINK="${NGINX_SITES_ENABLED}/${NGINX_DOMAIN}"
NGINX_TEMPLATE="${BASE}/nginx-vps.conf.example"

echo "→ fetching nginx-vps.conf.example template (always fresh from master)"
curl -fsSL "https://raw.githubusercontent.com/zcqiand/lab-management-system-django/refs/heads/master/deploy/nginx-vps.conf.example" -o "${NGINX_TEMPLATE}"

# 渲染到临时文件 —— sed 顺序：cert 归一化规则必须排在 <domain>/YOUR_DOMAIN 通配之前
# （先替换 <domain> 会把 cert 路径占位符一并吃掉,2026-09-03 事故根因）。
TMP_VHOST="$(mktemp -t vpstpl.XXXXXX)"
sed \
  -e "s|/etc/nginx/ssl/<domain>\.crt|/etc/nginx/ssl/${NGINX_CERT_BASENAME}.cert|g" \
  -e "s|/etc/nginx/ssl/<domain>\.cert|/etc/nginx/ssl/${NGINX_CERT_BASENAME}.cert|g" \
  -e "s|/etc/nginx/ssl/<domain>\.key|/etc/nginx/ssl/${NGINX_CERT_BASENAME}.key|g" \
  -e "s|/etc/nginx/ssl/your-cert\.crt|/etc/nginx/ssl/${NGINX_CERT_BASENAME}.cert|g" \
  -e "s|/etc/nginx/ssl/your-cert\.cert|/etc/nginx/ssl/${NGINX_CERT_BASENAME}.cert|g" \
  -e "s|/etc/nginx/ssl/your-cert\.key|/etc/nginx/ssl/${NGINX_CERT_BASENAME}.key|g" \
  -e "s|<domain>|${NGINX_DOMAIN}|g" \
  -e "s|lab\.YOUR_DOMAIN|${NGINX_DOMAIN}|g" \
  -e "s|saas\.YOUR_DOMAIN|${NGINX_DOMAIN}|g" \
  "${NGINX_TEMPLATE}" > "${TMP_VHOST}"

if [ -e "${NGINX_VHOST_FILE}" ] && diff -q "${TMP_VHOST}" "${NGINX_VHOST_FILE}" >/dev/null 2>&1; then
  echo "→ nginx vhost ${NGINX_VHOST_FILE} unchanged, skip"
  rm -f "${TMP_VHOST}"
else
  echo "→ rendering nginx vhost ${NGINX_VHOST_FILE} (domain=${NGINX_DOMAIN} cert=${NGINX_CERT_BASENAME})"
  if [ -w "${NGINX_SITES_AVAILABLE}" ]; then
    cp "${TMP_VHOST}" "${NGINX_VHOST_FILE}"
  else
    sudo cp "${TMP_VHOST}" "${NGINX_VHOST_FILE}" \
      || { echo "ERROR: sudo cp ${NGINX_VHOST_FILE} failed"; rm -f "${TMP_VHOST}"; exit 1; }
  fi
  if [ -w "${NGINX_SITES_ENABLED}" ]; then
    ln -sf "${NGINX_VHOST_FILE}" "${NGINX_VHOST_LINK}"
  else
    sudo ln -sf "${NGINX_VHOST_FILE}" "${NGINX_VHOST_LINK}" \
      || { echo "ERROR: sudo ln ${NGINX_VHOST_LINK} failed"; rm -f "${TMP_VHOST}"; exit 1; }
  fi
  rm -f "${TMP_VHOST}"
  echo "→ nginx -t"
  sudo nginx -t
  echo "→ systemctl reload nginx"
  sudo systemctl reload nginx
  echo "✓ nginx reloaded"
fi

# 存量 env-file 补键：逐 key append-if-missing 到 django.env 全集
# (显式写值,漂移在 deploy 期暴露)。
if [ -f "$BASE/django.env" ]; then
  append_if_missing() {
    key="$1"; val="$2"
    if ! grep -q "^${key}=" "$BASE/django.env"; then
      echo "→ append ${key} to existing $BASE/django.env"
      umask 077
      printf '%s=%s\n' "$key" "$val" >> "$BASE/django.env"
    fi
  }
  append_if_missing DJANGO_DEBUG 'false'
  append_if_missing JWT_ISSUER 'lab-management-system'
  append_if_missing JWT_TTL_SECONDS '3600'
  append_if_missing JWT_REFRESH_TTL_SECONDS '604800'
  append_if_missing LAB_SAAS_BASE_URL 'https://saas-kotlin.xiangru.uk'
  append_if_missing LAB_SSO_LOGIN_URL 'https://saas-kotlin.xiangru.uk'
  append_if_missing LAB_SAAS_CLIENT_ID 'lab-management'
  append_if_missing LAB_SAAS_DEFAULT_TENANT_ID '00000000-0000-0000-0000-000000000001'
  append_if_missing LAB_SAAS_SERVICE_CLIENT_ID 'lab-management'

  # 密钥类双模 append：缺 key 追加；key 在但值为空/CHANGE_ME 也覆盖
  # （bootstrap 残留占位会让 gunicorn 启动即 RuntimeError，容器起来即坏。
  # 空值与占位值都必须 reconcile。）
  upsert_if_placeholder() {
    key="$1"; val="$2"
    if ! grep -q "^${key}=..*" "$BASE/django.env" \
       || grep -q "^${key}=$" "$BASE/django.env" \
       || grep -q "^${key}=CHANGE_ME$" "$BASE/django.env"; then
      echo "→ upsert ${key} to existing $BASE/django.env"
      sed -i "s#^${key}=.*#${key}=${val}#" "$BASE/django.env"
    fi
  }
  upsert_if_placeholder DJANGO_SECRET_KEY "$DJANGO_SECRET_KEY"
  upsert_if_placeholder DATABASE_URL "$DATABASE_URL"
  upsert_if_placeholder JWT_SIGNING_KEY "$JWT_SIGNING_KEY"
  upsert_if_placeholder LAB_SAAS_CLIENT_SECRET "$LAB_SAAS_CLIENT_SECRET"
  upsert_if_placeholder LAB_SAAS_SERVICE_USER "${LAB_SAAS_SERVICE_USER:-alice}"
  upsert_if_placeholder LAB_SAAS_SERVICE_PASSWORD "${LAB_SAAS_SERVICE_PASSWORD:-dev123456}"

  # origin 级无损追加（家族同款）：本域 + lab 四前端 + lab-flutter + saas-react 登录页，
  # 存量 env-file 缺哪个 origin 就补哪个（不整值覆盖，运维手工 origin 保留）。
  for cors_origin in "https://${NGINX_DOMAIN}" \
                     "https://lab-vue.xiangru.uk" \
                     "https://lab-react.xiangru.uk" \
                     "https://lab-nextjs.xiangru.uk" \
                     "https://saas-react.xiangru.uk" \
                     "https://lab-angular.xiangru.uk" \
                     "https://lab-flutter.xiangru.uk"; do
    if grep -q '^LAB_CORS_ALLOWED_ORIGINS=' "$BASE/django.env" && ! grep '^LAB_CORS_ALLOWED_ORIGINS=' "$BASE/django.env" | grep -qF "$cors_origin"; then
      sed -i "s#^\(LAB_CORS_ALLOWED_ORIGINS=.*\)#\1,${cors_origin}#" "$BASE/django.env"
      echo "→ reconcile LAB_CORS_ALLOWED_ORIGINS: 追加缺失 origin ${cors_origin}（origin 级，不整值覆盖）"
    fi
  done
fi

echo "→ image: $IMAGE"
echo "→ docker login"
printf '%s' "$PASSWORD" | docker login -u "$USERNAME" --password-stdin

echo "→ docker pull"
docker pull "$IMAGE"

echo "→ docker stop & rm $CONTAINER_NAME"
docker stop "$CONTAINER_NAME" 2>/dev/null || true
docker rm "$CONTAINER_NAME" 2>/dev/null || true

echo "→ docker run"
docker run -d \
  --name "$CONTAINER_NAME" \
  --restart unless-stopped \
  -p "127.0.0.1:5213:5213" \
  --env-file "$BASE/django.env" \
  "$IMAGE"

echo "→ docker image prune"
docker image prune -f

echo "→ docker ps"
docker ps --filter name="$CONTAINER_NAME"

# 健康检查: 直接 wget /health 探 200。容器死亡提前终止循环, 立刻报失败。
i=0
while [ $i -lt 120 ]; do
  if wget --tries=1 --timeout=3 -q "http://127.0.0.1:5213/health" -O /dev/null 2>/dev/null; then
    echo "→ /health 200 (host 127.0.0.1:5213) after ${i}s"
    break
  fi
  if ! docker inspect --format='{{.State.Running}}' "$CONTAINER_NAME" 2>/dev/null | grep -q true; then
    echo "→ container not running, logs:"
    docker logs --tail 30 "$CONTAINER_NAME"
    exit 1
  fi
  i=$((i+1))
  sleep 1
done

if [ $i -ge 120 ]; then
  echo "→ /health 仍未 200（120s 上限）, logs:"
  docker logs --tail 30 "$CONTAINER_NAME"
  exit 1
fi

echo "→ deploy done at $(date -u)"
