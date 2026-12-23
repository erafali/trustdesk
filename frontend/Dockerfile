# Stage 1: Build Vue application
FROM node:22-alpine AS build

WORKDIR /app

COPY package*.json ./
RUN npm install

COPY . .
RUN npm run build


# Stage 2: Run Nginx as non-root
FROM nginx:alpine

COPY nginx-main.conf /etc/nginx/nginx.conf
COPY nginx.conf.template /etc/nginx/templates/default.conf.template

COPY --from=build /app/dist /usr/share/nginx/html

RUN mkdir -p /tmp/client_temp \
    /tmp/proxy_temp \
    /tmp/fastcgi_temp \
    /tmp/uwsgi_temp \
    /tmp/scgi_temp \
    /tmp/nginx-conf \
    && chown -R nginx:nginx /tmp/client_temp \
    /tmp/proxy_temp \
    /tmp/fastcgi_temp \
    /tmp/uwsgi_temp \
    /tmp/scgi_temp \
    /tmp/nginx-conf

USER nginx

EXPOSE 8080

ENV NGINX_ENVSUBST_FILTER=^TRUSTDESK_BACKEND_HOST$
ENV NGINX_ENVSUBST_OUTPUT_DIR=/tmp/nginx-conf

CMD ["nginx", "-g", "daemon off;"]