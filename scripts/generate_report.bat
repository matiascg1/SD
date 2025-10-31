@echo off
echo ============================================================
echo   GENERANDO REPORTE DEL SISTEMA
echo ============================================================
echo.

docker-compose exec storage-consumer python scripts/generate_report.py

echo.
echo Reporte generado en: data/reporte_sistema.md
echo.
pause
