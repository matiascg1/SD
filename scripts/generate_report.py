#!/usr/bin/env python3
"""
Script para generar un reporte completo del sistema en formato Markdown
"""
import sqlite3
import json
from datetime import datetime
from pathlib import Path

def connect_db():
    """Conectar a la base de datos"""
    db_path = Path(__file__).parent.parent / "data" / "results.sqlite3"
    return sqlite3.connect(str(db_path))

def generate_markdown_report():
    """Generar reporte en formato Markdown"""
    conn = connect_db()
    cursor = conn.cursor()
    
    report = []
    report.append("# Reporte del Sistema de Análisis de Preguntas y Respuestas")
    report.append(f"\n**Fecha de generación:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    # Estadísticas básicas
    report.append("## 1. Estadísticas Generales\n")
    
    cursor.execute("SELECT COUNT(DISTINCT question_id) FROM query_results")
    total = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM query_results WHERE decision = 'accept'")
    accepted = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM query_results WHERE decision = 'regenerate'")
    regenerated = cursor.fetchone()[0]
    
    cursor.execute("SELECT AVG(quality_score) FROM query_results WHERE quality_score IS NOT NULL")
    avg_score = cursor.fetchone()[0] or 0
    
    report.append(f"- **Total de preguntas procesadas:** {total}")
    report.append(f"- **Preguntas aceptadas:** {accepted} ({accepted/total*100:.2f}%)" if total > 0 else "- **Preguntas aceptadas:** 0")
    report.append(f"- **Preguntas regeneradas:** {regenerated}")
    report.append(f"- **Score promedio:** {avg_score:.4f}\n")
    
    # Distribución de scores
    report.append("## 2. Distribución de Scores de Calidad\n")
    
    cursor.execute("""
        SELECT quality_score 
        FROM query_results 
        WHERE quality_score IS NOT NULL 
        ORDER BY quality_score
    """)
    scores = [row[0] for row in cursor.fetchall()]
    
    if scores:
        def percentile(data, p):
            n = len(data)
            idx = int(n * p / 100)
            return data[min(idx, n-1)]
        
        report.append("| Métrica | Valor |")
        report.append("|---------|-------|")
        report.append(f"| Mínimo | {min(scores):.4f} |")
        report.append(f"| P25 | {percentile(scores, 25):.4f} |")
        report.append(f"| Mediana (P50) | {percentile(scores, 50):.4f} |")
        report.append(f"| P75 | {percentile(scores, 75):.4f} |")
        report.append(f"| P90 | {percentile(scores, 90):.4f} |")
        report.append(f"| Máximo | {max(scores):.4f} |")
        report.append("")
    
    # Estadísticas de latencia
    report.append("## 3. Latencias del Sistema\n")
    
    cursor.execute("SELECT AVG(lat_llm_ms), AVG(lat_quality_ms), AVG(lat_e2e_ms) FROM query_results")
    lat_llm, lat_quality, lat_e2e = cursor.fetchone()
    
    report.append("| Componente | Latencia Promedio (ms) |")
    report.append("|------------|------------------------|")
    report.append(f"| LLM | {lat_llm:.2f} |" if lat_llm else "| LLM | N/A |")
    report.append(f"| Procesamiento de Calidad | {lat_quality:.2f} |" if lat_quality else "| Procesamiento de Calidad | N/A |")
    report.append(f"| End-to-End | {lat_e2e:.2f} |" if lat_e2e else "| End-to-End | N/A |")
    report.append("")
    
    # Estadísticas de reintentos
    report.append("## 4. Análisis de Reintentos\n")
    
    cursor.execute("""
        SELECT attempt_no, COUNT(*) 
        FROM query_results 
        GROUP BY attempt_no 
        ORDER BY attempt_no
    """)
    attempts = cursor.fetchall()
    
    if attempts:
        report.append("| Número de Intento | Cantidad |")
        report.append("|-------------------|----------|")
        for attempt, count in attempts:
            report.append(f"| {attempt} | {count} |")
        report.append("")
    
    # Estadísticas de errores
    report.append("## 5. Análisis de Errores\n")
    
    cursor.execute("""
        SELECT prev_error, COUNT(*) 
        FROM query_results 
        WHERE prev_error IS NOT NULL AND prev_error != 'None'
        GROUP BY prev_error
    """)
    errors = cursor.fetchall()
    
    if errors:
        report.append("| Tipo de Error | Cantidad |")
        report.append("|---------------|----------|")
        for error, count in errors:
            report.append(f"| {error} | {count} |")
        report.append("")
    else:
        report.append("No se registraron errores durante el procesamiento.\n")
    
    # Ejemplos de preguntas procesadas
    report.append("## 6. Ejemplos de Preguntas Procesadas\n")
    
    cursor.execute("""
        SELECT question_id, question_title, quality_score, decision
        FROM query_results
        ORDER BY t_ingest DESC
        LIMIT 10
    """)
    examples = cursor.fetchall()
    
    if examples:
        report.append("| ID | Título | Score | Decisión |")
        report.append("|----|--------|-------|----------|")
        for qid, title, score, decision in examples:
            title_short = (title[:50] + '...') if title and len(title) > 50 else (title or 'N/A')
            score_str = f"{score:.4f}" if score else "N/A"
            report.append(f"| {qid} | {title_short} | {score_str} | {decision} |")
        report.append("")
    
    conn.close()
    
    # Guardar reporte
    output_path = Path(__file__).parent.parent / "data" / "reporte_sistema.md"
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(report))
    
    print("=" * 60)
    print("  REPORTE GENERADO EXITOSAMENTE")
    print("=" * 60)
    print(f"\nReporte guardado en: {output_path}")
    print("\nPuedes visualizarlo con cualquier visor de Markdown")
    print("o convertirlo a PDF usando herramientas como pandoc:")
    print(f"  pandoc {output_path} -o reporte_sistema.pdf")
    print("=" * 60)

if __name__ == "__main__":
    generate_markdown_report()
