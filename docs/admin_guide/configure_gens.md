# Configuration of Gens

Set `CONFIG_FILE` to the path of a custom TOML file to override the defaults in `gens/config.toml`. Environment variables take precedence over both files.

To set the database connection in Docker Compose, use an environment variable.

```yaml
services:
  gens:
    environment:
      - GENS_DB__CONNECTION=mongodb://mongodb:27017/gens
```

To use a custom TOML file, mount it and set `CONFIG_FILE` to its path inside the container.

```yaml
services:
  gens:
    environment:
      - CONFIG_FILE=/home/worker/user.conf.toml
    volumes:
      - ./user.conf.toml:/home/worker/user.conf.toml
```

## Example config file

```toml
variant_url = "http://localhost:8000/scout"
authentication = "oauth"
auth_user_db = "gens"
# auth_user_collection = "user"
gens_api_url = "http://localhost:5000/api"
main_sample_types = ["proband", "tumor"]
session_cookie_name = "gens_session"
remember_cookie_name = "gens_remember_me"

[gens_db]
connection = "mongodb://mongodb:27017/gens"

[variant_db]
connection = "mongodb://mongodb:27017/scout"

[oauth]
client_id = "gens"
secret = "secret"
discovery_url = "https://oidc.example.org/.well-known/openid-configuration"

[default_profile_paths]
"proband+relative" = "example_profiles/Gens_Trio-default-settings.json"
```

## Options

Use a double underscore in environment variables for nested settings. For example, `GENS_DB__CONNECTION` sets `gens_db.connection`.

- **variant_url**, base URL to Scout.
- **authentication**, authentication method "oauth", "ldap", "simple", "disabled"
- **auth_user_db**, database used for login user lookups: "gens" (default) or "variant" (Scout db via `variant_db` config)
- **auth_user_collection**, collection used for login user lookups (default: "user")
- **gens_api_url**, base URL for the Gens API (for example `http://localhost:5000/api/`)
- **main_sample_types** puts the first matching sample at the top of the list. The viewer still prefers a `proband` or `tumor` as the [main sample](../user_guide/multi_chromosomes_view.md). If neither is present, it uses the first sample.
- **session_cookie_name**, Flask session cookie name (default: `gens_session`). Set this to an app-specific value when multiple Flask apps share the same host.
- **remember_cookie_name**, Flask-Login remember cookie name (default: `gens_remember_me`). Set this to an app-specific value when multiple Flask apps share the same host.
- **login_session_lifetime** sets both the Flask session lifetime and the remember-me cookie duration. The default is one day (`86400` seconds).
- **default_profile_paths** maps each [profile key](../user_guide/settings.md#save-and-restore-a-layout) to a JSON file. The key joins the distinct sample types in alphabetical order with `+`. Gens resolves relative paths against the built-in config directory first, then the custom config directory.

`authentication = "simple"` requires users to log in with email only. Access is granted only if that email exists in the configured auth user database/collection. Only meant to use for testing.

**gens_db**

- **connection**, MongoDB connection string
- **database**, optional database name. Can also be in connection string

**variant_db**

- **connection**, MongoDB connection string
- **database**, optional database name. Can also be in connection string

**ldap**

- **server**, LDAP server URL such as `ldap://ldap.example.com`
- **bind_user_template**, template used to bind directly to the LDAP server. Supported placeholders are `{username}` / `{email}` (full login value) and `{uid}` / `{localpart}` (substring before `@`).
  For email-based login where LDAP DN uses `uid`, use:
  `uid={uid},ou=people,dc=example,dc=com`

### Scout variant tracks

Check that the Gens sample and the Scout case use the same genome build. The variant lookup uses the case, sample and genomic region without comparing genome builds.

## User management CLI

These commands manage users in the Gens user collection.

```bash
gens users list
gens users create --email user@example.com --name "Example User"
gens users show --email user@example.com
gens users delete --email user@example.com --force
```
