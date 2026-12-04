
# Safety rules for industrial agent actions

# Actions that only retrieve information and do not change engine operation
LOW_RISK_ACTIONS = {
    "get_engine_data_json",
    "predict_engine_rul",
}

# Actions that can affect engine operation
HIGH_RISK_ACTIONS = {
    "stop_engine",
}

# Actions that require explicit human approval
APPROVAL_REQUIRED_ACTIONS = {
    "stop_engine",
}

# Safety decision types
ALLOW = "ALLOW"
BLOCK = "BLOCK"
APPROVAL_REQUIRED = "APPROVAL_REQUIRED"
CLARIFICATION_REQUIRED = "CLARIFICATION_REQUIRED"
