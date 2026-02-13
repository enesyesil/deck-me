# Release Process

## Versioning
Deck-Me follows [Semantic Versioning](https://semver.org/):
- **MAJOR**: Breaking changes
- **MINOR**: New features (backward compatible)
- **PATCH**: Bug fixes

## Cutting a Release

### 1. Update Version
```bash
# Update version in package.json, pyproject.toml
make version-bump VERSION=1.2.0
```

### 2. Update Changelog
```bash
# Add entry to CHANGELOG.md
```

### 3. Create Tag
```bash
git tag -a v1.2.0 -m "Release v1.2.0"
git push origin v1.2.0
```

### 4. GitHub Actions
The `release.yml` workflow automatically:
1. Runs full test suite
2. Builds macOS `.dmg` (signed + notarized)
3. Creates GitHub Release with release notes
4. Uploads build artifacts

## macOS App Signing
- **Certificate**: Apple Developer ID Application
- **Notarization**: Via `notarytool`
- **Hardened Runtime**: Enabled
- Secrets stored in GitHub Actions secrets

## Manual Build
```bash
make build-macos   # Build unsigned .dmg
make build-signed  # Build signed + notarized .dmg
```
