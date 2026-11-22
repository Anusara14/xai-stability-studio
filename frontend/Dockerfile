# Web front end. Build from the repo root: docker build -f frontend/Dockerfile .
# NEXT_PUBLIC_API_URL is baked in at build time (it is also the CSP connect-src).
FROM node:24-slim
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
COPY study/results/summary.json /app/study/results/summary.json
COPY study/results/ui /app/study/results/ui
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL NEXT_TELEMETRY_DISABLED=1
RUN npm run build && npm prune --omit=dev --no-audit --no-fund
USER node
EXPOSE 3000
CMD ["npx", "next", "start", "-p", "3000"]
