# Deployment

## Desktop App (macOS)
The primary distribution is a macOS desktop application.

### Building
```bash
make build-macos    # Unsigned .dmg
make build-signed   # Signed + notarized .dmg
```

### Distribution
- GitHub Releases (primary)
- Direct download from website (future)

## Backend (Docker)
For development or shared/team use, the backend can run in Docker.

### Docker Compose
```bash
docker compose up -d
```

### Dokploy
For self-hosted deployment:
1. Create project in Dokploy
2. Link GitHub repository
3. Set environment variables
4. Deploy from `main` branch
5. Configure domain + SSL

See `agents/12_dokploy_deployment.md` for detailed instructions.

## Health Check
```bash
curl http://localhost:8000/api/v1/health
# { "status": "ok", "version": "1.0.0" }
```
