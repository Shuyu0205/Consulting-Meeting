FROM scratch AS npmcache
FROM node:24.22.3-bookworm-slim@sha256:873f586f3794f52281bd039bf02c048a0be08fde619338f9941bad1eb6b34530 AS base
WORKDIR /srv/contra
FROM base AS builder
COPY . .
RUN --mount=type=bind,from=npmcache,target=/cache mkdir -p /root/.npm && cp -r /cache/. /root/.npm/ && \
    npm ci --fetch-retries=1 --prefer-offline --omit=dev --ignore-scripts --no-audit --no-fund && npm run build && \
    mkdir -p /release/server /release/web /release/dist/server && cp dist/server/index.js /release/dist/server/ && \
    cp package.json /release/ && cp server/prompts.js /release/server/ && \
    cp web/agenda.js web/council.js web/model-id.js /release/web/ && cp -r review /release/review && \
    chmod -R a+rX /release && rm -rf /root/.npm node_modules
FROM base AS review
COPY --from=builder /release/ ./
RUN mkdir /data && chown node:node /data
ENV REVIEW_DB_DIR=/data REVIEW_CONTAINER=yes PORT=3616
USER node
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 CMD ["node","-e","fetch('http://127.0.0.1:3616/healthz').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"]
ENTRYPOINT ["node","review/main.mjs"]
CMD ["serve"]
