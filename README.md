# Python Fast Explore API

REST API untuk **User Management** yang dibangun dengan **FastAPI** dan **PostgreSQL**. Proyek ini merupakan eksplorasi best-practice pengembangan API Python modern, mencakup layered architecture, validasi input ketat, dan sistem logging end-to-end berbasis Trace ID.

---

## Daftar Isi

- [Gambaran Umum](#gambaran-umum)
- [Fitur](#fitur)
- [Arsitektur & Struktur Proyek](#arsitektur--struktur-proyek)
- [Teknologi](#teknologi)
- [Cara Instalasi](#cara-instalasi)
- [Konfigurasi](#konfigurasi)
- [Menjalankan Aplikasi](#menjalankan-aplikasi)
- [API Endpoints](#api-endpoints)
  - [System](#system)
  - [Users](#users)
  - [Query Parameters](#query-parameters)
  - [Contoh Request & Response](#contoh-request--response)
- [Validasi Input](#validasi-input)
- [Error Reference](#error-reference)
- [Sistem Logging & Trace ID](#sistem-logging--trace-id)
- [Database Schema](#database-schema)
- [Pengembangan Lebih Lanjut](#pengembangan-lebih-lanjut)
- [Troubleshooting](#troubleshooting)

---

## Gambaran Umum

Aplikasi ini menyediakan CRUD lengkap untuk entitas **User** tanpa autentikasi (no-auth by design). Fokus utama proyek:

- **Layered architecture** — Router → Service → Repository, setiap lapisan punya tanggung jawab tunggal
- **Validasi ketat** — Pydantic v2 untuk request masuk, duplikat dicek di service layer sebelum menyentuh DB
- **Observability** — Setiap request mendapat `trace_id` unik yang tampil di semua baris log, memudahkan tracing dari ujung ke ujung
- **Async full-stack** — FastAPI + SQLAlchemy asyncio + asyncpg, tidak ada blocking I/O

---

## Fitur

| Fitur | Detail |
|---|---|
| **CRUD User** | Create, Read (list paginasi + by ID), Update full & partial, Delete permanen |
| **Soft Delete** | Endpoint `/activate` dan `/deactivate` tanpa menghapus record dari DB |
| **Paginasi** | `page` + `page_size` di semua list endpoint, respons sertakan `total_pages` |
| **Filter** | Filter list user berdasarkan `is_active` (aktif / nonaktif / semua) |
| **Validasi Input** | Format username, email (RFC 5322), phone; field wajib & opsional dengan pesan error spesifik |
| **Duplikat Check** | Username dan email dicek unik di service layer sebelum query INSERT |
| **Health Check** | `GET /health` — ping DB, ukur latensi, hitung uptime sejak startup |
| **Echo Request** | `ANY /echo` — pantulkan balik semua detail request (method, header, body, client) |
| **Trace ID** | UUID per request via `ContextVar`, tampil di semua log, dikembalikan di header `X-Trace-ID` |
| **Logging Terstruktur** | Format konsisten ke konsol + file harian, rotasi otomatis, simpan 30 hari |
| **Docs Interaktif** | Swagger UI (`/docs`) dan ReDoc (`/redoc`) otomatis dari kode |
| **Async** | Seluruh stack I/O non-blocking: FastAPI + SQLAlchemy async + asyncpg |

---

## Arsitektur & Struktur Proyek

```
python-fast-explore-api/
├── app/
│   ├── main.py                      # Entry point: inisialisasi app, middleware, exception handlers
│   ├── core/
│   │   ├── config.py                # Settings — baca .env via pydantic-settings
│   │   ├── database.py              # Async engine, session factory, Base ORM declarative
│   │   ├── logger.py                # Setup logging + ContextVar trace_id
│   │   └── state.py                 # App-level mutable state (start_time untuk uptime)
│   ├── middleware/
│   │   └── trace_logging.py         # Assign trace_id, log request masuk & response keluar
│   ├── models/
│   │   └── user.py                  # SQLAlchemy ORM model — tabel user_management.users
│   ├── schemas/
│   │   └── user.py                  # Pydantic v2 schemas: UserCreate, UserUpdate, UserResponse
│   ├── repositories/
│   │   └── user_repository.py       # Data-access layer — query DB, tidak ada business logic
│   ├── services/
│   │   └── user_service.py          # Business-logic layer — validasi unik, orchestrasi repo
│   └── routers/
│       ├── system_router.py         # GET /health, ANY /echo
│       └── user_router.py           # CRUD /api/v1/users — routing + DI
├── logs/                            # File log harian (daily rotating)
│   └── .gitkeep
├── sql/
│   ├── ddl.sql                      # DDL: schema, tabel, index, trigger auto-update updated_at
│   └── dml.sql                      # DML: seed data awal (5 user contoh)
├── .env.example                     # Template variabel environment
├── .gitignore                       # Exclude: venv, __pycache__, .env, .claude/, dll.
├── requirements.txt
└── README.md
```

### Alur Request (Layered Architecture)

```
Client
  │
  │  Request + optional X-Trace-ID header
  ▼
┌─────────────────────────────────────────┐
│  TraceLoggingMiddleware                 │
│  • Baca X-Trace-ID header atau gen UUID │
│  • Set trace_id ke ContextVar           │
│  • Log "→ REQUEST method path"          │
└──────────────────┬──────────────────────┘
                   │
  ▼
┌─────────────────────────────────────────┐
│  Router (user_router / system_router)   │
│  • Route matching                       │
│  • Inject dependencies (DB session)     │
│  • Validasi schema via Pydantic         │
└──────────────────┬──────────────────────┘
                   │
  ▼
┌─────────────────────────────────────────┐
│  Service (user_service)                 │
│  • Business logic                       │
│  • Cek duplikat username/email          │
│  • Raise HTTP 404 / 409 jika perlu      │
└──────────────────┬──────────────────────┘
                   │
  ▼
┌─────────────────────────────────────────┐
│  Repository (user_repository)           │
│  • Query PostgreSQL via SQLAlchemy      │
│  • SELECT / INSERT / UPDATE / DELETE    │
└──────────────────┬──────────────────────┘
                   │
  ▼
  PostgreSQL (schema: user_management)

  ──── Response path (kebalikannya) ────▶

  TraceLoggingMiddleware
  • Log "← RESPONSE status Xms"
  • Tambah X-Trace-ID ke response header

  ──────────────────────────────────────▶ Client
```

Setiap baris log di semua layer membawa `trace_id` yang sama, sehingga satu request bisa di-trace end-to-end hanya dengan filter satu nilai.

---

## Teknologi

| Package | Versi Minimum | Kegunaan |
|---|---|---|
| **Python** | 3.12 | Runtime |
| **FastAPI** | 0.115 | Web framework async, auto-docs OpenAPI |
| **Uvicorn** | 0.30 | ASGI server |
| **SQLAlchemy** | 2.0 | ORM + async engine |
| **asyncpg** | 0.29 | Driver PostgreSQL async (native) |
| **Pydantic v2** | 2.7 | Validasi & serialisasi data |
| **pydantic-settings** | 2.3 | Load konfigurasi dari `.env` |
| **email-validator** | 2.2 | Validasi format email (RFC 5322) |
| **python-dotenv** | 1.0 | Fallback load `.env` |
| **PostgreSQL** | 14 | Database relasional |

---

## Cara Instalasi

### 1. Prasyarat

- **Python 3.12 atau 3.13** — disarankan pakai `pyenv-win` (Windows) untuk mengelola versi
- **PostgreSQL 14+** — berjalan dan dapat diakses secara lokal atau remote
- **Git**

> **Tips pyenv-win:** Setelah install pyenv-win, jalankan `pyenv global 3.13.13` untuk set versi default.

### 2. Clone Repository

```bash
git clone https://github.com/<your-org>/python-fast-explore-api.git
cd python-fast-explore-api
```

### 3. Buat Virtual Environment

```bash
# Windows — PowerShell
python -m venv .venv
.venv\Scripts\Activate.ps1

# Mac / Linux
python -m venv .venv
source .venv/bin/activate
```

Setelah aktif, prompt terminal menampilkan `(.venv)`.

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 5. Siapkan Database PostgreSQL

Buat database `python_explore` terlebih dahulu, lalu jalankan SQL secara berurutan:

```bash
# Buat database (jika belum ada)
psql -U postgres -c "CREATE DATABASE python_explore;"

# Jalankan DDL (schema, tabel, index, trigger)
psql -U postgres -d python_explore -f sql/ddl.sql

# Jalankan DML — seed data 5 user contoh (opsional)
psql -U postgres -d python_explore -f sql/dml.sql
```

> Alternatif: buka file `.sql` via DBeaver, pgAdmin, atau tool SQL apa pun dan eksekusi secara manual.

### 6. Konfigurasi Environment

```bash
# Windows
copy .env.example .env
notepad .env

# Mac / Linux
cp .env.example .env
nano .env
```

Isi minimal yang perlu diubah:

```env
DATABASE_URL=postgresql+asyncpg://postgres:PASSWORD_ANDA@localhost:5432/python_explore
```

---

## Konfigurasi

Semua variabel dibaca dari file `.env`. Dapat juga di-override langsung via environment variable sistem.

| Variable | Default | Keterangan |
|---|---|---|
| `APP_NAME` | `User Management API` | Nama tampil di docs & log |
| `APP_VERSION` | `1.0.0` | Versi aplikasi |
| `DEBUG` | `false` | Jika `true`, aktifkan SQL echo ke konsol |
| `HOST` | `0.0.0.0` | Bind address server |
| `PORT` | `8000` | Port server |
| `DATABASE_URL` | `postgresql+asyncpg://postgres:postgres@localhost:5432/python_explore` | Connection string PostgreSQL — **wajib diubah** |
| `DB_POOL_SIZE` | `5` | Jumlah koneksi permanen di pool |
| `DB_MAX_OVERFLOW` | `10` | Koneksi ekstra di atas pool (sementara) |
| `DB_ECHO` | `false` | Print query SQL mentah ke konsol |
| `LOG_LEVEL` | `INFO` | Level log: `DEBUG` / `INFO` / `WARNING` / `ERROR` / `CRITICAL` |
| `LOG_DIR` | `logs` | Folder penyimpanan file log harian |

**Contoh `.env` lengkap:**

```env
APP_NAME="User Management API"
APP_VERSION="1.0.0"
DEBUG=false

HOST=0.0.0.0
PORT=8000

DATABASE_URL=postgresql+asyncpg://postgres:rahasia@localhost:5432/python_explore
DB_POOL_SIZE=5
DB_MAX_OVERFLOW=10
DB_ECHO=false

LOG_LEVEL=INFO
LOG_DIR=logs
```

---

## Menjalankan Aplikasi

```bash
# Development — auto-reload saat ada perubahan file
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Production — multi-worker (gunakan jumlah CPU × 2 + 1 sebagai acuan)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

Setelah berjalan, akses:

| URL | Keterangan |
|---|---|
| `http://localhost:8000/docs` | Swagger UI — interaktif, bisa langsung uji endpoint |
| `http://localhost:8000/redoc` | ReDoc — dokumentasi API yang lebih rapi |
| `http://localhost:8000/health` | Health check — status app + koneksi database |
| `http://localhost:8000/echo` | Echo endpoint — debug request/response |

Log startup yang normal terlihat seperti ini:

```
2026-06-04 10:00:00.001 | INFO     | trace_id=- | app.main | Starting up User Management API v1.0.0
2026-06-04 10:00:00.002 | INFO     | trace_id=- | app.main | Database: localhost:5432/python_explore
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8000
```

---

## API Endpoints

### System

| Method | Path | Deskripsi | Response |
|---|---|---|---|
| `GET` | `/health` | Status app + ping database + uptime | 200 |
| `GET` `POST` `PUT` `PATCH` `DELETE` | `/echo` | Echo seluruh detail request kembali ke client | 200 |
| `GET` | `/docs` | Swagger UI interaktif | 200 |
| `GET` | `/redoc` | ReDoc dokumentasi | 200 |
| `GET` | `/openapi.json` | OpenAPI schema mentah | 200 |

### Users

Base URL: `/api/v1/users`

| Method | Path | Deskripsi | Status Code |
|---|---|---|---|
| `GET` | `/api/v1/users` | List semua user dengan paginasi dan filter | 200 |
| `GET` | `/api/v1/users/{id}` | Detail satu user berdasarkan ID | 200, 404 |
| `POST` | `/api/v1/users` | Buat user baru | 201, 409, 422 |
| `PUT` | `/api/v1/users/{id}` | Update penuh — semua field harus disertakan | 200, 404, 409, 422 |
| `PATCH` | `/api/v1/users/{id}` | Update sebagian — hanya field yang dikirim yang berubah | 200, 404, 409, 422 |
| `PATCH` | `/api/v1/users/{id}/activate` | Aktifkan user (`is_active = true`), idempoten | 200, 404 |
| `PATCH` | `/api/v1/users/{id}/deactivate` | Nonaktifkan user (`is_active = false`), idempoten | 200, 404 |
| `DELETE` | `/api/v1/users/{id}` | Hapus user secara permanen dari database | 204, 404 |

> **PUT vs PATCH:** `PUT` menggunakan schema `UserCreate` sehingga semua field wajib disertakan. `PATCH` menggunakan `UserUpdate` di mana semua field opsional — hanya field yang dikirim yang diperbarui, field lain tetap.

### Query Parameters

**`GET /api/v1/users`**

| Parameter | Tipe | Default | Validasi | Keterangan |
|---|---|---|---|---|
| `page` | integer | `1` | ≥ 1 | Nomor halaman |
| `page_size` | integer | `20` | 1 – 100 | Jumlah item per halaman |
| `is_active` | boolean | *(tidak difilter)* | `true` / `false` | Jika tidak disertakan, semua user dikembalikan |

---

### Contoh Request & Response

#### `POST /api/v1/users` — Buat User Baru

```http
POST /api/v1/users
Content-Type: application/json

{
  "username": "budi_s",
  "email": "budi@example.com",
  "full_name": "Budi Santoso",
  "phone": "081200000010",
  "is_active": true
}
```

```json
// 201 Created
{
  "id": 6,
  "username": "budi_s",
  "email": "budi@example.com",
  "full_name": "Budi Santoso",
  "phone": "081200000010",
  "is_active": true,
  "created_at": "2026-06-04T10:00:00.123456+00:00",
  "updated_at": "2026-06-04T10:00:00.123456+00:00"
}
```

---

#### `GET /api/v1/users` — List User (Paginasi + Filter)

```http
GET /api/v1/users?page=1&page_size=3&is_active=true
```

```json
// 200 OK
{
  "total": 4,
  "page": 1,
  "page_size": 3,
  "total_pages": 2,
  "data": [
    {
      "id": 1,
      "username": "admin",
      "email": "admin@example.com",
      "full_name": "Administrator",
      "phone": "081200000001",
      "is_active": true,
      "created_at": "2026-06-04T09:00:00+00:00",
      "updated_at": "2026-06-04T09:00:00+00:00"
    },
    { "..." : "..." }
  ]
}
```

---

#### `GET /api/v1/users/{id}` — Detail User

```http
GET /api/v1/users/1
```

```json
// 200 OK
{
  "id": 1,
  "username": "admin",
  "email": "admin@example.com",
  "full_name": "Administrator",
  "phone": "081200000001",
  "is_active": true,
  "created_at": "2026-06-04T09:00:00+00:00",
  "updated_at": "2026-06-04T09:00:00+00:00"
}
```

---

#### `PATCH /api/v1/users/{id}` — Partial Update

```http
PATCH /api/v1/users/6
Content-Type: application/json

{
  "phone": "081299990000",
  "is_active": false
}
```

```json
// 200 OK — hanya phone dan is_active yang berubah, field lain tetap
{
  "id": 6,
  "username": "budi_s",
  "email": "budi@example.com",
  "full_name": "Budi Santoso",
  "phone": "081299990000",
  "is_active": false,
  "created_at": "2026-06-04T10:00:00+00:00",
  "updated_at": "2026-06-04T10:05:00+00:00"
}
```

---

#### `DELETE /api/v1/users/{id}` — Hapus User

```http
DELETE /api/v1/users/6
```

```
// 204 No Content — body kosong
```

---

#### `GET /health` — Health Check

```http
GET /health
```

```json
// 200 OK — database oke
{
  "status": "healthy",
  "trace_id": "3f2e1a4b-8c7d-4e5f-9a0b-1c2d3e4f5a6b",
  "timestamp": "2026-06-04T10:00:00.123456+00:00",
  "uptime_seconds": 342.517,
  "app": {
    "name": "User Management API",
    "version": "1.0.0",
    "debug": false
  },
  "components": {
    "database": {
      "status": "healthy",
      "latency_ms": 1.832
    }
  }
}
```

```json
// 200 OK — database bermasalah (status menjadi "degraded")
{
  "status": "degraded",
  "trace_id": "...",
  "timestamp": "...",
  "uptime_seconds": 342.517,
  "app": { "..." : "..." },
  "components": {
    "database": {
      "status": "unhealthy",
      "latency_ms": null,
      "error": "could not connect to server: Connection refused"
    }
  }
}
```

---

#### `POST /echo` — Echo Request (tersedia semua method)

```http
POST /echo?source=test&env=dev
Content-Type: application/json
X-Trace-ID: my-custom-trace-123

{
  "hello": "world",
  "count": 42
}
```

```json
// 200 OK
{
  "trace_id": "my-custom-trace-123",
  "timestamp": "2026-06-04T10:00:01.000000+00:00",
  "request": {
    "method": "POST",
    "url": "http://localhost:8000/echo?source=test&env=dev",
    "path": "/echo",
    "query_params": {
      "source": "test",
      "env": "dev"
    },
    "headers": {
      "content-type": "application/json",
      "accept": "*/*",
      "x-trace-id": "my-custom-trace-123",
      "user-agent": "curl/8.0.0"
    },
    "client": {
      "host": "127.0.0.1",
      "port": 54321
    },
    "body": {
      "size_bytes": 30,
      "encoding": "json",
      "content": {
        "hello": "world",
        "count": 42
      }
    }
  }
}
```

Aturan decode body:

| `Content-Type` | `encoding` | `content` |
|---|---|---|
| `application/json` | `json` | Object / array JSON |
| `text/*` atau `application/x-www-form-urlencoded` | `text` | String biasa |
| Binary / tidak dikenal | `base64` | String base64 |
| Tidak ada body | `none` | `null` |

---

## Validasi Input

### Field `UserCreate` (POST / PUT)

| Field | Wajib | Aturan |
|---|---|---|
| `username` | Ya | 3–50 karakter; hanya huruf kecil, angka, `_`, `-`; dikonversi lowercase otomatis; unik di DB |
| `email` | Ya | Format email valid (RFC 5322); unik di DB |
| `full_name` | Ya | 1–255 karakter; tidak boleh kosong atau hanya spasi |
| `phone` | Tidak | Default `""`; jika diisi max 20 karakter; hanya angka, `+`, `-`, spasi, `()` |
| `is_active` | Tidak | Default `true`; boolean |

### Field `UserUpdate` (PATCH)

Semua field sama persis dengan `UserCreate` namun **seluruhnya opsional**. Satu kondisi wajib: **minimal satu field harus dikirimkan**, jika tidak ada satu pun field yang disertakan maka request akan ditolak dengan `422`.

### Contoh Error Validasi (422)

```json
{
  "trace_id": "3f2e1a4b-...",
  "detail": "Request validation failed",
  "errors": [
    {
      "field": "body → username",
      "message": "Username may only contain lowercase letters, digits, underscores, and hyphens",
      "type": "value_error"
    },
    {
      "field": "body → email",
      "message": "value is not a valid email address: An email address must have an @-sign",
      "type": "value_error"
    }
  ]
}
```

---

## Error Reference

Semua response error menyertakan `trace_id` untuk korelasi dengan log server.

| HTTP Status | Kondisi | Contoh `detail` |
|---|---|---|
| `404 Not Found` | User dengan ID tersebut tidak ada | `"User with id=99 not found"` |
| `409 Conflict` | Username atau email sudah dipakai user lain | `"Username 'admin' is already taken"` |
| `422 Unprocessable Entity` | Field tidak lolos validasi Pydantic | Lihat array `errors` di response |
| `500 Internal Server Error` | Exception tidak terduga di server | `"An unexpected error occurred. Please contact support."` |

**Format umum error response:**

```json
{
  "trace_id": "3f2e1a4b-8c7d-4e5f-9a0b-1c2d3e4f5a6b",
  "detail": "pesan error"
}
```

**Format error 422 (validasi):**

```json
{
  "trace_id": "...",
  "detail": "Request validation failed",
  "errors": [
    {
      "field": "body → <nama_field>",
      "message": "<pesan spesifik>",
      "type": "<tipe_error_pydantic>"
    }
  ]
}
```

---

## Sistem Logging & Trace ID

### Format Log

Setiap baris log mengikuti format yang seragam:

```
YYYY-MM-DD HH:MM:SS.mmm | LEVEL    | trace_id=<uuid> | <logger.name> | <pesan>
```

### Contoh Output Nyata (satu request POST)

```
2026-06-04 10:00:00.001 | INFO     | trace_id=3f2e1a4b-8c7d-4e5f-9a0b-1c2d3e4f5a6b | app.middleware       | → REQUEST  POST /api/v1/users | client=127.0.0.1 | user-agent=curl/8.0.0
2026-06-04 10:00:00.002 | INFO     | trace_id=3f2e1a4b-8c7d-4e5f-9a0b-1c2d3e4f5a6b | app.services.user    | create_user username='budi_s' email='budi@example.com'
2026-06-04 10:00:00.003 | INFO     | trace_id=3f2e1a4b-8c7d-4e5f-9a0b-1c2d3e4f5a6b | app.repositories.user| Created user id=6 username='budi_s'
2026-06-04 10:00:00.004 | INFO     | trace_id=3f2e1a4b-8c7d-4e5f-9a0b-1c2d3e4f5a6b | app.middleware       | ← RESPONSE POST /api/v1/users | status=201 | 3.21ms
```

Keempat baris di atas berasal dari satu request yang sama — identifiable hanya dari satu nilai `trace_id`.

### Cara Kerja Trace ID

```
Client Request
  │
  │  [X-Trace-ID: abc-123]  ←── header opsional
  ▼
TraceLoggingMiddleware
  ├── Ada header X-Trace-ID?  → pakai nilai tersebut
  └── Tidak ada?              → generate UUID v4 baru
        │
        ▼
  trace_id_var.set("abc-123")     ← ContextVar — aman untuk async concurrent
        │
        ├──▶ Router log:     trace_id=abc-123
        ├──▶ Service log:    trace_id=abc-123
        ├──▶ Repository log: trace_id=abc-123
        │
  Response Header: X-Trace-ID: abc-123  ←── dikembalikan ke client
```

- **`contextvars.ContextVar`** — bukan `threading.local`. Aman untuk async, setiap coroutine mendapat konteks isolasi sendiri.
- Jika client mengirim `X-Trace-ID` → trace_id tersebut dipakai (berguna untuk distributed tracing lintas service).
- Jika tidak → UUID v4 baru di-generate per request.

### Level Log

| Level | Kapan Digunakan |
|---|---|
| `DEBUG` | Query DB, jumlah record yang di-fetch, detail internal (dev only) |
| `INFO` | Request masuk/keluar, operasi CRUD berhasil (create/update/delete) |
| `WARNING` | User tidak ditemukan (404), konflik duplikat (409) |
| `ERROR` | Exception tidak terduga, DB tidak bisa dijangkau |

Ubah level via `LOG_LEVEL=DEBUG` di `.env` untuk melihat semua query SQL dan detail internal.

### File Log

```
logs/
├── app-2026-06-04.log   ← hari ini (aktif ditulis)
├── app-2026-06-03.log   ← kemarin
├── app-2026-06-02.log
└── ...                  ← otomatis dihapus setelah 30 hari
```

**Monitor log secara real-time:**

```bash
# Windows (PowerShell)
Get-Content logs\app-2026-06-04.log -Wait -Tail 50

# Mac / Linux
tail -f logs/app-$(date +%Y-%m-%d).log

# Filter berdasarkan trace_id tertentu
grep "3f2e1a4b" logs/app-2026-06-04.log

# Filter hanya error
grep "ERROR" logs/app-2026-06-04.log
```

---

## Database Schema

Semua objek berada di schema PostgreSQL: **`user_management`**

### Tabel `users`

| Kolom | Tipe | Constraint | Keterangan |
|---|---|---|---|
| `id` | `BIGSERIAL` | `PRIMARY KEY` | Auto-increment ID |
| `username` | `VARCHAR(50)` | `NOT NULL`, `UNIQUE` | Login identifier, max 50 karakter |
| `email` | `VARCHAR(255)` | `NOT NULL`, `UNIQUE` | Alamat email unik |
| `full_name` | `VARCHAR(255)` | `NOT NULL` | Nama tampil / nama lengkap |
| `phone` | `VARCHAR(20)` | `NOT NULL`, `DEFAULT ''` | Nomor telepon — string kosong jika tidak diisi |
| `is_active` | `BOOLEAN` | `NOT NULL`, `DEFAULT TRUE` | Flag aktif/nonaktif untuk soft delete |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT NOW()` | Timestamp pembuatan record |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT NOW()` | Timestamp update terakhir |

### Index

| Index | Kolom | Kegunaan |
|---|---|---|
| `pk_users` | `id` | Primary key lookup |
| `uq_users_username` | `username` | Unique constraint + fast lookup |
| `uq_users_email` | `email` | Unique constraint + fast lookup |
| `idx_users_email` | `email` | Optimasi query filter by email |
| `idx_users_is_active` | `is_active` | Optimasi filter aktif/nonaktif |

### Trigger

`trg_users_updated_at` — dijalankan `BEFORE UPDATE` pada setiap row, memanggil fungsi `fn_set_updated_at()` yang men-set `updated_at = NOW()` secara otomatis. Tidak perlu diurus dari sisi aplikasi.

---

## Pengembangan Lebih Lanjut

Fitur-fitur yang bisa ditambahkan sebagai langkah berikutnya:

| Fitur | Teknologi / Pendekatan |
|---|---|
| **Autentikasi & Otorisasi** | JWT via `python-jose`, OAuth2 dengan FastAPI Security |
| **Rate Limiting** | `slowapi` (wrapper Limits untuk FastAPI) |
| **Caching** | Redis via `redis-py` async, cache response list |
| **Database Migration** | `Alembic` — versi schema terstruktur, rollback aman |
| **Search & Sort** | Full-text search username/email, multi-column sort |
| **Unit Tests** | `pytest` + `pytest-asyncio` + `httpx.AsyncClient` |
| **Integration Tests** | Database real (bukan mock), fixture seed data |
| **Docker** | `Dockerfile` + `docker-compose.yml` (app + PostgreSQL) |
| **CI/CD** | GitHub Actions: lint, test, build image, deploy |
| **Password Hashing** | `bcrypt` / `passlib` — persiapan fitur auth |
| **Audit Log** | Tabel `audit_log` + trigger / service layer hook |
| **Metrics** | `prometheus-fastapi-instrumentator` — endpoint `/metrics` |
| **Request ID di Header** | Standarisasi pakai `X-Request-ID` (RFC) selain trace_id |
| **Pagination Cursor** | Cursor-based pagination untuk performa dataset besar |

---

## Troubleshooting

### `ModuleNotFoundError: No module named 'app'`

Pastikan menjalankan `uvicorn` dari root direktori proyek (tempat folder `app/` berada), bukan dari dalam folder `app/`.

```bash
# Benar (dari root)
cd python-fast-explore-api
uvicorn app.main:app --reload

# Salah
cd python-fast-explore-api/app
uvicorn main:app --reload
```

---

### `asyncpg.exceptions.InvalidCatalogNameError: database "python_explore" does not exist`

Database belum dibuat. Buat dulu:

```bash
psql -U postgres -c "CREATE DATABASE python_explore;"
psql -U postgres -d python_explore -f sql/ddl.sql
```

---

### `asyncpg.exceptions.InvalidPasswordError` / `Connection refused`

Periksa `DATABASE_URL` di file `.env`. Pastikan host, port, username, password, dan nama database sudah benar.

```bash
# Test koneksi langsung
psql "postgresql://postgres:PASSWORD@localhost:5432/python_explore"
```

---

### `Schema "user_management" does not exist`

DDL belum dijalankan. Jalankan:

```bash
psql -U postgres -d python_explore -f sql/ddl.sql
```

---

### `pydantic_settings.env_settings.SecretsDirectoryNotFoundError`

File `.env` tidak ditemukan. Salin dari template:

```bash
copy .env.example .env   # Windows
cp .env.example .env     # Mac/Linux
```

---

### `uvicorn` tidak ditemukan / `python` tidak dikenal

Virtual environment belum diaktifkan. Aktifkan dulu:

```bash
# Windows
.venv\Scripts\Activate.ps1

# Mac/Linux
source .venv/bin/activate
```

---

### Health check mengembalikan `"status": "degraded"`

Database tidak dapat dijangkau saat health check dijalankan. Periksa:
1. PostgreSQL service berjalan (`pg_isready -h localhost -p 5432`)
2. `DATABASE_URL` di `.env` sudah benar
3. Tidak ada firewall yang memblokir port 5432
