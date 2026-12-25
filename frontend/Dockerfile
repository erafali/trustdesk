# Stage 1: Build Vue application
FROM node:22-alpine AS build

WORKDIR /app

COPY package*.json ./
RUN npm install

COPY . .

# The browser calls the backend's public HTTPS API directly.
# Override this build argument for another deployment environment.
ARG VITE_API_BASE_URL=https://trustdesk-production.up.railway.app
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}

RUN npm run build


# Stage 2: Run Nginx as non-root
FROM nginx:alpine

COPY nginx-main.conf /etc/nginx/nginx.conf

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

COPY nginx.conf /tmp/nginx-conf/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

USER nginx

EXPOSE 8080

CMD ["nginx", "-g", "daemon off;"]