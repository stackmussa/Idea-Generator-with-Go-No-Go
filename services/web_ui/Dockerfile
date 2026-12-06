FROM node:24-alpine@sha256:c20202e30389495313c0525dea9595a486ff2b09dda6bdf40bf95706e2498a54 AS build
WORKDIR /app
RUN corepack enable
COPY services/web_ui/package.json services/web_ui/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY services/web_ui/ ./
RUN pnpm build

FROM node:24-alpine@sha256:c20202e30389495313c0525dea9595a486ff2b09dda6bdf40bf95706e2498a54
WORKDIR /app
RUN addgroup -S app && adduser -S -G app app
COPY --from=build /app/dist ./dist
COPY services/web_ui/container-server.mjs ./server.mjs
ENV PORT=8080 GATEWAY_URL=http://gateway:8000
USER app
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s CMD node -e "fetch('http://127.0.0.1:8080/ready').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"
CMD ["node", "server.mjs"]
