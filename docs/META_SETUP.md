# Meta WhatsApp Business API & Webhooks Configuration Guide

This guide explains how to register a Meta Developer Application, configure WhatsApp Business API integration credentials, and expose your webhook endpoint.

---

## Part 1: Developer Account Setup

1. **Register as a Meta Developer**: Go to [Meta for Developers](https://developers.facebook.com/) and register.
2. **Create a Meta App**:
   - Click **My Apps** > **Create App**.
   - Select **Other** > **Business** app type.
   - Fill in your application name and email address, then create the app.
3. **Add WhatsApp Product**:
   - In your App Dashboard, scroll down and find the **WhatsApp** card.
   - Click **Set Up**.

---

## Part 2: Credentials Configuration

Under the **WhatsApp** menu on the left sidebar:

1. Click **API Setup**.
2. **Phone Number ID**: You will see a temporary phone number, a "Phone Number ID", and a "WhatsApp Business Account ID".
   - Copy the **Phone Number ID** to your `.env` as `WHATSAPP_PHONE_NUMBER_ID`.
3. **Access Token**: You can generate a temporary access token on this page. For production, you must set up a System User token in the Meta Business Manager.
   - Copy this token to your `.env` as `WHATSAPP_ACCESS_TOKEN`.
4. **App Secret**:
   - Go to **App Settings** > **Basic**.
   - Find your **App Secret**, click **Show**, and copy it to your `.env` as `META_APP_SECRET`.

---

## Part 3: Webhook Setup

1. Go to **WhatsApp** > **Configuration** on the left menu.
2. Under **Webhook**, click **Edit**.
3. **Callback URL**: Enter your server's endpoint address.
   - Format: `https://<your-domain>/api/v1/webhooks/whatsapp`
   - For local development, use an HTTP tunneling tool like [ngrok](https://ngrok.com/) to expose port `8000`:
     ```bash
     ngrok http 8000
     ```
     Then set the callback URL to the generated HTTPS address (e.g. `https://1234.ngrok-free.app/api/v1/webhooks/whatsapp`).
4. **Verify Token**: Define a custom secret token (e.g., `my_secure_webhook_token`) and enter it here.
   - Set the same token in your `.env` as `WHATSAPP_VERIFY_TOKEN`.
5. Click **Verify and Save**. Meta will execute a `GET` handshake request to verify the token, returning the challenge text.
6. **Subscribe to Fields**:
   - After saving, click **Manage** in the Webhook section.
   - Find **messages** in the list and click **Subscribe**. This is critical; otherwise, you won't receive incoming customer messages or status updates!
