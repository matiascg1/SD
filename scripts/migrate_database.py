#!/usr/bin/env python3
"""
Script para migrar o recrear la base de datos con el esquema correcto.
"""

import sys
import os
import sqlite3
import shutil
from datetime import datetime

# Agregar el directorio raíz al path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import settings


def backup_database(db_path):
    """Crea un backup de la base de datos existente."""
    if os.path.exists(db_path):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = f"{db_path}.backup_{timestamp}"
        shutil.copy2(db_path, backup_path)
        print(f"✅ Backup creado: {backup_path}")
        return backup_path
    return None


def get_old_schema_columns(conn):
    """Obtiene las columnas del esquema antiguo."""
    try:
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(query_results)")
        columns = [row[1] for row in cursor.fetchall()]
        return columns
    except sqlite3.Error:
        return []


def migrate_data(old_conn, new_conn):
    """Migra datos del esquema antiguo al nuevo."""
    try:
        old_cursor = old_conn.cursor()
        old_cursor.execute("SELECT * FROM query_results")
        old_data = old_cursor.fetchall()
        
        # Obtener nombres de columnas del esquema antiguo
        old_columns = [desc[0] for desc in old_cursor.description]
        
        print(f"📊 Encontradas {len(old_data)} filas para migrar")
        print(f"📋 Columnas antiguas: {', '.join(old_columns)}")
        
        # Mapeo de columnas antiguas a nuevas
        new_cursor = new_conn.cursor()
        migrated = 0
        
        for row in old_data:
            row_dict = dict(zip(old_columns, row))
            
            # Crear registro con valores por defecto para columnas faltantes
            new_row = {
                'question_id': row_dict.get('question_id', ''),
                'attempt_no': row_dict.get('attempt_no', 0),
                'question_title': row_dict.get('question_title', ''),
                'question_content': row_dict.get('question_content', ''),
                'original_best_answer': row_dict.get('original_best_answer', ''),
                'llm_generated_answer': row_dict.get('llm_generated_answer', ''),
                'quality_score': row_dict.get('quality_score', None),
                'decision': row_dict.get('decision', 'accept'),
                'prev_error': row_dict.get('prev_error', None),
                't_ingest': row_dict.get('t_ingest', None),
                't_llm_end': row_dict.get('t_llm_end', None),
                't_quality_end': row_dict.get('t_quality_end', None),
                'lat_llm_ms': row_dict.get('lat_llm_ms', None),
                'lat_quality_ms': row_dict.get('lat_quality_ms', None),
                'lat_e2e_ms': row_dict.get('lat_e2e_ms', None),
            }
            
            new_cursor.execute("""
                INSERT INTO query_results (
                    question_id, attempt_no, question_title, question_content,
                    original_best_answer, llm_generated_answer, quality_score, decision,
                    prev_error, t_ingest, t_llm_end, t_quality_end,
                    lat_llm_ms, lat_quality_ms, lat_e2e_ms
                ) VALUES (
                    :question_id, :attempt_no, :question_title, :question_content,
                    :original_best_answer, :llm_generated_answer, :quality_score, :decision,
                    :prev_error, :t_ingest, :t_llm_end, :t_quality_end,
                    :lat_llm_ms, :lat_quality_ms, :lat_e2e_ms
                )
            """, new_row)
            migrated += 1
        
        new_conn.commit()
        print(f"✅ Migradas {migrated} filas exitosamente")
        return True
        
    except Exception as e:
        print(f"❌ Error durante la migración: {e}")
        return False


def create_new_schema(db_path):
    """Crea una nueva base de datos con el esquema correcto."""
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    
    # Esquema correcto
    schema = """
    CREATE TABLE IF NOT EXISTS query_results (
        question_id TEXT NOT NULL,
        attempt_no INTEGER NOT NULL DEFAULT 0,
        question_title TEXT,
        question_content TEXT,
        original_best_answer TEXT,
        llm_generated_answer TEXT,
        quality_score REAL,
        decision TEXT,
        prev_error TEXT,
        t_ingest TEXT,
        t_llm_end TEXT,
        t_quality_end TEXT,
        lat_llm_ms REAL,
        lat_quality_ms REAL,
        lat_e2e_ms REAL,
        PRIMARY KEY (question_id, attempt_no)
    );
    """
    
    conn.execute(schema)
    conn.commit()
    return conn


def main():
    db_path = settings.SQLITE_DB_PATH
    print(f"🔍 Verificando base de datos: {db_path}")
    
    # Verificar si existe la base de datos
    if not os.path.exists(db_path):
        print(f"⚠️  Base de datos no encontrada. Creando nueva...")
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        conn = create_new_schema(db_path)
        conn.close()
        print(f"✅ Base de datos creada con esquema correcto: {db_path}")
        return
    
    # Verificar esquema actual
    conn = sqlite3.connect(db_path)
    columns = get_old_schema_columns(conn)
    
    if not columns:
        print("⚠️  Tabla query_results no existe. Creando esquema...")
        conn.close()
        conn = create_new_schema(db_path)
        conn.close()
        print("✅ Esquema creado exitosamente")
        return
    
    # Verificar si tiene las columnas necesarias
    required_columns = ['attempt_no', 'decision', 'prev_error']
    missing_columns = [col for col in required_columns if col not in columns]
    
    if not missing_columns:
        print("✅ La base de datos ya tiene el esquema correcto")
        conn.close()
        return
    
    print(f"⚠️  Faltan columnas: {', '.join(missing_columns)}")
    print("🔄 Iniciando migración...")
    
    # Crear backup
    backup_path = backup_database(db_path)
    
    # Crear nueva base de datos temporal
    temp_db_path = f"{db_path}.new"
    new_conn = create_new_schema(temp_db_path)
    
    # Migrar datos
    if migrate_data(conn, new_conn):
        conn.close()
        new_conn.close()
        
        # Reemplazar base de datos antigua con la nueva
        os.replace(temp_db_path, db_path)
        print(f"✅ Migración completada exitosamente")
        print(f"📁 Base de datos actualizada: {db_path}")
        if backup_path:
            print(f"💾 Backup disponible en: {backup_path}")
    else:
        conn.close()
        new_conn.close()
        if os.path.exists(temp_db_path):
            os.remove(temp_db_path)
        print("❌ Migración fallida. Base de datos original preservada.")


if __name__ == "__main__":
    main()
