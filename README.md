# Archival Photo Search

This web application provides a platform for managing and searching a collection of archival photographs. It allows an administrator to upload photos and enables public users to search for photos based on text content found within the images.

## Features

- **Manager View**: A private, password-protected section for administrators to upload photos.
- **Automated Processing Pipeline**:
    - Photos are securely stored in Google Cloud Storage.
    - Text is automatically extracted from images using the Google Cloud Vision API (OCR).
    - Photo metadata (file location, extracted text) is stored in a local SQLite database.
    - Extracted text is indexed for fast searching using Whoosh.
- **User View**: A public-facing search page.
- **Secure Image Access**: Image search results are served using temporary, secure GCS signed URLs, keeping the storage bucket private.

## Project Setup

### 1. Prerequisites

- Python 3.8+
- A Google Cloud Platform (GCP) project.
- A Google Cloud Storage (GCS) bucket.
- A GCP Service Account with permissions to read/write to the GCS bucket and access the Vision API. You will need to download the JSON key file for this service account.

### 2. Installation

Clone the repository and install the required Python packages:

```bash
git clone <repository_url>
cd photo-search
pip install -r requirements.txt
```

### 3. Environment Configuration

This project uses a `.env` file to manage secret keys and configuration.

1.  **Create the file**: Copy the example file to a new `.env` file:
    ```bash
    cp .env.example .env
    ```

2.  **Edit `.env`**: Open the `.env` file and fill in the following values:

    - `GCP_PROJECT_ID`: Your Google Cloud project ID.
    - `GCS_BUCKET_NAME`: The name of your GCS bucket.
    - `GOOGLE_APPLICATION_CREDENTIALS`: The absolute path to your downloaded GCP service account JSON key file.
    - `MANAGER_USERNAME`: The username for the private Manager View (default is `admin`).
    - `MANAGER_PASSWORD`: A secure password for the Manager View.

## Running the Application

1.  **Initialize the Database**: The first time you run the application, it will automatically create the `instance/photos.db` SQLite database file.

2.  **Start the Server**:
    ```bash
    python app.py
    ```

3.  The application will be available at `http://127.0.0.1:8080`.

    - The public search page is at `http://127.0.0.1:8080/`.
    - The private manager page is at `http://127.0.0.1:8080/manager`. You will be prompted for the username and password you set in the `.env` file.
