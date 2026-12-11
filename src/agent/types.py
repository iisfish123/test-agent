from typing import Dict, List, Any, TypedDict, Optional

class Message(TypedDict):
    role: str
    content: str
    tool_calls: Optional[List[Dict[str, Any]]]
    tool_call_id: Optional[str]

class AgentState(TypedDict):
    context: List[Message]
    checkPoint: Dict[str, Any]
