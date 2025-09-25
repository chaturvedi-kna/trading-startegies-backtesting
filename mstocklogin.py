import http.client
import json

conn = http.client.HTTPSConnection('api.mstock.trade')
headers = {
    'X-Mirae-Version': '1',
    'Content-Type': 'application/json',
}
json_data = {
    'clientcode': 'MA7618188',
    'password': 'Stock@123',
    'totp': '',
    'state': '',
}
conn.request(
    'POST',
    '/openapi/typeb/connect/login',
    json.dumps(json_data),
    # '{\n    "clientcode": "XXXXX",\n    "password": "YYYYY",\n    "totp": "",\n    "state": ""\n    }',
    headers
)
response = conn.getresponse()
# Read and decode the response body
data = response.read().decode('utf-8')

# Print the content
print(data)