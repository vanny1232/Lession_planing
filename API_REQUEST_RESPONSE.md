# Simple API Request/Response Docs

Base URL:

```text
http://127.0.0.1:8000/api/
```

Frontend login page:

```text
http://127.0.0.1:8000/login/
```

Auth header for protected endpoints:

```http
Authorization: Bearer <access_token>
Content-Type: application/json
```

Subscription note:

This app requires an active subscription to use its paid features. The payment endpoints below show how to create and manage subscription payments.

## 1. Health Check

### Request

```http
GET /api/health/
```

### Response

```json
{
  "status": "ok",
  "service": "ai-lesson-plan-generator"
}
```

## 2. Register Teacher

### Request

```http
POST /api/auth/register/
```

```json
{
  "username": "teacher01",
  "email": "teacher01@example.com",
  "first_name": "John",
  "last_name": "Doe",
  "password": "strongpass123",
  "password_confirm": "strongpass123"
}
```

### Response

```json
{
  "id": 1,
  "username": "teacher01",
  "email": "teacher01@example.com",
  "first_name": "John",
  "last_name": "Doe"
}

## 2A. Sign In Or Create Account With Gmail

### Request

```http
POST /api/auth/google/
```

```json
{
  "id_token": "google_id_token_here"
}
```

### Response When A New Teacher Is Created

```json
{
  "refresh": "refresh_token_here",
  "access": "access_token_here",
  "created": true,
  "user": {
    "id": 1,
    "username": "teacher01",
    "email": "teacher01@gmail.com",
    "first_name": "John",
    "last_name": "Doe",
    "role": "teacher",
    "is_active": true,
    "date_joined": "2026-04-01T13:00:00Z"
  }
}
```

### Response When The Gmail Account Already Exists

```json
{
  "refresh": "refresh_token_here",
  "access": "access_token_here",
  "created": false,
  "user": {
    "id": 1,
    "username": "teacher01",
    "email": "teacher01@gmail.com",
    "first_name": "John",
    "last_name": "Doe",
    "role": "teacher",
    "is_active": true,
    "date_joined": "2026-04-01T13:00:00Z"
  }
}
```

### Error Response

```json
{
  "detail": "Invalid Google ID token."
}
```
```

## 3. Login

### Request

```http
POST /api/auth/token/
```

```json
{
  "username": "teacher01",
  "password": "strongpass123"
}
```

### Response

```json
{
  "refresh": "refresh_token_here",
  "access": "access_token_here",
  "user": {
    "id": 1,
    "username": "teacher01",
    "email": "teacher01@example.com",
    "first_name": "John",
    "last_name": "Doe",
    "role": "teacher",
    "is_active": true,
    "date_joined": "2026-04-01T13:00:00Z"
  }
}
```

## 4. Refresh Token

### Request

```http
POST /api/auth/token/refresh/
```

```json
{
  "refresh": "refresh_token_here"
}
```

### Response

```json
{
  "access": "new_access_token_here"
}
```

## 5. Get Profile

### Request

```http
GET /api/auth/profile/
```

### Response

```json
{
  "id": 1,
  "username": "teacher01",
  "email": "teacher01@example.com",
  "first_name": "John",
  "last_name": "Doe",
  "role": "teacher"
}
```

## 6. Update Profile

### Request

```http
PATCH /api/auth/profile/
```

```json
{
  "email": "teachernew@example.com",
  "first_name": "John Updated"
}
```

### Response

```json
{
  "id": 1,
  "username": "teacher01",
  "email": "teachernew@example.com",
  "first_name": "John Updated",
  "last_name": "Doe",
  "role": "teacher"
}
```

## 7. Create Lesson Plan

### Request

```http
POST /api/lesson-plans/
```

```json
{
  "subject": "Science",
  "grade_level": "Grade 6",
  "topic": "Photosynthesis",
  "duration_minutes": 45,
  "learning_objectives": [
    "Explain the process of photosynthesis",
    "Identify the role of sunlight and water"
  ],
  "teaching_style": "inquiry",
  "notes": "Use simple classroom examples"
}
```

### Response

