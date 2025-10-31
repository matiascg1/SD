@echo off
echo ============================================================
echo   VISUALIZANDO REPORTE DEL SISTEMA
echo ============================================================
echo.

if exist data\reporte_sistema.md (
    echo Abriendo reporte en el navegador...
    type data\reporte_sistema.md
    echo.
    echo ============================================================
    echo Reporte mostrado arriba
    echo ============================================================
    echo.
    echo Para ver el reporte formateado, puedes:
    echo 1. Abrirlo con un editor Markdown (VS Code, Typora, etc.)
    echo 2. Convertirlo a PDF con: pandoc data\reporte_sistema.md -o reporte.pdf
    echo.
) else (
    echo ERROR: No se encontro el reporte en data\reporte_sistema.md
    echo Ejecuta primero: scripts\generate_report.bat
)

pause
