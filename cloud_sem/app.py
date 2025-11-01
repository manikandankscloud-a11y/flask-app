import os
import csv
import tempfile
from datetime import datetime
from flask import Flask, request, redirect, url_for, render_template, flash, send_from_directory
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
from gcs_helper import upload_file_to_gcs, generate_signed_url

load_dotenv()

UPLOAD_BUCKET = os.getenv('GCS_BUCKET')
CSV_TRACKER = os.getenv('IMAGE_CSV', 'images.csv')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
LOCAL_UPLOAD_DIR = os.path.join(os.path.dirname(__file__), 'uploaded_files')

os.makedirs(LOCAL_UPLOAD_DIR, exist_ok=True)

app = Flask(__name__)
app.secret_key = os.getenv('FLASK_SECRET', 'dev-secret')


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route('/')
def index():
    # show upload form and simple list of tracked images
    images = []
    if os.path.exists(CSV_TRACKER):
        with open(CSV_TRACKER, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            images = list(reader)

    # For each image, if public_url is a gs:// path or empty, try to build a signed URL
    for img in images:
        public = img.get('public_url', '')
        if public.startswith('gs://') or public == '':
            # public stored as gs://bucket/path; extract path
            try:
                _, rest = public.split('gs://', 1)
                bucket_part, object_part = rest.split('/', 1)
                signed = generate_signed_url(bucket_part, object_part, expiration_minutes=60)
                img['view_url'] = signed or ''
            except Exception:
                img['view_url'] = ''
        else:
            img['view_url'] = public

    return render_template('upload.html', images=images)


@app.route('/upload', methods=['POST'])
def upload():
    if 'image' not in request.files:
        flash('No file part')
        return redirect(url_for('index'))

    file = request.files['image']
    if file.filename == '':
        flash('No selected file')
        return redirect(url_for('index'))

    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
        local_filename = f"{timestamp}_{filename}"
        local_path = os.path.join(LOCAL_UPLOAD_DIR, local_filename)

        # Save directly into the local upload dir (same drive) to avoid cross-device move errors
        file.save(local_path)

        # upload to GCS if configured (will return None if no bucket configured or upload fails)
        dest_path = f"uploads/{timestamp}_{filename}"
        public_url = upload_file_to_gcs(local_path, UPLOAD_BUCKET, dest_path)

        if public_url is None:
            # fallback: serve the saved local file
            public_url = url_for('serve_uploaded', filename=local_filename, _external=True)
            gcs_path = ''
        else:
            # uploaded to GCS; record the gcs path and attempt to ensure an HTTP URL
            gcs_path = dest_path
            # if upload_file_to_gcs returned a gs:// path or the URL is not HTTP, try signed URL
            if public_url.startswith('gs://') or not public_url.startswith('http'):
                signed = generate_signed_url(UPLOAD_BUCKET, dest_path, expiration_minutes=60)
                if signed:
                    public_url = signed
                else:
                    # as a last resort, build a storage.googleapis URL (may fail if not public)
                    public_url = f'https://storage.googleapis.com/{UPLOAD_BUCKET}/{dest_path}'

            # remove local copy after upload
            try:
                os.remove(local_path)
            except Exception:
                pass

        # append to CSV tracker
        created = datetime.utcnow().isoformat()
        row = {'filename': filename, 'gcs_path': gcs_path, 'public_url': public_url or '', 'uploaded_at': created}
        write_header = not os.path.exists(CSV_TRACKER)
        with open(CSV_TRACKER, 'a', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=row.keys())
            if write_header:
                writer.writeheader()
            writer.writerow(row)

        flash('Upload successful')
        return redirect(url_for('index'))

    flash('Invalid file type')
    return redirect(url_for('index'))


@app.route('/uploads/<path:filename>')
def serve_uploaded(filename):
    return send_from_directory(LOCAL_UPLOAD_DIR, filename)


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0')
