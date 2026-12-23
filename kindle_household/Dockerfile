ARG BUILD_ARCH=amd64
FROM ghcr.io/home-assistant/${BUILD_ARCH}-base-python:3.13-alpine3.22

ARG BUILD_VERSION=dev
ARG BUILD_ARCH=amd64

LABEL \
    io.hass.name="Kindle household" \
    io.hass.description="Kindle household management" \
    io.hass.arch="${BUILD_ARCH}" \
    io.hass.type="addon" \
    io.hass.version="${BUILD_VERSION}"

# openssl signs the requests to Amazon. The pages are served by a user who cannot read the sign-ins.
RUN apk add --no-cache openssl tzdata \
    && adduser -D -H -s /sbin/nologin web

ENV PYTHONPATH=/app PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY rootfs /
COPY shelves /app/shelves

RUN chmod 0755 /etc/services.d/kindle/run
