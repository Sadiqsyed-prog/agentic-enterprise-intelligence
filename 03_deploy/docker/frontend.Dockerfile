FROM node:22-alpine AS build
WORKDIR /app/01_source/frontend

COPY 01_source/frontend/package*.json ./
RUN npm ci

COPY 01_source/frontend ./
RUN npm run build

FROM nginx:1.27-alpine
COPY 03_deploy/docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/01_source/frontend/dist /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
