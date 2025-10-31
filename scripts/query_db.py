#!/usr/bin/env python3
"""
Script para consultar la base de datos de resultados.
Uso:
    python scripts/query_db.py count              # Contar preguntas procesadas
    python scripts/query_db.py latest <N>         # Mostrar últimas N preguntas
    python scripts/query_db.py stats              # Mostrar estadísticas por decisión
"""

import sys
import os
import sqlite3

# Agregar el directorio raíz al path para importar config
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import settings


def get_connection():
    """Obtiene una conexión a la base de datos."""
    db_path = settings.SQLITE_DB_PATH
    if not os.path.exists(db_path):
        print(f"⚠️  Base de datos no encontrada: {db_path}")
        print("   Ejecuta el sistema primero para generar datos.")
        return None
    return sqlite3.connect(db_path)


def count_questions():
    """Cuenta el total de preguntas procesadas."""
    conn = get_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(DISTINCT question_id) FROM query_results")
        total = cursor.fetchone()[0]
        print(f"Total de preguntas procesadas: {total}")
    except sqlite3.Error as e:
        print(f"❌ Error al consultar la base de datos: {e}")
    finally:
        conn.close()


def latest_questions(n=5):
    """Muestra las últimas N preguntas procesadas."""
    conn = get_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor()
        query = """
        SELECT 
            question_id,
            attempt_no,
            decision,
            quality_score,
            prev_error,
            t_ingest
        FROM query_results
        ORDER BY t_ingest DESC
        LIMIT ?
        """
        cursor.execute(query, (n,))
        rows = cursor.fetchall()
        
        if not rows:
            print("No hay preguntas procesadas aún.")
            return
        
        print(f"\nÚltimas {n} preguntas procesadas:")
        print("-" * 100)
        print(f"{'Question ID':<15} {'Intento':<8} {'Decisión':<25} {'Score':<8} {'Error Previo':<15} {'Timestamp':<20}")
        print("-" * 100)
        
        for row in rows:
            qid, attempt, decision, score, error, timestamp = row
            qid_str = str(qid) if qid is not None else "N/A"
            attempt_str = str(attempt) if attempt is not None else "0"
            decision_str = str(decision) if decision is not None else "N/A"
            score_str = f"{score:.4f}" if score is not None else "N/A"
            error_str = str(error) if error and error != "None" else "None"
            timestamp_str = str(timestamp) if timestamp is not None else "N/A"
            
            print(f"{qid_str:<15} {attempt_str:<8} {decision_str:<25} {score_str:<8} {error_str:<15} {timestamp_str:<20}")
            
    except sqlite3.Error as e:
        print(f"❌ Error al consultar la base de datos: {e}")
    finally:
        conn.close()


def show_stats():
    """Muestra estadísticas por tipo de decisión."""
    conn = get_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor()
        
        # Estadísticas por decisión
        query = """
        SELECT 
            decision,
            COUNT(*) as count,
            AVG(quality_score) as avg_score,
            AVG(lat_e2e_ms) as avg_latency_ms
        FROM query_results
        GROUP BY decision
        ORDER BY count DESC
        """
        cursor.execute(query)
        rows = cursor.fetchall()
        
        if not rows:
            print("No hay estadísticas disponibles aún.")
            return
        
        print("\nEstadísticas por decisión:")
        print("-" * 90)
        print(f"{'Decisión':<30} {'Cantidad':<12} {'Score Promedio':<18} {'Latencia Promedio (ms)':<20}")
        print("-" * 90)
        
        for row in rows:
            decision, count, avg_score, avg_latency = row
            score_str = f"{avg_score:.4f}" if avg_score is not None else "N/A"
            latency_str = f"{avg_latency:.2f}" if avg_latency is not None else "N/A"
            print(f"{decision:<30} {count:<12} {score_str:<18} {latency_str:<20}")
        
        # Estadísticas de errores
        print("\n\nEstadísticas de errores previos:")
        print("-" * 60)
        query_errors = """
        SELECT 
            prev_error,
            COUNT(*) as count
        FROM query_results
        WHERE prev_error IS NOT NULL AND prev_error != 'None'
        GROUP BY prev_error
        ORDER BY count DESC
        """
        cursor.execute(query_errors)
        error_rows = cursor.fetchall()
        
        if error_rows:
            print(f"{'Tipo de Error':<30} {'Cantidad':<12}")
            print("-" * 60)
            for error, count in error_rows:
                print(f"{error:<30} {count:<12}")
        else:
            print("No hay errores registrados.")
        
        # Estadísticas de reintentos
        print("\n\nEstadísticas de reintentos:")
        print("-" * 60)
        query_retries = """
        SELECT 
            attempt_no,
            COUNT(*) as count
        FROM query_results
        WHERE attempt_no > 0
        GROUP BY attempt_no
        ORDER BY attempt_no
        """
        cursor.execute(query_retries)
        retry_rows = cursor.fetchall()
        
        if retry_rows:
            print(f"{'Número de Intento':<30} {'Cantidad':<12}")
            print("-" * 60)
            for attempt, count in retry_rows:
                print(f"Intento {attempt:<23} {count:<12}")
        else:
            print("No hay reintentos registrados.")
            
    except sqlite3.Error as e:
        print(f"❌ Error al consultar la base de datos: {e}")
    finally:
        conn.close()


def main():
    if len(sys.argv) < 2:
        print("Uso:")
        print("  python scripts/query_db.py count              # Contar preguntas")
        print("  python scripts/query_db.py latest <N>         # Últimas N preguntas")
        print("  python scripts/query_db.py stats              # Estadísticas")
        sys.exit(1)
    
    command = sys.argv[1].lower()
    
    if command == "count":
        count_questions()
    elif command == "latest":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 5
        latest_questions(n)
    elif command == "stats":
        show_stats()
    else:
        print(f"❌ Comando desconocido: {command}")
        print("Comandos disponibles: count, latest, stats")
        sys.exit(1)


if __name__ == "__main__":
    main()
