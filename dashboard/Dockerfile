FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm install
COPY . .
RUN npm run build \
    && mkdir -p /app/dist-telebot/telebot \
    && cp -r /app/dist/assets /app/dist-telebot/telebot/ \
    && cp /app/dist/index.html /app/dist-telebot/telebot/

FROM nginx:alpine
COPY --from=build /app/dist-telebot /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
