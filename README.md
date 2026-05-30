# GoPro Plus Downloader

If you’re a GoPro Plus user, you’ve probably felt the frustration of trying to download
your media in bulk, **only to be stopped by the 25-file limit**. This arbitrary restriction
makes it tedious 😤😡 to migrate your content to other platforms like
Google Drive, Dropbox, or your self-hosted NAS (e.g. Synology).

GoPro Plus is an open-source project designed to enable users to interact with
the GoPro Plus media library from the command line. This project aims to provide
a convenient way to access and manage your GoPro media without the need
to use the web interface.

* 🐳 Docker hub: [https://hub.docker.com/r/itsankoff/gopro](https://hub.docker.com/r/itsankoff/gopro)
* 📝 Article: [https://thetooth.io/blog/gopro-plus-downloader/](https://thetooth.io/blog/gopro-plus-downloader/)


## GitHub Container Image (GHCR)

This repository now publishes Docker images from GitHub Actions to:

* `ghcr.io/onellan/gopro-plus:latest` (default branch)
* `ghcr.io/onellan/gopro-plus:<branch-name>` (branch builds)
* `ghcr.io/onellan/gopro-plus:sha-<commit>` (immutable commit tags)

You can pull and run the image directly without building locally.

### Pull

```bash
docker pull ghcr.io/onellan/gopro-plus:latest
```

### Run Web UI

```bash
docker run --rm --name gopro-webui \
        -p 8080:8080 \
        -e MODE=web-ui \
        -e GOPRO_AUTH_TOKEN='<gopro-auth-token>' \
        -e GOPRO_USER_ID='<gopro-user-id>' \
        -v ./download:/app/download \
        ghcr.io/onellan/gopro-plus:latest
```

### Run CLI mode

```bash
docker run --rm --name gopro-cli \
        -e AUTH_TOKEN='<gopro-auth-token>' \
        -e USER_ID='<gopro-user-id>' \
        -v ./download:/app/download \
        ghcr.io/onellan/gopro-plus:latest
```

### Using private packages

If the package is private, authenticate first:

```bash
echo <github_token> | docker login ghcr.io -u <github_username> --password-stdin
```


## Usage (Docker environment)

For `<AUTH_TOKEN>` and `<USER_ID>` check [Environment Variables](#environment-variables)

`docker run --name gopro-downloader -e AUTH_TOKEN='<AUTH_TOKEN>' -e USER_ID='<USER_ID>' -v </path/to/download>:/app/download itsankoff/gopro:latest`

or

```bash
docker run \
--name gopro-downloader
-e AUTH_TOKEN='<AUTH_TOKEN>' \
-e USER_ID='<USER_ID>' \
-v </path/to/download>:/app/download \
itsankoff/gopro:latest
```

Supported Docker ENV variable options:

* `-e AUTH_TOKEN=<gopro-auth-token>` - (**required**) authentication token
        obtained from GoPro Media Library website. See [Environment Variables](#environment-variables).
* `-e USER_ID=<gopro-user-id>` - (**required**) user id
        obtained from GoPro Media Library website. See [Environment Variables](#environment-variables).
* `-e ACTION=<list|download>` - (*optional*) action to execute. The default is `download`.
* `-e START_PAGE=<number>` - (*optional*) run the `<action>` from specific page
        (GoPro Media Library API is paginated). The default `1`.
* `-e PAGES=<number>` - (*optional*) run the `<action>` over the specified number of pages.
        Default `1000000` which should mean max and will download the all cloud assets.
* `-e PER_PAGE=<number>` - (*optional*) specify number of items per page. Default `15`.
* `-e PROGRESS_MODE=<inline|newline|noline>` - (*optional*) specify printing mode
        for download progress. Default `noline`.

## Environment Variables

### For Docker Compose Users

Simply copy `.env.example` to `.env` and fill in your credentials:

```bash
cp .env.example .env
# Then edit .env and add your GOPRO_AUTH_TOKEN and GOPRO_USER_ID
```

The `.env` file will be automatically loaded when you run `docker-compose up`.

### For Other Setups

To set up `AUTH_TOKEN` as an environment variable, you'll need to retrieve
your JWT token by logging into your GoPro Plus media library account.

1. Open a browser of choice (Firefox/Chrome is prefered, for Safari you need to enable Developer Tools)
2. Go to [GoPro Plus Media Library](https://plus.gopro.com/media-library/)  (assuming that you are signed out. If you are not, please sing out)
3. Open your browser's Developer Tools (Ctrl+Shift+I on most browsers or Cmd+Option+I on Mac).
4. Go to the Network Tab on the Developer Tools console.
5. In the Filter field enter - `user`
6. Open the request and find the Cookies tab in the Sub Preview. You need to find the two mandatory cookies:
    * `gp_access_token` - usually starts with `eyJhbGc...`. Copy this long sequence of gibberish characters into the env variable `AUTH_TOKEN` (or `GOPRO_AUTH_TOKEN` for Docker)
    * `gp_user_id` - the user ID. Copy this ID into the env variable `USER_ID` (or `GOPRO_USER_ID` for Docker)

For Docker:
```bash
docker run -e AUTH_TOKEN=<gopro-auth-token> -e USER_ID=<gopro-user-id> itsankoff/gopro:latest
```

For Linux/macOS:
```bash
export AUTH_TOKEN="<gibberish_string_here>"
export USER_ID="<user-id>`
```

For Windows Command Prompt:
```cmd
set AUTH_TOKEN="<gibberish_string_here>"
set USER_ID="<user-id>"
```

For Windows PowerShell:
```sh
$env:AUTH_TOKEN="<gibberish_string_here>"
$env:USER_ID="<user-id>"
```

Once the `AUTH_TOKEN` and `USER_ID` is set, you can run the GoPro Plus application without needing to pass the token explicitly.
Remember to replace `<gibberish_string_here>` with the actual token you copied from the console.
By following these steps, you should be able to effectively manage your GoPro Plus media directly from your command line using GoPro Plus.


## Local Development Prerequisites

Before you can use GoPro Plus, you need to have the following installed:

* `python3.10+`
* `pip3`
* `direnv` (*optional*)
* `docker` (*optional*)


## Local Installation

To run GoPro Plus locally on your machine, follow these steps:

* `git clone https://github.com/itsankoff/gopro-plus.git`
* `cd gopro-plus`
* `python3 -m venv .venv`
* `pip3 install -r requirements.txt`
* (*optional*) `echo source .venv/bin/activate > .envrc # assuming direnv usage`
* (*optional*) `echo "export AUTH_TOKEN='<gopro-auth-token (see below)>'" >> .envrc # assuming direnv usage`


## Local Usage

* `./gopro` - running the help section

## Local Web UI

The project also includes a small local web UI for credentials, folder selection, and download management.

1. Install dependencies:

```bash
pip3 install -r requirements.txt
```

2. Start the web UI:

```bash
python3 web_ui.py
```

3. Open the app in your browser:

* [http://127.0.0.1:8080](http://127.0.0.1:8080)

What you can do in the UI:

* Save and validate `AUTH_TOKEN` and `USER_ID`
* Choose and approve a download folder with the folder picker
* Browse media pages (`start page`, `pages`, `per page`)
* Download a selected page as a `.zip`
* Download all media with one action
* Open and delete downloaded zip files from the download table
* Browse Windows drive roots, Docker Desktop mounts, and WSL paths when available

## Docker Web UI

### Quick Start (with Docker Compose) - Recommended ⭐

For persistent storage of credentials, settings, and download progress:

1. Copy the environment file and configure your credentials:
```bash
cp .env.example .env
# Edit .env and add your GOPRO_AUTH_TOKEN and GOPRO_USER_ID
```

2. Start the application:
```bash
docker-compose up -d
```

3. Open [http://127.0.0.1:8080](http://127.0.0.1:8080) in your browser

Your data will persist even after rebuilding the container. All credentials, settings, and download progress are stored in the `gopro-data` Docker volume.

### Manual Docker Command

If you prefer not to use Docker Compose:

```bash
docker build -t gopro-plus-local .
docker run --rm --name gopro-webui -p 8080:8080 -e MODE=web-ui -v ./download:/app/download gopro-plus-local
```

Or use the Makefile shortcut:

```bash
make web-ui-docker
```

⚠️ **Note:** This approach stores data in `./download` which may be lost on rebuild. Use Docker Compose for persistent storage.

## Persistent Storage

When using Docker Compose, all application data is stored in the `gopro-data` Docker volume. This includes:

* **Credentials** - GOPRO_AUTH_TOKEN and GOPRO_USER_ID (via .env file)
* **Settings** - `.ui-settings.json` - approved locations and download folder preferences
* **Download Manifest** - `.download_manifest.json` - tracks which media has been downloaded
* **Download Progress** - `.download_tracker.json` - chunk-level progress for resumed downloads
* **Download Verification** - `.download_verification.json` - stores the last cloud-vs-local coverage check

### Backing Up Your Data

To backup your data:

```bash
# Inspect the volume location
docker volume inspect gopro-data

# Or create a backup by copying from the volume
docker run --rm -v gopro-data:/data -v $(pwd):/backup \
  busybox tar czf /backup/gopro-data-backup.tar.gz -C /data .

# Restore from backup
docker run --rm -v gopro-data:/data -v $(pwd):/backup \
  busybox tar xzf /backup/gopro-data-backup.tar.gz -C /data
```

### Using a Host Directory Instead of Docker Volume

If you prefer to store data on your host machine instead of a Docker volume, edit `docker-compose.yml`:

```yaml
volumes:
  # Replace: gopro-data:/app/download
  # With: ./gopro-data:/app/download
  - ./gopro-data:/app/download
```

This creates a `./gopro-data` folder on your host that persists across container rebuilds.

## Dev Tooling

* `Makefile` - check for convenient shortcuts
    * `build` - build a docker container
    * `release` - build and release the docker image for multiple platforms.
    * `run` - run as local docker container
    * `stop` - stop docker container
    * `logs` - show docker logs in a follow mode
    * `clean` - stop and remove spawned containers

* `Dockerfile` - base configuration for the docker image

## Troubleshooting

* Docker logs `docker logs gopro-downloader`
