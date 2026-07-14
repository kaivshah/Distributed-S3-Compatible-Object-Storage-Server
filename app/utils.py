from typing import List, Tuple
import xml.etree.ElementTree as ET

def build_xml_response(root_element: ET.Element) -> bytes:
    return b'<?xml version="1.0" encoding="UTF-8"?>' + ET.tostring(root_element, encoding="utf-8")

def xml_list_buckets(buckets: List[str]) -> bytes:
    root = ET.Element("ListAllMyBucketsResult", xmlns="http://s3.amazonaws.com/doc/2006-03-01/")
    buckets_el = ET.SubElement(root, "Buckets")
    for b in buckets:
        b_el = ET.SubElement(buckets_el, "Bucket")
        ET.SubElement(b_el, "Name").text = b
        ET.SubElement(b_el, "CreationDate").text = "2026-07-14T12:00:00.000Z"
    return build_xml_response(root)

def xml_list_objects(bucket_name: str, prefix: str, objects: List[Tuple[str, int]]) -> bytes:
    root = ET.Element("ListBucketResult", xmlns="http://s3.amazonaws.com/doc/2006-03-01/")
    ET.SubElement(root, "Name").text = bucket_name
    ET.SubElement(root, "Prefix").text = prefix
    
    for key, size in objects:
        contents = ET.SubElement(root, "Contents")
        ET.SubElement(contents, "Key").text = key
        ET.SubElement(contents, "Size").text = str(size)
        ET.SubElement(contents, "StorageClass").text = "STANDARD"
    return build_xml_response(root)

def xml_init_multipart(bucket_name: str, object_key: str, upload_id: str) -> bytes:
    root = ET.Element("InitiateMultipartUploadResult", xmlns="http://s3.amazonaws.com/doc/2006-03-01/")
    ET.SubElement(root, "Bucket").text = bucket_name
    ET.SubElement(root, "Key").text = object_key
    ET.SubElement(root, "UploadId").text = upload_id
    return build_xml_response(root)

def xml_complete_multipart(bucket_name: str, object_key: str, etag: str) -> bytes:
    root = ET.Element("CompleteMultipartUploadResult", xmlns="http://s3.amazonaws.com/doc/2006-03-01/")
    ET.SubElement(root, "Bucket").text = bucket_name
    ET.SubElement(root, "Key").text = object_key
    ET.SubElement(root, "ETag").text = etag
    return build_xml_response(root)