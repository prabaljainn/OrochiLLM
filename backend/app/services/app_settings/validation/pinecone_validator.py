"""
Pinecone API key validator.

Educational Note: Validates Pinecone API keys and auto-creates the
configured Pinecone index if it doesn't exist.
"""
import logging
import os
from typing import Tuple, Dict, Optional
from urllib.parse import urlparse
from pinecone import Pinecone
from pinecone.grpc import PineconeGRPC as Pinecone
from pinecone import ServerlessSpec
import time

logger = logging.getLogger(__name__)


def _normalize_index_name(value: str) -> str:
    """Normalize PINECONE_INDEX_NAME to a bare index name."""
    candidate = (value or "").strip()
    if not candidate:
        return candidate

    if "://" in candidate:
        parsed = urlparse(candidate)
        candidate = parsed.netloc or parsed.path or candidate

    host = candidate.split("/")[0]
    if ".svc." not in host:
        return host

    prefix = host.split(".svc.", 1)[0]
    if "-" not in prefix:
        return prefix

    return prefix.rsplit("-", 1)[0]


def validate_pinecone_key(api_key: str) -> Tuple[bool, str, Optional[Dict[str, str]]]:
    """
    Validate Pinecone API key and auto-create/check index.

    Educational Note: This validator does more than just test the API key.
    It also ensures the configured index exists for the application to use.
    If the index doesn't exist, it creates it automatically.

    Args:
        api_key: The Pinecone API key to validate

    Returns:
        Tuple of (is_valid, message, index_details)
        index_details contains: {'index_name': '<configured-index>', 'region': '<region>'}
    """
    if not api_key or api_key == '':
        return False, "API key is empty", None

    # Standard index configuration for the application
    INDEX_NAME = _normalize_index_name(os.getenv("PINECONE_INDEX_NAME") or "") or "growthxlearn"
    REGION = (os.getenv("PINECONE_REGION") or "").strip() or "us-east-1"
    CLOUD = "aws"

    try:
        # Create Pinecone client with the provided API key
        pc = Pinecone(api_key=api_key)

        # Check if the index already exists
        if pc.has_index(INDEX_NAME):
            # Index exists, just return success
            index_details = {
                'index_name': INDEX_NAME,
                'region': REGION
            }
            return True, f"Valid Pinecone API key (using existing index '{INDEX_NAME}')", index_details
        else:
            # Index doesn't exist, create it
            logger.info("Creating Pinecone index %s", INDEX_NAME)
            pc.create_index(
                name=INDEX_NAME,
                vector_type="dense",
                dimension=1536,  # Standard for OpenAI embeddings
                metric="cosine",
                spec=ServerlessSpec(
                    cloud=CLOUD,
                    region=REGION
                ),
                deletion_protection="disabled",
                tags={
                    "environment": "development",
                    "created_by": "NoobBook"
                }
            )

            # Wait for the index to be ready (with timeout)
            logger.info("Waiting for Pinecone index %s to be ready", INDEX_NAME)
            max_wait_time = 60  # seconds
            start_time = time.time()

            while time.time() - start_time < max_wait_time:
                try:
                    # Check index status
                    index_list = pc.list_indexes()
                    for idx in index_list:
                        if idx['name'] == INDEX_NAME and idx.get('status', {}).get('ready', False):
                            index_details = {
                                'index_name': INDEX_NAME,
                                'region': REGION
                            }
                            return True, f"Valid Pinecone API key (created index '{INDEX_NAME}')", index_details

                    # Wait a bit before checking again
                    time.sleep(2)
                except Exception as e:
                    logger.error("Failed to check Pinecone index status: %s", e)
                    time.sleep(2)

            # If we get here, index creation timed out but might still succeed
            # Return success anyway since the API key is valid
            index_details = {
                'index_name': INDEX_NAME,
                'region': REGION
            }
            return True, f"Valid Pinecone API key (index '{INDEX_NAME}' is being created)", index_details

    except Exception as e:
        error_message = str(e).lower()

        # Check for common error types
        if 'invalid' in error_message or 'unauthorized' in error_message or 'api key' in error_message:
            return False, "Invalid API key", None
        elif 'quota' in error_message or 'limit' in error_message:
            return False, "API key valid but quota/limit exceeded", None
        elif 'rate' in error_message:
            return True, "Valid API key (rate limited)", {'index_name': INDEX_NAME, 'region': REGION}
        else:
            logger.error("Pinecone validation error: %s: %s", type(e).__name__, e)
            return False, f"Validation failed: {str(e)[:100]}", None
