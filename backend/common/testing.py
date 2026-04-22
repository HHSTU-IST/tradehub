import json

from django.test import Client, TestCase


def _attach_data(response):
    try:
        payload = response.content.decode("utf-8")
        response.data = json.loads(payload) if payload else None
    except (json.JSONDecodeError, UnicodeDecodeError):
        response.data = None
    return response


class APIClient(Client):
    def _json_kwargs(self, kwargs):
        format_type = kwargs.pop("format", None)
        if format_type != "json":
            return kwargs

        body = kwargs.get("data", {})
        kwargs["content_type"] = "application/json"
        kwargs["data"] = json.dumps(body)
        return kwargs

    def get(self, path, data=None, follow=False, secure=False, **extra):
        response = super().get(path, data=data, follow=follow, secure=secure, **extra)
        return _attach_data(response)

    def post(
        self,
        path,
        data=None,
        content_type="application/octet-stream",
        follow=False,
        secure=False,
        **extra,
    ):
        kwargs = {
            "data": data,
            "content_type": content_type,
            "follow": follow,
            "secure": secure,
            **extra,
        }
        kwargs = self._json_kwargs(kwargs)
        response = super().post(path, **kwargs)
        return _attach_data(response)


class APITestCase(TestCase):
    client_class = APIClient
