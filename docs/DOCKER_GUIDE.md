# Docker Setup Guide

This guide details how to spin up the WhatsApp Business Bot service using Docker and Docker Compose. The setup builds the application, provisions a PostgreSQL database, runs migrations automatically, and starts the FastAPI web server.

---

## Prerequisites

Ensure you have the following installed on your system:
1. [Docker](https://docs.docker.com/get-docker/) (v20.10+)
2. [Docker Compose](https://docs.docker.com/compose/install/) (v2.0+)

---

## Step 1: Configuration

1. Copy the template `.env.example` file to create your active environment file:
   ```bash
   cp .env.example .env
   ```
2. Open `.env` and fill out your configuration values.
   > [!NOTE]
   > Even if you leave the WhatsApp API keys blank, the application will boot successfully, entering a graceful fallback mode.

---

## Step 2: Spin Up Containers

Run the following command in the project root folder:
```bash
docker compose up -d --build
```

This command will:
- Download the PostgreSQL database image and spin up the database container.
- Build the FastAPI application image using the local `Dockerfile`.
- Wait for the database container to become healthy (applying a secure health check constraint).
- Automatically run Alembic database migrations inside the web container.
- Expose the web server on port `8000` of your host machine.

---

## Step 3: Verify the Running Services

Check container status using:
```bash
docker compose ps
```

You should see two healthy running containers:
- `whatsapp_bot_web`
- `whatsapp_bot_db`

Verify the FastAPI application is alive and check the fallback status:
```bash
curl http://localhost:8000/health
```

Expected JSON response:
```json
{
  "status": "healthy",
  "app_name": "WhatsApp Business Bot",
  "environment": "local",
  "whatsapp_integration_enabled": false
}
```

---

## Step 4: Accessing Generated Excel Logs

The `docker-compose.yml` mounts a local directory `./exports` to the container's export folder `/app/exports`.
Whenever you call the `/api/v1/export` endpoint, the generated `.xlsx` file is written there and is immediately accessible on your host machine under:
```
<project_root>/exports/conversations.xlsx
```

---

## Docker Commands Cheat Sheet

- **Stop Services**:
  ```bash
  docker compose down
  ```
- **Stop and Delete Database Volumes** (Warning: deletes database state):
  ```bash
  docker compose down -v
  ```
- **View Container Logs**:
  ```bash
  docker compose logs -f web
  ```
