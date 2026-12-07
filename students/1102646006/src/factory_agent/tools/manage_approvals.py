
from factory_agent.memory.memory_manager import get_connection
from factory_agent.safety.approval_manager import resolve_approval


def show_pending_approvals() -> dict:
    """
    Show all pending engine shutdown approval requests.
    """

    with get_connection() as connection:
        records = connection.execute("""
            SELECT id, engine_id, action_name,
                   approval_status, execution_status,
                   created_at, result_summary
            FROM action_records
            WHERE action_name = 'stop_engine'
              AND approval_status = 'pending'
            ORDER BY id DESC
        """).fetchall()

    requests = [dict(record) for record in records]

    return {
        "status": "SUCCESS",
        "count": len(requests),
        "pending_requests": requests
    }


def approve_shutdown(approval_request_id: int) -> dict:
    """
    Approve a pending engine shutdown request.

    This function records approval only.
    It does NOT execute the shutdown.
    """

    if approval_request_id is None:
        return {
            "status": "ERROR",
            "reason": "Approval request ID is required."
        }

    with get_connection() as connection:
        record = connection.execute("""
            SELECT id, engine_id, action_name,
                   approval_status, execution_status
            FROM action_records
            WHERE id = ?
        """, (approval_request_id,)).fetchone()

    if record is None:
        return {
            "status": "ERROR",
            "reason": "Approval request not found."
        }

    if record["action_name"] != "stop_engine":
        return {
            "status": "BLOCKED",
            "reason": "This request is not an engine shutdown request."
        }

    if record["approval_status"] != "pending":
        return {
            "status": "BLOCKED",
            "reason": "This request is not pending approval."
        }

    try:
        result = resolve_approval(
            action_id=approval_request_id,
            approved=True,
            approved_by="chatbot_user"
        )

        return {
            "status": "APPROVED",
            "approval_request_id": approval_request_id,
            "engine_id": record["engine_id"],
            "approval_result": result,
            "execution_status": "not_executed",
            "message": (
                "Shutdown request approved. "
                "The engine has NOT been stopped. "
                "A separate protected execution step is required."
            )
        }

    except ValueError as error:
        return {
            "status": "ERROR",
            "reason": str(error)
        }


def reject_shutdown(approval_request_id: int) -> dict:
    """
    Reject a pending engine shutdown request.
    """

    if approval_request_id is None:
        return {
            "status": "ERROR",
            "reason": "Approval request ID is required."
        }

    with get_connection() as connection:
        record = connection.execute("""
            SELECT id, engine_id, action_name,
                   approval_status, execution_status
            FROM action_records
            WHERE id = ?
        """, (approval_request_id,)).fetchone()

    if record is None:
        return {
            "status": "ERROR",
            "reason": "Approval request not found."
        }

    if record["action_name"] != "stop_engine":
        return {
            "status": "BLOCKED",
            "reason": "This request is not an engine shutdown request."
        }

    if record["approval_status"] != "pending":
        return {
            "status": "BLOCKED",
            "reason": "This request is not pending approval."
        }

    try:
        result = resolve_approval(
            action_id=approval_request_id,
            approved=False,
            approved_by="chatbot_user"
        )

        return {
            "status": "REJECTED",
            "approval_request_id": approval_request_id,
            "engine_id": record["engine_id"],
            "approval_result": result,
            "execution_status": "not_executed",
            "message": (
                "Shutdown request rejected. "
                "The engine was not stopped."
            )
        }

    except ValueError as error:
        return {
            "status": "ERROR",
            "reason": str(error)
        }
