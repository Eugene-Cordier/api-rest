# Start app

docer compose up -d  
pip install fastapi uvicorn requests pydantic  
python -m uvicorn main:app --reload --port 8000

# Endpoints

Netbox: localhost:8080  
Api: http://127.0.0.1:2375/version  
Swagger: http://127.0.0.1:8000/docs 
Netbox: http://127.0.0.1:8080/login
