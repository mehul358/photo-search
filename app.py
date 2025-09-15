import os
import uuid
import datetime
from functools import wraps
from flask import Flask, request, render_template, redirect, url_for, flash, Response
from dotenv import load_dotenv
from google.cloud import storage, vision
from flask_sqlalchemy import SQLAlchemy
from search import add_document_to_index, search_index

# --- App Initialization ---
load_dotenv()
app = Flask(__name__)
app.secret_key = os.urandom(24)

# --- Database Configuration ---
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///instance/photos.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# --- Global variables for GCS clients (to be initialized lazily) ---
storage_client = None
vision_client = None

def get_gcs_clients():
    """Initializes and returns the GCS clients lazily."""
    global storage_client, vision_client
    if storage_client is None or vision_client is None:
        GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID")
        if not os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
            raise Exception("GOOGLE_APPLICATION_CREDENTIALS environment variable not set.")
        if not GCP_PROJECT_ID:
            raise Exception("GCP_PROJECT_ID must be set in .env file.")

        storage_client = storage.Client(project=GCP_PROJECT_ID)
        vision_client = vision.ImageAnnotatorClient()

    return storage_client, vision_client

# --- Authentication Decorator ---
def auth_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth = request.authorization
        manager_user = os.getenv("MANAGER_USERNAME")
        manager_pass = os.getenv("MANAGER_PASSWORD")
        if not manager_user or not manager_pass:
            # If creds are not set, lock down the manager view completely
            return "Configuration error: Manager credentials not set.", 500

        if auth and auth.username == manager_user and auth.password == manager_pass:
            return f(*args, **kwargs)

        return Response(
            'Could not verify your access level for that URL.\n'
            'You have to login with proper credentials', 401,
            {'WWW-Authenticate': 'Basic realm="Login Required"'})

    return decorated

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}

# --- Database Model ---
class Photo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    gcs_object_name = db.Column(db.String(256), nullable=False, unique=True)
    extracted_text = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    def __repr__(self):
        return f'<Photo {self.id}>'

# --- Routes ---
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/search')
def search():
    query = request.args.get('query', '')
    photos = []
    if query:
        photo_ids = search_index(query)
        if photo_ids:
            photos = Photo.query.filter(Photo.id.in_(photo_ids)).all()
            try:
                storage_client, _ = get_gcs_clients()
                gcs_bucket_name = os.getenv("GCS_BUCKET_NAME")
                bucket = storage_client.bucket(gcs_bucket_name)
                for photo in photos:
                    blob = bucket.blob(photo.gcs_object_name)
                    signed_url = blob.generate_signed_url(
                        version="v4",
                        expiration=datetime.timedelta(minutes=15),
                        method="GET",
                    )
                    photo.view_url = signed_url
            except Exception as e:
                flash(f"Could not generate image URLs: {e}")
                photos = []

    return render_template('index.html', photos=photos, query=query)

@app.route('/manager')
@auth_required
def manager_view():
    return render_template('manager.html')

@app.route('/upload', methods=['POST'])
@auth_required
def upload_file():
    if 'photo' not in request.files:
        flash('No file part')
        return redirect(request.url)
    file = request.files['photo']
    if file.filename == '':
        flash('No selected file')
        return redirect(url_for('manager_view'))

    if file and allowed_file(file.filename):
        try:
            storage_client, vision_client = get_gcs_clients()
            gcs_bucket_name = os.getenv("GCS_BUCKET_NAME")
            bucket = storage_client.bucket(gcs_bucket_name)
            unique_filename = f"{uuid.uuid4().hex}-{file.filename}"
            blob = bucket.blob(unique_filename)

            file.stream.seek(0)
            blob.upload_from_file(file.stream, content_type=file.content_type)
            gcs_uri = f"gs://{gcs_bucket_name}/{unique_filename}"
            flash(f"File '{file.filename}' uploaded to GCS.")

            image = vision.Image()
            image.source.image_uri = gcs_uri
            response = vision_client.text_detection(image=image)
            texts = response.text_annotations
            extracted_text = ""

            if texts:
                extracted_text = texts[0].description
                flash("Image processed and text extracted successfully.")
            else:
                flash("No text found in the image.")

            if response.error.message:
                raise Exception(f'Vision API Error: {response.error.message}')

            new_photo = Photo(gcs_object_name=unique_filename, extracted_text=extracted_text)
            db.session.add(new_photo)
            db.session.commit()

            add_document_to_index(photo_id=new_photo.id, content=extracted_text)
            flash("Photo metadata saved to database and indexed.")

        except Exception as e:
            flash(f"An error occurred: {e}")
            db.session.rollback()
            return redirect(url_for('manager_view'))

        return redirect(url_for('manager_view'))
    else:
        flash('Invalid file type. Please upload a PNG, JPG, or JPEG.')
        return redirect(url_for('manager_view'))

if __name__ == '__main__':
    # Ensure the instance folder exists before creating the database
    instance_folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'instance')
    os.makedirs(instance_folder, exist_ok=True)
    with app.app_context():
        db.create_all()
    app.run(host='0.0.0.0', port=8080, debug=True)
