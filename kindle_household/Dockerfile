# One image for every architecture. Dependabot keeps the digest up to date. Home Assistant builds the last stage.
FROM ghcr.io/home-assistant/base-python:3.15-alpine3.22@sha256:298af5546da4710fb2a67670dc3424aa71bad33229a035678ddce09a4d1c3f59 AS app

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

# Without Home Assistant; see docs/standalone.md. Started directly, so the container ends when a setting is wrong.
FROM app AS standalone
VOLUME /data
EXPOSE 8099
HEALTHCHECK --interval=1m --timeout=5s --start-period=20s CMD wget -qO /dev/null http://127.0.0.1:8099/health
ENTRYPOINT ["python3", "-m", "shelves", "app"]
CMD []

FROM app
