import http.client

conn = http.client.HTTPSConnection('api.mstock.trade')
headers = {
    'X-Mirae-Version': '1',
    'Authorization': 'Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJVU0VSTkFNRSI6Ik1BNzYxODE4OCIsIkFQSVRZUEUiOiJUWVBFQiIsIm5iZiI6MTc1ODY5Mzc1OSwiZXhwIjoxNzU4Njk0MDU5LCJpYXQiOjE3NTg2OTM3NTl9.oiqlY2tM-2KIJmpoRY1L-zrnxsCnimlACFakFqfP17o',
    'X-PrivateKey': 'Fny/eJmLvZfde9Edxn+k2fpxlPxAk4GG9e09w7z5IO8=',
    'Content-Type': 'application/x-www-form-urlencoded',
}
conn.request(
    'GET',
    '/openapi/typeb/GetOptionChain/2/1429972200/25',
    headers=headers
)
response = conn.getresponse()
# Read and decode the response body
data = response.read().decode('utf-8')

# Print the content
print(data)