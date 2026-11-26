FROM node:24-bookworm-slim

# Keep the OS trust store current and make it available alongside Node's CAs.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && update-ca-certificates \
    && rm -rf /var/lib/apt/lists/*

ENV NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt

# Preserve the published CLI used by Jenkins. This image does not build the
# development (0.8.x) source tree in this repository.
RUN npm install --global broken-link-checker@0.7.8 \
    && npm cache clean --force

USER node

ENTRYPOINT ["blc"]
