from typing import Protocol, Any, Dict, runtime_checkable

@runtime_checkable
class Tool(Protocol):
    name: str
    description: str
    parameters: Dict[str, Any]
    async def __call__(self, **kwargs) -> Any: ...
