# MS-TAS Assessment Guide: Solutions & Explanations

This document provides the expected answers and technical rationale for the questions presented in the Assessment Guide.

---

## 1. Interview-style Questions: Solutions
1. **Hybrid Databases**: SQLite handles internal application state (users, sessions, OTPs) for low latency and zero configuration. PostgreSQL (TAS DB) stores high-volume subscriber and telemetry data, which requires robust relational features and external accessibility.
2. **Dynamic Querying**: The `AnalyticsService` uses a `QUERY_MAPPING` dictionary. It iterates through the UI `filters` JSON, fetches the corresponding SQL snippet/column from the mapping, and joins them using a `WHERE` clause with sanitized parameters.
3. **K8s Integration**: It uses `subprocess.run` to call the `kubectl` binary. Security risk: Command injection if user input isn't sanitized (though here input is mapped to static keys). Mitigation: Use the official K8s Python Client library.
4. **Environment Isolation**: To prevent session collisions on `localhost` if multiple versions of the app (v3, v4) are running simultaneously.
5. **Django Patterns**: `FormView` and `CreateView` minimize boilerplate for form handling, validation, and redirection.
6. **Docker Orchestration**: Ro (Read-Only) mount allows the container to use the developer's existing K8s credentials to query the cluster without storing secrets inside the image.
7. **Frontend State**: Alpine.js reads/writes to `localStorage` using `JSON.stringify/parse` during the `init()` and `onEnd` events of Sortable.js.
8. **Logging**: `logs/subscriber_queries.log`. It captures the timestamp and the exact SQL string executed against the TAS DB.
9. **Authentication**: `is_valid()` checks if `created_at` is within the last 10 minutes relative to `timezone.now()`.
10. **Mapping Layer**: Add a new entry to `AnalyticsService.QUERY_MAPPING` specifying the UI key, the DB column, and the appropriate SQL operator template.
11. **Subprocess Management**: Risks include blocking the main thread and resource leaks. Mitigation: Use `timeout` parameters and move to an async worker (like Celery) for long-running commands.
12. **Static Assets**: Alpine's `init()` method pulls the order from `localStorage` and manually re-orders the DOM elements before Sortable.js takes over.
13. **Migration Strategy**: The `CMD` in Dockerfile runs `python manage.py migrate` before `runserver`.
14. **Template Logic**: The `get_mmtel_target` helper function parses the service profile string to find the specific rule target (e.g., a phone number).
15. **Service Layer**: Decouples business logic from HTTP handling, making the code testable and reusable in management commands or APIs.
16. **Middleware**: `CsrfViewMiddleware` is critical for `POST` requests.
17. **Data Transformation**: It uses `NULLIF` or custom SQL logic to treat specific values (like empty strings) as `NULL` to match the "Deactivated" state.
18. **Build Stages**: Keeps the final image small by excluding build tools (gcc, musl-dev) and only including the compiled dependencies and binaries.
19. **Node Monitoring**: `views.py` calls `kubectl get nodes`, parses the output (often JSON/Table), and passes it to the template context.
20. **Error Handling**: Uses a `try/except` block in the view to return a `JsonResponse` with an error message, which the frontend displays via a toast or alert.

---

## 2. Scenario-based Debugging: Solutions
1. **The Ghost Filter**: Verify if the filter key is present in `QUERY_MAPPING`. If missing, the loop in `execute_dynamic_query` will skip it.
2. **The 20-Second Dashboard**: Run `kubectl` manually from within the container to check latency. Check if the cluster is under heavy load or if network throttling is active.
3. **The Invalid OTP**: Check `settings.py` for `TIME_ZONE`. If the DB stores UTC but the server checks local time, the 10-minute window might shift.
4. **Draggable Reset**: Frontend issue. Check if `saveOrder()` is firing and if `localStorage` is actually being populated in the browser's DevTools.
5. **Postgres Connection Refused**: Check the `.env` file and verify the `DB_HOST` and `DB_PASSWORD` match the remote TAS DB credentials.
6. **The Boolean Bug**: Modify `QUERY_MAPPING` to use `(column IS NULL OR column = 'false')` instead of a simple equality check.
7. **Kubectl Not Found**: Check if the `builder` stage successfully downloaded the binary and if the `COPY --from=builder` path in the final stage is correct (`/usr/local/bin/`).
8. **Static Assets 404**: Run `python manage.py collectstatic` and ensure the web server (or `whitenoise`) is configured to serve the `STATIC_ROOT`.
9. **Zombie Pods**: Check if `views.py` is utilizing any global variables or local caching for the `kubectl` output. In this project, it's likely a browser-side polling delay or a lack of `PYTHONUNBUFFERED=1`.
10. **The .trim() Error**: Ensure the frontend JS checks `typeof value === 'string'` before calling `.trim()`.

---

## 3. Production Simulations: Solutions
1. **K8s Lockout**: Dashboard pod stats and node monitors will fail (500 or N/A). Subscriber/Analytics views (DB-based) will remain functional.
2. **TAS DB Migration**: Since `AnalyticsService` is code-based, you would need to update `analytics.py` and restart the container. Using a database-driven mapping table would be a better "live" improvement.
3. **SQLite Corruption**: If no backups exist, you lose user accounts and OTPs. You would need to re-run migrations to recreate the file and have users sign up again.
4. **API Rate Limiting**: Implement a cache in Django (e.g., `cache.set('pod_stats', data, 60)`) so that multiple users hitting the dashboard only trigger one `kubectl` call per minute.
5. **Memory Leak**: Use `QuerySet.iterator()` or raw SQL cursor fetching with a limit/offset to process rows in chunks instead of loading the entire result set into a list.

---

## 4. Optimization: Solutions
1. **Async kubectl**: Use `asyncio.gather(*[run_command(cmd) for cmd in commands])` within an `async def` view.
2. **SQL Indexing**: `CREATE INDEX idx_msisdn ON subscribers(msisdn);`
3. **Frontend Debouncing**: Use Alpine's `.debounce.500ms` modifier on the input listener.
4. **Caching Layer**: Cache the result of `get_dashboard_stats()` for 5-10 minutes, as strategic metrics don't need second-by-second updates.
5. **Connection Pooling**: Use a proxy like `PgBouncer` or Django's built-in `CONN_MAX_AGE` setting to persist connections to the Postgres DB.
