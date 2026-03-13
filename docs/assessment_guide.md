# IMS-TAS Project Assessment & Learning Guide

This guide contains a series of questions and scenarios designed to test a developer's understanding of the IMS-TAS Testing Repo (v4) architecture, implementation, and operational challenges.

---

## 1. Interview-style Questions (Architecture & Logic)
1. **Hybrid Databases**: Why does this project use both SQLite and PostgreSQL? What are the specific roles of each?
2. **Dynamic Querying**: Explain how the `AnalyticsService` translates a human-readable "Sentence Builder" filter into a raw SQL query.
3. **K8s Integration**: How does the application interact with the Kubernetes cluster? What are the security implications of this method?
4. **Environment Isolation**: Why did we use customized session and CSRF cookie names (`sessionid_v4`, `csrftoken_v4`)?
5. **Django Patterns**: Which Django generic views were used for the password reset flow, and why were they chosen over function-based views?
6. **Docker Orchestration**: Explain the purpose of the volume mount `/home/cdot/.kube/config:/root/.kube/config:ro` in `docker-compose.yml`.
7. **Frontend State**: How does the dashboard persist the order of draggable widgets without a backend database call?
8. **Logging**: Where are subscriber-specific queries logged, and what information is captured there?
9. **Authentication**: Explain the TTL logic for the `PasswordResetOTP` model.
10. **Mapping Layer**: How would you add a new MMTEL service filter (e.g., "CW - Call Waiting") to the Analytics dashboard?
11. **Subprocess Management**: What is the risk of using `subprocess.run` for `kubectl` commands, and how can it be mitigated?
12. **Static Assets**: How are the dashboard layout preferences synchronized between the browser's `localStorage` and the Alpine.js components?
13. **Migration Strategy**: How does the Dockerfile ensure the database schema is up-to-date before starting the web server?
14. **Template Logic**: How are the MMTEL "Target" values (e.g., for CFNA) determined in the `subscribers_view`?
15. **Service Layer**: What is the benefit of keeping `AnalyticsService` separate from the Django `views.py`?
16. **Middleware**: Which standard Django middleware is essential for protecting the analytics query builder from cross-site attacks?
17. **Data Transformation**: Explain how the application handles the `IS NULL_IF_TRUE` operator in the analytics filter logic.
18. **Build Stages**: Why does the Dockerfile use a multi-stage build (Builder vs. Final stage)?
19. **Node Monitoring**: Describe the flow of data from the Kubernetes API to the "Node Monitor" UI.
20. **Error Handling**: How does the UI notify the user if the `test-db` API call fails?

---

## 2. Scenario-based Debugging Questions
1. **The Ghost Filter**: A user adds a "Status" filter in the UI, but it doesn't appear in the generated SQL. Where do you look first in `analytics.py`?
2. **The 20-Second Dashboard**: The "Pods" dashboard takes indefinitely to load. You check logs and see multiple `kubectl` timeouts. How do you debug the connectivity?
3. **The Invalid OTP**: A user receives an OTP but it is rejected immediately. You suspect a timezone mismatch between the SQLite DB and the application server. How do you verify this?
4. **Draggable Reset**: Every time a user refreshes the page, their dashboard widget order resets to default. Is this likely a Frontend (JS) or Backend issue? Trace the logic.
5. **Postgres Connection Refused**: The app starts fine, but clicking "Analytics" triggers a 500 error. The log says `FATAL: password authentication failed`. Which environment variables do you check?
6. **The Boolean Bug**: A "CFU Activated" filter is returning 0 results even though data exists. You discover the DB uses `NULL` for false. How do you modify the `QUERY_MAPPING`?
7. **Kubectl Not Found**: The application works on your local machine but fails in the Docker container with `sh: kubectl: not found`. Trace the Dockerfile to find the error.
8. **Static Assets 404**: After deploying to a new environment, the dashboard styles are missing. `DEBUG` is set to `False`. What common Django configuration did we forget?
9. **Zombie Pods**: The dashboard shows pods that were deleted 10 minutes ago. You suspect the `get_kubectl_data` output is being cached incorrectly. Where would this cache exist?
10. **The .trim() Error**: A JS console error says `Cannot read property 'trim' of undefined` when applying a filter. This usually happens with boolean values. How do you bypass this in the query builder logic?

---

## 3. "What if Production Breaks?" Simulations
1. **The .kube/config Lockout**: The K8s cluster rotated its certificates, and the `config` file mounted in Docker is now invalid. What is the immediate impact on the users?
2. **TAS DB Migration Fail**: A remote database schema change removed a column used in `AnalyticsService.QUERY_MAPPING`. How quickly can you update the app without a full redeploy?
3. **SQLite Corruption**: The local `db.sqlite3` file becomes corrupted. Users can't log in. What is your recovery plan using the existing project structure?
4. **API Rate Limiting**: The K8s API starts throttling the `kubectl` commands because the dashboard polls every 5 seconds. How do you implement a "circuit breaker" or "cooldown" phase?
5. **Memory Leak**: The Django server container restarts every 2 hours due to OOM (Out of Memory). You suspect the analytics query results (thousands of rows) are being stored in memory. How do you refactor the view to stream the results?

---

## 4. Optimization Questions
1. **Async kubectl**: How would you use Python's `asyncio` or Django's `sync_to_async` to fetch pod stats and node stats in parallel?
2. **SQL Indexing**: The subscriber search is slow on the `msisdn` column. Provide the SQL command to optimize this for the PostgreSQL TAS DB.
3. **Frontend Debouncing**: The "Sentence Builder" sends a request for every small change. How would you implement debouncing with Alpine.js to reduce server load?
4. **Caching Layer**: Where would you introduce Redis in this architecture to speed up the Strategic Dashboard statistics?
5. **Database Connection Pooling**: Currently, the app might be opening a new connection for every Postgres query. How would you implement `django-db-geventpool` or similar to handle 100+ concurrent users?
