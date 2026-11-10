FROM node:22-alpine

WORKDIR /app

# Install dependencies first so this layer is cached when only code changes
COPY package.json package-lock.json ./
RUN npm ci

COPY . .

CMD ["npm", "run", "dev"]
