@echo off
echo ============================================================
echo   VERIFICACION COMPLETA DEL SISTEMA
echo ============================================================
echo.

echo [1] Verificando servicios Docker...
docker-compose ps
echo.

echo [2] Verificando topicos de Kafka...
docker-compose exec -T kafka kafka-topics --list --bootstrap-server localhost:9092
echo.

echo [3] Verificando mensajes en topicos...
echo.
echo --- Topico: new-questions ---
docker-compose exec -T kafka kafka-run-class kafka.tools.GetOffsetShell --broker-list localhost:9092 --topic new-questions --time -1
echo.
echo --- Topico: llm-responses ---
docker-compose exec -T kafka kafka-run-class kafka.tools.GetOffsetShell --broker-list localhost:9092 --topic llm-responses --time -1
echo.
echo --- Topico: validated-results ---
docker-compose exec -T kafka kafka-run-class kafka.tools.GetOffsetShell --broker-list localhost:9092 --topic validated-results --time -1
echo.

echo [4] Estadisticas de la base de datos...
docker-compose exec -T storage-consumer python scripts/query_db.py stats
echo.

echo [5] Generando metricas...
docker-compose exec -T storage-consumer python scripts/generate_metrics.py
echo.

echo ============================================================
echo   VERIFICACION COMPLETA
echo ============================================================
echo.
echo Interfaces Web:
echo   - Kafka UI: http://localhost:8080
echo   - Flink Dashboard: http://localhost:8081
echo.
pause
