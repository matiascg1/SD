#!/usr/bin/env python3
"""
Script para generar métricas y análisis del sistema
"""
import sqlite3
import json
from datetime import datetime
from pathlib import Path

def connect_db():
    """Conectar a la base de datos"""
    db_path = Path(__file__).parent.parent / "data" / "results.sqlite3"
    return sqlite3.connect(str(db_path))

def get_basic_stats(conn):
    """Obtener estadísticas básicas"""
    cursor = conn.cursor()
    
    # Total de preguntas procesadas
    cursor.execute("SELECT COUNT(*) FROM query_results")
    total = cursor.fetchone()[0]
    
    # Preguntas aceptadas
    cursor.execute("SELECT COUNT(*) FROM query_results WHERE decision = 'accept'")
    accepted = cursor.fetchone()[0]
    
    # Preguntas regeneradas
    cursor.execute("SELECT COUNT(*) FROM query_results WHERE decision = 'regenerate'")
    regenerated = cursor.fetchone()[0]
    
    # Score promedio
    cursor.execute("SELECT AVG(quality_score) FROM query_results WHERE quality_score IS NOT NULL")
    avg_score = cursor.fetchone()[0] or 0
    
    # Score promedio de aceptadas
    cursor.execute("SELECT AVG(quality_score) FROM query_results WHERE decision = 'accept' AND quality_score IS NOT NULL")
    avg_score_accepted = cursor.fetchone()[0] or 0
    
    # Errores
    cursor.execute("SELECT COUNT(DISTINCT question_id) FROM query_results WHERE prev_error IS NOT NULL")
    errors = cursor.fetchone()[0]
    
    return {
        'total': total,
        'accepted': accepted,
        'regenerated': regenerated,
        'errors': errors,
        'avg_score': round(avg_score, 4),
        'avg_score_accepted': round(avg_score_accepted, 4),
        'acceptance_rate': round(accepted / total * 100, 2) if total > 0 else 0
    }

def get_retry_stats(conn):
    """Obtener estadísticas de reintentos"""
    cursor = conn.cursor()
    
    # Distribución de intentos
    cursor.execute("""
        SELECT attempt_no, COUNT(*) 
        FROM query_results 
        GROUP BY attempt_no 
        ORDER BY attempt_no
    """)
    attempts_dist = dict(cursor.fetchall())
    
    # Preguntas con reintentos
    cursor.execute("""
        SELECT COUNT(DISTINCT question_id) 
        FROM query_results 
        WHERE attempt_no > 0
    """)
    with_retries = cursor.fetchone()[0]
    
    return {
        'attempts_distribution': attempts_dist,
        'questions_with_retries': with_retries
    }

def get_error_stats(conn):
    """Obtener estadísticas de errores"""
    cursor = conn.cursor()
    
    # Tipos de errores
    cursor.execute("""
        SELECT prev_error, COUNT(*) 
        FROM query_results 
        WHERE prev_error IS NOT NULL 
        GROUP BY prev_error
    """)
    error_types = dict(cursor.fetchall())
    
    return {
        'error_types': error_types
    }

