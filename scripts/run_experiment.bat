@echo off
REM Script para ejecutar experimentos en Windows
REM Uso: run_experiment.bat [duracion_en_segundos]

SET DURATION=%1
IF "%DURATION%"=="" SET DURATION=300

echo ========================================
echo Ejecutando experimento del sistema
echo Duracion: %DURATION% segundos
echo ========================================

echo.
echo [1/5] Verificando que los servicios esten corriendo...
docker-compose ps

echo.
echo [2/5] Limpiando datos anteriores...
docker-compose exec -T storage-consumer python -c "import sqlite3; conn = sqlite3.connect('data/results.sqlite3'); conn.execute('DELETE FROM query_results'); conn.commit(); conn.close(); print('Base de datos limpiada')"

echo.
echo [3/5] Iniciando generador de trafico...
docker-compose restart traffic-generator

echo.
echo [4/5] Esperando %DURATION% segundos para recolectar datos...
timeout /t %DURATION% /nobreak

echo.
echo [5/5] Generando analisis...
docker-compose exec -T storage-consumer python scripts/analyze_system.py

echo.
echo ========================================
echo Experimento completado!
echo ========================================
echo.
echo Resultados guardados en: reports/system_analysis.json
echo.
echo Para generar tablas LaTeX, ejecuta:
echo   docker-compose exec storage-consumer python scripts/generate_latex_report.py
echo.
