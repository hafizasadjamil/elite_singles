# EliteSingles Automation - Deployment Guide

This guide provides step-by-step instructions for deploying the EliteSingles automation system using Docker.

## Table of Contents

- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [Deployment Options](#deployment-options)
- [Scaling](#scaling)
- [Monitoring](#monitoring)
- [Troubleshooting](#troubleshooting)

## Prerequisites

### System Requirements

- **CPU**: 8 cores minimum (16 recommended for 30 concurrent accounts)
- **RAM**: 16GB minimum (32GB+ recommended)
- **Storage**: 100GB+ SSD
- **OS**: Linux (Ubuntu 20.04+ recommended), macOS, or Windows with WSL2

### Software Requirements

- Docker 20.10+
- Docker Compose 2.0+
- Git (for cloning repository)

## Quick Start

### 1. Clone the Repository

```bash
git clone <repository-url>
cd elitesingles-automation
```

### 2. Configure Environment

```bash
cp .env.example .env
nano .env  # Edit configuration as needed
```

### 3. Build and Start

```bash
# Build the Docker image
docker-compose build

# Start the service
docker-compose up -d

# Check logs
docker-compose logs -f
```

### 4. Verify Deployment

```bash
# Check service status
docker-compose ps

# Test WebSocket connection
wscat -c ws://localhost:8001
```

## Configuration

### Essential Configuration

Edit `.env` file with your settings:

```env
# WebSocket endpoints
CONSUMING_APPS_WS_URL=ws://your-backend:8002

# Proxy configuration (for IP rotation)
PROXY_SERVER=http://your-proxy:8080
PROXY_USERNAME=your_username
PROXY_PASSWORD=your_password
```

### Proxy Configuration

For anti-ban measures, configure residential proxies:

1. **Residential Proxies** (Recommended)
   - Use services like BrightData, Oxylabs, or Smartproxy
   - Configure rotating residential IPs
   - Set proxy credentials in `.env`

2. **Proxy Format**
   ```env
   PROXY_SERVER=http://proxy.example.com:8080
   PROXY_USERNAME=user
   PROXY_PASSWORD=pass
   ```

### Browser Configuration

Two options:

1. **Local Chromium** (Default)
   ```env
   USE_NST=false
   ```

2. **NST Browser** (Remote)
   ```env
   USE_NST=true
   NST_BROWSER_URL=ws://nst-browser:3000
   ```

## Deployment Options

### Option 1: Docker Compose (Recommended)

```bash
# Start all services
docker-compose up -d

# Scale automation service
docker-compose up -d --scale elitesingles-automation=3

# Stop services
docker-compose down
```

### Option 2: Docker Run

```bash
docker build -t elitesingles-automation .

docker run -d \
  --name elitesingles-automation \
  -p 8001:8001 \
  -e CONSUMING_APPS_WS_URL=ws://host.docker.internal:8002 \
  -v $(pwd)/logs:/logs \
  -v $(pwd)/data:/data \
  --shm-size=2gb \
  elitesingles-automation
```

### Option 3: Kubernetes

See `k8s/` directory for Kubernetes deployment manifests.

```bash
kubectl apply -f k8s/
```

## Scaling

### Horizontal Scaling

Support for 30+ concurrent accounts:

1. **Single Container** (Up to 10 accounts)
   ```bash
   docker-compose up -d
   ```

2. **Multiple Containers** (10-30 accounts)
   ```bash
   docker-compose up -d --scale elitesingles-automation=3
   ```

3. **Kubernetes** (30+ accounts)
   - Use Horizontal Pod Autoscaler
   - See `k8s/hpa.yaml`

### Resource Allocation

Per 10 concurrent accounts:
- **CPU**: 2-3 cores
- **RAM**: 4-6 GB
- **Disk**: 10 GB

### Performance Tuning

```yaml
# docker-compose.yml
deploy:
  resources:
    limits:
      cpus: '8.0'
      memory: 16G
    reservations:
      cpus: '4.0'
      memory: 8G
```

## Monitoring

### Health Checks

```bash
# Check container health
docker-compose ps

# View health check logs
docker inspect elitesingles-automation | jq '.[0].State.Health'
```

### Logs

```bash
# Follow logs
docker-compose logs -f

# View specific service
docker-compose logs -f elitesingles-automation

# Export logs
docker-compose logs > logs/docker.log
```

### Metrics

Monitor key metrics:

1. **Account Status**
   - Created accounts
   - Active accounts
   - Banned accounts

2. **Performance**
   - Swipe count
   - Message count
   - Match count

3. **Resource Usage**
   - CPU usage
   - Memory usage
   - Network I/O

View logs in `logs/` directory:
```
logs/
  <profile_id>/
    <session_id>/
      actions.jsonl
      screenshots/
```

## Troubleshooting

### Common Issues

#### 1. Port Already in Use

```bash
# Check what's using port 8001
lsof -i :8001

# Kill process or change port in docker-compose.yml
```

#### 2. Out of Memory

```bash
# Increase Docker memory limit
# Docker Desktop: Settings > Resources > Memory

# Or in docker-compose.yml
services:
  elitesingles-automation:
    deploy:
      resources:
        limits:
          memory: 32G
```

#### 3. Browser Crashes

```bash
# Increase shared memory
services:
  elitesingles-automation:
    shm_size: '4gb'  # Increase from 2gb
```

#### 4. WebSocket Connection Failed

```bash
# Check if service is running
docker-compose ps

# Check logs
docker-compose logs -f elitesingles-automation

# Test connection
wscat -c ws://localhost:8001
```

#### 5. Proxy Issues

```bash
# Test proxy connectivity
curl -x http://proxy-server:port --proxy-user user:pass https://api.ipify.org

# Check proxy configuration in logs
docker-compose logs -f | grep -i proxy
```

### Debug Mode

Enable debug mode for troubleshooting:

```env
DEV_MODE=true
LOG_LEVEL=DEBUG
```

```bash
# Rebuild and restart
docker-compose down
docker-compose build
docker-compose up
```

### Container Shell Access

```bash
# Access container shell
docker-compose exec elitesingles-automation /bin/bash

# Check Python environment
python --version
pip list

# Test imports
python -c "import playwright; print(playwright.__version__)"
```

## Production Deployment Checklist

- [ ] Configure proxy for IP rotation
- [ ] Set strong credentials
- [ ] Configure resource limits
- [ ] Set up log rotation
- [ ] Configure monitoring/alerting
- [ ] Test failover scenarios
- [ ] Document deployment procedures
- [ ] Set up backup/restore
- [ ] Configure security (firewall, etc.)
- [ ] Test with 1-2 accounts first
- [ ] Gradually scale to target load

## Support

For issues and questions:
- Check logs in `logs/` directory
- Review GitHub issues
- Contact project maintainer

## Security Notes

1. **Never commit `.env` files** with real credentials
2. **Use secrets management** in production (Kubernetes secrets, Docker secrets)
3. **Restrict network access** to WebSocket ports
4. **Regular security updates** for Docker images
5. **Monitor for suspicious activity**

## Updates

To update the application:

```bash
# Pull latest code
git pull

# Rebuild images
docker-compose build

# Restart services
docker-compose down
docker-compose up -d
```

## Backup and Restore

### Backup

```bash
# Backup logs and data
tar -czf backup-$(date +%Y%m%d).tar.gz logs/ data/

# Backup database (if using external DB)
pg_dump elitesingles_db > backup.sql
```

### Restore

```bash
# Restore logs and data
tar -xzf backup-20231223.tar.gz

# Restore database
psql elitesingles_db < backup.sql
```
