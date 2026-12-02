
from datetime import datetime, timezone

from factory_agent.memory.memory_manager import save_verification_record


COMPLETED = "COMPLETED"
PARTIALLY_COMPLETED = "PARTIALLY_COMPLETED"
FAILED = "FAILED"
AWAITING_APPROVAL = "AWAITING_APPROVAL"


def verify_decision(
    action_name,
    tool_result=None,
    approval_status="not_required",
    expected_engine_id=None,
    actual_engine_id=None,
    action_id=None
):
    """
    Verify an agent action and save the result in industrial memory.
    """

    verified_at = datetime.now(timezone.utc).isoformat()

    # 1. Check pending approval
    if approval_status == "pending":
        status = AWAITING_APPROVAL
        reason = "The action is waiting for human approval."

    # 2. Check rejected action
    elif approval_status == "rejected":
        status = FAILED
        reason = "The action was rejected by the human operator."

    # 3. Check engine identity
    elif (
        expected_engine_id is not None
        and actual_engine_id != expected_engine_id
    ):
        status = FAILED
        reason = "The tool result does not match the requested engine."

    # 4. Check tool result
    elif tool_result is None:
        status = FAILED
        reason = "No tool execution result was received."

    # 5. Evaluate structured tool result
    elif isinstance(tool_result, dict):

        if tool_result.get("success") is False:
            status = FAILED
            reason = tool_result.get(
                "error", "The tool reported execution failure."
            )

        elif tool_result.get("partial") is True:
            status = PARTIALLY_COMPLETED
            reason = "The tool reported partial completion."

        elif tool_result.get("success") is True:
            status = COMPLETED
            reason = "The tool reported successful execution."

        else:
            status = FAILED
            reason = "The tool result could not be verified."

    else:
        status = FAILED
        reason = "The tool result has an unsupported format."

    # 6. Save verification result in SQLite
    if expected_engine_id is not None:
        save_verification_record(
            engine_id=expected_engine_id,
            action_name=action_name,
            verification_status=status,
            verification_reason=reason,
            action_id=action_id
        )

    return {
        "status": status,
        "reason": reason,
        "verified_at": verified_at
    }
