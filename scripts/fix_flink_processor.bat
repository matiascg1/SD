@echo off
echo ========================================
echo   REINICIANDO FLINK QUALITY PROCESSOR
echo ========================================
echo.

echo [1] Deteniendo contenedor actual...
docker-compose stop flink-quality-processor
docker-compose rm -f flink-quality-processor

echo.
echo [2] Reconstruyendo imagen...
docker-compose build flink-quality-processor

echo.
echo [3] Iniciando nuevo contenedor...
docker-compose up -d flink-quality-processor

echo.
echo [4] Verificando logs...
timeout /t 5 /nobreak > nul
docker-compose logs --tail=50 flink-quality-processor

echo.
echo ========================================
echo   FLINK QUALITY PROCESSOR REINICIADO
echo ========================================
pause