```json
{
  "id": 1,
  "created_by": 1,
  "created_by_username": "teacher01",
  "template": null,
  "template_name": null,
  "subject": "Science",
  "grade_level": "Grade 6",
  "topic": "Photosynthesis",
  "duration_minutes": 45,
  "learning_objectives": [
    "Explain the process of photosynthesis",
    "Identify the role of sunlight and water"
  ],
  "teaching_style": "inquiry",
  "notes": "Use simple classroom examples",
  "generated_plan": {},
  "status": "draft",
  "ai_model": "",
  "last_generated_at": null,
  "created_at": "2026-04-01T13:10:00Z",
  "updated_at": "2026-04-01T13:10:00Z"
}
```

## 8. Generate New Lesson Plan With AI

### Request

```http
POST /api/lesson-plans/generate/
```

```json
{
  "subject": "Math",
  "grade_level": "Grade 5",
  "topic": "Fractions",
  "duration_minutes": 40,
  "learning_objectives": [
    "Define fractions",
    "Compare simple fractions"
  ],
  "teaching_style": "standard",
  "notes": "Include quick assessment"
}
```

### Response

```json
{
  "id": 2,
  "created_by": 1,
  "created_by_username": "teacher01",
  "template": null,
  "template_name": null,
  "subject": "Math",
  "grade_level": "Grade 5",
  "topic": "Fractions",
  "duration_minutes": 40,
  "learning_objectives": [
    "Define fractions",
    "Compare simple fractions"
  ],
  "teaching_style": "standard",
  "notes": "Include quick assessment",
  "generated_plan": {
    "lesson_title": "Introduction to Fractions",
    "summary": "Students learn the meaning of fractions using visual examples.",
    "objectives": [
      "Define fractions",
      "Compare simple fractions"
    ],
    "materials_needed": [
      "Whiteboard",
      "Fraction cards"
    ],
    "lesson_sequence": [
      {
        "phase": "Warm up",
        "duration_minutes": 5,
        "teacher_activity": "Ask students where they see fractions in daily life.",
        "student_activity": "Share examples from food and objects."
      }
    ],
    "assessment_methods": [
      "Exit ticket"
    ],
    "differentiation_strategies": [
      "Pair support"
    ],
    "closure": "Review the meaning of numerator and denominator.",
    "homework": [
      "Complete a short worksheet"
    ],
    "teacher_notes": [
      "Use visuals for struggling learners"
    ]
  },
  "status": "generated",
  "ai_model": "gpt-5-mini",
  "last_generated_at": "2026-04-01T13:15:00Z",
  "created_at": "2026-04-01T13:15:00Z",
  "updated_at": "2026-04-01T13:15:00Z"
}
```

## 9. Generate Existing Lesson Plan

### Request

```http
POST /api/lesson-plans/1/generate/
```

### Response

```json
{
  "id": 1,
  "created_by": 1,
  "created_by_username": "teacher01",
  "template": null,
  "template_name": null,
  "subject": "Science",
  "grade_level": "Grade 6",
  "topic": "Photosynthesis",
  "duration_minutes": 45,
  "learning_objectives": [
    "Explain the process of photosynthesis",
    "Identify the role of sunlight and water"
  ],
  "teaching_style": "inquiry",
  "notes": "Use simple classroom examples",
  "generated_plan": {
    "lesson_title": "Introduction to Photosynthesis",
    "summary": "Students explore how plants make food.",
    "objectives": [
      "Explain the process of photosynthesis"
    ],
    "materials_needed": [
      "Chart paper",
      "Leaf diagram"
    ],
    "lesson_sequence": [
      {
        "phase": "Warm up",
        "duration_minutes": 5,
        "teacher_activity": "Introduce key vocabulary.",
        "student_activity": "Discuss prior knowledge."
      }
    ],
    "assessment_methods": [
      "Exit ticket"
    ],
    "differentiation_strategies": [
      "Pair work"
    ],
    "closure": "Review the main concept.",
    "homework": [
      "Draw the photosynthesis cycle"
    ],
    "teacher_notes": [
      "Keep examples simple"
    ]
  },
  "status": "generated",
  "ai_model": "gpt-5-mini",
  "last_generated_at": "2026-04-01T13:20:00Z",
  "created_at": "2026-04-01T13:10:00Z",
  "updated_at": "2026-04-01T13:20:00Z"
}
```

## 10. List Lesson Plans

### Request

```http
GET /api/lesson-plans/
```

### Response

