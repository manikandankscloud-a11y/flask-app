from dotenv import load_dotenv
import os, json
from google.cloud import storage

load_dotenv()
key = os.getenv('GOOGLE_APPLICATION_CREDENTIALS')
bucket_name = os.getenv('GCS_BUCKET')
print('GOOGLE_APPLICATION_CREDENTIALS=', key)
if key and os.path.exists(key):
    try:
        with open(key, 'r', encoding='utf-8') as f:
            jd = json.load(f)
        print('service account project_id in key:', jd.get('project_id'))
    except Exception as e:
        print('failed to read key file:', e)
else:
    print('key file not found at path')

# ensure env var for google lib
if key:
    os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = key

try:
    client = storage.Client()
    print('storage client project:', client.project)
except Exception as e:
    print('failed to create storage client:', e)
    raise SystemExit(1)

try:
    bucket = client.get_bucket(bucket_name)
    print('bucket fetched:', bucket.name)
except Exception as e:
    print('error fetching bucket metadata:', repr(e))
    # try listing buckets in project as a fallback
    try:
        print('Listing buckets in project...')
        for b in client.list_buckets():
            print(' -', b.name)
    except Exception as le:
        print('failed listing buckets:', le)
    raise SystemExit(1)

# list blobs under uploads/
print('\nObjects under uploads/:')
blobs = list(client.list_blobs(bucket_name, prefix='uploads/'))
if not blobs:
    print(' (no objects found under uploads/)')
else:
    for b in blobs:
        print('-', b.name, 'size=', b.size, 'public_url=', getattr(b, 'public_url', None))
