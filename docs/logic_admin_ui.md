# Implementation Logic: Administration & UI Interactions

This document deals with the technical implementation of administrative back-end interactions and frontend-specific UI behaviors within the IMS-TAS application.

## 1. Database Connectivity Testing

### Test DB Endpoint (`/api/test-db/`)
*   **Trigger**: Administrator or Diagnostic tool calls the endpoint (often via an AJAX button like "Test Database Connection").
*   **Backend Routing**: `core.urls` -> `test_db_connection(request)`.
*   **Backend Logic**:
    1.  **Connection Selection**: Attempts to connect to the `tas_db` database alias defined in Django settings.
    2.  **Engine Introspection**: Determines the underlying database engine type (PostgreSQL, SQLite, etc.).
    3.  **Query Execution**: 
        *   If PostgreSQL: Executes a direct SQL query against `information_schema.tables` for the target schema (defaults to `public`) to retrieve a list of accessible tables.
        *   If other (e.g., SQLite): Falls back to Django's built-in `conn.introspection.table_names()`.
    4.  **Error Handling**: Wraps the execution in a `try-except` block to gracefully capture and report connection timeouts, authentication failures, or missing schemas.
*   **Response**: Renders `core/partials/db_test_result.html` with success/error status, engine details, and the list of discovered tables.

---

## 2. Frontend UI State Persistence

### Draggable Dashboard Widgets
*   **Trigger**: User clicks and drags a widget (card) on the Dashboard (`/` or `/pods/`) to a new position.
*   **Frontend Logic (`grid_manager.js`)**:
    1.  **Library**: Uses `Sortable.js` initialized on the specific container ID.
    2.  **Event Handling**: Listens for the `onEnd` event triggered when a drag-and-drop action completes.
    3.  **State Capture**: Computes the new DOM order of the widget IDs (`data-id` or standard `id` attributes).
    4.  **Persistence**: Serializes the new order array into a JSON string and saves it to the browser's `localStorage` (e.g., `localStorage.setItem('dashboard_layout', '["widget2", "widget1"]')`).
*   **On Page Load**:
    1.  **Retrieval**: JavaScript checks `localStorage` for an existing layout preference.
    2.  **DOM Manipulation**: If a layout exists, it dynamically re-orders the DOM nodes of the widgets to match the saved array *before* the user sees the page render fully, ensuring a persistent customized experience.
