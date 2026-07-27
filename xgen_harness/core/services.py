"""
ServiceProvider — 플러거블 서비스 프로토콜

xgen 서비스(DB, MCP, Documents, Config)를 추상화하여
하네스가 독립 실행(서비스 없음)과 xgen 연동(서비스 있음) 모두 지원.

설계 원칙:
  - 각 서비스는 Optional: 없으면 graceful fallback
  - Stage는 state.services.xxx로 접근
  - xgen 환경이 아니면 NullServiceProvider 사용 (모든 서비스 None)
"""

from abc import ABC, abstractmethod
from typing import Any, Optional, Protocol, runtime_checkable


@runtime_checkable
class DatabaseService(Protocol):
    """xgen-workflow의 DatabaseClient와 호환. s11_save, session, artifact에서 사용."""

    async def insert_record(self, table: str, record: dict[str, Any]) -> Optional[int]:
        """성공 시 ID 반환."""
        ...

    async def find_records(
        self, table: str, conditions: dict[str, Any], limit: int = 10
    ) -> list[dict[str, Any]]:
        ...

    async def upsert_record(
        self, table: str, match: dict[str, Any], record: dict[str, Any]
    ) -> bool:
        ...

    async def get_schema_summary(
        self, connection_name: str, max_tables: int = 20
    ) -> str:
        """스키마 요약 한 줄 텍스트 — s06_context 가 시스템 프롬프트에 주입.

        라이브러리는 connection_name 같은 추상 식별자만 다루고,
        실제 SQL/엔진별 해석(information_schema, SHOW TABLES 등)은 구현체 책임.
        실패/미지원 시 빈 문자열 반환 — 호출자는 graceful skip.
        """
        ...


@runtime_checkable
class ConfigService(Protocol):
    """xgen-core의 persistent_configs 테이블 → Redis → 환경변수.
    s01_input에서 API 키 해석에 사용.
    """

    async def get_value(self, key: str, default: str = "") -> str:
        ...

    async def get_api_key(self, provider: str) -> Optional[str]:
        """환경변수 → config store → 폴백 순서."""
        ...

    async def get_setting(
        self, key: str, *, default: Optional[str] = None
    ) -> Optional[str]:
        """Redis(xgen-core) → .env → default 순서 강제.

        정책: 관리자 UI 에서 런타임 변경한 Redis 값이 부팅 고정 .env 보다 우선.
        구현체는 ServiceLookupEvent 를 발행해 어느 source 에서 히트했는지 가시화해야 함.
        """
        ...


@runtime_checkable
class MCPService(Protocol):
    """xgen-mcp-station HTTP API 래핑.
    s01_input(디스커버리), s08_act(실행)에서 사용.
    """

    async def list_sessions(self) -> list[dict[str, Any]]:
        ...

    async def list_tools(self, session_id: str) -> list[dict[str, Any]]:
        """각 항목: {name, description, inputSchema}"""
        ...

    async def call_tool(
        self, session_id: str, tool_name: str, arguments: dict[str, Any]
    ) -> str:
        ...


@runtime_checkable
class DocumentService(Protocol):
    """xgen-documents의 Hybrid RAG, Ontology GraphRAG.
    s03_prompt(RAG 프롬프트), s06_context(컨텍스트 보강)에서 사용.
    """

    async def search(
        self,
        query: str,
        collection_id: str,
        limit: int = 5,
        user_id: str = "",
        score_threshold: float = 0.0,
        filter: dict[str, Any] | None = None,
        rerank: bool = False,
        rerank_top_k: int | None = None,
    ) -> list[dict[str, Any]]:
        """각 항목: {content, source, score, ...}

        score_threshold 0.0 이면 필터링 없음. filter 예: {"file_name": "products.csv"}.
        rerank 는 구현체가 지원할 때 서버측 재순위, rerank_top_k None 이면 서버 기본값.
        """
        ...

    async def list_collections(self, user_id: str = "") -> list[dict[str, Any]]:
        ...

    async def embed_query(self, text: str, user_id: str = "") -> list[float]:
        """없으면 빈 리스트 반환."""
        ...

    async def rerank(
        self,
        query: str,
        documents: list[str],
        top_k: int = 5,
        user_id: str = "",
    ) -> list[dict[str, Any]]:
        """각 항목: {index, score, content}"""
        ...

    async def list_folders(self, user_id: str = "") -> list[dict[str, Any]]:
        ...

    async def ontology_query(
        self,
        collection_id: str,
        query: str,
        user_id: str = "",
    ) -> dict[str, Any]:
        """{nodes, relations, ...} 반환."""
        ...


class ServiceProvider:
    """플러거블 서비스 컨테이너 — None 인 서비스는 graceful skip.

    사용 예:
        # xgen 환경
        provider = XgenServiceProvider(db_manager, config_client)
        pipeline.run(state, services=provider)

        # 독립 실행 (서비스 없음)
        pipeline.run(state)  # NullServiceProvider 자동 적용
    """

    def __init__(
        self,
        database: Optional[DatabaseService] = None,
        config: Optional[ConfigService] = None,
        mcp: Optional[MCPService] = None,
        documents: Optional[DocumentService] = None,
    ):
        self._database = database
        self._config = config
        self._mcp = mcp
        self._documents = documents

    @property
    def database(self) -> Optional[DatabaseService]:
        return self._database

    @property
    def config(self) -> Optional[ConfigService]:
        return self._config

    @property
    def mcp(self) -> Optional[MCPService]:
        return self._mcp

    @property
    def documents(self) -> Optional[DocumentService]:
        return self._documents

    def has(self, service_name: str) -> bool:
        return getattr(self, f"_{service_name}", None) is not None

    def describe(self) -> dict[str, bool]:
        return {
            "database": self._database is not None,
            "config": self._config is not None,
            "mcp": self._mcp is not None,
            "documents": self._documents is not None,
        }


class NullServiceProvider(ServiceProvider):
    """모든 서비스가 None — xgen 없이 독립 실행할 때 사용."""

    def __init__(self):
        super().__init__()
