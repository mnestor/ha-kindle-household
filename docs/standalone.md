# Without Home Assistant

The same app runs as a container on its own. A reverse proxy in front of it signs people in and tells the app who they are; the app has no login page itself.

**With Home Assistant? You do not need this page.** Install it as [the README](../README.md#installing) says.

| | In Home Assistant | On its own |
|---|---|---|
| Who signs people in | Home Assistant | Your proxy, with something like Pocket ID, Authelia, Authentik, oauth2-proxy or Tinyauth |
| Where the settings are | *Configuration* of the app | Environment variables of the container |
| Whose shelf opens | The Home Assistant login | The user name the proxy sends |
| Sensors and automations | With the integration | Only if you also [connect a Home Assistant](#connecting-a-home-assistant) |
| Backups | Part of Home Assistant's | [Yours to make](#backups-and-updates) |

Everything on the shelves works the same.

## Before you start

You need Docker on `amd64` or `arm64`, and a proxy that already asks people to log in for other things. The app believes what the proxy says about who somebody is, so three things have to be right:

1. **Only the proxy can reach the app.** Do not publish port 8099 to your network. The app refuses every other address, but anything that shares the proxy's address gets in.
2. **The proxy replaces the login headers.** A visitor can send `Remote-User` too. The proxy has to overwrite or remove what they send. The examples below do.
3. **The login covers the whole address.** Leave no path open, except `/health` if you want it.

## Starting it

```yaml
services:
  kindle:
    image: ghcr.io/mnestor/kindle-household:latest
    restart: unless-stopped
    environment:
      TZ: America/New_York
      TRUSTED_PROXY: traefik
      PUBLIC_URL: https://books.example.com
      ADMIN_GROUPS: admins
    volumes:
      - kindle:/data
    networks: [proxy]

volumes:
  kindle:

networks:
  proxy:
    external: true   # the network your proxy is on
```

Then set up the proxy, open the address as an administrator, and go on with [Setting up](../kindle_household/DOCS.md#setting-up) from step 2. Everybody else has to open the address once before you can choose their login.

When a setting is wrong, the container stops and its log says which one.

## The login

| Setting | | What it is |
|---|---|---|
| `TRUSTED_PROXY` | Required | Who may talk to the app: the name of the proxy's container, its address, or a network with only the proxy in it. Several with commas between them. |
| `PUBLIC_URL` | Required | The address you open the shelves at. Emails link to it, and changes are only taken from it. |
| `ADMIN_GROUPS` | One of these two | Groups whose members may change the settings and connect accounts, with commas between them. |
| `ADMIN_USERS` | One of these two | The same, by user name. |
| `USER_HEADER` | `Remote-User` | The header with the user name. It decides whose shelf opens, so it has to stay the same for a person. |
| `NAME_HEADER` | `Remote-Name` | The header with the name to show. |
| `GROUPS_HEADER` | `Remote-Groups` | The header with the groups. |

What the headers are called depends on what signs people in:

| | `USER_HEADER` | `NAME_HEADER` | `GROUPS_HEADER` |
|---|---|---|---|
| Authelia, Tinyauth | as it is | as it is | as it is |
| [Pocket ID with traefik-oidc-auth](#traefik-with-pocket-id) | as it is | as it is | as it is |
| Authentik | `X-authentik-username` | `X-authentik-name` | `X-authentik-groups` |
| oauth2-proxy | `X-Auth-Request-User` | `X-Auth-Request-Preferred-Username` | `X-Auth-Request-Groups` |

## The other settings

All of them are optional.

| Setting | Without it | What it is |
|---|---|---|
| `SYNC_DAY` | `wednesday` | The day of the weekly sync, in English. |
| `SYNC_TIME` | `08:00` | Its time. |
| `CHECK_TIME` | `06:00` | When the sign-in and the reading places are looked at, every day. |
| `RELEASE_MAIL_TIME` | `07:30` | When emails about new books go out. |
| `MAIL_SERVER` | No emails | Your mail server. |
| `MAIL_PORT` | `25` | Its port. |
| `MAIL_SECURITY` | `starttls` | `starttls`, `tls` or `none`. A password is never sent with `none`. |
| `MAIL_USER` | | The user name for it. |
| `MAIL_PASSWORD` | | The password for it. |
| `MAIL_PASSWORD_FILE` | | A file with the password instead, such as a Docker secret. |
| `MAIL_FROM` | | Who the emails come from. Needed for any email. |
| `MAIL_TO` | | Who gets the weekly summary and hears of problems. |
| `HARDCOVER_TOKEN` | No suggestions | See [Suggestions and Hardcover](../kindle_household/DOCS.md#suggestions-and-hardcover). |
| `HARDCOVER_TOKEN_FILE` | | A file with the token instead. |

`TZ` sets the time zone of all times. Without it they are in UTC.

The setup with [Pocket ID](#traefik-with-pocket-id) was tried from login to logout, with Traefik 3.8, traefik-oidc-auth 0.25.1 and Pocket ID 3.4. The other examples follow the manuals of those programs and were not tried yet. When one of them needs a change, please [open an issue](https://github.com/mnestor/ha-kindle-household/issues).

## Traefik

Labels for the container above, with a forward-auth middleware you already have, here called `auth`:

```yaml
    labels:
      traefik.enable: "true"
      traefik.http.routers.kindle.rule: Host(`books.example.com`)
      traefik.http.routers.kindle.entrypoints: websecure
      traefik.http.routers.kindle.tls: "true"
      traefik.http.routers.kindle.middlewares: auth@docker
      traefik.http.services.kindle.loadbalancer.server.port: "8099"
```

The middleware has to name the headers, or Traefik passes on whatever a visitor sends:

```yaml
      traefik.http.middlewares.auth.forwardauth.address: http://authelia:9091/api/authz/forward-auth
      traefik.http.middlewares.auth.forwardauth.authResponseHeaders: Remote-User,Remote-Name,Remote-Groups
```

## Traefik with Pocket ID

[Pocket ID](https://pocket-id.org) signs people in with a passkey, and the plugin [traefik-oidc-auth](https://traefik-oidc-auth.sevensolutions.cc) connects Traefik to it. Nothing else has to run.

**1. In Pocket ID**, add a client under *Administration*, *Clients*:

| | |
|---|---|
| Client type | *Confidential* |
| Callback URL | `https://books.example.com/oidc/callback` |
| Logout callback URL, under *Advanced* | The same address |
| Skip consent screen, under *Advanced* | On. Otherwise people can untick their groups, and an administrator who does is none here. |
| Who can sign in, on the *Access* tab | The groups of your readers. A new client lets nobody in. |

Copy the client ID and the secret. `ADMIN_GROUPS` of the app is the **name** of a group in Pocket ID, not its friendly name.

**2. In Traefik's own configuration**, add the plugin, and start Traefik again:

```yaml
experimental:
  plugins:
    traefik-oidc-auth:
      moduleName: github.com/sevensolutions/traefik-oidc-auth
      version: v0.25.1
```

**3. In a file that Traefik's file provider reads**, add the middleware:

```yaml
http:
  middlewares:
    kindle-login:
      plugin:
        traefik-oidc-auth:
          Secret: "${file:/run/secrets/kindle_cookie_secret}"
          Provider:
            Url: "https://id.example.com/"
            ClientId: "the client ID"
            ClientSecret: "${file:/run/secrets/kindle_client_secret}"
            UsePkce: true
          Scopes: ["openid", "profile", "groups", "offline_access"]
          Headers:
            - Name: "Remote-User"
              Value: "{{`{{ .claims.sub }}`}}"
            - Name: "Remote-Name"
              Value: "{{`{{ .claims.name }}`}}"
            - Name: "Remote-Groups"
              Value: "{{`{{ range .claims.groups }}{{ . }},{{ end }}`}}"
```

- **`Secret` encrypts the login cookie. Always set your own.** Without it the plugin uses one that everybody can look up. It has to be 32 characters long, such as from `openssl rand -hex 16`.
- Both secrets are files in Traefik's container here, such as Docker secrets.
- `Remote-User` is the ID of the person in Pocket ID, because a user name can change and then belong to somebody else. *Settings* shows the name. With `ADMIN_USERS` you would need that ID too, so `ADMIN_GROUPS` is easier.
- Copy the line for `Remote-Groups` as it is. Without the commas it adds, no group is recognized.
- `offline_access` keeps people logged in on their phone after their login at Pocket ID ends.

**4. On the container of the app**, use the labels from [Traefik](#traefik) with this middleware:

```yaml
      traefik.http.routers.kindle.middlewares: kindle-login@file
```

`https://books.example.com/logout` logs somebody out, at Pocket ID too. When you add somebody to a group or take them out, it counts from their next login, or within the hour.

## nginx

With Authelia. For something else, change the address of the check and the names of the headers it answers with.

```nginx
server {
    listen 443 ssl;
    server_name books.example.com;
    # ssl_certificate and ssl_certificate_key as for your other sites

    client_max_body_size 16m;   # for bringing data from another installation

    location / {
        auth_request /auth-check;
        auth_request_set $user   $upstream_http_remote_user;
        auth_request_set $name   $upstream_http_remote_name;
        auth_request_set $groups $upstream_http_remote_groups;
        error_page 401 =302 https://auth.example.com/?rd=$scheme://$http_host$request_uri;

        proxy_set_header Remote-User   $user;
        proxy_set_header Remote-Name   $name;
        proxy_set_header Remote-Groups $groups;
        proxy_set_header Host          $http_host;
        proxy_pass http://kindle:8099;
    }

    location = /auth-check {
        internal;
        proxy_pass http://authelia:9091/api/authz/auth-request;
        proxy_pass_request_body off;
        proxy_set_header Content-Length "";
        proxy_set_header X-Original-Method $request_method;
        proxy_set_header X-Original-URL $scheme://$http_host$request_uri;
    }
}
```

## Apache

Apache has no forward auth of its own. The usual way is `mod_auth_openidc`, which signs people in at any OpenID Connect provider. It needs `mod_headers` and `mod_proxy_http` too.

```apache
<VirtualHost *:443>
    ServerName books.example.com
    # SSLCertificateFile and the like as for your other sites

    OIDCProviderMetadataURL https://auth.example.com/.well-known/openid-configuration
    OIDCClientID kindle
    OIDCClientSecret change-me
    OIDCCryptoPassphrase change-me-too
    OIDCRedirectURI https://books.example.com/oidc-callback
    OIDCScope "openid profile"
    OIDCRemoteUserClaim preferred_username

    <Location />
        AuthType openid-connect
        Require valid-user
        RequestHeader set Remote-User "expr=%{REMOTE_USER}"
        RequestHeader unset Remote-Name
        RequestHeader unset Remote-Groups
    </Location>

    ProxyPass        /oidc-callback !
    ProxyPass        / http://127.0.0.1:8099/
    ProxyPassReverse / http://127.0.0.1:8099/
</VirtualHost>
```

This sends no groups, so use `ADMIN_USERS` with it.

## When the proxy is not in a container

Let only the computer itself reach the app, by adding this to the container:

```yaml
    ports:
      - 127.0.0.1:8099:8099
```

The app then sees the address of Docker's gateway instead of the proxy's. Open the page once: it is refused, and the first thing on that line in the container's log is the address to put in `TRUSTED_PROXY`. Every program on that computer can then reach the app and say to be anybody, so do this only where you trust them all. In nginx, use `http://127.0.0.1:8099` instead of `http://kindle:8099`.

## An assistant (MCP)

An assistant such as Claude can read the household's books, and add or take off printed books, at `PUBLIC_URL/mcp`. The app signs it in itself, with OAuth: you are asked once, behind your proxy's login, whether to let it in, and it sees your shelf.

The proxy has to let the assistant reach these without its login. They have no `Remote-User`, and the app does not read one there:

- `/mcp`
- `/oauth/token` and `/oauth/register`
- `/.well-known/oauth-protected-resource`, `/.well-known/oauth-protected-resource/mcp` and `/.well-known/oauth-authorization-server`

`/oauth/authorize` stays behind the login: there you say yes. With Traefik, a second router without the middleware:

```yaml
      traefik.http.routers.kindle-mcp.rule: Host(`books.example.com`) && (Path(`/mcp`) || Path(`/oauth/token`) || Path(`/oauth/register`) || PathPrefix(`/.well-known/`))
      traefik.http.routers.kindle-mcp.entrypoints: websecure
      traefik.http.routers.kindle-mcp.tls: "true"
      traefik.http.routers.kindle-mcp.service: kindle
```

With nginx, next to `location /`:

```nginx
    location ~ ^/(mcp|oauth/token|oauth/register|\.well-known/.*)$ {
        proxy_set_header Remote-User   "";
        proxy_set_header Host          $http_host;
        proxy_pass http://kindle:8099;
    }
```

In Claude: *Settings → Connectors → Add custom connector*, with `https://books.example.com/mcp`. Leave the OAuth client ID and secret empty. This needs `PUBLIC_URL` at the root of its address, without a path after the name: an assistant looks for `/.well-known/` there.

## Backups and updates

Everything is in the volume at `/data`. Stop the container while you copy it, as the database must not be written to meanwhile. **A copy holds the Amazon sign-in**, so encrypt the ones that leave the house.

To update, pull the image and start the container again. `latest` is the newest version, and each version has a tag of its own, as in [the changelog](../kindle_household/CHANGELOG.md).

Do not set `user:` for the container. It starts as root so that the part that serves the pages can run as somebody else, who cannot read the Amazon sign-in.

## Moving from Home Assistant, or to it

1. Stop the old one. Two that run at once both send emails and change the same Kindle collections.
2. Copy `marks/shelves.db` out of its data folder.
3. In the new one, open *Settings*, *Bring data from another installation*, and choose the file.
4. Connect the Amazon accounts again, and choose each reader's login. Both belong to an installation and do not come along.

## Connecting a Home Assistant

The integration can read a container too, for its sensors and alerts. Publish port 8098 where your Home Assistant can reach it, install the integration, and enter what *Settings* shows under *Connect Home Assistant*. The key goes over the network unencrypted, so keep that port inside your own network.

## When something is wrong

- **"Open it at …"**: the request did not come from `TRUSTED_PROXY`. The log has the address it came from. With a container's name, both have to be on the same Docker network.
- **"The proxy did not say who you are"**: the header is missing. Check `USER_HEADER`, and that the proxy passes it on.
- **"The proxy sent … more than once"**: the proxy adds its header to the one a visitor sends. It has to replace it.
- **"Changes are only taken from …"**: you opened the shelves at another address than `PUBLIC_URL`.
- **"Your login has ended"**: reload the page and log in again. Changes that were not saved yet are kept on the device.
