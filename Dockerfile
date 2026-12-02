# Generado por Andamio: imagen del backend (puerto 8080) que usan los emisores de infraestructura.
#   docker build -t turnos-clinica .
FROM python:3.12-slim
WORKDIR /turnos-clinica
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
# Archivos subidos (almacenamiento en disco): montar un volumen aquí para conservarlos. El proceso corre como
# uid 1000: el volumen tiene que dejarle escribir.
RUN mkdir -p /turnos-clinica/archivos && chown 1000:1000 /turnos-clinica/archivos
ENV ARCHIVOS_DIRECTORIO=/turnos-clinica/archivos
EXPOSE 8080
# Sin privilegios: el proceso no necesita root.
USER 1000:1000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
