

# Enterprise Semiconductor Market Intelligence Platform

A comprehensive **Agentic AI Platform** designed for Semiconductor Market Analysts. This system automates the ingestion of technical datasheets, analyzes earnings call transcripts, and updates CRM records, governed by a secure Human-in-the-Loop (HITL) workflow.

It leverages the **Model Context Protocol (MCP)** to modularize AI skills into microservices.

---

##  High-Level Architecture

The platform follows a microservices architecture orchestrated by a central API node.

```mermaid
graph TD
    subgraph "Frontend Layer"
        UI[Next.js Dashboard] --> API_GW[Ingress / API Gateway]
    end

    subgraph "Core Orchestration"
        API_GW --> API[FastAPI Orchestrator]
        API --> Redis[(Redis Cache/Queue)]
        API --> DB[(PostgreSQL Audit Log)]
        API --> Claude[Anthropic API]
        Worker[Celery Worker] --> Redis
    end

    subgraph "MCP Service Mesh"
        API -- "SSE" --> MCP_Drive[MCP: Google Drive]
        API -- "SSE" --> MCP_RAG[MCP: Knowledge Base]
        API -- "SSE" --> MCP_Fire[MCP: Fireflies.ai]
        API -- "SSE" --> MCP_Hub[MCP: HubSpot]
        
        Worker -- "Async Tasks" --> MCP_Drive
        Worker -- "Async Tasks" --> MCP_RAG
    end

    subgraph "External Data"
        MCP_Drive --> GDrive[Google Drive]
        MCP_RAG --> Pinecone[Pinecone Vector DB]
        MCP_Fire --> Fireflies[Fireflies API]
        MCP_Hub --> HubSpot[HubSpot CRM]
    end
```

---

##  Key Features

###  Cognitive Engine
*   **Model:** Anthropic Claude 3.5 Sonnet.
*   **Safety:** PII Sanitization & Human-in-the-Loop (HITL) for write operations.
*   **Memory:** Context window management & Redis semantic caching.

###  Knowledge Vertical (RAG)
*   **Hybrid Search:** Combines Dense Vectors (Semantic) with BM25 (Keyword) for exact part-number matching.
*   **Re-Ranking:** Cross-Encoder re-ranking for high-precision retrieval.
*   **Ingestion:** Async background processing of PDFs with Table-to-Markdown extraction.

###  Integrations (MCP Servers)
*   **Google Drive:** Search & Stream massive datasheets with local LRU caching.
*   **Fireflies.ai:** Intelligent transcript windowing (retrieves only relevant meeting segments).
*   **HubSpot:** Batch note creation, company lookup, and draft approval workflows.

###  Operations & Security
*   **RBAC:** Role-based access (Analyst, Editor, Admin) via NextAuth.js.
*   **Observability:** Full OpenTelemetry (OTel) tracing from UI to LLM to Tool.
*   **Resiliency:** Circuit breakers and exponential backoff on all external APIs.

---

##  Repository Structure

This project is structured as a monorepo.

```text
/
├── .github/                 # CI/CD Workflows (Lint, Test, Build)
├── infrastructure/          # IaC (Terraform) & K8s Manifests
│   ├── k8s/                 # Kubernetes Base & Overlays
│   └── terraform/           # AWS EKS & VPC Setup
├── mcp-servers/             # The AI "Limbs" (Microservices)
│   ├── mcp-drive/           # Google Drive Integration
│   ├── mcp-fireflies/       # Meeting Intelligence
│   ├── mcp-hubspot/         # CRM Operations
│   └── mcp-rag/             # Vector DB & Hybrid Search
├── semi-intel-orchestrator/ # The "Brain" (FastAPI Backend + Celery)
│   ├── app/
│   │   ├── services/        # LLM, MCP Client, Audit Logic
│   │   ├── worker/          # Background Research Tasks
│   │   └── api/             # REST Endpoints
└── semi-intel-web-ui/       # The "Face" (Next.js 14 App Router)
```

---

##  Getting Started (Local Development)

### Prerequisites
*   Docker & Docker Compose
*   Python 3.11+
*   Node.js 20+
*   API Keys: Anthropic, Pinecone, Fireflies, HubSpot, Google Service Account.

### 1. Configuration
Create a `.env` file in the root directory:

```bash
APP_ENV=local
ANTHROPIC_API_KEY=sk-ant-...
PINECONE_API_KEY=...
PINECONE_INDEX=semi-intel-index
FIREFLIES_API_KEY=...
HUBSPOT_ACCESS_TOKEN=...
NEXTAUTH_SECRET=secret
# Google Creds (Path mapped in Docker Compose)
GOOGLE_APPLICATION_CREDENTIALS=/app/service_account.json
```

### 2. Run the Stack
Start the Orchestrator, Database, Redis, and all MCP Servers.

```bash
# Place your google service account json in infra/gdrive_service_account.json first
docker-compose up --build
```

### 3. Access the Platform
*   **Web UI:** [http://localhost:3000](http://localhost:3000)
    *   *Login:* `analyst@semi-firm.com` / `password`
*   **API Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)
*   **Jaeger Tracing:** [http://localhost:16686](http://localhost:16686)

---

##  Deployment (Production)

Production deployment utilizes **AWS EKS** (Kubernetes) and **Terraform**.

### 1. Provision Infrastructure
```bash
cd infrastructure/terraform
terraform init
terraform apply -var="environment=production"
```
This provisions the VPC, EKS Cluster, RDS (Postgres), and ElastiCache (Redis).

### 2. Deploy Microservices
We use **Kustomize** for managing Kubernetes manifests.

```bash
# Update k8s/base/secrets-placeholder.yaml with real secrets first (or use SealedSecrets)
kubectl apply -k infrastructure/k8s/overlays/production
```

### 3. Verify Observability
Access the OTel Collector / Jaeger instance to ensure traces are flowing.
```bash
kubectl port-forward svc/jaeger-collector 16686:16686
```

---

##  Operational Workflows

### Deep Research Task (Async)
To prevent timeouts when analyzing large datasets:
1.  **Trigger:** User requests "Analyze the last 5 earnings calls for NVIDIA."
2.  **Orchestrator:** Offloads request to `deep_research_task` in Celery.
3.  **Worker:**
    *   Queries `mcp-fireflies` for 5 transcripts.
    *   Queries `mcp-rag` for historical context.
    *   Synthesizes report via Claude.
4.  **Completion:** User receives notification and report is saved to Drive.

### Human-in-the-Loop (HubSpot Write)
1.  **Trigger:** User requests "Draft a note for TSMC."
2.  **Orchestrator:**
    *   Detects `draft_research_note` tool call.
    *   **PAUSES** execution.
    *   Returns `pending_action` object to UI.
3.  **UI:** Displays "Approve Action?" button.
4.  **Action:** User clicks Approve -> API resumes execution -> Note created in HubSpot -> Audit Log updated.

---

##  Testing

### Backend & MCPs
```bash
# Run Unit Tests
cd semi-intel-orchestrator
pytest

# Run MCP Tests
cd mcp-servers/mcp-drive
pytest
```

### Frontend
```bash
cd semi-intel-web-ui
npm run lint
npm run build
```

---

##  Security

*   **Zero Trust:** MCP Servers do not share API keys. Keys are injected per container.
*   **PII:** All user input is sanitized via `bleach` and Regex before reaching the LLM.
*   **Audit:** Every tool execution and user approval is logged to PostgreSQL with a timestamp and User ID.

