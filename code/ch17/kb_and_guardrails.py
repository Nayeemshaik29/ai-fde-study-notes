"""Bedrock Knowledge Base retrieval and ApplyGuardrail. OFFLINE with botocore Stubber (shapes only).
Run: python code/ch17/kb_and_guardrails.py
For real use: create the clients with your credentials and pass real IDs (UNTESTED)."""
import boto3
from botocore.stub import Stubber

FAKE = {"region_name": "ap-south-1", "aws_access_key_id": "offline", "aws_secret_access_key": "offline"}


def retrieve(client, kb_id: str, question: str) -> list[tuple[float, str]]:
    response = client.retrieve(knowledgeBaseId=kb_id, retrievalQuery={"text": question})
    return [(r.get("score", 0.0), r["content"]["text"]) for r in response["retrievalResults"]]


def check(client, guardrail_id: str, text: str, source: str) -> tuple[bool, str]:
    """source is INPUT (user text) or OUTPUT (model text). Returns (blocked_or_changed, text_to_use)."""
    response = client.apply_guardrail(guardrailIdentifier=guardrail_id, guardrailVersion="1",
                                      source=source, content=[{"text": {"text": text}}])
    if response["action"] == "GUARDRAIL_INTERVENED":
        return True, response["outputs"][0]["text"] if response["outputs"] else ""
    return False, text


if __name__ == "__main__":
    agent_runtime = boto3.client("bedrock-agent-runtime", **FAKE)
    runtime = boto3.client("bedrock-runtime", **FAKE)
    with Stubber(agent_runtime) as stub:
        stub.add_response("retrieve",
                          {"retrievalResults": [{"content": {"text": "Annual leave is 18 days."}, "score": 0.81}]},
                          {"knowledgeBaseId": "KB12345678", "retrievalQuery": {"text": "leave days"}})
        print("retrieved:", retrieve(agent_runtime, "KB12345678", "leave days"))
    usage = {k: 0 for k in ("topicPolicyUnits", "contentPolicyUnits", "wordPolicyUnits",
                            "sensitiveInformationPolicyUnits", "sensitiveInformationPolicyFreeUnits",
                            "contextualGroundingPolicyUnits")}
    with Stubber(runtime) as stub:
        stub.add_response("apply_guardrail",
                          {"usage": usage, "action": "GUARDRAIL_INTERVENED",
                           "outputs": [{"text": "Sorry, I cannot share personal data."}], "assessments": []})
        print("guardrail:", check(runtime, "gr123", "What is Asha's phone number?", "INPUT"))
