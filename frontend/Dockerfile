FROM node:22-alpine AS base
WORKDIR /app
COPY package*.json ./
RUN npm ci --ignore-scripts

FROM base AS dev
COPY index.html tsconfig.json vite.config.ts tailwind.config.js postcss.config.js eslint.config.js ./
COPY src ./src
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]

FROM base AS build
COPY index.html tsconfig.json vite.config.ts tailwind.config.js postcss.config.js eslint.config.js ./
COPY src ./src
RUN npm run build

FROM nginx:1.27-alpine AS prod
RUN addgroup -S nonroot \
    && adduser -S nonroot -G nonroot \
    && chown -R nonroot:nonroot /var/cache/nginx /var/log/nginx /etc/nginx/conf.d \
    && touch /run/nginx.pid \
    && chown nonroot:nonroot /run/nginx.pid
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
USER nonroot
EXPOSE 8080
CMD ["nginx", "-g", "daemon off;"]
