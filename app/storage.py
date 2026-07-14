import os
import shutil
from pathlib import Path
from typing import Generator, List, Tuple

DATA_DIR = Path(os.getenv("STORAGE_BASE_DIR", "./s3_data")).resolve()
MULTIPART_DIR = DATA_DIR / ".multipart_staging"

class LocalStorageEngine:
    def __init__(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        MULTIPART_DIR.mkdir(parents=True, exist_ok=True)

    def _get_bucket_path(self, bucket_name: str) -> Path:
        # Prevent directory traversal vulnerabilities
        path = (DATA_DIR / bucket_name).resolve()
        if not path.is_relative_to(DATA_DIR):
            raise ValueError("Access Denied: Invalid bucket scope.")
        return path

    def _get_object_path(self, bucket_name: str, object_key: str) -> Path:
        bucket_path = self._get_bucket_path(bucket_name)
        obj_path = (bucket_path / object_key).resolve()
        if not obj_path.is_relative_to(bucket_path):
            raise ValueError("Access Denied: Invalid object scope.")
        return obj_path

    def create_bucket(self, bucket_name: str) -> bool:
        path = self._get_bucket_path(bucket_name)
        if path.exists():
            return False
        path.mkdir(parents=True, exist_ok=True)
        return True

    def list_buckets(self) -> List[str]:
        return [d.name for d in DATA_DIR.iterdir() if d.is_dir() and not d.name.startswith(".")]

    def write_object_atomic(self, bucket_name: str, object_key: str, content: bytes) -> str:
        obj_path = self._get_object_path(bucket_name, object_key)
        obj_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Atomic Write Pattern: Write to temp file first, then atomicaly rename
        tmp_path = obj_path.with_suffix(".tmp")
        with open(tmp_path, "wb") as f:
            f.write(content)
        
        os.replace(tmp_path, obj_path)
        return f'"{hash(content)}"' # Simulating an S3 ETag MD5

    def read_object_stream(self, bucket_name: str, object_key: str) -> Generator[bytes, None, None]:
        obj_path = self._get_object_path(bucket_name, object_key)
        if not obj_path.exists() or obj_path.is_dir():
            raise FileNotFoundError()
        
        with open(obj_path, "rb") as f:
            while chunk := f.read(64 * 1024): # 64KB chunks
                yield chunk

    def list_objects(self, bucket_name: str, prefix: str = "") -> List[Tuple[str, int]]:
        bucket_path = self._get_bucket_path(bucket_name)
        if not bucket_path.exists():
            raise FileNotFoundError()
        
        results = []
        for p in bucket_path.rglob("*"):
            if p.is_file():
                relative_key = str(p.relative_to(bucket_path))
                if relative_key.startswith(prefix):
                    results.append((relative_key, p.stat().st_size))
        return results

    # --- Multipart Staging Logic ---
    def init_multipart(self, upload_id: str):
        (MULTIPART_DIR / upload_id).mkdir(parents=True, exist_ok=True)

    def write_part(self, upload_id: str, part_number: int, content: bytes):
        part_path = MULTIPART_DIR / upload_id / f"part_{part_number:05d}"
        with open(part_path, "wb") as f:
            f.write(content)

    def complete_multipart(self, bucket_name: str, object_key: str, upload_id: str) -> str:
        upload_path = MULTIPART_DIR / upload_id
        obj_path = self._get_object_path(bucket_name, object_key)
        obj_path.parent.mkdir(parents=True, exist_ok=True)

        parts = sorted(upload_path.glob("part_*"))
        tmp_path = obj_path.with_suffix(".tmp")

        with open(tmp_path, "wb") as dest:
            for part in parts:
                with open(part, "rb") as src:
                    shutil.copyfileobj(src, dest)

        os.replace(tmp_path, obj_path)
        shutil.rmtree(upload_path)
        return f'"{upload_id}"'