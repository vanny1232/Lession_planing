# AI Lesson Plan Generator Backend

A Django REST backend for an AI-powered lesson plan generator with:

- teacher and admin roles
- JWT authentication
- Gmail-based account creation/sign-in with Google ID tokens
- OpenAI-powered lesson plan generation with `gpt-5-mini`
- saved lesson plans with editing support
- lesson template management
- text and PDF export
- admin usage metrics
- ACLEDA Bank payment integration for wallet, card, KHQR, direct KHQR, and deeplink flows

## Core Scope Implemented

- Teachers can register, log in, create lesson plans, generate AI content, update saved plans, and export plans.
- Administrators can manage users, manage lesson templates, and monitor system usage through an admin-only dashboard endpoint.
- OpenAI lesson generation is isolated behind a service layer so the model can be swapped or tuned later.
- ACLEDA payment integration is isolated behind a gateway service so session opening, status checks, callback handling, and redirect payload generation stay consistent.

## Quick Start

1. Create and activate the virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Copy the environment file and configure OpenAI:

```bash
cp .env.example .env
```

Then edit `.env` and set:

- `DJANGO_SECRET_KEY` to a long secret value of at least 32 characters
- `GOOGLE_OAUTH_CLIENT_IDS` to your Google OAuth client ID, or a comma-separated list if multiple frontend clients can sign in
- `GOOGLE_WEB_CLIENT_ID` to the browser-facing Google web client ID used by the login page
- `OPENAI_API_KEY` to your OpenAI API key
- `OPENAI_MODEL` to the model you want to use, such as `gpt-5-mini`

Set the ACLEDA merchant credentials in `.env` before using the payment endpoints.

4. Run migrations:

```bash
python manage.py migrate
```

5. Create an admin user:

```bash
python manage.py createsuperuser
```

6. Start the API:

```bash
python manage.py runserver
```

## Main API Endpoints

- `GET /login/` Gmail sign-in page
- `POST /api/auth/register/`
- `POST /api/auth/google/`
- `POST /api/auth/token/`
- `POST /api/auth/token/refresh/`
- `GET|PATCH /api/auth/profile/`
- `GET|POST /api/users/` admin only
- `GET|POST /api/lesson-plans/`
- `POST /api/lesson-plans/generate/`
- `POST /api/lesson-plans/{id}/generate/`
- `GET /api/lesson-plans/{id}/export/text/`
- `GET /api/lesson-plans/{id}/export/pdf/`
- `GET|POST /api/templates/`
- `GET /api/dashboard/usage/` admin only
- `GET /api/health/`
- `GET|POST /api/payments/acleda/transactions/`
- `GET /api/payments/acleda/transactions/{id}/`
- `POST /api/payments/acleda/transactions/{id}/open-session/`
- `GET /api/payments/acleda/transactions/{id}/redirect-data/`
- `POST /api/payments/acleda/transactions/{id}/refresh-status/`
- `POST /api/payments/acleda/callback/`
- `GET|POST /api/payments/acleda/return/{success|error}/`

## ACLEDA Payment Flows

Supported `integration_type` values:

- `account_wallet`
- `mpgs_card`
- `khqr`
- `direct_khqr`
- `deeplink`

How each flow behaves:

- `POST /api/payments/acleda/transactions/` only creates the local payment record.
- `POST /api/payments/acleda/transactions/{id}/open-session/` is the step that actually calls ACLEDA `openSessionV2`.
- `account_wallet`, `mpgs_card`, and `khqr` return `redirect_data` with the ACLEDA `paymentPage.jsp` URL and form fields to post from your frontend.
- `direct_khqr` returns `qr_value`; your frontend or mobile app should render that string as a QR image.
- `deeplink` returns `deeplink_url`; your mobile client should open that URL directly.
- `POST /api/payments/acleda/transactions/{id}/refresh-status/` is the step that calls ACLEDA `getTxnStatus`.

Required ACLEDA environment variables:

- `ACLEDA_BASE_URL`
- `ACLEDA_MERCHANT_NAME`
- `ACLEDA_MERCHANT_ID`
- `ACLEDA_LOGIN_ID`
- `ACLEDA_PASSWORD`
- `ACLEDA_SECRET_KEY`

Optional ACLEDA environment variables:

- `ACLEDA_TIMEOUT`
- `ACLEDA_DEFAULT_SUCCESS_URL`
- `ACLEDA_DEFAULT_ERROR_URL`
- `ACLEDA_DEFAULT_CALLBACK_URL`

## Example Generate Request

```json
{
  "subject": "Science",
  "grade_level": "Grade 6",
  "topic": "Photosynthesis",
  "duration_minutes": 45,
  "learning_objectives": [
    "Explain the process of photosynthesis.",
    "Identify the role of sunlight, water, and carbon dioxide."
  ],
  "teaching_style": "inquiry",
  "notes": "Use simple examples and include a quick formative check."
}
```

## Notes

- By default, lesson generation uses `OPENAI_MODEL=gpt-5-mini`.
- The lesson plan generator calls the OpenAI Responses API and requests structured output that matches the lesson plan schema.
- The browser login page at `/login/` uses Google Identity Services and posts the returned ID token to `/api/auth/google/`.
- If `DJANGO_SECRET_KEY` is too short, JWT operations may log an `InsecureKeyLengthWarning`.
- If `OPENAI_API_KEY` is missing, invalid, or the OpenAI API is temporarily unavailable, lesson plan generation returns an error response.
- Simple request/response examples are available in `API_REQUEST_RESPONSE.md`.
- ACLEDA callback and return URLs must be publicly reachable by the bank in real deployments.
- The return URL endpoint does not call ACLEDA automatically anymore; use `refresh-status` when you want to check the latest bank status.
