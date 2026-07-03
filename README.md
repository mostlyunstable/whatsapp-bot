# WhatsApp Business Bot Service

A production-ready WhatsApp Business API integration service built with Python 3.12, FastAPI, PostgreSQL, SQLAlchemy (2.0), Alembic, and Docker.

This service implements **Clean Architecture** patterns to process incoming WhatsApp Business messages, verify Meta webhook signatures, parse complex message payloads (text, location, media, contacts, stickers, interactive replies), manage delivery status events (sent, delivered, read, failed), and export conversation transcripts directly to formatted Excel files using `openpyxl`.

---

## Architecture Blueprint

This application adheres to **SOLID** and Clean Architecture principles, structuring code in separate layers to enforce separation of concerns:

```
app/
 ├── api/             # FastAPI Route Controllers (HTTP endpoints)
 ├── config/          # Environment configuration loading & validation (Pydantic Settings)
 ├── core/            # Custom logging configs & global core exceptions
 ├── database/        # Async engine definition & database session managers
 ├── models/          # Declarative SQLAlchemy models (Conversations, Messages)
 ├── repositories/    # Database queries & CRUD operations (Repository Pattern)
 ├── schemas/         # Data transfer objects & schema validators (Pydantic v2)
 ├── services/        # Business logic services (WhatsApp client, exports, logs processing)
 ├── webhooks/        # HMAC-SHA256 signature verification hooks
 └── main.py          # Application bootloader
```

- **Domain Entities & Models**: Database tables represent clean business models (`Conversation` and `Message`).
- **Repository Abstraction**: Database interactions bypass route files and go through repository layers, allowing clean data access patterns.
- **Service Layer Separation**: Webhook JSON parsing, external API communication with Meta, and generating Excel files occur in specialized service classes.
- **Dependency Injection (DI)**: Injected database sessions, repositories, and services are dynamically allocated using FastAPI `Depends` providers.

---

## Production Features

- [x] **Webhook Validation & Signature Checks**: Secures callbacks by verifying the HMAC SHA-256 signatures generated with the app's secret.
- [x] **Comprehensive Message Type Support**: Parses and stores text, images, videos, audio, documents, stickers, locations, contact cards, and quick reply buttons.
- [x] **Graceful Decoupling / Fallback Mode**: Gracefully boots even if credentials are empty. Integrations will be paused/disabled until credentials are set, and the client receives clear warnings instead of crashing.
- [x] **Database Audit Logs & De-duplication**: Automatically parses Meta delivery statuses, updates billing IDs, and prevents duplicating record inputs.
- [x] **Excel Export Service**: Custom exports with support for time ranges, filtering by number, formatting headers, auto-fitting widths, and de-duplication when appending to existing logs.
- [x] **Asynchronous Alembic Migrations**: Fully integrated async migrations using async database drivers.
- [x] **Docker Compose Multi-Stage Setup**: Orchestrates PostgreSQL database, Alembic schema creation, healthcheck constraints, and the FastAPI application.

---

## Detailed Guides

For more details on setup, deployment, and usage, refer to:
- [Docker Setup Guide](docs/DOCKER_GUIDE.md) - Deploying using Docker & Compose.
- [Meta Setup & Webhook Guide](docs/META_SETUP.md) - Configuring the Facebook Developer App, generating credentials, and setting up webhooks.
- [Environment Variables Reference](docs/ENVIRONMENT.md) - Complete documentation for `.env` configurations.
