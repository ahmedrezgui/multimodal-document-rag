FROM node:22-bookworm-slim@sha256:c88745c2d38bc82ba20d2bdfdb18423b1d2b8968dbcfc6dbae140044ed14b31e AS build
WORKDIR /app/dashboard
COPY dashboard/package*.json ./
RUN npm ci --engine-strict --no-audit --no-fund
COPY dashboard/index.html dashboard/tsconfig.json dashboard/vite.config.ts ./
COPY dashboard/src ./src
COPY dashboard/public ./public
COPY LICENSE /app/LICENSE
RUN npm run build

FROM nginx:stable-alpine@sha256:83cc137be6094da4a311e2882a048eb15d463ff06250f4c05dd611d27468bdce
COPY dashboard/nginx.conf /etc/nginx/nginx.conf
COPY --from=build /app/dashboard/dist/ /usr/share/nginx/html/
USER nginx
EXPOSE 8080
ENTRYPOINT ["nginx","-g","daemon off;"]
