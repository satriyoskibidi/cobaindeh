import os

IMAGE_DIR = os.environ.get("IMAGE_DIR", "/images")
CONTAINER = "Docker volume wardrobe-images (%s)" % IMAGE_DIR


def _path(key):
    return os.path.join(IMAGE_DIR, os.path.basename(key))


def upload(key, data):
    os.makedirs(IMAGE_DIR, exist_ok=True)
    with open(_path(key), "wb") as f:
        f.write(data)


def download(key):
    with open(_path(key), "rb") as f:
        return f.read()


def delete(key):
    try:
        os.remove(_path(key))
    except FileNotFoundError:
        pass


def count():
    try:
        return len(os.listdir(IMAGE_DIR))
    except FileNotFoundError:
        return 0