FROM docker.io/library/node:24-alpine AS build
RUN corepack enable
WORKDIR /repo
COPY package.json pnpm-workspace.yaml pnpm-lock.yaml ./
COPY apps/web/package.json apps/web/
COPY packages/ui/package.json packages/ui/
COPY packages/api-client/package.json packages/api-client/
COPY packages/config/package.json packages/config/
RUN pnpm install --frozen-lockfile
COPY apps/web apps/web
COPY packages packages
# Vite build only: types are committed, so Python is not needed in this image.
RUN pnpm --filter @workspace/web exec vite build

# The base tag lags behind Alpine's security fixes, so apply them at build time.
FROM docker.io/nginxinc/nginx-unprivileged:1.28-alpine AS base
USER root
RUN apk upgrade --no-cache
USER 101

# Production: TLS on 8443, plain 8080 only redirects. Map 80 and 443 to these in compose.
FROM base AS prod
COPY infra/nginx/zones.conf /etc/nginx/conf.d/00-zones.conf
COPY infra/nginx/prod.conf.template /etc/nginx/templates/default.conf.template
COPY infra/nginx/security-headers.conf infra/nginx/api-proxy.conf /etc/nginx/
COPY --from=build /repo/apps/web/dist /usr/share/nginx/html
EXPOSE 8080 8443
HEALTHCHECK --interval=15s --timeout=3s --retries=5 \
  CMD wget -qO- http://127.0.0.1:8080/nginx-health || exit 1

# Development (the default target): plain HTTP on 8080 inside the container, published as 5173.
FROM base AS dev
COPY infra/nginx/zones.conf /etc/nginx/conf.d/00-zones.conf
COPY infra/nginx/default.conf /etc/nginx/conf.d/default.conf
COPY infra/nginx/security-headers.conf infra/nginx/api-proxy.conf /etc/nginx/
COPY --from=build /repo/apps/web/dist /usr/share/nginx/html
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=3s --retries=5 \
  CMD wget -qO- http://127.0.0.1:8080/nginx-health || exit 1
