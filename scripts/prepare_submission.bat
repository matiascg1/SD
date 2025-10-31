@echo off
echo ============================================================
echo   PREPARANDO ENTREGA COMPLETA
echo ============================================================
echo.

echo [1/5] Generando metricas del sistema...
docker-compose exec storage-consumer python scripts/generate_metrics.py

echo.
echo [2/5] Generando reporte del sistema...
docker-compose exec storage-consumer python scripts/generate_report.py

echo.
echo [3/5] Actualizando LaTeX con datos reales...
docker-compose exec storage-consumer python scripts/update_latex_data.py

echo.
echo [4/5] Compilando documento LaTeX...
call scripts\compile_latex.bat

echo.
echo [5/5] Creando resumen de entrega...
echo.
echo ============================================================
echo   RESUMEN DE ENTREGA
echo ============================================================
echo.
echo Archivos generados:
echo   - docs/informe_tecnico.pdf (Informe principal)
echo   - data/metrics.json (Metricas del sistema)
echo   - data/reporte_sistema.md (Reporte detallado)
echo   - docs/datos_sistema.tex (Datos para LaTeX)
echo.
echo Proximos pasos:
echo   1. Revisar y personalizar docs/informe_tecnico_completo.tex
echo   2. Compilar PDF final: scripts\compile_latex.bat
echo   3. Grabar video de demostracion (10 min)
echo   4. Subir codigo a GitHub/GitLab
echo   5. Entregar en Canvas:
echo      - informe_tecnico.pdf
echo      - Enlace al repositorio
echo      - Enlace al video
echo.
echo ============================================================
echo.
pause
