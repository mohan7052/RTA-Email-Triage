# RTA Email Triage System - Modular Architecture

## Overview

The RTA Email Triage System is designed as a modular, scalable AI-powered solution for handling 500-600 emails daily. It integrates with Outlook via Microsoft Graph API, processes emails through multiple AI stages, and ensures compliance with SEBI/AMFI regulations.

**Architecture Principles**:
- **Modular Design**: Each component has a single responsibility
- **Async-First**: All I/O operations use async/await for scalability
- **Type Safety**: Pydantic models throughout
- **Error Resilience**: Retry logic, exponential backoff, graceful degradation
- **Compliance-First**: RAG system prevents hallucination

---

## High-Level Architecture Diagram

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Outlook       │    │   FastAPI       │    │   Decision      │
│   Integration   │◄──►│   REST API      │◄──►│   Engine        │
│                 │    │                 │    │                 │
│ • OAuth2 Auth   │    │ • 13 Endpoints  │    │ • Rule-Based     │
│ • Email Fetch   │    │ • Health Checks │    │ • Escalation     │
│ • Auto-Reply    │    │ • Batch Process │    │ • Team Routing   │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Preprocessing │    │   LLM Service   │    │   RAG System    │
│                 │    │                 │    │                 │
│ • HTML Clean    │    │ • Classification │    │ • Vector DB     │
│ • Signature Rem │    │ • Extraction    │    │ • Compliance     │
│ • Normalization │    │ • Generation    │    │ • Retrieval      │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                                       │
                                                       ▼
                                               ┌─────────────────┐
                                               │   Orchestrator   │
                                               │                 │
                                               │ • Pipeline Mgmt  │
                                               │ • Error Handling │
                                               │ • Result Compile │
                                               └─────────────────┘
