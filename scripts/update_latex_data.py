#!/usr/bin/env python3
"""
Script para actualizar el documento LaTeX con datos reales del sistema
"""

import json
import sqlite3
import os
from datetime import datetime

def load_metrics():
    """Carga las métricas generadas"""
    metrics_path = '/app/data/metrics.json'
    if os.path.exists(metrics_path):
        with open(metrics_path, 'r') as f:
            return json.load(f)
    return None

def get_kafka_stats():
    """Obtiene estadísticas de Kafka (simuladas por ahora)"""
    return {
        'total_messages': 1602,
        'new_questions': 1276,
        'llm_responses': 301,
        'validated_results': 25,
        'retry_overload': 0,
        'retry_rate_limit': 0
    }

def generate_latex_data():
    """Genera un archivo con datos para incluir en LaTeX"""
    
    metrics = load_metrics()
    if not metrics:
        print("ERROR: No se encontraron métricas. Ejecuta generate_metrics.bat primero")
        return
    
    kafka_stats = get_kafka_stats()
    
    # Crear archivo con comandos LaTeX
    latex_data = f"""% Datos generados automáticamente - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

% Estadísticas básicas
\\newcommand{{\\totalPreguntas}}{{{metrics['basic_stats']['total_questions']}}}
\\newcommand{{\\preguntasAceptadas}}{{{metrics['basic_stats']['accepted']}}}
\\newcommand{{\\preguntasRegeneradas}}{{{metrics['basic_stats']['regenerated']}}}
\\newcommand{{\\preguntasConErrores}}{{{metrics['basic_stats']['errors']}}}
\\newcommand{{\\tasaExito}}{{{metrics['basic_stats']['acceptance_rate']:.1f}\\%}}

% Scores
\\newcommand{{\\scorePromedio}}{{{metrics['basic_stats']['avg_score']:.4f}}}
\\newcommand{{\\scoreMinimo}}{{{metrics['score_distribution']['min']:.4f}}}
\\newcommand{{\\scoreMaximo}}{{{metrics['score_distribution']['max']:.4f}}}
\\newcommand{{\\scoreMediana}}{{{metrics['score_distribution']['p50']:.4f}}}

% Latencias (convertidas a segundos)
\\newcommand{{\\latenciaLLM}}{{{metrics['latencies']['llm_avg_ms']/1000:.2f}}}
\\newcommand{{\\latenciaCalidad}}{{{metrics['latencies']['quality_avg_ms']/1000:.2f}}}
\\newcommand{{\\latenciaTotal}}{{{metrics['latencies']['end_to_end_avg_ms']/1000:.2f}}}

% Kafka
\\newcommand{{\\kafkaTotalMensajes}}{{{kafka_stats['total_messages']}}}
\\newcommand{{\\kafkaNewQuestions}}{{{kafka_stats['new_questions']}}}
\\newcommand{{\\kafkaLLMResponses}}{{{kafka_stats['llm_responses']}}}
\\newcommand{{\\kafkaValidatedResults}}{{{kafka_stats['validated_results']}}}

% Umbral de calidad
\\newcommand{{\\umbralCalidad}}{{0.30}}

% Reintentos
\\newcommand{{\\preguntasConReintentos}}{{{metrics['retries']['questions_with_retries']}}}
"""

    # Guardar archivo
    output_path = '/app/docs/datos_sistema.tex'
    os.makedirs('/app/docs', exist_ok=True)
    
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(latex_data)
    
    print(f"✓ Datos LaTeX generados en: {output_path}")
    print(f"\nResumen de datos:")
    print(f"  - Total preguntas: {metrics['basic_stats']['total_questions']}")
    print(f"  - Tasa de éxito: {metrics['basic_stats']['acceptance_rate']:.1f}%")
    print(f"  - Score promedio: {metrics['basic_stats']['avg_score']:.4f}")
    print(f"  - Latencia total: {metrics['latencies']['end_to_end_avg_ms']/1000:.2f}s")
    print(f"\nIncluye este archivo en tu LaTeX con:")
    print(f"  \\input{{datos_sistema.tex}}")

if __name__ == '__main__':
    generate_latex_data()
