# Web image (deploy/docker-compose.yml builds it). Not built locally: Docker isn't installed on the dev machine.
# API_INTERNAL_URL is needed at build time (rewrites) and at runtime (server components).
FROM node:24-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ARG API_INTERNAL_URL
ARG NEXT_PUBLIC_PRODUCT_NAME
ARG NEXT_PUBLIC_FACE_LANDMARKER_URL
ENV API_INTERNAL_URL=${API_INTERNAL_URL} NEXT_PUBLIC_PRODUCT_NAME=${NEXT_PUBLIC_PRODUCT_NAME} \
    NEXT_PUBLIC_FACE_LANDMARKER_URL=${NEXT_PUBLIC_FACE_LANDMARKER_URL} NEXT_TELEMETRY_DISABLED=1
RUN npm run build && npm prune --omit=dev

FROM node:24-slim
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1
COPY --from=build --chown=node /app/.next ./.next
COPY --from=build --chown=node /app/node_modules ./node_modules
COPY --from=build --chown=node /app/package.json /app/next.config.ts ./
COPY --from=build --chown=node /app/public ./public
USER node
EXPOSE 3000
CMD ["npx", "next", "start", "--port", "3000"]
