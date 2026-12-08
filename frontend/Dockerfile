FROM node:26-alpine@sha256:454d0b047f8c94058fee4e5c4c05c6ff84eb61989321c334cbb6f343f295a9eb AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# Local Docker Compose only: allow the development-token sign-in form in the
# production-built bundle. Production hosting builds must omit this flag.
ARG VITE_ALLOW_DEV_AUTH=false
ENV VITE_ALLOW_DEV_AUTH=$VITE_ALLOW_DEV_AUTH

RUN npm run build

FROM nginx:alpine@sha256:7fc0fb4af7bf006aeb31aea88069976060f8f0a0a86b667126742cc17f4e31ae
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
