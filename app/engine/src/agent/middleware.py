from typing import Protocol, Any, Dict, List

class Middleware(Protocol):
    def on_agent_start(self, user_input: str) -> str: return user_input
    def handle_llm_request(self, messages: List[Dict]) -> List[Dict]: return messages
    def handle_llm_response(self, response: Dict) -> Dict: return response
    def handle_tool_request(self, name: str, args: Dict) -> Dict: return args
    def on_agent_end(self, output: str) -> str: return output
