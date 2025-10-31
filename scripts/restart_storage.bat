@echo off
echo ========================================
echo Reiniciando Storage Consumer
echo ========================================

echo.
echo [1] Deteniendo storage-consumer...
docker-compose stop storage-consumer

echo.
echo [2] Eliminando contenedor...
docker-compose rm -f storage-consumer

echo.
echo [3] Reconstruyendo y levantando storage-consumer...
docker-compose up -d --build storage-consumer

echo.
echo [4] Esperando que el servicio este listo...
timeout /t 5 /nobreak > nul

echo.
echo [5] Verificando estado...
docker-compose ps storage-consumer

echo.
echo ========================================
echo Storage Consumer reiniciado!
echo ========================================
echo.
echo Ahora puedes ejecutar: scripts\check_status.bat
echo.