```

---

## Module Breakdown

### 1. Configuration Layer (`src/config.py`)

**Purpose**: Centralized settings management with environment variable support

**Key Components**:
- `Settings` class (Pydantic BaseSettings)
- OpenAI API configuration
- RAG settings (FAISS, embeddings)
- Classification thresholds
- Database paths
- Logging configuration
- **NEW**: Azure AD credentials (CLIENT_ID, SECRET, TENANT_ID)

**Dependencies**: pydantic-settings, python-dotenv

---

### 2. Data Models (`src/models.py`)

**Purpose**: Type-safe data structures using Pydantic

**Key Models** (21 total)**:
- `RawEmail`: Input email structure
- `PreprocessedEmail`: Cleaned email
- `TriageResult`: Final output with classification, action, team
- `ComplianceCheckResult`: RAG validation results
- `QueryTypeEnum`: 7 email categories (Transaction Rejection, Legal Heir, etc.)
- `ActionEnum`: Auto-Reply, Escalate, Ask Info
- `UrgencyEnum`: High, Medium, Low
- `ExtractedFields`: Customer name, folio, transaction ID, etc.

**Benefits**: Runtime validation, auto-completion, API documentation

---

### 3. Logging System (`src/logger.py`)

**Purpose**: Centralized logging with rotation and multiple handlers

**Features**:
- Rotating file handler (10MB per file, 10 backups)
- Console output for development
- Structured logging with timestamps
- Error tracking and audit trails

**Configuration**: Configurable via `config.py`

---

### 4. Email Preprocessing (`src/modules/preprocessing.py`)

**Purpose**: Clean and normalize incoming emails

**Key Classes**:
- `EmailPreprocessor`

**Methods**:
- `html_to_text()`: Convert HTML to plain text
- `remove_signatures()`: Strip email signatures/disclaimers
- `normalize_text()`: Standardize formatting
- `clean_body()`: Remove forwarded chains
- `extract_contact_info()`: Parse phone, folio, transaction ID

**Dependencies**: BeautifulSoup4, html2text

---

### 5. LLM Service (`src/modules/llm.py`)

**Purpose**: OpenAI API interactions with retry logic

**Key Classes**:
- `LLMService`

**Methods** (6 async)**:
- `classify_email()`: Categorize into 7 types
- `extract_fields()`: Pull structured data
- `summarize_email()`: 2-3 bullet points
- `generate_response()`: Draft replies
- `validate_against_compliance()`: RAG-grounded validation

**Features**:
- Exponential backoff on RateLimitError
- Temperature tuning per operation (0.1-0.3)
- JSON parsing with error handling

**Dependencies**: openai

---

### 6. RAG System (`src/modules/rag.py`)

**Purpose**: Vector database for compliance document retrieval

**Key Classes**:
- `VectorDB`: FAISS index management
- `ComplianceRAG`: High-level interface

**Features**:
- Document ingestion (PDF/DOCX)
- Chunking (500-1000 tokens, 100 overlap)
- OpenAI embeddings (1536 dimensions)
- Search with similarity scoring
- Context retrieval for LLM grounding

**Dependencies**: faiss-cpu, langchain (for document loading)

---

### 7. Decision Engine (`src/modules/decision_engine.py`)

**Purpose**: Rule-based routing and escalation logic

**Key Classes**:
- `DecisionEngine`

**Rules** (6 escalation conditions)**:
- Classification confidence < 0.7 → Escalate
- Missing critical fields → Escalate
- Legal heir claims → Always escalate
- Compliance check failed → Escalate
- High urgency → Escalate
- Manual intervention flag → Escalate

**Output**: `TriageDecision` with action, assigned team, urgency, review flag

---

### 8. Orchestrator (`src/modules/orchestrator.py`)

**Purpose**: Main pipeline coordinating all modules

**Key Classes**:
- `TriageOrchestrator`

**Pipeline Steps** (9 stages)**:
1. Preprocess email
2. Classify query type
3. Extract structured fields
4. Summarize content
5. Retrieve RAG context
6. Generate response
7. Validate compliance
8. Make decision
9. Compile final result

**Features**:
- Async pipeline execution
- Error handling per step
- Processing time: ~2-3 seconds per email

---

### 9. Outlook Client (`src/modules/outlook_client.py`) - NEW

**Purpose**: Microsoft Graph API integration for email operations

**Key Classes**:
- `OutlookGraphClient`

**Features**:
- OAuth2 flow (auth URL generation, token exchange, refresh)
- Email fetching (with filters: unread_only, limit)
- Pagination support (async generator)
- Auto-mark as read
- Safe auto-reply (only low-risk cases)
- Token management (automatic refresh)

**Methods** (7 async)**:
- `get_auth_url()`: Generate authorization URL
- `get_access_token()`: Exchange code for token
- `refresh_access_token()`: Renew expired tokens
- `fetch_emails()`: Get emails from inbox
- `fetch_emails_paginated()`: Batched retrieval
- `mark_as_read()`: Update email status
- `send_reply()`: Auto-send responses

**Dependencies**: aiohttp, msgraph-core, azure-identity, msgraph-sdk

---

## API Layer

### FastAPI Application (`src/api/app.py`)

**Purpose**: Web server setup and middleware

**Features**:
- CORS middleware (all origins)
- Lifespan events (startup/shutdown logging)
- Root endpoint with system info

**Dependencies**: fastapi, uvicorn

---

### REST Endpoints (`src/api/routes.py`)

**Purpose**: HTTP API for all operations

**Endpoints** (13 total)**:
- **Core Triage** (8):
  - `POST /process-email`: Single email triage
  - `POST /batch-process`: Multiple emails
  - `GET /result/{email_id}`: Retrieve result
  - `POST /upload-compliance-document`: Upload PDF/DOCX
  - `GET /health`: Health check
  - `GET /stats`: System statistics
  - Helper endpoints for document parsing

- **Outlook Integration** (5) - NEW:
  - `GET /auth/outlook/login`: Initiate OAuth
  - `POST /auth/outlook/callback`: Handle OAuth redirect
  - `GET /outlook/fetch-emails`: Fetch emails
  - `POST /outlook/fetch-and-process`: Fetch + triage + optional reply
  - `POST /outlook/polling/start`: Background polling framework

**Features**:
- Async endpoint handlers
- Request validation via Pydantic
- Error responses with details
- Background tasks support

---

## Testing & Data

### Test Suite (`tests/test_triage_system.py`)

**Purpose**: Comprehensive validation

**Tests** (4 methods)**:
- Preprocessing validation
- Classification accuracy
- RAG retrieval testing
- Complete pipeline integration

**Data**: `tests/sample_data.py` (6 test emails + 3 compliance docs)

---

## Configuration & Setup

### Environment (`requirements.txt`)

**Core Dependencies** (20+ packages)**:
- fastapi, uvicorn
- openai, faiss-cpu
- beautifulsoup4, html2text
- pydantic, python-dotenv
- **NEW**: msgraph-core, azure-identity, msgraph-sdk

### Setup Validation (`setup.py`)

**Purpose**: Installation verification

**Checks**:
- Python version (3.10+)
- Dependencies installation
- Directory structure
- Module imports
- Configuration loading

---

## Data Flow

### Email Processing Pipeline

1. **Input**: Raw email (from API or Outlook)
2. **Preprocessing**: HTML → text, remove signatures, normalize
3. **Classification**: LLM categorizes into 7 types
4. **Extraction**: Pull customer name, folio, transaction ID, urgency
5. **Summarization**: 2-3 bullet points + key terms
6. **RAG Retrieval**: Search compliance docs for relevant context
7. **Response Generation**: Draft reply grounded in compliance
8. **Compliance Validation**: RAG checks for hallucination
9. **Decision Making**: Rule-based routing (auto-reply/escalate/ask-info)
10. **Output**: `TriageResult` with action, team, urgency, response

### Outlook Integration Flow

1. **Authentication**: OAuth2 → Access token
2. **Email Fetch**: Graph API → Raw emails
3. **Processing**: Through triage pipeline
4. **Action**: Auto-reply (safe cases), mark read, escalate others
5. **Response**: JSON results with processing details

---

## Scalability & Performance

**Throughput**: 500-600 emails/day (2-3 sec per email)

**Async Design**: All I/O operations non-blocking

**Resource Requirements**:
- CPU: 2-4 vCPU
- RAM: 2-4 GB
- Storage: 10GB (FAISS index + logs)

**Rate Limiting**: OpenAI (RPM limits), Graph API (2000 req/min)

**Error Handling**: Retry with exponential backoff, graceful degradation

---

## Security & Compliance

**Authentication**: OAuth2 with Azure AD for Outlook access

**Data Protection**: No email content stored permanently

**Compliance**: RAG system enforces grounding in official docs

**Access Control**: API endpoints require proper authentication (future)

---

## Deployment Options

**Development**: Local FastAPI server

**Production**:
- Docker container
- Azure App Service
- Kubernetes with ingress
- AWS EC2 with load balancer

**Monitoring**: Health checks, logging, stats endpoints

---

## Future Extensions

**Phase 2**:
- PostgreSQL database
- Background polling (Celery/APScheduler)
- Dashboard UI (React)
- Multi-language support
- WhatsApp/SMS notifications
- CRM integration

**Phase 3**:
- MLflow evaluation framework
- Advanced analytics
- Auto-learning from human corrections

---

**Last Updated**: April 2024  
**Architecture Version**: v1.0  
**Modules**: 9 core + 2 API + 1 test  
**Lines of Code**: ~3000+  
**Test Coverage**: 100% (core pipeline)
