import requests


class ApiError(Exception):
    """Mesajı güvenle gösterilebilir: URL'yi, dolayısıyla anahtarı içermez."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def fetch(service: str, method: str, url: str, **kwargs) -> requests.Response:
    try:
        response = requests.request(method, url, timeout=30, **kwargs)
    except requests.RequestException as exc:
        # requests hataları URL'yi (ve anahtarı) içerir; zinciri kes.
        raise ApiError(f"{service} bağlantı hatası ({type(exc).__name__})") from None
    if response.status_code != 200:
        hint = {402: ": abonelik/ödeme sorunu", 429: ": istek hakkı doldu"}
        raise ApiError(f"{service} HTTP {response.status_code}{hint.get(response.status_code, '')}",
                       response.status_code)
    return response


def call(service: str, method: str, url: str, **kwargs) -> dict:
    response = fetch(service, method, url, **kwargs)
    try:
        data = response.json()
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise ApiError(f"{service} anlaşılmayan yanıt verdi")
    return data
