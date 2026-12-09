# Build context: thư mục `frontend/` (để truy cập được cả `shared-types/` và `admin-app/`).
FROM node:22-alpine AS build
WORKDIR /workspace/admin-app
COPY shared-types ../shared-types
COPY shared-styles ../shared-styles
COPY admin-app/package*.json ./
RUN npm ci
COPY admin-app/ .
RUN npm run build

FROM nginx:1.27-alpine
COPY --from=build /workspace/admin-app/dist /usr/share/nginx/html
RUN printf 'server { listen 80; root /usr/share/nginx/html; location / { try_files $uri /index.html; } }\n' > /etc/nginx/conf.d/default.conf
EXPOSE 80