def get_score_distribution(conn):
    """Obtener distribución de scores"""
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT quality_score 
        FROM query_results 
        WHERE quality_score IS NOT NULL 
        ORDER BY quality_score
    """)
    scores = [row[0] for row in cursor.fetchall()]
    
    if not scores:
        return {}
    
    # Calcular percentiles
    def percentile(data, p):
        n = len(data)
        idx = int(n * p / 100)
        return data[min(idx, n-1)]
    
    return {
        'min': round(min(scores), 4),
        'max': round(max(scores), 4),
        'p25': round(percentile(scores, 25), 4),
        'p50': round(percentile(scores, 50), 4),
        'p75': round(percentile(scores, 75), 4),
        'p90': round(percentile(scores, 90), 4),
        'p95': round(percentile(scores, 95), 4),
        'p99': round(percentile(scores, 99), 4)
    }

def get_latency_stats(conn):
    """Obtener estadísticas de latencia"""
    cursor = conn.cursor()
    
    # Latencia promedio del LLM
    cursor.execute("SELECT AVG(lat_llm_ms) FROM query_results WHERE lat_llm_ms IS NOT NULL")
    avg_llm = cursor.fetchone()[0] or 0
    
    # Latencia promedio de calidad
    cursor.execute("SELECT AVG(lat_quality_ms) FROM query_results WHERE lat_quality_ms IS NOT NULL")
    avg_quality = cursor.fetchone()[0] or 0
    
    # Latencia promedio end-to-end
    cursor.execute("SELECT AVG(lat_e2e_ms) FROM query_results WHERE lat_e2e_ms IS NOT NULL")
    avg_e2e = cursor.fetchone()[0] or 0
    
    return {
        'avg_llm_ms': round(avg_llm, 2),
        'avg_quality_ms': round(avg_quality, 2),
        'avg_e2e_ms': round(avg_e2e, 2)
    }

def main():
    """Función principal"""
    print("=" * 60)
    print("  GENERANDO MÉTRICAS DEL SISTEMA")
    print("=" * 60)
    print()
    
    conn = connect_db()
    
    # Recopilar todas las métricas
    metrics = {
        'timestamp': datetime.now().isoformat(),
        'basic_stats': get_basic_stats(conn),
        'retry_stats': get_retry_stats(conn),
        'error_stats': get_error_stats(conn),
        'score_distribution': get_score_distribution(conn),
        'latency_stats': get_latency_stats(conn)
    }
    
    # Guardar en JSON
    output_path = Path(__file__).parent.parent / "data" / "metrics.json"
    with open(output_path, 'w') as f:
        json.dump(metrics, f, indent=2)
    
    # Mostrar resumen
    print("ESTADÍSTICAS BÁSICAS:")
    print(f"  Total de preguntas: {metrics['basic_stats']['total']}")
    print(f"  Aceptadas: {metrics['basic_stats']['accepted']} ({metrics['basic_stats']['acceptance_rate']}%)")
    print(f"  Regeneradas: {metrics['basic_stats']['regenerated']}")
    print(f"  Con errores: {metrics['basic_stats']['errors']}")
    print(f"  Score promedio: {metrics['basic_stats']['avg_score']}")
    print(f"  Score promedio (aceptadas): {metrics['basic_stats']['avg_score_accepted']}")
    print()
    
    print("DISTRIBUCIÓN DE SCORES:")
    if metrics['score_distribution']:
        print(f"  Mínimo: {metrics['score_distribution']['min']}")
        print(f"  P25: {metrics['score_distribution']['p25']}")
        print(f"  Mediana (P50): {metrics['score_distribution']['p50']}")
        print(f"  P75: {metrics['score_distribution']['p75']}")
        print(f"  P90: {metrics['score_distribution']['p90']}")
        print(f"  P95: {metrics['score_distribution']['p95']}")
        print(f"  P99: {metrics['score_distribution']['p99']}")
        print(f"  Máximo: {metrics['score_distribution']['max']}")
    else:
        print("  No hay datos de scores disponibles")
    print()
    
    print("LATENCIAS:")
    print(f"  LLM promedio: {metrics['latency_stats']['avg_llm_ms']} ms")
    print(f"  Calidad promedio: {metrics['latency_stats']['avg_quality_ms']} ms")
    print(f"  End-to-end promedio: {metrics['latency_stats']['avg_e2e_ms']} ms")
    print()
    
    print("REINTENTOS:")
    print(f"  Preguntas con reintentos: {metrics['retry_stats']['questions_with_retries']}")
    print(f"  Distribución por intento: {metrics['retry_stats']['attempts_distribution']}")
    print()
    
    print("ERRORES:")
    if metrics['error_stats']['error_types']:
        for error_type, count in metrics['error_stats']['error_types'].items():
            print(f"  {error_type}: {count}")
    else:
        print("  No hay errores registrados")
    print()
    
    print(f"Métricas guardadas en: {output_path}")
    print("=" * 60)
    
    conn.close()

if __name__ == "__main__":
    main()
