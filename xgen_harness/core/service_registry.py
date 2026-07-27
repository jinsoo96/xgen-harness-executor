"""외부 서비스 엔드포인트 레지스트리.

하네스는 특정 인프라(xgen, AWS 등)를 가정하지 않는다 — 실행기가 부팅 시
register_service()로 등록하고, 미등록 서비스 조회는 None (해당 기능 graceful skip).
"""

import os
import logging
from typing import Optional

logger = logging.getLogger(__name__)

_SERVICES: dict[str, str] = {}
_ENV_MAP: dict[str, list[str]] = {}


def register_service(name: str, url: str) -> None:
    _SERVICES[name] = url.rstrip("/")


def register_env_mapping(name: str, *env_vars: str) -> None:
    """register_service() 없이도 환경변수로 해석되도록 폴백 등록."""
    _ENV_MAP[name] = list(env_vars)


def get_service_url(name: str) -> Optional[str]:
    """우선순위: 명시적 등록 > 환경변수 매핑 > {NAME}_URL 추측 > None."""
    if name in _SERVICES:
        return _SERVICES[name]

    for env_var in _ENV_MAP.get(name, []):
        value = os.environ.get(env_var)
        if value:
            return value.rstrip("/")

    env_guess = f"{name.upper().replace('-', '_')}_URL"
    value = os.environ.get(env_guess)
    if value:
        return value.rstrip("/")

    return None


def list_services() -> dict[str, Optional[str]]:
    result = {}
    for name in set(list(_SERVICES.keys()) + list(_ENV_MAP.keys())):
        result[name] = get_service_url(name)
    return result


def clear_services() -> None:
    """테스트용."""
    _SERVICES.clear()
    _ENV_MAP.clear()
