@echo off
REM Script para ver resultados de la base de datos

echo ========================================
echo VISUALIZACION DE RESULTADOS
echo ========================================

echo.
echo [1] Total de preguntas procesadas:
docker-compose exec -T storage-consumer sqlite3 data/results_entrega2.db "SELECT COUNT(*) as total FROM results;"

echo.
echo [2] Distribucion por decision:
docker-compose exec -T storage-consumer sqlite3 data/results_entrega2.db "SELECT decision, COUNT(*) as count FROM results GROUP BY decision;"

echo.
echo [3] Estadisticas de scores:
docker-compose exec -T storage-consumer sqlite3 data/results_entrega2.db "SELECT AVG(score) as avg_score, MIN(score) as min_score, MAX(score) as max_score FROM results WHERE score IS NOT NULL;"

echo.
echo [4] Ultimas 10 preguntas procesadas:
docker-compose exec -T storage-consumer sqlite3 data/results_entrega2.db "SELECT question_id, score, decision, retry_count FROM results ORDER BY t_ingest DESC LIMIT 10;"

echo.
echo [5] Preguntas con reintentos:
docker-compose exec -T storage-consumer sqlite3 data/results_entrega2.db "SELECT COUNT(*) as with_retries FROM results WHERE retry_count > 0;"

echo.
echo [6] Tiempo promedio de procesamiento (si disponible):
docker-compose exec -T storage-consumer sqlite3 data/results_entrega2.db "SELECT AVG(JULIANDAY(t_storage) - JULIANDAY(t_ingest)) * 86400 as avg_seconds FROM results WHERE t_storage IS NOT NULL;"

echo.
echo ========================================
