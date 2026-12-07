
import sqlite3
import json
from pathlib import Path


# Store the database in the memory folder
DB_PATH = Path(__file__).resolve().parent / "industrial_memory.db"


def get_connection():
    """Create a connection to the industrial memory database."""
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database():
    """Create the industrial memory tables if they do not exist."""

    with get_connection() as connection:

        # 1. Store engine events and observations
        connection.execute("""
            CREATE TABLE IF NOT EXISTS engine_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                engine_id INTEGER NOT NULL,
                event_type TEXT NOT NULL,
                description TEXT,
                source TEXT NOT NULL,
                event_timestamp TEXT,
                recorded_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 2. Store decisions made by the agents
        connection.execute("""
            CREATE TABLE IF NOT EXISTS agent_decisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                engine_id INTEGER NOT NULL,
                user_request TEXT,
                decision TEXT NOT NULL,
                rationale TEXT,
                evidence_summary TEXT,
                status TEXT NOT NULL DEFAULT 'proposed',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 3. Store actions and their execution status
        connection.execute("""
            CREATE TABLE IF NOT EXISTS action_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                decision_id INTEGER,
                engine_id INTEGER NOT NULL,
                action_name TEXT NOT NULL,
                parameters_json TEXT,
                approval_status TEXT DEFAULT 'pending',
                execution_status TEXT DEFAULT 'not_executed',
                result_summary TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                executed_at TEXT,
                FOREIGN KEY (decision_id)
                    REFERENCES agent_decisions(id)
            )
        """)

        # 4. Store maintenance outcomes
        connection.execute("""
            CREATE TABLE IF NOT EXISTS maintenance_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                engine_id INTEGER NOT NULL,
                maintenance_action TEXT NOT NULL,
                outcome TEXT,
                outcome_source TEXT,
                verified INTEGER NOT NULL DEFAULT 0,
                related_decision_id INTEGER,
                maintenance_date TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (related_decision_id)
                    REFERENCES agent_decisions(id)
            )
        """)

        # 5. Store decision verification results
        connection.execute("""
            CREATE TABLE IF NOT EXISTS verification_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action_id INTEGER,
                engine_id INTEGER NOT NULL,
                action_name TEXT NOT NULL,
                verification_status TEXT NOT NULL,
                verification_reason TEXT,
                verified_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (action_id)
                    REFERENCES action_records(id)
            )
        """)

    print("Industrial memory database initialized successfully!")
    print(f"Database location: {DB_PATH}")


# --------------------------------------------------
# ENGINE EVENTS
# --------------------------------------------------

def save_engine_event(
    engine_id,
    event_type,
    description,
    source,
    event_timestamp=None
):
    """Save an engine event in industrial memory."""

    with get_connection() as connection:
        cursor = connection.execute("""
            INSERT INTO engine_events (
                engine_id, event_type, description, source, event_timestamp
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            engine_id, event_type, description, source, event_timestamp
        ))

        event_id = cursor.lastrowid

    print(f"Engine event saved successfully. Event ID: {event_id}")
    return event_id


def get_engine_events(engine_id, limit=10):
    """Retrieve recent events for a specific engine."""

    with get_connection() as connection:
        cursor = connection.execute("""
            SELECT *
            FROM engine_events
            WHERE engine_id = ?
            ORDER BY recorded_at DESC, id DESC
            LIMIT ?
        """, (engine_id, limit))

        events = cursor.fetchall()

    return [dict(event) for event in events]


# --------------------------------------------------
# AGENT DECISIONS
# --------------------------------------------------

def save_agent_decision(
    engine_id,
    decision,
    user_request=None,
    rationale=None,
    evidence_summary=None,
    status="proposed"
):
    """Save an agent decision in industrial memory."""

    with get_connection() as connection:
        cursor = connection.execute("""
            INSERT INTO agent_decisions (
                engine_id, user_request, decision,
                rationale, evidence_summary, status
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            engine_id, user_request, decision,
            rationale, evidence_summary, status
        ))

        decision_id = cursor.lastrowid

    print(f"Agent decision saved successfully. Decision ID: {decision_id}")
    return decision_id


def get_agent_decisions(engine_id, limit=10):
    """Retrieve recent agent decisions for a specific engine."""

    with get_connection() as connection:
        cursor = connection.execute("""
            SELECT *
            FROM agent_decisions
            WHERE engine_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
        """, (engine_id, limit))

        decisions = cursor.fetchall()

    return [dict(decision) for decision in decisions]


# --------------------------------------------------
# ACTION RECORDS
# --------------------------------------------------

def save_action_record(
    engine_id,
    action_name,
    decision_id=None,
    parameters=None,
    approval_status="pending",
    execution_status="not_executed",
    result_summary=None
):
    """Save an action and its approval/execution status."""

    parameters_json = json.dumps(parameters) if parameters is not None else None

    with get_connection() as connection:
        cursor = connection.execute("""
            INSERT INTO action_records (
                decision_id, engine_id, action_name,
                parameters_json, approval_status,
                execution_status, result_summary
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            decision_id, engine_id, action_name,
            parameters_json, approval_status,
            execution_status, result_summary
        ))

        action_id = cursor.lastrowid

    print(f"Action record saved successfully. Action ID: {action_id}")
    return action_id


def get_action_records(engine_id, limit=10):
    """Retrieve recent action records for a specific engine."""

    with get_connection() as connection:
        cursor = connection.execute("""
            SELECT *
            FROM action_records
            WHERE engine_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
        """, (engine_id, limit))

        actions = cursor.fetchall()

    return [dict(action) for action in actions]


# --------------------------------------------------
# MAINTENANCE HISTORY
# --------------------------------------------------

def save_maintenance_history(
    engine_id,
    maintenance_action,
    outcome,
    outcome_source,
    verified=False,
    related_decision_id=None,
    maintenance_date=None
):
    """Save a maintenance outcome in industrial memory."""

    if not isinstance(verified, bool):
        raise ValueError("verified must be True or False")

    with get_connection() as connection:
        cursor = connection.execute("""
            INSERT INTO maintenance_history (
                engine_id,
                maintenance_action,
                outcome,
                outcome_source,
                verified,
                related_decision_id,
                maintenance_date
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            engine_id,
            maintenance_action,
            outcome,
            outcome_source,
            int(verified),
            related_decision_id,
            maintenance_date
        ))

        history_id = cursor.lastrowid

    print(f"Maintenance history saved. Record ID: {history_id}")
    return history_id


def get_maintenance_history(engine_id, verified_only=False, limit=10):
    """Retrieve maintenance history for a specific engine."""

    query = """
        SELECT *
        FROM maintenance_history
        WHERE engine_id = ?
    """

    if verified_only:
        query += " AND verified = 1"

    query += " ORDER BY created_at DESC, id DESC LIMIT ?"

    with get_connection() as connection:
        cursor = connection.execute(query, (engine_id, limit))
        records = cursor.fetchall()

    return [dict(record) for record in records]


# --------------------------------------------------
# DECISION VERIFICATION RECORDS
# --------------------------------------------------

def save_verification_record(
    engine_id,
    action_name,
    verification_status,
    verification_reason=None,
    action_id=None
):
    """Save a decision verification result in industrial memory."""

    with get_connection() as connection:
        cursor = connection.execute("""
            INSERT INTO verification_records (
                action_id,
                engine_id,
                action_name,
                verification_status,
                verification_reason
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            action_id,
            engine_id,
            action_name,
            verification_status,
            verification_reason
        ))

        record_id = cursor.lastrowid

    print(f"Verification record saved. Record ID: {record_id}")
    return record_id


def get_verification_records(engine_id, limit=10):
    """Retrieve recent verification results for a specific engine."""

    with get_connection() as connection:
        cursor = connection.execute("""
            SELECT *
            FROM verification_records
            WHERE engine_id = ?
            ORDER BY verified_at DESC, id DESC
            LIMIT ?
        """, (engine_id, limit))

        records = cursor.fetchall()

    return [dict(record) for record in records]


# --------------------------------------------------
# INDUSTRIAL HISTORY CONTEXT
# --------------------------------------------------

def get_engine_history_context(engine_id, limit=5):
    """
    Retrieve relevant historical information for an engine
    and format it as context for an AI agent.

    Only verified maintenance outcomes are included.
    """

    if engine_id is None:
        return "Engine ID is required to retrieve industrial history."

    if not isinstance(limit, int) or limit < 1:
        raise ValueError("limit must be a positive integer.")

    # Retrieve historical information
    events = get_engine_events(engine_id, limit)
    decisions = get_agent_decisions(engine_id, limit)
    actions = get_action_records(engine_id, limit)

    maintenance = get_maintenance_history(
        engine_id,
        verified_only=True,
        limit=limit
    )

    verifications = get_verification_records(engine_id, limit)

    # Start building the context
    sections = []

    sections.append(
        f"INDUSTRIAL MEMORY CONTEXT FOR ENGINE {engine_id}"
    )

    sections.append(
        "This information comes from previously recorded database history. "
        "It should be considered alongside current sensor data and safety rules."
    )

    # Engine events
    sections.append("\n1. PREVIOUS ENGINE EVENTS")

    if events:
        for event in events:
            sections.append(
                f"- Event: {event['event_type']}; "
                f"Description: {event['description']}; "
                f"Source: {event['source']}; "
                f"Recorded: {event['recorded_at']}"
            )
    else:
        sections.append("- No previous engine events found.")

    # Agent decisions
    sections.append("\n2. PREVIOUS AGENT DECISIONS")

    if decisions:
        for decision in decisions:
            sections.append(
                f"- Decision: {decision['decision']}; "
                f"Status: {decision['status']}; "
                f"Rationale: {decision['rationale']}; "
                f"Evidence: {decision['evidence_summary']}"
            )
    else:
        sections.append("- No previous agent decisions found.")

    # Action records
    sections.append("\n3. PREVIOUS ACTIONS")

    if actions:
        for action in actions:
            sections.append(
                f"- Action: {action['action_name']}; "
                f"Approval: {action['approval_status']}; "
                f"Execution: {action['execution_status']}; "
                f"Result: {action['result_summary']}"
            )
    else:
        sections.append("- No previous actions found.")

    # Verified maintenance history
    sections.append("\n4. VERIFIED MAINTENANCE HISTORY")

    if maintenance:
        for record in maintenance:
            sections.append(
                f"- Maintenance: {record['maintenance_action']}; "
                f"Outcome: {record['outcome']}; "
                f"Source: {record['outcome_source']}; "
                f"Date: {record['maintenance_date']}"
            )
    else:
        sections.append(
            "- No verified maintenance history found."
        )

    # Verification records
    sections.append("\n5. PREVIOUS DECISION VERIFICATIONS")

    if verifications:
        for record in verifications:
            sections.append(
                f"- Action: {record['action_name']}; "
                f"Verification: {record['verification_status']}; "
                f"Reason: {record['verification_reason']}; "
                f"Verified at: {record['verified_at']}"
            )
    else:
        sections.append("- No previous verification records found.")

    # Important instruction for the AI agent
    sections.append(
        "\nIMPORTANT: Historical records are supporting evidence, "
        "not proof of the engine's current condition. "
        "Always prioritize current sensor readings and safety rules. "
        "Do not treat unverified maintenance outcomes as completed work."
    )

    return "\n".join(sections)


# --------------------------------------------------
# DATABASE VERIFICATION
# --------------------------------------------------

def check_database():
    """Display all tables in the database."""

    with get_connection() as connection:
        cursor = connection.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            ORDER BY name
        """)

        tables = cursor.fetchall()

        print("\nTables in Industrial Memory Database:")

        for table in tables:
            print("-", table["name"])


if __name__ == "__main__":
    initialize_database()
    check_database()
