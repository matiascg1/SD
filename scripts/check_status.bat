@echo off
REM Script para verificar el estado del sistema

echo ========================================
echo Estado del Sistema
echo ========================================

echo.
echo [1] Estado de los servicios:
docker-compose ps

echo.
echo [2] Conteo de preguntas procesadas:
docker-compose exec -T storage-consumer python scripts/query_db.py count

echo.
echo [3] Ultimas 5 preguntas procesadas:
docker-compose exec -T storage-consumer python scripts/query_db.py latest 5

echo.
echo [4] Estadisticas por decision:
docker-compose exec -T storage-consumer python scripts/query_db.py stats

echo.
echo ========================================
