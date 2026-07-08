"""
Helpers for reading provider-specific default headers from environment variables.
"""
import json
import logging
import os
from typing import Dict

logger = logging.getLogger(__name__)


def load_provider_headers(provider_prefix: str) -> Dict[str, str]:
    """
    Load optional default headers for a provider from env vars.

    Supported patterns:
    - <PREFIX>_GATEWAY_HEADER_NAME / <PREFIX>_GATEWAY_HEADER_VALUE
    - <PREFIX>_DEFAULT_HEADERS_JSON  (JSON object of string:string)
    """
    headers: Dict[str, str] = {}

    header_name = (os.getenv(f"{provider_prefix}_GATEWAY_HEADER_NAME") or "").strip()
    header_value = (os.getenv(f"{provider_prefix}_GATEWAY_HEADER_VALUE") or "").strip()
    if header_name and header_value:
        headers[header_name] = header_value

    headers_json = (os.getenv(f"{provider_prefix}_DEFAULT_HEADERS_JSON") or "").strip()
    if not headers_json:
        return headers

    try:
        parsed = json.loads(headers_json)
        if isinstance(parsed, dict):
            for key, value in parsed.items():
                if isinstance(key, str) and isinstance(value, str) and key.strip() and value.strip():
                    headers[key.strip()] = value.strip()
        else:
            logger.warning("%s_DEFAULT_HEADERS_JSON must be a JSON object", provider_prefix)
    except json.JSONDecodeError as exc:
        logger.warning("Failed to parse %s_DEFAULT_HEADERS_JSON: %s", provider_prefix, exc)

    return headers