```json
{
  "count": 2,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 1,
      "created_by": 1,
      "created_by_username": "teacher01",
      "template": null,
      "template_name": null,
      "subject": "Science",
      "grade_level": "Grade 6",
      "topic": "Photosynthesis",
      "duration_minutes": 45,
      "learning_objectives": [
        "Explain the process of photosynthesis"
      ],
      "teaching_style": "inquiry",
      "notes": "Use simple classroom examples",
      "generated_plan": {},
      "status": "draft",
      "ai_model": "",
      "last_generated_at": null,
      "created_at": "2026-04-01T13:10:00Z",
      "updated_at": "2026-04-01T13:10:00Z"
    }
  ]
}
```

## 11. Update Lesson Plan

### Request

```http
PATCH /api/lesson-plans/1/
```

```json
{
  "notes": "Add group discussion",
  "teaching_style": "differentiated"
}
```

### Response

```json
{
  "id": 1,
  "created_by": 1,
  "created_by_username": "teacher01",
  "template": null,
  "template_name": null,
  "subject": "Science",
  "grade_level": "Grade 6",
  "topic": "Photosynthesis",
  "duration_minutes": 45,
  "learning_objectives": [
    "Explain the process of photosynthesis"
  ],
  "teaching_style": "differentiated",
  "notes": "Add group discussion",
  "generated_plan": {},
  "status": "draft",
  "ai_model": "",
  "last_generated_at": null,
  "created_at": "2026-04-01T13:10:00Z",
  "updated_at": "2026-04-01T13:25:00Z"
}
```

## 12. List Templates

### Request

```http
GET /api/templates/
```

