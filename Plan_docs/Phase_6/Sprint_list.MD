# Phase 6: E2E Integration Testing & Billing Removal (Sprints 21-27)

Phase 6 focuses on simplifying the onboarding workflow by removing the Billing & Plan gating, establishing a robust testing environment with Keycloak auth bypass, preparing rich mock datasets, and implementing granular, detailed End-to-End (E2E) integration tests using Playwright.

To ensure high reliability, testing is split into dedicated, focused sprints with comprehensive test cases.

---

## Sprint 21: Billing Removal, E2E Env Setup & Mock Data Seeding
*   **Sprint Goal**: Completely remove Stripe and payment-tier gating, simplify workspace onboarding, set up Keycloak authentication bypass in the frontend/backend for E2E mode, configure Playwright, and seed rich mock datasets in the source database.
*   **Activities & Implementation**:
    *   **Billing Feature Cleanup**:
        *   Remove Stripe checkout, webhook, and simulated billing redirection logic from FastAPI backend (`billing.py`).
        *   Update the `/checkout` route to directly provision workspace resources (`provision_tenant_resources`) and redirect the user back to the frontend with `billing_success=true`.
        *   Delete `PricingWorkspace.svelte` (the Billing & Pricing tab) from the frontend.
        *   Remove the "Billing & Plans" link from the sidebar navigation and header routing.
        *   Simplify `OnboardingWorkspace.svelte` to only require the "Workspace Name" and proceed directly to activation.
    *   **E2E Auth Bypass**:
        *   Update frontend authentication helper (`auth.ts`) to intercept boot checks. If query parameters or `localStorage` contain `e2e_test=true`, the application bypasses Keycloak init and mocks credentials.
        *   Use the existing `X-Tenant-ID` header fallback in the backend dependency injection to authorize API calls for mock tenants during E2E tests.
    *   **Testing Harness Setup**:
        *   Install `@playwright/test` in the frontend directory and configure `playwright.config.ts`.
    *   **Source Mock Data Seeding**:
        *   Write a seeding script to populate the source database `mock_source_db` with rich mock datasets (`users`, `products`, `orders` tables with actual mock rows: complete orders, users with distinct emails, sales revenue numbers).
        *   This ensures downstream ingestion, Trino catalogs, and Metabase dashboards have realistic metrics to query and display.
*   **Test Log Requirement**:
    *   Execute and log unit tests for the updated billing/checkout API routes:
        *   *Test File*: `backend/tests/test_billing_provisioning.py`
        *   *Test Cases*: Simplified checkout redirection & tenant resources auto-provisioning.
    *   Verify the PostgreSQL `mock_source_db` is populated with mock records.

---

## Sprint 22: Workspace Onboarding E2E Testing
*   **Sprint Goal**: Implement E2E Playwright tests verifying the fullscreen onboarding page under different scenarios.
*   **Activities & Implementation**:
    *   **Onboarding Playwright Test Case (`onboarding.spec.ts`)**:
        *   **Validation Case (Empty Workspace Name)**: Try submitting without entering a name, assert that the error toast ("Please enter a Workspace name before activating.") is displayed and submission is blocked.
        *   **Success Case**: Enter a valid workspace name, click "Create & Activate Workspace", verify the loading overlay is shown with provisioning logs, and assert that the user is successfully redirected to the dashboard.
        *   **Verification Case**: Verify that the main dashboard layout (Sidebar & Header) is unlocked and the active tenant dropdown shows the correct new workspace name.
*   **Test Log Requirement**:
    *   Execute and record onboarding tests. Log browser testing results (Chromium, Firefox, Webkit) and assertions.

---

## Sprint 23: Data Connection & Schema Discovery E2E Testing
*   **Sprint Goal**: Implement E2E Playwright tests verifying the Data Wizard connection form across multiple database types and validation scenarios.
*   **Activities & Implementation**:
    *   **Data Connection Playwright Test Case (`connections.spec.ts`)**:
        *   **Validation Cases (Missing/Incorrect Fields)**:
            - Attempt connection tests with missing fields (empty host, port, user), and assert frontend field validations block submission or return appropriate hints.
            - Input incorrect password/credentials, verify that the backend returns 400 Bad Request and the UI displays a readable error toast with docker-environment hints.
        *   **SQL Source Test (PostgreSQL/MySQL)**:
            - Enter valid connection credentials for PostgreSQL.
            - Click **Test Connection**, verify success toast, and assert the tables list appears on the right (Schema Discovery).
        *   **NoSQL Source Test (MongoDB)**:
            - Change source type to MongoDB, enter credentials/host details.
            - Click **Test Connection**, and assert collections list is fetched and displayed.
        *   **Google Sheets Source Test**:
            - Change source type to Google Sheets, enter spreadsheet link.
            - Click **Test Connection**, and assert sheets list is successfully parsed and listed.
        *   **Critical Assertion**: Verify that throughout all connection testing, **no records** are added to the registered connections table in the database (active source list remains empty).
