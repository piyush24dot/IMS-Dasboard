# Implementation Logic: Subscriber Data & Analytics

This document details the step-by-step logic for user interactions related to exploring subscriber profiles and executing dynamic analytics queries in the IMS-TAS application.

## 1. Subscriber Explorer (`/subscribers/`)

### Searching for a Subscriber
*   **Trigger**: User enters an MSISDN in the search bar and submits (either via standard form GET or HTMX partial load).
*   **Frontend**: If via HTMX, the request header `HX-Request: true` is set.
*   **Backend Routing**: `core.urls` -> `subscribers_view(request)`.
*   **Backend Logic**:
    1.  **State Management**: Retrieves the `recent_searches` list from the session. Updates it with the new query (keeping the latest 5).
    2.  **Database Connection**: Selects the `tas_db` connection alias.
    3.  **Query Execution**: Executes `SELECT * FROM "GetSubscriberDetails"(%s)` passing the MSISDN.
    4.  **Logging**: Logs the raw query attempt and result to `logs/subscriber_queries.log`.
    5.  **Data Parsing**: 
        *   Extracts the JSON payload returned by the stored function.
        *   Parses the raw JSON into Python dictionaries (`subs_info`, `mmtel_profile`, `sip_profile`, `vas_profile`, `camel_profile`, `registrations`).
        *   Maps numerical codes to human-readable text (e.g., `subs_type` '12' -> 'lte+ postpaid').
        *   Evaluates feature status logic (e.g., A feature is 'ACTIVE' if `rule_deactivated` is absent and a target exists).
    6.  **Context Construction**: Builds the `subscriber` dictionary containing localized features lists (`mmtel_features`, `sip_features`, etc.) to simplify the template rendering.
*   **Response**: 
    *   If `HX-Request` is present, renders and returns just the `core/partials/subscriber_grid_partial.html` fragment.
    *   Otherwise, renders the full `core/subscribers.html` page.

---

## 2. Analytics & Dynamic Query Builder

### View Dashboard Stats (`/analytics/`)
*   **Trigger**: User navigates to the Analytics page.
*   **Backend Logic (`analytics_view`)**: Calls `AnalyticsService.get_dashboard_stats()`.
    *   Executes hardcoded aggregate queries against `tas_db` (e.g., `COUNT(*) FROM subscribers`, type distributions, and active rule counts).
*   **Response**: Renders `core/analytics.html` with the high-level stats injected into the context.

### Execute Dynamic "Sentence Builder" Query (`/api/analytics/query`)
*   **Trigger**: User constructs a filter in the UI (e.g., "Feature" -> '=' -> "Call Waiting") and clicks Execute.
*   **Frontend (Alpine.js / JS)**: 
    *   **Filter Packaging**: Packages the filters into a JSON array along with `page` and `page_size` parameters.
    *   **Page State**: Manages the local `currentPage` and `itemsPerPage` variables.
    *   **Page Changes**: When a user clicks "Next", "Previous", or a specific page number, it updates `currentPage` and re-triggers the POST request to the API with the identical `filters` object but an incremented/decremented `page` payload.
    *   **Size Adjustments**: When a user changes the "Rows per page" dropdown, it updates `itemsPerPage`, resets `currentPage` to 1 (to avoid landing out of bounds), and re-triggers the POST request.
*   **Backend Logic (`analytics_query_builder`)**:
    1.  **Validation**: Parses the JSON payload, extracting `filters`, `page`, and `page_size`. Ensures filters exist.
    2.  **Delegation**: Calls `AnalyticsService.execute_dynamic_query(filters, limit, offset)`.
    3.  **Query Construction (`AnalyticsService.build_where_clause`)**:
        *   Iterates through the JSON filter objects.
        *   Uses a `FIELD_MAPPING` dictionary to translate UI labels to DB columns and schemas (e.g., 'Subscriber Type' maps to `{'table': 'subs_info', 'col': 'subs_type', 'type': 'exact'}`).
        *   Safely constructs parameterized SQL strings (handling `LIKE`, `IN`, `>`, `<`, `IS NULL`, and Boolean transformations).
    4.  **Query Execution & Pagination (`execute_dynamic_query`)**:
        *   Constructs the full `SELECT` statement JOINing the necessary JSONB tables.
        *   Constructs the `COUNT(*)` query to derive the `total_count` of records matching the filters. This is crucial for calculating `total_pages`.
        *   Applies pagination to the data query by appending `LIMIT %s OFFSET %s` to the end of the SQL string.
        *   Executes both queries via `django.db.connection`.
    5.  **Data Structuring**: Maps the raw tuple results back into a list of dictionaries, ensuring only the exact `page_size` slice of data is processed in memory.
*   **Response**: Returns a JSON payload containing `results` (the rows), `total_count`, `total_pages`, and potentially aggregation data (`agg_by_type`).
