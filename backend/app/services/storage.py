import httpx2

from app.core.errors import ApiError
from app.core.logging import logger
from app.core.settings import Settings

RESUME_BUCKET = "resumes"
DEFAULT_SIGNED_URL_TTL = 120


def _storage_headers(settings: Settings, bearer_token: str) -> dict[str, str]:
    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise ApiError(503, "storage_unconfigured", "Resume storage is not configured.")
    return {
        "apikey": settings.supabase_publishable_key.get_secret_value(),
        "Authorization": f"Bearer {bearer_token}",
    }


def upload_resume_object(
    settings: Settings,
    bearer_token: str,
    storage_path: str,
    data: bytes,
    content_type: str,
    client: httpx2.Client | None = None,
) -> None:
    headers = {
        **_storage_headers(settings, bearer_token),
        "Content-Type": content_type,
        "x-upsert": "false",
    }
    url = f"{settings.supabase_url}/storage/v1/object/{RESUME_BUCKET}/{storage_path}"
    try:
        if client is not None:
            response = client.post(url, headers=headers, content=data)
        else:
            with httpx2.Client(timeout=15.0, follow_redirects=False) as http:
                response = http.post(url, headers=headers, content=data)
    except httpx2.RequestError:
        logger.warning("Resume storage upload failed due to network error")
        raise ApiError(
            503, "storage_unavailable", "Resume storage is temporarily unavailable."
        ) from None

    if response.status_code not in {200, 201}:
        logger.warning("Resume storage upload rejected with status %s", response.status_code)
        raise ApiError(502, "storage_upload_failed", "Could not store the resume document.")


def create_signed_download_url(
    settings: Settings,
    bearer_token: str,
    storage_path: str,
    expires_in: int = DEFAULT_SIGNED_URL_TTL,
    client: httpx2.Client | None = None,
) -> str:
    headers = {
        **_storage_headers(settings, bearer_token),
        "Content-Type": "application/json",
    }
    url = f"{settings.supabase_url}/storage/v1/object/sign/{RESUME_BUCKET}/{storage_path}"
    try:
        if client is not None:
            response = client.post(url, headers=headers, json={"expiresIn": expires_in})
        else:
            with httpx2.Client(timeout=10.0, follow_redirects=False) as http:
                response = http.post(url, headers=headers, json={"expiresIn": expires_in})
    except httpx2.RequestError:
        logger.warning("Resume signed URL generation failed due to network error")
        raise ApiError(
            503, "storage_unavailable", "Resume storage is temporarily unavailable."
        ) from None

    if response.status_code != 200:
        logger.warning("Resume signed URL failed with status %s", response.status_code)
        raise ApiError(502, "storage_download_failed", "Could not generate a download link.")

    body = response.json()
    signed_path = body.get("signedURL") or body.get("signedUrl")
    if not isinstance(signed_path, str) or not signed_path:
        raise ApiError(502, "storage_download_failed", "Could not generate a download link.")

    if signed_path.startswith("http://") or signed_path.startswith("https://"):
        return signed_path
    if not signed_path.startswith("/"):
        signed_path = f"/{signed_path}"
    return f"{settings.supabase_url}/storage/v1{signed_path}"


def delete_resume_object(
    settings: Settings,
    bearer_token: str,
    storage_path: str,
    client: httpx2.Client | None = None,
) -> None:
    headers = {
        **_storage_headers(settings, bearer_token),
        "Content-Type": "application/json",
    }
    url = f"{settings.supabase_url}/storage/v1/object/{RESUME_BUCKET}"
    try:
        if client is not None:
            response = client.request(
                "DELETE", url, headers=headers, json={"prefixes": [storage_path]}
            )
        else:
            with httpx2.Client(timeout=10.0, follow_redirects=False) as http:
                response = http.request(
                    "DELETE", url, headers=headers, json={"prefixes": [storage_path]}
                )
    except httpx2.RequestError:
        logger.warning("Resume storage delete failed due to network error")
        raise ApiError(
            503, "storage_unavailable", "Resume storage is temporarily unavailable."
        ) from None

    if response.status_code not in {200, 204, 404}:
        logger.warning("Resume storage delete failed with status %s", response.status_code)
        raise ApiError(502, "storage_delete_failed", "Could not delete the stored resume file.")
