"""Akses Swift (Object Storage): semua foto baju disimpan di sini."""
import os
from swiftclient.client import Connection

CONTAINER = os.environ.get("SWIFT_CONTAINER", "wardrobe-images")


def _conn():
    return Connection(
        authurl=os.environ["OS_AUTH_URL"],
        user=os.environ["OS_USERNAME"],
        key=os.environ["OS_PASSWORD"],
        auth_version="3",
        os_options={
            "project_name": os.environ.get("OS_PROJECT_NAME"),
            "user_domain_name": os.environ.get("OS_USER_DOMAIN_NAME", "Default"),
            "project_domain_name": os.environ.get("OS_PROJECT_DOMAIN_NAME", "Default"),
            "region_name": os.environ.get("OS_REGION_NAME", "RegionOne"),
        },
    )


def upload(key, data):
    c = _conn()
    c.put_container(CONTAINER)
    c.put_object(CONTAINER, key, contents=data, content_type="image/jpeg")


def download(key):
    return _conn().get_object(CONTAINER, key)[1]


def delete(key):
    _conn().delete_object(CONTAINER, key)


def count():
    c = _conn()
    c.put_container(CONTAINER)
    return int(c.head_container(CONTAINER).get("x-container-object-count", 0))
