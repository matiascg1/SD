@echo off
REM Script completo para probar el sistema paso a paso

echo ========================================
echo TEST COMPLETO DEL SISTEMA
echo ========================================

echo.
echo [PASO 1/8] Verificando Docker...
docker --version
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Docker no esta instalado o no esta corriendo
    exit /b 1
)

echo.
echo [PASO 2/8] Deteniendo servicios anteriores...
docker-compose down -v

echo.
echo [PASO 3/8] Construyendo imagenes...
docker-compose build

echo.
echo [PASO 4/8] Iniciando servicios base (Kafka, Redis)...
docker-compose up -d zookeeper kafka redis

echo Esperando 30 segundos para que Kafka este listo...
timeout /t 30 /nobreak

echo.
echo [PASO 5/8] Verificando servicios base...
docker-compose ps

echo.
echo [PASO 6/8] Iniciando servicios de procesamiento...
docker-compose up -d llm-consumer retry-consumer storage-consumer flink-jobmanager flink-taskmanager flink-quality-processor

echo Esperando 20 segundos para que los servicios esten listos...
timeout /t 20 /nobreak

echo.
echo [PASO 7/8] Iniciando generador de trafico...
docker-compose up -d traffic-generator

echo.
echo [PASO 8/8] Verificando estado final...
docker-compose ps

echo.
echo ========================================
echo SISTEMA INICIADO CORRECTAMENTE
echo ========================================
echo.
echo Interfaces disponibles:
echo   - Kafka UI: http://localhost:8080
echo   - Flink Dashboard: http://localhost:8081
echo.
echo Comandos utiles:
echo   Ver logs en tiempo real:
echo     docker-compose logs -f
echo.
echo   Ver logs de un servicio:
echo     docker-compose logs -f traffic-generator
echo     docker-compose logs -f llm-consumer
echo     docker-compose logs -f flink-quality-processor
echo.
echo   Verificar estado:
echo     scripts\check_status.bat
echo.
echo   Detener todo:
echo     docker-compose down
echo.
