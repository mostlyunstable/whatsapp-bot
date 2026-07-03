# Environment Variables Reference Guide

The application loads configuration variables from a `.env` file located in the project root directory. This guide describes all supported parameters.

---

## Complete Variables Reference

| Variable Name | Required | Default Value | Description |
| :--- | :--- | :--- | :--- |
| `APP_NAME` | No | `"WhatsApp Business Bot"` | The title of the service, shown in logging and health checks. |
| `APP_ENV` | No | `"local"` | Set to `local`, `staging`, or `production`. Controls structured logger formatting (JSON vs pretty console). |
| `DEBUG` | No | `true` | Toggles debug level logger output. |
| `DATABASE_URL` | Yes | *None* | Connection URL for PostgreSQL. Format: `postgresql+asyncpg://<user>:<password>@<host>:<port>/<db_name>` |
| `EXCEL_EXPORT_PATH` | No | `"exports/conversations.xlsx"` | Relative path to write conversation sheet backups. |
| `WHATSAPP_ACCESS_TOKEN` | Yes* | *None* | Authentication Bearer token provided by the Meta Developer Panel. |
| `WHATSAPP_PHONE_NUMBER_ID` | Yes* | *None* | ID of the sending phone number from Meta API dashboard. |
| `WHATSAPP_VERIFY_TOKEN` | Yes* | *None* | Custom string token configured in Meta developer settings to complete GET webhook verification handshakes. |
| `META_APP_SECRET` | Yes* | *None* | Meta Application Secret Key, used to verify HMAC-SHA256 request header signatures. |

> [!IMPORTANT]
> \* **Graceful Decoupling**: If any of the four WhatsApp configuration keys are missing or blank, the application will still boot successfully, but outbound and inbound API processing will be disabled gracefully. This allows you to deploy and configure the system in staging before credentials are ready.
