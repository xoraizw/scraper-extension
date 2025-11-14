"""
Simple test to check if the server is accessible
"""
import requests

try:
    response = requests.get('http://localhost:5000/api/health')
    print(f"✓ Server is running!")
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.json()}")
except requests.exceptions.ConnectionError:
    print("✗ Server is NOT running!")
    print("Start the server with: python api_server.py")
except Exception as e:
    print(f"✗ Error: {e}")

