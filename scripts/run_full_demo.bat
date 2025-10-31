@echo off
echo ========================================
echo   DEMO COMPLETO DEL SISTEMA
echo ========================================
echo.

echo [1/6] Verificando estado del sistema...
call scripts\check_status.bat
echo.
pause

echo [2/6] Abriendo Kafka UI...
start http://localhost:8080
timeout /t 3
echo.

echo [3/6] Abriendo Flink Dashboard...
start http://localhost:8081
timeout /t 3
echo.

echo [4/6] Mostrando ultimas 10 preguntas procesadas...
docker-compose exec storage-consumer python scripts/query_db.py latest 10
echo.
pause

echo [5/6] Generando estadisticas completas...
docker-compose exec storage-consumer python scripts/query_db.py stats
echo.
pause

echo [6/6] Mostrando logs en tiempo real...
echo Presiona Ctrl+C para salir
docker-compose logs -f --tail=50

pause
