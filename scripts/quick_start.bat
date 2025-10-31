@echo off
REM Script de inicio rapido para Windows

echo ========================================
echo Sistema Distribuido - Inicio Rapido
echo ========================================

echo.
echo [1/4] Deteniendo servicios anteriores...
docker-compose down -v

echo.
echo [2/4] Limpiando sistema Docker...
docker system prune -f

echo.
echo [3/4] Construyendo imagenes...
docker-compose build

echo.
echo [4/4] Iniciando servicios...
docker-compose up -d

echo.
echo ========================================
echo Sistema iniciado correctamente!
echo ========================================
echo.
echo Verifica el estado con:
echo   docker-compose ps
echo.
echo Ver logs en tiempo real:
echo   docker-compose logs -f
echo.
