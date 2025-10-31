@echo off
echo ========================================
echo Migracion de Base de Datos
echo ========================================
echo.

docker-compose exec storage-consumer python scripts/migrate_database.py

echo.
echo ========================================
echo Migracion completada
echo ========================================
pause
