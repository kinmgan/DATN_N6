# Build context: thư mục `frontend/` (để truy cập được cả `shared-types/` và `user-app/`).
FROM node:22-alpine AS build
WORKDIR /workspace/user-app
COPY shared-types ../shared-types
COPY shared-styles ../shared-styles
COPY user-app/package*.json ./
RUN npm ci
COPY user-app/ .
RUN npm run build

FROM nginx:1.27-alpine
COPY --from=build /workspace/user-app/dist /usr/share/nginx/html
RUN printf 'server { listen 80; root /usr/share/nginx/html; location / { try_files $uri /index.html; } }\n' > /etc/nginx/conf.d/default.conf
EXPOSE 80
