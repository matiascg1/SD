@echo off
echo Generando metricas del sistema...
docker-compose exec storage-consumer python /app/scripts/generate_metrics.py
pause
