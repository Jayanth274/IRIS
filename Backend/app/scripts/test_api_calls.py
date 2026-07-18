import json
from urllib.request import Request, urlopen

def req(method, path, data=None):
    url = f"http://127.0.0.1:8000{path}"
    headers = {"Content-Type": "application/json"}
    if data is not None:
        data = json.dumps(data).encode("utf-8")
    req = Request(url, data=data, headers=headers, method=method)
    with urlopen(req) as resp:
        return resp.read().decode()

if __name__ == '__main__':
    print('GET /health ->')
    print(req('GET', '/health'))

    print('\nPOST /cases ->')
    body = {"equipment_type": "Centrifugal Pump", "failure_mode": "Bearing wear", "description": "Test API run"}
    print(req('POST', '/cases', body))

    print('\nPOST /cases/test123/decision ->')
    body2 = {"case_id": "test123", "equipment_type": "Centrifugal Pump", "failure_mode": "Bearing wear", "description": "Decision test", "resolution": "Checked"}
    print(req('POST', '/cases/test123/decision', body2))
