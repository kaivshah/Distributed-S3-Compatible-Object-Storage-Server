import os
import shutil
from fastapi.testclient import TestClient
import pytest
from app.main import app

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_and_teardown():
    # Setup test workspace
    os.environ["STORAGE_BASE_DIR"] = "./s3_test_data"
    yield
    # Cleanup after test runs
    if os.path.exists("./s3_test_data"):
        shutil.rmtree("./s3_test_data")

def test_bucket_crud_and_object_stream_lifecycle():
    # 1. Put bucket
    res = client.put("/my-test-bucket")
    assert res.status_code == 200

    # 2. List buckets
    res = client.get("/")
    assert b"<Name>my-test-bucket</Name>" in res.content

    # 3. Put single object
    payload = b"High-performance cloud architectures require robust abstractions."
    res = client.put("/my-test-bucket/docs/manifest.txt", content=payload)
    assert res.status_code == 200
    assert "ETag" in res.headers

    # 4. Get object
    res = client.get("/my-test-bucket/docs/manifest.txt")
    assert res.status_code == 200
    assert res.content == payload

def test_multipart_upload_pipeline():
    client.put("/multipart-bucket")
    
    # 1. Initialize
    res = client.post("/multipart-bucket/large-file.bin?uploads")
    assert res.status_code == 200
    assert b"InitiateMultipartUploadResult" in res.content
    
    # Extract mock Upload ID via splitting string cleanly
    upload_id = res.text.split("<UploadId>")[1].split("</UploadId>")[0]

    # 2. Upload chunks
    client.put(f"/multipart-bucket/large-file.bin?uploadId={upload_id}&partNumber=1", content=b"Chunk-A_")
    client.put(f"/multipart-bucket/large-file.bin?uploadId={upload_id}&partNumber=2", content=b"Chunk-B")

    # 3. Complete
    res = client.post(f"/multipart-bucket/large-file.bin?uploadId={upload_id}")
    assert res.status_code == 200

    # 4. Read combined object
    res = client.get("/multipart-bucket/large-file.bin")
    assert res.content == b"Chunk-A_Chunk-B"