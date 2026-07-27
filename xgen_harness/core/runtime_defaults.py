"""Runtime safety floors — 정책 sentinel(None)이 산술/비교 위치로 흘러 크래시하는 것을 막는 레지스트리.

해소 순서: 이식측 명시 값 > 등록된 floor > fallback. floor 는 엔진 자기방어 라인이지
권장값이 아니며, 외부 패키지가 `register_runtime_default()` 로 override 할 수 있다.
"""

from __future__ import annotations

from typing import Any


# 새 키 추가 시 README §환경변수 치트시트 와 docs/harness/PHILOSOPHY.md 동시 갱신.
_RUNTIME_DEFAULTS: dict[str, Any] = {
    "max_iterations": 10,
    "max_retries": 3,
    "max_tool_rounds": 8,
    "validation_threshold": 0.0,            # 0.0 = judge 항상 통과 (sentinel-as-safe)
    "rag_top_k": 4,
    "synthesis_intro_threshold_chars": 200, # tool_use 후 인트로가 이하면 synthesis 재호출
    "max_pending_tool_results": 256,
    "context_window": 200_000,
    "max_tokens": 8192,
    "thinking_budget_tokens": 0,
    "temperature": 0.7,

    # 컨텍스트 사용률(%) 임계 — 0 이면 해당 compaction strategy 비활성.
    "cascade_l3_threshold_pct": 70,
    "cascade_l4_threshold_pct": 85,
    "cascade_l5_threshold_pct": 95,
    "compaction_threshold_pct": 80,
    "microcompact_threshold_pct": 75,
    "context_collapse_threshold_pct": 85,
    "autocompact_threshold_pct": 90,

    "synth_raw_threshold": 2000,            # 본문(chars)이 이하면 sub-agent skip (raw passthrough)
    "synth_sub_max_turns": 8,
    "tool_consecutive_failure_limit": 3,
}


def register_runtime_default(key: str, value: Any) -> None:
    """안전 바닥 override — value=None 은 의도적으로 허용 ("정책 sentinel 그대로")."""
    if not isinstance(key, str) or not key.strip():
        raise ValueError("key must be non-empty string")
    _RUNTIME_DEFAULTS[key.strip()] = value


def get_runtime_default(key: str, fallback: Any = None) -> Any:
    """안전 바닥 조회 — 미등록 키는 fallback (기본 None: sentinel 그대로 흘림)."""
    return _RUNTIME_DEFAULTS.get(key, fallback)


def resolve_with_default(value: Any, key: str, fallback: Any = None) -> Any:
    """value 가 None 이 아니면 value, 아니면 floor, 그것도 없으면 fallback."""
    if value is not None:
        return value
    return _RUNTIME_DEFAULTS.get(key, fallback)


def list_runtime_defaults() -> dict[str, Any]:
    """등록된 안전 바닥 전수 읽기 복사 — 디버깅·UI 진단용."""
    return dict(_RUNTIME_DEFAULTS)


def unregister_runtime_default(key: str) -> None:
    """floor 제거 — 테스트/리셋 용도."""
    _RUNTIME_DEFAULTS.pop(key, None)
