import os
from pathlib import Path
from dotenv import load_dotenv
from google.cloud import storage

load_dotenv()

KEY = os.getenv('GOOGLE_APPLICATION_CREDENTIALS')
BUCKET = os.getenv('GCS_BUCKET')
LOCAL_DIR = Path(__file__).parent / 'uploaded_files'

if not BUCKET:
    print('GCS_BUCKET not set in .env')
    raise SystemExit(1)

if KEY:
    os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = KEY

client = storage.Client()
bucket = client.bucket(BUCKET)

if not bucket.exists():
    print('Bucket does not exist or you do not have access:', BUCKET)
    raise SystemExit(1)

for p in sorted(LOCAL_DIR.iterdir() if LOCAL_DIR.exists() else []):
    if p.is_file():
        dest = f'uploads/{p.name}'
        blob = bucket.blob(dest)
        try:
            blob.upload_from_filename(str(p))
            try:
                blob.make_public()
                url = blob.public_url
            except Exception:
                url = f'gs://{BUCKET}/{dest}'
            print(f'Uploaded: {p.name} -> {url}')
        except Exception as e:
            print(f'Failed to upload {p.name}:', e)
