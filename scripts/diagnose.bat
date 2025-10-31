@echo off
echo ========================================
echo Diagnostico del Sistema
echo ========================================
echo.

echo [1/4] Verificando servicios corriendo...
docker-compose ps
echo.

echo [2/4] Verificando logs de llm-consumer...
echo ----------------------------------------
docker-compose logs --tail=50 llm-consumer
echo.

echo [3/4] Verificando logs de flink-quality-processor...
echo ----------------------------------------
docker-compose logs --tail=50 flink-quality-processor
echo.

echo [4/4] Verificando mensajes en Kafka...
echo ----------------------------------------
docker-compose exec -T kafka kafka-console-consumer --bootstrap-server localhost:9092 --topic new-questions --from-beginning --max-messages 5 --timeout-ms 5000 2>nul
echo.

echo ========================================
echo Diagnostico completado
echo ========================================
