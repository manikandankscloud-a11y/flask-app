import os
from google.cloud import storage


def upload_file_to_gcs(local_path: str, bucket_name: str, dest_path: str) -> str | None:
    """Upload local file to GCS and make it public (if possible).

    Returns a public HTTP URL if possible, a gs:// path as a fallback,
    or None when no bucket_name is provided (caller can fallback to local storage).
    """
    if not bucket_name:
        # No bucket configured; caller should handle a local fallback.
        return None

    try:
        client = storage.Client()
        bucket = client.bucket(bucket_name)
        blob = bucket.blob(dest_path)
        blob.upload_from_filename(local_path)

        try:
            blob.make_public()
            return blob.public_url
        except Exception:
            return f'gs://{bucket_name}/{dest_path}'
    except Exception:
        # On any storage error return None to let caller decide how to proceed.
        return None


def generate_signed_url(bucket_name: str, dest_path: str, expiration_minutes: int = 15) -> str | None:
    """Generate a V4 signed URL for an existing object. Returns the signed HTTP URL or None on error."""
    try:
        client = storage.Client()
        bucket = client.bucket(bucket_name)
        blob = bucket.blob(dest_path)
        # v4 signed URL
        url = blob.generate_signed_url(expiration=expiration_minutes * 60, version='v4')
        return url
    except Exception:
        return None
