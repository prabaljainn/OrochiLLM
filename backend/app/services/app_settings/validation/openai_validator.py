"""
OpenAI API key validator.

Educational Note: Validates OpenAI API keys by making a minimal
embeddings request - this is cost-effective and tests the key.
"""
import os
import logging
from typing import Optional, Tuple
import openai

from app.utils.env_headers import load_provider_headers

logger = logging.getLogger(__name__)


def validate_openai_key(api_key: str, base_url: Optional[str] = None) -> Tuple[bool, str]:
    """
    Validate an OpenAI API key by making a test embeddings request.

    Educational Note: We use the embeddings endpoint since that's what
    we'll use this key for (text-embedding-3-small model for RAG).
    This is a lightweight way to verify the key works.

    Args:
        api_key: The API key to validate

    Returns:
        Tuple of (is_valid, message)
    """
    if not api_key or api_key == '':
        return False, "API key is empty"

    try:
        # Create client with the provided key
        resolved_base_url = base_url if base_url is not None else os.getenv("OPENAI_BASE_URL")
        resolved_base_url = (resolved_base_url or "").strip() or None
        client_kwargs = {"api_key": api_key}
        if resolved_base_url:
            client_kwargs["base_url"] = resolved_base_url
        default_headers = load_provider_headers("OPENAI")
        if default_headers:
            client_kwargs["default_headers"] = default_headers
        client = openai.OpenAI(**client_kwargs)

        # Make a minimal embeddings request to test the key
        # Using text-embedding-3-small which is cost-effective
        response = client.embeddings.create(
            model="text-embedding-3-small",
            input="test",
            encoding_format="float"
        )

        # If we get here with data, the key is valid
        if response.data and len(response.data) > 0:
            return True, "Valid OpenAI API key"
        else:
            return False, "API returned empty response"

    except openai.AuthenticationError as e:
        return False, "Invalid API key - authentication failed"
    except openai.PermissionDeniedError as e:
        return False, "API key lacks required permissions"
    except openai.RateLimitError as e:
        # Rate limit actually means the key is valid but rate limited
        return True, "Valid API key (rate limited)"
    except openai.InsufficientQuotaError as e:
        # Insufficient quota means the key is valid but has no credits
        return True, "Valid API key (insufficient quota)"
    except Exception as e:
        # Log the actual error for debugging
        logger.error("OpenAI validation error: %s: %s", type(e).__name__, e)
        return False, f"Validation failed: {str(e)}"
