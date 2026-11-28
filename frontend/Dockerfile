FROM node:26-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# Local Docker Compose only: allow the development-token sign-in form in the
# production-built bundle. Production hosting builds must omit this flag.
ARG VITE_ALLOW_DEV_AUTH=false
ENV VITE_ALLOW_DEV_AUTH=$VITE_ALLOW_DEV_AUTH

RUN npm run build

FROM nginx:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
