#!/usr/bin/env python3
"""
Script de análisis del sistema distribuido
Genera métricas y visualizaciones para el informe técnico
"""

import os
import sqlite3
import json
from datetime import datetime
from typing import Dict, List, Any
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DB_PATH = os.getenv("SQLITE_PATH", "data/results.sqlite3")
OUTPUT_DIR = "reports"

class SystemAnalyzer:
    """Analizador de métricas del sistema distribuido"""
    
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    def get_basic_stats(self) -> Dict[str, Any]:
        """Obtiene estadísticas básicas del sistema"""
        cursor = self.conn.cursor()
        
        # Total de preguntas procesadas
        cursor.execute("SELECT COUNT(DISTINCT question_id) as total FROM query_results")
        total_questions = cursor.fetchone()['total']
        
        # Total de intentos
        cursor.execute("SELECT COUNT(*) as total FROM query_results")
        total_attempts = cursor.fetchone()['total']
        
        # Distribución de decisiones
        cursor.execute("""
            SELECT decision, COUNT(*) as count 
            FROM query_results 
            GROUP BY decision
        """)
        decisions = {row['decision']: row['count'] for row in cursor.fetchall()}
        
        # Distribución de errores previos
        cursor.execute("""
            SELECT prev_error, COUNT(*) as count 
            FROM query_results 
            WHERE prev_error IS NOT NULL
            GROUP BY prev_error
        """)
        errors = {row['prev_error']: row['count'] for row in cursor.fetchall()}
        
        return {
            'total_questions': total_questions,
            'total_attempts': total_attempts,
            'avg_attempts_per_question': total_attempts / total_questions if total_questions > 0 else 0,
            'decisions': decisions,
            'errors': errors
        }
    
    def get_quality_metrics(self) -> Dict[str, Any]:
        """Obtiene métricas de calidad"""
        cursor = self.conn.cursor()
        
        # Score promedio general
        cursor.execute("""
            SELECT 
                AVG(quality_score) as avg_score,
                MIN(quality_score) as min_score,
                MAX(quality_score) as max_score,
                COUNT(*) as total
            FROM query_results
            WHERE quality_score IS NOT NULL
        """)
        overall = cursor.fetchone()
        
        # Score por intento
        cursor.execute("""
            SELECT 
                attempt_no,
                AVG(quality_score) as avg_score,
                COUNT(*) as count
            FROM query_results
            WHERE quality_score IS NOT NULL
            GROUP BY attempt_no
            ORDER BY attempt_no
        """)
        by_attempt = [dict(row) for row in cursor.fetchall()]
        
        # Distribución de scores
        cursor.execute("""
            SELECT 
                ROUND(quality_score, 1) as score_bucket,
                COUNT(*) as count
            FROM query_results
            WHERE quality_score IS NOT NULL
            GROUP BY score_bucket
            ORDER BY score_bucket
        """)
        distribution = [dict(row) for row in cursor.fetchall()]
        
        return {
            'overall': dict(overall),
            'by_attempt': by_attempt,
            'distribution': distribution
        }
    
    def get_latency_metrics(self) -> Dict[str, Any]:
        """Obtiene métricas de latencia"""
        cursor = self.conn.cursor()
        
        # Latencias promedio
        cursor.execute("""
            SELECT 
                AVG(lat_llm_ms) as avg_llm,
                AVG(lat_quality_ms) as avg_quality,
                AVG(lat_e2e_ms) as avg_e2e,
                MIN(lat_e2e_ms) as min_e2e,
                MAX(lat_e2e_ms) as max_e2e
            FROM query_results
            WHERE lat_e2e_ms IS NOT NULL
        """)
        overall = cursor.fetchone()
        
        # Latencias por intento
        cursor.execute("""
            SELECT 
                attempt_no,
                AVG(lat_llm_ms) as avg_llm,
                AVG(lat_quality_ms) as avg_quality,
                AVG(lat_e2e_ms) as avg_e2e,
                COUNT(*) as count
            FROM query_results
            WHERE lat_e2e_ms IS NOT NULL
            GROUP BY attempt_no
            ORDER BY attempt_no
        """)
        by_attempt = [dict(row) for row in cursor.fetchall()]
        
        return {
            'overall': dict(overall),
            'by_attempt': by_attempt
        }
    
    def get_retry_effectiveness(self) -> Dict[str, Any]:
        """Analiza efectividad del sistema de reintentos"""
        cursor = self.conn.cursor()
        
        # Preguntas que mejoraron con reintentos
        cursor.execute("""
            WITH first_attempt AS (
                SELECT question_id, quality_score as first_score
                FROM query_results
                WHERE attempt_no = 0
            ),
            final_attempt AS (
                SELECT question_id, quality_score as final_score, attempt_no
                FROM query_results
                WHERE (question_id, attempt_no) IN (
                    SELECT question_id, MAX(attempt_no)
                    FROM query_results
                    GROUP BY question_id
                )
            )
            SELECT 
                COUNT(*) as total_retried,
                SUM(CASE WHEN f.final_score > fa.first_score THEN 1 ELSE 0 END) as improved,
                AVG(fa.first_score) as avg_first_score,
                AVG(f.final_score) as avg_final_score
            FROM first_attempt fa
            JOIN final_attempt f ON fa.question_id = f.question_id
            WHERE f.attempt_no > 0
        """)
        improvement = cursor.fetchone()
        
        # Tasa de recuperación por tipo de error
        cursor.execute("""
            SELECT 
                prev_error,
                COUNT(*) as total,
                SUM(CASE WHEN decision = 'accept' THEN 1 ELSE 0 END) as recovered
            FROM query_results
            WHERE prev_error IS NOT NULL
            GROUP BY prev_error
        """)
        recovery_by_error = [dict(row) for row in cursor.fetchall()]
        
        return {
            'improvement': dict(improvement) if improvement else {},
            'recovery_by_error': recovery_by_error
        }
    
    def get_feedback_loop_analysis(self) -> Dict[str, Any]:
        """Analiza el feedback loop de calidad"""
        cursor = self.conn.cursor()
        
        # Preguntas regeneradas por baja calidad
        cursor.execute("""
            SELECT COUNT(DISTINCT question_id) as total
            FROM query_results
            WHERE prev_error = 'low_quality'
        """)
        regenerated = cursor.fetchone()['total']
        
        # Efectividad de regeneración
        cursor.execute("""
            WITH regenerated_questions AS (
                SELECT DISTINCT question_id
                FROM query_results
                WHERE prev_error = 'low_quality'
            ),
            scores AS (
                SELECT 
                    r.question_id,
                    r.attempt_no,
                    r.quality_score
                FROM query_results r
                JOIN regenerated_questions rq ON r.question_id = rq.question_id
                ORDER BY r.question_id, r.attempt_no
            )
            SELECT 
                attempt_no,
                AVG(quality_score) as avg_score,
                COUNT(*) as count
            FROM scores
            GROUP BY attempt_no
            ORDER BY attempt_no
        """)
        score_progression = [dict(row) for row in cursor.fetchall()]
        
        # Costo computacional
        cursor.execute("""
            SELECT 
                COUNT(*) as total_attempts,
                COUNT(DISTINCT question_id) as unique_questions,
                CAST(COUNT(*) AS FLOAT) / COUNT(DISTINCT question_id) as avg_attempts
            FROM query_results
        """)
        cost = cursor.fetchone()
        
        return {
            'regenerated_count': regenerated,
            'score_progression': score_progression,
            'computational_cost': dict(cost)
        }
    
    def generate_report(self) -> Dict[str, Any]:
        """Genera reporte completo del sistema"""
        logger.info("Generando reporte de análisis...")
        
        report = {
            'timestamp': datetime.now().isoformat(),
            'basic_stats': self.get_basic_stats(),
            'quality_metrics': self.get_quality_metrics(),
            'latency_metrics': self.get_latency_metrics(),
            'retry_effectiveness': self.get_retry_effectiveness(),
            'feedback_loop': self.get_feedback_loop_analysis()
        }
        
        # Guardar reporte en JSON
        report_path = os.path.join(OUTPUT_DIR, f"system_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Reporte guardado en: {report_path}")
        
        return report
    
    def print_summary(self, report: Dict[str, Any]):
        """Imprime resumen del reporte"""
        print("\n" + "="*80)
        print(" "*20 + "ANÁLISIS DEL SISTEMA DISTRIBUIDO")
        print("="*80 + "\n")
        
        # Estadísticas básicas
        basic = report['basic_stats']
        print("📊 ESTADÍSTICAS BÁSICAS")
        print("-" * 80)
        print(f"Total de preguntas procesadas: {basic['total_questions']}")
        print(f"Total de intentos: {basic['total_attempts']}")
        print(f"Promedio de intentos por pregunta: {basic['avg_attempts_per_question']:.2f}")
        print(f"\nDecisiones:")
        for decision, count in basic['decisions'].items():
            percentage = (count / basic['total_attempts']) * 100 if basic['total_attempts'] > 0 else 0
            print(f"  - {decision}: {count} ({percentage:.1f}%)")
        
        # Métricas de calidad
        quality = report['quality_metrics']
        print(f"\n📈 MÉTRICAS DE CALIDAD")
        print("-" * 80)
        
        if quality['overall']['avg_score'] is not None:
            print(f"Score promedio: {quality['overall']['avg_score']:.4f}")
            print(f"Score mínimo: {quality['overall']['min_score']:.4f}")
            print(f"Score máximo: {quality['overall']['max_score']:.4f}")
            print(f"\nScore por intento:")
            for attempt in quality['by_attempt']:
                print(f"  Intento {attempt['attempt_no']}: {attempt['avg_score']:.4f} (n={attempt['count']})")
        else:
            print("No hay datos de calidad disponibles aún")
        
        # Latencias
        latency = report['latency_metrics']
        print(f"\n⏱️  LATENCIAS")
        print("-" * 80)
        
        if latency['overall']['avg_e2e'] is not None:
            print(f"Latencia LLM promedio: {latency['overall']['avg_llm']:.2f} ms")
            print(f"Latencia Quality promedio: {latency['overall']['avg_quality']:.2f} ms")
            print(f"Latencia E2E promedio: {latency['overall']['avg_e2e']:.2f} ms")
            print(f"Latencia E2E mínima: {latency['overall']['min_e2e']:.2f} ms")
            print(f"Latencia E2E máxima: {latency['overall']['max_e2e']:.2f} ms")
        else:
            print("No hay datos de latencia disponibles aún")
        
        # Efectividad de reintentos
        retry = report['retry_effectiveness']
        if retry['improvement'] and retry['improvement'].get('total_retried', 0) > 0:
            improvement = retry['improvement']
            print(f"\n♻️  EFECTIVIDAD DE REINTENTOS")
            print("-" * 80)
            print(f"Preguntas reintentadas: {improvement['total_retried']}")
            print(f"Preguntas mejoradas: {improvement['improved']}")
            improvement_rate = (improvement['improved'] / improvement['total_retried']) * 100
            print(f"Tasa de mejora: {improvement_rate:.1f}%")
            print(f"Score promedio primer intento: {improvement['avg_first_score']:.4f}")
            print(f"Score promedio intento final: {improvement['avg_final_score']:.4f}")
            score_improvement = ((improvement['avg_final_score'] - improvement['avg_first_score']) / improvement['avg_first_score']) * 100
            print(f"Mejora de score: +{score_improvement:.1f}%")
        else:
            print(f"\n♻️  EFECTIVIDAD DE REINTENTOS")
            print("-" * 80)
            print("No hay datos de reintentos disponibles aún")
        
        # Feedback loop
        feedback = report['feedback_loop']
        print(f"\n🔄 FEEDBACK LOOP DE CALIDAD")
        print("-" * 80)
        print(f"Preguntas regeneradas por baja calidad: {feedback['regenerated_count']}")
        
        if feedback['score_progression']:
            print(f"\nProgresión de score en regeneraciones:")
            for prog in feedback['score_progression']:
                print(f"  Intento {prog['attempt_no']}: {prog['avg_score']:.4f} (n={prog['count']})")
        
        cost = feedback['computational_cost']
        print(f"\nCosto computacional:")
        print(f"  Total de llamadas al LLM: {cost['total_attempts']}")
        print(f"  Preguntas únicas: {cost['unique_questions']}")
        if cost['unique_questions'] > 0:
            print(f"  Promedio de llamadas por pregunta: {cost['avg_attempts']:.2f}")
            overhead = ((cost['avg_attempts'] - 1) / 1) * 100
            print(f"  Overhead por feedback loop: +{overhead:.1f}%")
        
        print("\n" + "="*80 + "\n")
    
    def close(self):
        """Cierra conexión a la base de datos"""
        self.conn.close()

def main():
    """Función principal"""
    try:
        analyzer = SystemAnalyzer()
        report = analyzer.generate_report()
        analyzer.print_summary(report)
        analyzer.close()
        
        print("✅ Análisis completado exitosamente")
        print(f"📁 Reporte guardado en: {OUTPUT_DIR}/")
        
    except Exception as e:
        logger.error(f"Error en análisis: {e}")
        raise

if __name__ == "__main__":
    main()
