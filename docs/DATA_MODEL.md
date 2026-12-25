# Data Model

NEXUS uses SQLAlchemy 2 with SQLite (WAL mode, `foreign_keys=ON`). All timestamps are UTC ISO-8601.

```mermaid
erDiagram
    TASK ||--o{ TASK_STEP : contains
    TASK ||--o{ EXECUTION_EVENT : logs
    TASK ||--o{ APPROVAL_REQUEST : requests
    TASK ||--o{ CHECKPOINT : saves
    TASK ||--o{ VERIFICATION_RESULT : records
    TASK ||--o{ ARTIFACT : produces
    TASK_STEP ||--o{ EXECUTION_ATTEMPT : executes
    TASK_STEP ||--o{ APPROVAL_REQUEST : gates
    TASK_STEP ||--o{ VERIFICATION_RESULT : verifies
    WORKFLOW ||--o{ TASK : spawns

    TASK {
        string id PK
        string instruction
        string status
        string root_path
        string planner_mode
        string idempotency_key UK
        string error_message
        json plan_json
        json summary_json
        datetime created_at
        datetime updated_at
    }
    TASK_STEP {
        string id PK
        string task_id FK
        int step_index
        string capability_id
        string title
        string risk_level
        string status
        string idempotency_key UK
        json params_json
        json depends_on_json
        json output_json
        string error_classification
        string error_message
    }
    EXECUTION_ATTEMPT {
        string id PK
        string step_id FK
        int attempt_number
        string status
        datetime started_at
        datetime finished_at
        string error_message
    }
    APPROVAL_REQUEST {
        string id PK
        string task_id FK
        string step_id FK
        string capability_id
        string risk_level
        string params_hash
        string reason
        string status
        json preview_json
        datetime decided_at
    }
    VERIFICATION_RESULT {
        string id PK
        string task_id FK
        string step_id FK
        string verifier
        bool passed
        json evidence_json
        datetime checked_at
    }
    CHECKPOINT {
        string id PK
        string task_id FK
        string step_id
        string phase
        json state_json
        datetime created_at
    }
    EXECUTION_EVENT {
        int id PK
        string task_id FK
        string step_id
        string event_type
        string level
        string message
        json payload_json
        datetime created_at
    }
    WORKFLOW {
        string id PK
        string name
        string description
        string category
        bool enabled
        int version
        json parameters_json
        json steps_json
        datetime created_at
    }
```

Additional persisted tables: `user_settings` (key-value config, never secrets) and `artifacts` (references to generated reports/manifests stored outside the DB).
