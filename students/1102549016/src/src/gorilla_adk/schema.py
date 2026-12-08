"""The structured answer every version returns."""
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

NO_MATCH_TEXT = "NO_MATCHING_API"


class ApiCallAnswer(BaseModel):
    status: Literal["call", "no_matching_api"] = Field(
        description='"call" if you give a call; "no_matching_api" if no Kubernetes API operation fits.')
    call: str = Field(default="", description=(
        'Exactly one Python call, for example apps_v1.read_namespaced_deployment(name="web", '
        'namespace="default"). Empty for no_matching_api.'))
    operation_id: str = Field(default="", description=(
        "The REST operation id of the call, for example readAppsV1NamespacedDeployment. "
        "Empty for no_matching_api."))
    rationale: str = Field(default="", description="One sentence on why this operation fits the request.")


def answer_text(answer: dict | None) -> str | None:
    """What the scorer reads: the call, NO_MATCHING_API, or None if there is no valid answer."""
    if not answer:
        return None
    try:
        a = ApiCallAnswer.model_validate(answer)
    except ValidationError:
        return None
    return NO_MATCH_TEXT if a.status == "no_matching_api" else a.call
