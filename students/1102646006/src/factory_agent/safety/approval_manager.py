
from factory_agent.memory.memory_manager import (
    get_connection,
    save_action_record,
)


def request_approval(engine_id, action_name, parameters=None):
    """
    Create a pending human approval request.
    """

    if engine_id is None:
        raise ValueError("Engine ID is required.")

    action_id = save_action_record(
        engine_id=engine_id,
        action_name=action_name,
        parameters=parameters,
        approval_status="pending",
        execution_status="not_executed",
        result_summary="Waiting for human approval."
    )

    print(f"Approval request created. Request ID: {action_id}")
    return action_id


def resolve_approval(action_id, approved, approved_by="human"):
    """
    Approve or reject a pending action.
    """

    if not isinstance(approved, bool):
        raise ValueError("approved must be True or False.")

    new_status = "approved" if approved else "rejected"
    approval_note = (
        f"{new_status.capitalize()} by {approved_by}."
    )

    with get_connection() as connection:

        cursor = connection.execute("""
            UPDATE action_records
            SET approval_status = ?,
                result_summary = ?
            WHERE id = ?
              AND approval_status = 'pending'
        """, (new_status, approval_note, action_id))

        if cursor.rowcount == 0:
            raise ValueError(
                "Approval request not found or already resolved."
            )

    print(f"Request {action_id}: {new_status.upper()}")
    return new_status

