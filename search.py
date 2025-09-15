import os
from whoosh.index import create_in, open_dir
from whoosh.fields import Schema, TEXT, ID
from whoosh.qparser import QueryParser

# Define the new schema for the search index
# We will now store the ID of the photo from our database
SCHEMA = Schema(
    photo_id=ID(stored=True, unique=True),
    content=TEXT() # We only need to index the content, not store it
)

INDEX_DIR = "indexdir"

def get_or_create_index():
    """
    Initializes a new Whoosh index or opens an existing one.
    """
    if not os.path.exists(INDEX_DIR):
        os.makedirs(INDEX_DIR)
        ix = create_in(INDEX_DIR, SCHEMA)
    else:
        ix = open_dir(INDEX_DIR)
    return ix

def add_document_to_index(photo_id, content):
    """
    Adds a new document to the search index with the photo's DB ID.
    """
    ix = get_or_create_index()
    writer = ix.writer()
    # Use update_document to prevent duplicates if re-indexing
    writer.update_document(photo_id=str(photo_id), content=content)
    writer.commit()

def search_index(query_str):
    """
    Searches the index for a given query string and returns photo IDs.
    """
    ix = get_or_create_index()
    parser = QueryParser("content", ix.schema)
    query = parser.parse(query_str)

    photo_ids = []
    with ix.searcher() as searcher:
        results = searcher.search(query, limit=50) # Increased limit slightly
        for hit in results:
            # The photo_id is stored as text, so convert to int
            photo_ids.append(int(hit['photo_id']))

    return photo_ids
