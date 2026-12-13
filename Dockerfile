# Build React frontend
FROM node:20-alpine AS frontend-build
WORKDIR /app/frontend
COPY frontend/package.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

# Run Flask API and serve the built React app from the same origin
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py ./
COPY --from=frontend-build /app/frontend/dist ./frontend/dist
ENV PYTHONUNBUFFERED=1
EXPOSE 10000
CMD ["python", "app.py"]
