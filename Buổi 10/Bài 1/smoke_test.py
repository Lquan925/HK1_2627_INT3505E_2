"""Check the HTTP responses of the running API using only the standard library."""

import json
import time
from urllib.error import URLError
from urllib.request import urlopen

BASE_URL = "http://127.0.0.1:8000"


def get_json(path):
    with urlopen(BASE_URL + path, timeout=2) as response:
        assert response.status == 200, response.status
        assert response.headers.get_content_type() == "application/json"
        return json.load(response)


def main():
    for attempt in range(30):
        try:
            assert get_json("/health") == {"status": "ok"}
            break
        except (URLError, TimeoutError):
            if attempt == 29:
                raise
            time.sleep(1)

    assert get_json("/") == {
        "service": "flask-api",
        "endpoints": ["/health", "/api/hello"],
    }
    assert get_json("/api/hello") == {"message": "Hello, World!"}
    assert get_json("/api/hello?name=Quan") == {"message": "Hello, Quan!"}
    assert get_json("/api/hello?name=%20%20") == {"message": "Hello, World!"}
    print("PASS: health, JSON responses, default name, custom name, blank name")


if __name__ == "__main__":
    main()
