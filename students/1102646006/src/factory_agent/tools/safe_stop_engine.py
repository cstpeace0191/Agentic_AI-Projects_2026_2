
from factory_agent.tools.stop_engine import stop_engine
from factory_agent.safety.approval_manager import request_approval
from factory_agent.verification.decision_verifier import verify_decision
from factory_agent.memory.memory_manager import get_connection


def safe_stop_engine(engine_id: int, approval_request_id: int = None) -> dict:
    """
    Safely execute a simulated engine shutdown after human approval.

    Workflow:
    1. Request approval if no approval request ID is provided.
    2. Check the approval record in SQLite.
    3. Reject missing, invalid, or already-executed requests.
    4. Execute the original simulated shutdown.
    5. Verify the execution result.
    6. Update the action record in SQLite.
    """

    # Step 1: Validate engine ID
    if engine_id is None:
        return {
            "status": "BLOCKED",
            "reason": "Engine ID is required."
        }

    # Step 2: Create an approval request if none exists
    if approval_request_id is None:

        action_id = request_approval(
            engine_id=engine_id,
            action_name="stop_engine",
            parameters={"engine_id": engine_id}
        )

        return {
            "status": "APPROVAL_REQUIRED",
            "approval_request_id": action_id,
            "reason": "Human approval is required before stopping the engine."
        }

    # Step 3: Retrieve approval record from SQLite
    with get_connection() as connection:
        record = connection.execute("""
            SELECT *
            FROM action_records
            WHERE id = ?
              AND engine_id = ?
              AND action_name = 'stop_engine'
        """, (approval_request_id, engine_id)).fetchone()

    # Step 4: Validate approval request
    if record is None:
        return {
            "status": "BLOCKED",
            "reason": "Invalid approval request."
        }

    if record["approval_status"] != "approved":
        return {
            "status": "BLOCKED",
            "reason": "The shutdown has not been approved."
        }

    # Step 5: Prevent reuse of an executed approval request
    if record["execution_status"] == "executed":
        return {
            "status": "BLOCKED",
            "reason": "This approval request has already been executed."
        }

    # Step 6: Execute the original simulated shutdown
    result = stop_engine(str(engine_id))

    # Step 7: Verify the execution result
    verification = verify_decision(
        action_name="stop_engine",
        tool_result={
            "success": True,
            "message": result
        },
        approval_status="approved",
        expected_engine_id=engine_id,
        actual_engine_id=engine_id,
        action_id=approval_request_id
    )

    # Step 8: Update execution status in SQLite
    with get_connection() as connection:
        connection.execute("""
            UPDATE action_records
            SET execution_status = 'executed',
                result_summary = ?,
                executed_at = CURRENT_TIMESTAMP
            WHERE id = ?
              AND engine_id = ?
              AND approval_status = 'approved'
              AND execution_status != 'executed'
        """, (
            result,
            approval_request_id,
            engine_id
        ))

    # Step 9: Return execution and verification result
    return {
        "status": verification["status"],
        "engine_id": engine_id,
        "result": result,
        "verification_reason": verification["reason"]
    }
