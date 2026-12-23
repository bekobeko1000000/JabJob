# syntax=docker/dockerfile:1
# Build the React app, then serve it with nginx, which also proxies the
# Odoo API so the session cookie stays same-origin.
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
# A corporate proxy CA can be passed with: --secret id=ca,src=/path/ca.crt
RUN --mount=type=secret,id=ca,required=false \
    if [ -f /run/secrets/ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/ca; fi; npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
COPY site /usr/share/nginx/site
