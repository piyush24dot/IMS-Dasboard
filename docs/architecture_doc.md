# System Architecture Documentation: IMS-TAS Testing Repo (v4)

## Executive Summary
The **IMS-TAS Testing Repository (v4)** is a specialized diagnostic and analytics dashboard designed to interact with Telephony Application Servers (TAS) within an IMS (IP Multimedia Subsystem) environment. It provides a centralized interface for monitoring Kubernetes pods, analyzing subscriber data via a "Sentence Builder" query interface, and managing system-wide analytics.

Key value propositions:
- **Unified Visibility**: Real-time pod metrics and node monitoring.
- **Advanced Querying**: Non-technical users can build complex SQL queries using a human-readable interface.
- **Multi-Source Data**: Combines local application state with remote high-scale subscriber databases.

---

## Technical Overview
The system is built on a modern containerized stack, emphasizing modularity and hybrid database management.

- **Backend**: Django 5.0 (Python 3.10)
- **Frontend**: Vanilla CSS, Alpine.js (Interactivity), Sortable.js (Dashboard customization)
- **Databases**: 
    - **SQLite**: Local state (Authentication, Settings, UI metadata).
    - **PostgreSQL**: Remote subscriber and analytics data (TAS DB).
- **Infrastructure**: 
    - **Docker**: Containerized deployment.
    - **Kubernetes**: Orchestration platform, accessed via `kubectl` sub-processes.
- **Communication**: RESTful JSON APIs for data fetching and real-time pod stats.

---

## Architecture Diagram

```mermaid
graph TD
    User((User/Browser))
    
    subgraph "Docker Container (ims_web)"
        Django[Django Web Server]
        Core[Core App Logic]
        AS[Analytics Service]
        Templates[HTML Templates / Alpine.js]
    end
    
    subgraph "Storage & Services"
        SQLite[(Local SQLite)]
        Postgres[(Remote Postgres - TAS DB)]
        K8s[K8s Cluster - kubectl API]
    end

    User <--> Django
    Django <--> Templates
    Django <--> Core
    Core <--> AS
    
    Core <--> SQLite
    AS <--> Postgres
    Core <--> K8s
    
    style User fill:#f9f,stroke:#333,stroke-width:2px
    style Postgres fill:#69f,stroke:#333,stroke-width:2px
    style K8s fill:#f96,stroke:#333,stroke-width:2px
```

---

## Component Description

### 1. Analytics Service (`core/analytics.py`)
The engine of the "Sentence Builder". It translates UI filter objects into sanitized, performant SQL queries.
- **Dynamic Mapping**: Maps high-level concepts (e.g., "MMTEL: CFU") to low-level DB columns (`cfu_rule_deactivated`).
- **Dashboard Stats**: Aggregates macro-level metrics for executive views.

### 2. Frontend Management (`static/js/grid_manager.js`)
Handles the "Draggable Dashboard" experience.
- Uses **Sortable.js** for rearranging dashboard widgets.
- Persists user layout preferences in `localStorage`.

### 3. Kubernetes Integration (`core/views.py`)
Direct interface with the cluster environment.
- **`get_kubectl_data`**: Wrapper around `subprocess` to execute cluster commands.
- **Pod Discovery**: Automatically fetches and parses pod states for the dashboard.

---

## APIs / Interfaces

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/api/analytics/query` | `POST` | Executes dynamic SQL based on filter JSON. |
| `/api/stats/` | `GET` | Returns real-time pod memory/CPU utilization. |
| `/api/test-db/` | `GET` | Verifies connectivity to the remote TAS database. |
| `/node-monitor/` | `GET` | View cluster node health and status. |

---

## Configuration Details
- **Dual DB Setup**: Defined in `settings.py` via `tas_db` entry. Environment variables control connectivity (`DB_HOST`, `DB_USER`).
- **Session Isolation**: Uses specific cookie names (`sessionid_v4`) to avoid conflicts when running multiple versions on the same host.
- **Docker Mounts**: Mounts the host's `.kube/config` to allow the containerized app to communicate with the local K8s cluster.

---

## Runtime Behavior & Data Flow
### Subscriber Query Lifecycle:
1. **Selection**: User adds a filter (e.g., "Subscription Active") in the UI.
2. **Request**: UI sends a JSON payload to the Django backend.
3. **Translation**: `AnalyticsService` builds a SQL `WHERE` clause using pre-defined mappings.
4. **Execution**: Query is sent to the **PostgreSQL** (TAS) database.
5. **Response**: Filtered records are returned and rendered via Django templates.

---

## Failure Scenarios
- **TAS DB Timeout**: If the remote Postgres is unreachable, the Analytics and Subscriber pages will degrade gracefully with an error toast.
- **Kubectl Auth Failure**: If the mounted `.kube/config` is invalid, pod stats will display "N/A" or "Cluster Unreachable".
- **JSON Parsing Errors**: Inconsistent state in the "Sentence Builder" can lead to 400 errors, handled by the frontend Alpine.js logic.

---

## Monitoring & Logs
- **Subscriber Logs**: File-based logging at `logs/subscriber_queries.log`.
- **Query Debugging**: The `AnalyticsService` logs generated SQL strings for troubleshooting performance or logic errors.
- **Django Debug**: Standard application logs for routing and internal server errors (500).

---

## Known Issues
- **Performance**: The `/api/stats/` endpoint can take up to 20s to load due to serial `kubectl` calls.
- **MMTEL Logic**: Some Boolean filters require specific `IS NULL` vs `IS FALSE` handling which is currently being refined.

---

## Improvement Scope
1. **Parallelization**: Implement async processing for `kubectl` calls to reduce dashboard latency.
2. **Caching**: Utilize Redis for frequently accessed analytics results.
3. **Enhanced Security**: Move from `subprocess` for `kubectl` to the official Python K8s client library for better error handling and security.
