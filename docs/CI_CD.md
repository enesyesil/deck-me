# CI/CD

## GitHub Actions Workflows

### CI (`ci.yml`)
**Triggers**: Push to `main`, Pull Requests

| Step          | Tool       | Description              |
|---------------|------------|--------------------------|
| Lint (Python) | ruff       | Code style + errors      |
| Lint (TS)     | eslint     | Frontend code quality    |
| Type Check    | mypy + tsc | Static type analysis     |
| Unit Tests    | pytest     | Backend unit tests       |
| Unit Tests    | vitest     | Frontend unit tests      |
| Integration   | pytest     | API + pipeline tests     |
| Build Check   | make build | Ensure everything builds |

### Release (`release.yml`)
**Triggers**: Tag push matching `v*`

| Step           | Description                     |
|----------------|----------------------------------|
| Full CI        | Run all CI checks               |
| Build macOS    | Create `.dmg` (signed)          |
| Notarize       | Apple notarization              |
| GitHub Release | Create release + upload artifact|

## Required Secrets
| Secret              | Purpose                     |
|---------------------|-----------------------------|
| APPLE_CERTIFICATE   | Code signing                |
| APPLE_ID            | Notarization account        |
| APPLE_TEAM_ID       | Developer team              |
| APPLE_APP_PASSWORD  | App-specific notarization   |
