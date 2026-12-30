FROM node:22.13.1-alpine3.21

WORKDIR /app
COPY --chown=node:node . .
USER node
CMD ["npm", "test"]
