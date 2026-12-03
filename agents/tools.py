
"""All operational database access from agents happens through FastAPI."""

import os
import requests
from dotenv import load_dotenv

load_dotenv()


def call(method, path, **kwargs):
    base_url = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
    url = base_url + "/" + path.lstrip("/")

    try:
        response = requests.request(
            method=method,
            url=url,
            timeout=30,
            **kwargs
        )

        # Handle FastAPI errors.
        if response.status_code >= 400:
            try:
                error_data = response.json()
                detail = (
                    error_data.get("detail", response.text)
                    if isinstance(error_data, dict)
                    else error_data
                )
            except ValueError:
                detail = response.text

            raise ValueError(
                f"API {response.status_code}: {detail}"
            )

        # Handle successful responses with no content.
        if not response.content:
            return None

        # Parse JSON responses.
        try:
            return response.json()
        except ValueError:
            raise ValueError(
                "FastAPI returned an invalid JSON response."
            )

    except requests.exceptions.Timeout:
        raise ValueError(
            "FastAPI request timed out. Please try again."
        )

    except requests.exceptions.ConnectionError:
        raise ValueError(
            "Cannot connect to FastAPI. "
            "Make sure the backend server is running."
        )

    except requests.exceptions.RequestException as e:
        raise ValueError(
            f"FastAPI request failed: {e}"
        )
