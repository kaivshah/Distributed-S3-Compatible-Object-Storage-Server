import uuid
from fastapi import FastAPI, Response, Request, status, HTTPException
from fastapi.responses import StreamingResponse
from app.storage import LocalStorageEngine
from app import utils

app = FastAPI(title="S3-Compatible Object Store Backend")
engine = LocalStorageEngine()

@app.put("/{bucket_name}")
async def create_bucket(bucket_name: str):
    success = engine.create_bucket(bucket_name)
    if not success:
        return Response(status_code=status.HTTP_409_CONFLICT)
    return Response(status_code=status.HTTP_200_OK)

@app.get("/")
async def list_buckets():
    buckets = engine.list_buckets()
    xml_data = utils.xml_list_buckets(buckets)
    return Response(content=xml_data, media_type="application/xml")

@app.get("/{bucket_name}")
async def list_objects(bucket_name: str, prefix: str = ""):
    try:
        objects = engine.list_objects(bucket_name, prefix=prefix)
        xml_data = utils.xml_list_objects(bucket_name, prefix, objects)
        return Response(content=xml_data, media_type="application/xml")
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Bucket Not Found")

@app.post("/{bucket_name}/{object_key:path}")
async def handle_multipart_or_post(bucket_name: str, object_key: str, request: Request):
    query_params = request.query_params
    
    # Init Multipart Upload
    if "uploads" in query_params:
        upload_id = str(uuid.uuid4().hex)
        engine.init_multipart(upload_id)
        xml_data = utils.xml_init_multipart(bucket_name, object_key, upload_id)
        return Response(content=xml_data, media_type="application/xml")
    
    # Complete Multipart Upload
    if "uploadId" in query_params:
        upload_id = query_params["uploadId"]
        etag = engine.complete_multipart(bucket_name, object_key, upload_id)
        xml_data = utils.xml_complete_multipart(bucket_name, object_key, etag)
        return Response(content=xml_data, media_type="application/xml")
        
    raise HTTPException(status_code=400, detail="Unsupported operation")

@app.put("/{bucket_name}/{object_key:path}")
async def put_object(bucket_name: str, object_key: str, request: Request):
    query_params = request.query_params
    content = await request.body()
    
    # Stream individual Part of a Multipart upload
    if "uploadId" in query_params and "partNumber" in query_params:
        upload_id = query_params["uploadId"]
        part_num = int(query_params["partNumber"])
        engine.write_part(upload_id, part_num, content)
        return Response(status_code=200, headers={"ETag": f'"part-{part_num}"'})

    # Regular single-shot PUT object write
    etag = engine.write_object_atomic(bucket_name, object_key, content)
    return Response(status_code=200, headers={"ETag": etag})

@app.get("/{bucket_name}/{object_key:path}")
async def get_object(bucket_name: str, object_key: str):
    try:
        stream = engine.read_object_stream(bucket_name, object_key)
        return StreamingResponse(stream, media_type="application/octet-stream")
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Object Not Found")