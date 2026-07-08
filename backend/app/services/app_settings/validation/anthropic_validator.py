"""
Anthropic API key validator.

Educational Note: Validates Anthropic API keys using the token counting API.
This is free (no cost) and fast - much better than making a full message request.
"""
import os
import logging
from typing import Optional, Tuple
import anthropic

from app.utils.env_headers import load_provider_headers

logger = logging.getLogger(__name__)


def validate_anthropic_key(api_key: str, base_url: Optional[str] = None) -> Tuple[bool, str]:
    """
    Validate an Anthropic API key using the token counting API.

    Educational Note: We use count_tokens instead of messages.create because:
    - Token counting is FREE (no cost)
    - It's faster than generating a response
    - It still validates the API key works

    Args:
        api_key: The API key to validate

    Returns:
        Tuple of (is_valid, message)
    """
    if not api_key or api_key == '':
        return False, "API key is empty"

    try:
        # Create client with the provided key
        resolved_base_url = base_url if base_url is not None else os.getenv("ANTHROPIC_BASE_URL")
        resolved_base_url = (resolved_base_url or "").strip() or None
        auth_token = (os.getenv("ANTHROPIC_AUTH_TOKEN") or "").strip() or None
        client_kwargs = {}
        if auth_token:
            client_kwargs["auth_token"] = auth_token
        else:
            client_kwargs["api_key"] = api_key
        if resolved_base_url:
            client_kwargs["base_url"] = resolved_base_url
        default_headers = load_provider_headers("ANTHROPIC")
        if default_headers:
            client_kwargs["default_headers"] = default_headers
        client = anthropic.Anthropic(**client_kwargs)

        # Use count_tokens API - this is FREE and validates the key
        response = client.messages.count_tokens(
            model="claude-sonnet-4-6",
            messages=[
                {
                    "role": "user",
                    "content": "Hello!"
                }
            ]
        )

        # If we get here with a token count, the key is valid
        return True, "Valid Anthropic API key"

    except anthropic.AuthenticationError as e:
        return False, "Invalid API key - authentication failed"
    except anthropic.PermissionDeniedError as e:
        return False, "API key lacks required permissions"
    except anthropic.RateLimitError as e:
        # Rate limit actually means the key is valid but rate limited
        return True, "Valid API key (rate limited)"
    except Exception as e:
        # Log the actual error for debugging
        logger.error("Anthropic validation error: %s: %s", type(e).__name__, e)
        return False, f"Validation failed: {str(e)}"
