FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY core/ ./core/
COPY kvstore/ ./kvstore/
COPY frontend/ ./frontend/
RUN useradd --create-home orbit && mkdir /data && chown orbit /data
USER orbit
CMD ["python","-m","uvicorn","core.main:app","--host","0.0.0.0","--port","8007","--no-access-log"]