*   **Test Log Requirement**:
    *   Execute and log database connection E2E test results, reporting inputs tested and schema discovery assertions.

---

## Sprint 24: Data Ingestion & System Monitor E2E Testing
*   **Sprint Goal**: Implement E2E Playwright tests verifying the data ingestion execution flow and live monitoring updates.
*   **Activities & Implementation**:
    *   **Data Ingestion Playwright Test Case (`ingestion.spec.ts`)**:
        *   **Bypassed Ingestion Validation**: Verify that the "Start Ingestion Sync" button is disabled if no tables are selected.
        *   **Sync Execution**: Select tables, click **Start Ingestion Sync**, verify that the ingestion log console appears showing live status updates (`dlt.pipeline` run, SeaweedFS upload, Trino registration) and updates progress percentage.
        *   **System Monitor Verification**:
            - Navigate to the **System Monitor** tab.
            - Verify that the connection is now officially listed under "Registered Data Connections" with correct host, tables, and manual schedule.
            - Verify that the sync run is listed in "Execution History" with a status of "SUCCESS" or "RUNNING".
*   **Test Log Requirement**:
    *   Execute and log the ingestion and monitoring E2E tests, verifying status transitions and UI list updates.

---

## Sprint 25: Analytics Workspace E2E Testing
*   **Sprint Goal**: Implement E2E Playwright tests verifying the Analytics tab with realistic synced metrics.
*   **Activities & Implementation**:
    *   **Analytics Playwright Test Case (`analytics.spec.ts`)**:
        *   Verify the Analytics tab displays either the Metabase embedded iframe or falls back to the local mock dashboard when Metabase is offline.
        *   Assert that the dashboard successfully displays the metrics based on the seeded database data (e.g. correct Total Sales Revenue, Completed Sync Rows, and Active Customers counts).
        *   Verify the chart elements (line charts, doughnut charts) render properly on the UI.
*   **Test Log Requirement**:
    *   Execute and log Analytics E2E test results.

---

## Sprint 26: Transforms & Alerts E2E Testing
*   **Sprint Goal**: Implement E2E Playwright tests verifying DBT transformations and custom alerts configurations.
*   **Activities & Implementation**:
    *   **Transforms & Alerts Playwright Test Case (`transforms_alerts.spec.ts`)**:
        *   **DBT Model Verification**:
            - Create a new DBT model, input custom SQL queries (both valid queries and syntax-broken queries).
            - Verify that saving behaves correctly and that broken queries raise helpful errors.
            - Trigger "Run DBT Transformation", verify success status and toast notifications.
        *   **Alerts Configuration**:
            - Create a new warning alert. Input Telegram Chat ID and custom threshold values.
            - Verify the alert is listed and can be toggled on/off.
            - Trigger a manual check and verify success alert.
*   **Test Log Requirement**:
    *   Execute and log Transforms & Alerts E2E test results.

---

## Sprint 27: User Management & Feedback E2E Testing
*   **Sprint Goal**: Implement E2E Playwright tests verifying User Management list rendering and the customer Feedback Modal.
*   **Activities & Implementation**:
    *   **User Management & Feedback Playwright Test Case (`user_feedback.spec.ts`)**:
        *   **User Management**:
            - Open the User Management tab, verify the list of team members loads.
            - Click "Add New User", input username/email/role, submit, and verify the user appears in the list.
            - Edit a user's permissions, and verify changes persist.
        *   **Feedback Modal**:
            - Click the "Feedback" floating button, verify the modal pops up.
            - Submit feedback with missing rating stars, assert validation blocks submission.
            - Submit valid feedback (5 stars + comment), verify success toast, and check that the backend handles the endpoint call correctly (submitting feedback to the database).
*   **Test Log Requirement**:
    *   Execute and log User Management & Feedback E2E test results.
