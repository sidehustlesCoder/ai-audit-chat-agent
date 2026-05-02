# AI Chat Agent – Audit Issue Analyst

An AI-powered chat interface for querying audit issue data stored in Amazon Athena using natural language. It translates conversational queries into precise SQL, executes them against Athena, and renders the data securely and instantly.

![Python](https://img.shields.io/badge/Python-3.10+-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-green)
![Gemini](https://img.shields.io/badge/Google_Gemini-Flash_Lite-purple)
![Athena](https://img.shields.io/badge/Amazon-Athena-orange)

## Features

- **Natural Language Queries** – Ask questions in plain English; the AI (Google Gemini) converts them to Athena SQL automatically, strictly adhering to the schema.
- **Blazing Fast Results** – Optimized to bypass heavy LLM data processing. Results are formatted dynamically into tables immediately after Athena executes the query.
- **Interactive Data Tables** – Query results are rendered in beautiful, sortable tables with color-coded status badges.
- **SQL Transparency** – Dynamically toggle "Show SQL" to instantly reveal or hide the generated query behind any answer.
- **Quick Query Shortcuts** – One-click access to common audit queries directly from the sidebar.
- **Graceful Error Handling** – Built-in interception for API rate limits and SQL errors with user-friendly fallback messages.

## Architecture

```text
┌─────────────┐    ┌──────────────┐    ┌──────────────┐    ┌─────────┐
│   Browser    │───▶│   FastAPI     │───▶│ Google Gemini│    │         │
│  (Chat UI)   │◀───│   Backend    │    │  (NL → SQL)  │    │ Amazon  │
│              │    │              │───▶│              │    │ Athena  │
│              │    │              │◀───│              │    │         │
└─────────────┘    └──────────────┘    └──────────────┘    └─────────┘
                          │                                      ▲
                          └──────────────────────────────────────┘
                                    Execute SQL
```

## Data Source

- **S3 Location**: `s3://prcfiles/AuditIssues/`
- **Table**: `audit_issues`

| Column         | Type   | Description                        |
|---------------|--------|------------------------------------|
| `report_name` | string | Name of the audit report           |
| `created_date`| date   | Date when the issue was created    |
| `status`      | string | Status (Open, Closed, ReadyToPublish, In Progress) |
| `template_id` | string | Identifier of the audit template   |

## Setup

### 1. Clone & Install

Ensure you are using Python 3.10+.
```bash
cd AI-Chat-Agent
pip install -r requirements.txt
```

### 2. Configure Environment

Copy the example environment file:
```bash
cp .env.example .env
```

Edit `.env` with your credentials:

```env
# AWS Configuration
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
AWS_REGION=ap-south-1

# Athena Configuration
ATHENA_DATABASE=default
ATHENA_S3_OUTPUT=s3://your-bucket/athena-results/
ATHENA_WORKGROUP=primary

# Google Gemini Configuration
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-flash-lite-latest
```
*(Note: Using `gemini-flash-lite-latest` or `gemini-1.5-flash` is highly recommended to avoid the strict daily limits imposed on preview models).*

### 3. Run the Server

```bash
uvicorn app:app --reload --port 8000
```

Open [http://localhost:8000](http://localhost:8000) in your browser to start querying.

## Example Queries

| Question | What it does |
|----------|-------------|
| "Give me all A-CS audit records" | Template-specific lookup filtering for `A-CS` |
| "Fetch A-CS audit data for 26-06-2014" | Combines template ID with date casting |
| "Get Polyethylene report data with ReadyToPublish on 2013-09-11" | Combines strict string matching with date filters |

## API Endpoints

| Method | Endpoint       | Description                    |
|--------|---------------|--------------------------------|
| GET    | `/`            | Serves the frontend chat UI    |
| POST   | `/api/chat`    | Main chat endpoint for querying|

### POST `/api/chat`

**Request payload:**
```json
{
  "message": "How many open issues are there?",
  "session_id": "optional-uuid"
}
```
*(Note: The `show_sql` setting is now managed dynamically entirely on the frontend via CSS toggling).*

## Performance Note
The application has been explicitly optimized to execute the LLM inference (NL-to-SQL) *only* prior to the Athena query. To keep response times blazing fast and conserve API rate limits, post-query data is tabulated dynamically without a second round-trip to the Gemini API. 

## License

Internal use – RBI.
