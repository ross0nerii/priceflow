FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY app ./app
COPY examples ./examples
RUN python examples/make_demo.py && useradd --create-home --uid 10001 priceflow && chown -R priceflow:priceflow /app
USER priceflow
EXPOSE 8000
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
