# GoPro Plus - Deployment & Data Persistence Guide

This guide covers how to deploy GoPro Plus with persistent storage so your credentials and download progress are never lost.

## Overview

GoPro Plus stores the following data that needs to persist across container rebuilds:

1. **Credentials** - GoPro authentication token and user ID
2. **Settings** - Approved download locations, UI preferences
3. **Download Metadata** - Which files have been downloaded
4. **Download Progress** - Chunk-level tracker for resumed downloads

## Quick Start (Docker Compose - Recommended)

### 1. Clone the Repository

```bash
git clone https://github.com/itsankoff/gopro-plus.git
cd gopro-plus
```

### 2. Configure Credentials

```bash
# Copy the example environment file
cp .env.example .env

# Edit .env with your credentials
# GOPRO_AUTH_TOKEN=your_token_here
# GOPRO_USER_ID=your_user_id_here
nano .env
```

See [Getting Your Credentials](#getting-your-gopro-credentials) below for how to obtain these.

### 3. Start the Application

```bash
# Start in background
docker-compose up -d

# Or run in foreground (useful for debugging)
docker-compose up
```

The application will be available at `http://localhost:8080`

### 4. View Logs

```bash
docker-compose logs -f
```

### 5. Stop the Application

```bash
docker-compose down
```

Data is preserved in the `gopro-data` Docker volume and will be available when you restart.

## Storage Options

### Option 1: Docker Named Volume (Recommended)

**Default configuration** - Data stored in Docker's managed volume system.

```yaml
volumes:
  gopro-data:
    driver: local
```

**Advantages:**
- Docker manages the storage location
- Easy to backup and restore
- Works on all platforms (Windows, Mac, Linux)
- No manual directory management

**View volume location:**
```bash
docker volume inspect gopro-data
```

### Option 2: Host Directory Bind Mount

**Store data in a specific folder on your computer.**

Edit `docker-compose.yml`:
```yaml
services:
  gopro-plus-web:
    volumes:
      - ./gopro-data:/app/download
```

**Advantages:**
- Data is visible in your file system
- Easy to access files directly
- Simple manual backups

**Disadvantages:**
- Requires proper permissions setup
- May have performance implications on some systems

### Option 3: External Drive Bind Mount

**Store data on an external drive or network share.**

Edit `docker-compose.yml`:
```yaml
services:
  gopro-plus-web:
    volumes:
      - /mnt/external-drive/gopro-data:/app/download
```

## Backup & Restore

### Backup Using Docker Volume

```bash
# Create a compressed backup
docker run --rm \
  -v gopro-data:/data \
  -v $(pwd):/backup \
  busybox tar czf /backup/gopro-backup-$(date +%Y%m%d).tar.gz -C /data .

# On Windows (PowerShell):
docker run --rm `
  -v gopro-data:/data `
  -v $(Get-Location):/backup `
  busybox tar czf /backup/gopro-backup-$((Get-Date).ToString('yyyyMMdd')).tar.gz -C /data .
```

### Restore from Backup

```bash
# Restore a backup
docker run --rm \
  -v gopro-data:/data \
  -v $(pwd):/backup \
  busybox tar xzf /backup/gopro-backup-20240529.tar.gz -C /data

# Restart the container
docker-compose restart gopro-plus-web
```

### Backup with Host Directory

If using a host bind mount (`./gopro-data`), simply copy the directory:

```bash
# Backup
cp -r gopro-data gopro-data-backup-$(date +%Y%m%d)

# Restore
cp -r gopro-data-backup-20240529/* gopro-data/
```

## Data Structure

Inside the storage volume, you'll find:

```
/app/download/
├── .ui-settings.json          # UI preferences and approved locations
├── .download_manifest.json     # List of downloaded media IDs
├── .download_tracker.json      # Chunk-level download progress
└── [actual downloads go here]
```

**Important:** These `.json` files are automatically created by the app. Do not modify them manually.

## Getting Your GoPro Credentials

### Step 1: Log in to GoPro Plus

1. Open your browser (Firefox or Chrome recommended)
2. Go to [GoPro Plus Media Library](https://plus.gopro.com/media-library/)
3. Log in with your GoPro account

### Step 2: Extract Your Token

1. Open Developer Tools:
   - **Windows/Linux:** Press `Ctrl+Shift+I`
   - **Mac:** Press `Cmd+Option+I`

2. Go to the **Network** tab

3. In the Filter field, type: `user`

4. Reload the page (F5)

5. Click on one of the network requests that appears

6. Look for the **Cookies** section in the request details

7. Find and copy these two cookies:
   - `gp_access_token` (starts with `eyJhbGc...`)
   - `gp_user_id` (numeric ID)

### Step 3: Save in .env

```bash
# Edit .env
GOPRO_AUTH_TOKEN=eyJhbGc...paste_your_token_here
GOPRO_USER_ID=paste_your_user_id_here
```

## Troubleshooting

### "Permission denied" when accessing files

If using a host bind mount, you might see permission errors. Run this to fix:

```bash
# On Unix/Linux/Mac
sudo chown -R $USER:$USER gopro-data
chmod -R 755 gopro-data

# The app will handle permissions automatically inside Docker
```

### Data not persisting after rebuild

**Make sure you're using docker-compose:**
```bash
# ✅ Correct - preserves data
docker-compose up -d
docker-compose down
docker-compose up -d

# ❌ Wrong - loses data
docker-compose down -v  # Don't use -v flag!
```

The `-v` flag deletes volumes. Never use it unless you want to erase data.

### How to check if data is being saved

```bash
# View the container logs
docker-compose logs gopro-plus-web

# Inspect what files are in the volume
docker run --rm -v gopro-data:/data busybox ls -la /data/
```

### Migrating from old setup

If you previously stored data in `./download`:

```bash
# Backup your old data
cp -r download download-backup

# Copy to new volume location
docker run --rm -v gopro-data:/data -v $(pwd):/source \
  busybox cp -r /source/download/* /data/

# Restart the app
docker-compose up -d
```

## Environment Variables Reference

### Required
- `GOPRO_AUTH_TOKEN` - Your GoPro authentication token
- `GOPRO_USER_ID` - Your GoPro user ID

### Optional
- `WEB_UI_SECRET` - Custom session secret (auto-generated if not set)
- `WEB_UI_HOST` - Host to bind to (default: `0.0.0.0`)
- `WEB_UI_PORT` - Port to bind to (default: `8080`)

## Production Deployment

For production use, consider:

1. **Use a Docker volume** (default setup) for better reliability
2. **Regular backups** - Schedule automated backups of the `gopro-data` volume
3. **Restart policy** - `docker-compose.yml` includes `restart: unless-stopped`
4. **Health checks** - Container has built-in health checks
5. **Update strategy** - `docker-compose up -d` will pull the latest image and restart

### Example: Daily Backup Cron Job

```bash
# Add to crontab (crontab -e)
0 2 * * * docker run --rm -v gopro-data:/data -v /backups:/backup busybox tar czf /backup/gopro-backup-$(date +\%Y\%m\%d).tar.gz -C /data .
```

## Support

For issues or questions:
- [GitHub Issues](https://github.com/itsankoff/gopro-plus/issues)
- Check the main [README.md](README.md)