### Response

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 1,
      "name": "Standard Lesson Format",
      "description": "Basic format for daily lessons",
      "structure": {
        "sections": ["objectives", "activities", "assessment"]
      },
      "is_active": true,
      "created_by": 2,
      "created_by_username": "admin1",
      "created_at": "2026-04-01T13:05:00Z",
      "updated_at": "2026-04-01T13:05:00Z"
    }
  ]
}
```

## 13. Create Template

Admin only.

### Request

```http
POST /api/templates/
```

```json
{
  "name": "Standard Lesson Format",
  "description": "Basic format for daily lessons",
  "structure": {
    "sections": ["objectives", "activities", "assessment"]
  },
  "is_active": true
}
```

### Response

```json
{
  "id": 1,
  "name": "Standard Lesson Format",
  "description": "Basic format for daily lessons",
  "structure": {
    "sections": ["objectives", "activities", "assessment"]
  },
  "is_active": true,
  "created_by": 2,
  "created_by_username": "admin1",
  "created_at": "2026-04-01T13:05:00Z",
  "updated_at": "2026-04-01T13:05:00Z"
}
```

## 14. Usage Dashboard

Admin only.

### Request

```http
GET /api/dashboard/usage/
```

### Response

```json
{
  "users": {
    "total_users": 10,
    "active_users": 9,
    "teachers": 8,
    "admins": 2,
    "recent_signups": 3
  },
  "lesson_plans": {
    "total_plans": 25,
    "drafts": 7,
    "generated": 18,
    "generated_last_7_days": 6
  },
  "templates": {
    "total_templates": 4,
    "active_templates": 3
  }
}
```

## 15. Admin User Management

Admin only.

### Request

```http
POST /api/users/
```

```json
{
  "username": "admin2",
  "email": "admin2@example.com",
  "first_name": "Admin",
  "last_name": "Two",
  "password": "strongpass123",
  "role": "admin",
  "is_active": true
}
```

### Response

```json
{
  "id": 2,
  "username": "admin2",
  "email": "admin2@example.com",
  "first_name": "Admin",
  "last_name": "Two",
  "role": "admin",
  "is_active": true
}
```

## Common Error Response

```json
{
  "detail": "Authentication credentials were not provided."
}
```

Validation example:

```json
{
  "learning_objectives": [
    "Learning objectives must be a non-empty list of strings."
  ]
}
```

## 16. Create ACLEDA Payment Record

Protected endpoint.

### Request

```http
POST /api/payments/acleda/transactions/
```

Browser redirect example for `mpgs_card`:

```json
{
  "integration_type": "mpgs_card",
  "purchase_amount": "12.50",
  "purchase_currency": "USD",
  "purchase_description": "Lesson plan subscription",
  "item": "1",
  "quantity": 1,
  "expiry_time": 5,
  "success_url": "https://merchant.example.com/api/payments/acleda/return/success/",
  "error_url": "https://merchant.example.com/api/payments/acleda/return/error/"
}
```

Direct KHQR example:

```json
{
  "integration_type": "direct_khqr",
  "purchase_amount": "25.00",
  "purchase_currency": "USD",
  "purchase_description": "Walk-in payment",
  "item": "1",
  "quantity": 1,
  "expiry_time": 5,
  "terminal_id": "ABC",
  "counter_id": "Counter 1"
}
```

DeepLink example:

```json
{
  "integration_type": "deeplink",
  "purchase_amount": "10.00",
  "purchase_currency": "USD",
  "purchase_description": "Mobile payment",
  "item": "1",
  "quantity": 1,
  "expiry_time": 5,
  "opr_device": "android",
  "callback_url": "appmobile://merchant.com.kh/callback"
}
```

### Response

```json
{
  "id": 1,
  "created_by": 1,
  "created_by_username": "teacher01",
  "integration_type": "mpgs_card",
  "status": "created",
  "txid": "TX20260406124500ABCDEF1234",
  "invoice_id": "TX20260406124500ABCDEF1234",
  "purchase_amount": "12.50",
  "purchase_currency": "USD",
  "purchase_date": "2026-04-06",
  "purchase_description": "Lesson plan subscription",
  "item": "1",
  "quantity": 1,
  "expiry_time": 5,
  "success_url": "https://merchant.example.com/api/payments/acleda/return/success/",
  "error_url": "https://merchant.example.com/api/payments/acleda/return/error/",
  "callback_url": "",
  "payment_card": 1,
  "operation_type": null,
  "terminal_id": "",
  "counter_id": "",
  "opr_device": "",
  "session_id": "",
  "payment_token_id": null,
  "qr_value": "",
  "deeplink_url": "",
  "core_ref_num": "",
  "provider_result_code": null,
  "provider_error_details": "",
  "payment_result": "",
  "payment_type": "",
  "masked_card": "",
  "bank_transaction_id": "",
  "open_session_response": {},
  "last_status_response": {},
  "callback_payload": {},
  "metadata": {},
  "last_status_checked_at": null,
  "confirmed_at": null,
  "created_at": "2026-04-06T12:45:10Z",
  "updated_at": "2026-04-06T12:45:10Z",
  "redirect_data": null
}
```

## 17. Call ACLEDA openSessionV2

Protected endpoint.

### Request

```http
POST /api/payments/acleda/transactions/1/open-session/
```

### Response

```json
{
  "id": 1,
  "created_by": 1,
  "created_by_username": "teacher01",
  "integration_type": "mpgs_card",
  "status": "session_opened",
  "txid": "TX20260406124500ABCDEF1234",
  "invoice_id": "TX20260406124500ABCDEF1234",
  "purchase_amount": "12.50",
  "purchase_currency": "USD",
  "purchase_date": "2026-04-06",
  "purchase_description": "Lesson plan subscription",
  "item": "1",
  "quantity": 1,
  "expiry_time": 5,
  "success_url": "https://merchant.example.com/api/payments/acleda/return/success/",
  "error_url": "https://merchant.example.com/api/payments/acleda/return/error/",
  "callback_url": "",
  "payment_card": 1,
  "operation_type": null,
  "terminal_id": "",
  "counter_id": "",
  "opr_device": "",
  "session_id": "15AxMdTY9Gba0QmbAXKNcXaV0xY=",
  "payment_token_id": "5lFQsWyQUDdJfP2zcj50zDTVbJQ=",
  "qr_value": "",
  "deeplink_url": "",
  "core_ref_num": "",
  "provider_result_code": 0,
  "provider_error_details": "SUCCESS",
  "payment_result": "",
  "payment_type": "",
  "masked_card": "",
  "bank_transaction_id": "",
  "open_session_response": {
    "result": {
      "code": 0,
      "errorDetails": "SUCCESS"
    }
  },
  "last_status_response": {},
  "callback_payload": {},
  "metadata": {},
  "last_status_checked_at": null,
  "confirmed_at": null,
  "created_at": "2026-04-06T12:45:10Z",
  "updated_at": "2026-04-06T12:46:00Z",
  "redirect_data": {
    "url": "https://epaymentuat.acledabank.com.kh/MERCHANTNAME/paymentPage.jsp",
    "method": "POST",
    "fields": {
      "merchantID": "merchant-id",
      "sessionid": "15AxMdTY9Gba0QmbAXKNcXaV0xY=",
      "paymenttokenid": "5lFQsWyQUDdJfP2zcj50zDTVbJQ=",
      "description": "Lesson plan subscription",
      "expirytime": "5",
      "amount": "12.5",
      "quantity": "1",
      "item": "1",
      "invoiceid": "TX20260406124500ABCDEF1234",
      "currencytype": "USD",
      "transactionID": "TX20260406124500ABCDEF1234",
      "paymentCard": "1",
      "successUrlToReturn": "https://merchant.example.com/api/payments/acleda/return/success/",
      "errorUrl": "https://merchant.example.com/api/payments/acleda/return/error/"
    }
  }
}
```

Mode-specific behavior after `open-session`:

- `account_wallet`: returns browser `redirect_data` with `paymentCard` set to `"0"`.
- `mpgs_card`: returns browser `redirect_data` with `paymentCard` set to `"1"`.
- `khqr`: returns browser `redirect_data` and stores `operation_type` as `3`.
- `direct_khqr`: returns `qr_value`; `redirect_data` is `null`.
- `deeplink`: returns `deeplink_url`; `redirect_data` is `null`.

## 18. Get ACLEDA Redirect Payload

Protected endpoint for browser-based ACLEDA flows.

### Request

```http
GET /api/payments/acleda/transactions/1/redirect-data/
```

### Response

```json
{
  "url": "https://epaymentuat.acledabank.com.kh/MERCHANTNAME/paymentPage.jsp",
  "method": "POST",
  "fields": {
    "merchantID": "merchant-id",
    "sessionid": "15AxMdTY9Gba0QmbAXKNcXaV0xY=",
    "paymenttokenid": "5lFQsWyQUDdJfP2zcj50zDTVbJQ=",
    "description": "Lesson plan subscription",
    "expirytime": "5",
    "amount": "12.5",
    "quantity": "1",
    "item": "1",
    "invoiceid": "TX20260406124500ABCDEF1234",
    "currencytype": "USD",
    "transactionID": "TX20260406124500ABCDEF1234",
    "paymentCard": "1",
    "successUrlToReturn": "https://merchant.example.com/api/payments/acleda/return/success/",
    "errorUrl": "https://merchant.example.com/api/payments/acleda/return/error/"
  }
}
```

## 19. Refresh ACLEDA Transaction Status

Protected endpoint.

### Request

```http
POST /api/payments/acleda/transactions/1/refresh-status/
```

### Response

```json
{
  "id": 1,
  "status": "success",
  "payment_token_id": "5lFQsWyQUDdJfP2zcj50zDTVbJQ=",
  "core_ref_num": "FT221190F2J9PNL2",
  "provider_result_code": 0,
  "provider_error_details": "SUCCESS",
  "confirmed_at": "2026-04-06T12:49:02Z"
}
```

## 20. ACLEDA Callback URL

Public endpoint for bank-to-server notifications.

### Request

```http
POST /api/payments/acleda/callback/
```

```json
{
  "_maskedCard": "385555xxxx0005",
  "_paymenttokenid": "4fy80G/RKvByzUUI9nrY29L84fM=",
  "_resultCode": 0,
  "_paymentresult": "SUCCESS",
  "_paymenttype": "DINERS_CLUB CREDIT",
  "_amount": "10000",
  "_transactionid": "998437435"
}
```

### Response

```json
{
  "status": "ok",
  "payment_id": 1
}
```

## 21. Default ACLEDA Return URLs

Public endpoints you can use for `success_url` and `error_url` if you want the backend to receive the bank redirect before you manually call `refresh-status`.

### Request

```http
GET /api/payments/acleda/return/success/?paymenttokenid=5lFQsWyQUDdJfP2zcj50zDTVbJQ=
```

### Response

```json
{
  "outcome": "success",
  "payment_id": 1,
  "payment_token_id": "5lFQsWyQUDdJfP2zcj50zDTVbJQ=",
  "txid": null,
  "payload": {
    "paymenttokenid": "5lFQsWyQUDdJfP2zcj50zDTVbJQ="
  }
}
```
