from typing import Callable, Protocol, runtime_checkable


@runtime_checkable
class DomainAdapter(Protocol):
    def extra_nodes(self) -> dict[str, Callable]: ...
    def short_circuit_intents(self) -> dict[str, str]: ...
    def intent_descriptions(self) -> dict[str, str]: ...


class SimpleDomainAdapter:
    """
    DomainAdapter의 기본 구현체.
    register()로 특수 인텐트→노드를 등록하고, agent.py가
    도메인(Redmine) 이름을 직접 참조하지 않도록 분리한다.
    """

    def __init__(self) -> None:
        self._nodes: dict[str, Callable] = {}
        self._routes: dict[str, str] = {}
        self._descriptions: dict[str, str] = {}

    def register(self, intent: str, node_name: str, node_fn: Callable) -> "SimpleDomainAdapter":
        self._nodes[node_name] = node_fn
        self._routes[intent] = node_name
        return self

    def set_descriptions(self, descriptions: dict[str, str]) -> "SimpleDomainAdapter":
        self._descriptions = descriptions
        return self

    def extra_nodes(self) -> dict[str, Callable]:
        return dict(self._nodes)

    def short_circuit_intents(self) -> dict[str, str]:
        return dict(self._routes)

    def intent_descriptions(self) -> dict[str, str]:
        return dict(self._descriptions)
