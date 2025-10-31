import os
import sqlite3
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime, timedelta
import json
import logging

# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuración
DB_PATH = os.getenv("SQLITE_PATH", "data/results_entrega2.db")
OUT_DIR = os.getenv("OUT_DIR", "reports")

# Crear directorio de reportes
os.makedirs(OUT_DIR, exist_ok=True)

# Configurar estilo de gráficos
plt.style.use('seaborn-v0_8')
sns.set_palette("husl")

class ResultsAnalyzer:
    """
    Analizador mejorado de resultados con métricas avanzadas
    y generación de gráficos para la Tarea 2
    """
    
    def __init__(self, db_path: str = DB_PATH, output_dir: str = OUT_DIR):
        self.db_path = db_path
        self.output_dir = output_dir
        self.df = None
        
        logger.info(f"Analizador inicializado:")
        logger.info(f"  Base de datos: {db_path}")
        logger.info(f"  Directorio salida: {output_dir}")
    
    def load_data(self) -> pd.DataFrame:
        """Carga datos desde la base de datos SQLite"""
        try:
            conn = sqlite3.connect(self.db_path)
            
            # Verificar si la tabla existe
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='query_results';")
            if not cursor.fetchone():
                logger.error("Tabla 'query_results' no encontrada en la base de datos")
                return pd.DataFrame()
            
            # Cargar datos
            query = "SELECT * FROM query_results ORDER BY t_ingest"
            self.df = pd.read_sql_query(query, conn)
            conn.close()
            
            if self.df.empty:
                logger.warning("No se encontraron datos en la tabla query_results")
                return self.df
            
            # Procesar timestamps
            timestamp_cols = ['t_ingest', 't_llm_end', 't_quality_end']
            for col in timestamp_cols:
                if col in self.df.columns:
                    self.df[col] = pd.to_datetime(self.df[col], errors='coerce', utc=True)
            
            # Calcular métricas derivadas
            self.df['accepted'] = (self.df['decision'] == 'accept').astype(int)
            self.df['regenerated'] = (self.df['decision'] == 'reject_max_attempts').astype(int)
            
            logger.info(f"✓ Datos cargados: {len(self.df)} registros")
            return self.df
            
        except Exception as e:
            logger.error(f"Error cargando datos: {e}")
            return pd.DataFrame()
    
    def generate_summary_stats(self) -> dict:
        """Genera estadísticas de resumen"""
        if self.df is None or self.df.empty:
            return {}
        
        stats = {
            'total_questions': len(self.df['question_id'].unique()),
            'total_attempts': len(self.df),
            'accepted_responses': self.df['accepted'].sum(),
            'regenerated_responses': self.df['regenerated'].sum(),
            'acceptance_rate': self.df['accepted'].mean(),
            'regeneration_rate': self.df['regenerated'].mean(),
        }
        
        # Estadísticas de calidad
        if 'quality_score' in self.df.columns:
            quality_scores = self.df['quality_score'].dropna()
            if not quality_scores.empty:
                stats.update({
                    'avg_quality_score': quality_scores.mean(),
                    'median_quality_score': quality_scores.median(),
                    'min_quality_score': quality_scores.min(),
                    'max_quality_score': quality_scores.max(),
                    'std_quality_score': quality_scores.std()
                })
        
        # Estadísticas de latencia
        latency_cols = ['lat_llm_ms', 'lat_quality_ms', 'lat_e2e_ms']
        for col in latency_cols:
            if col in self.df.columns:
                latencies = self.df[col].dropna()
                if not latencies.empty:
                    stats.update({
                        f'{col}_mean': latencies.mean(),
                        f'{col}_median': latencies.median(),
                        f'{col}_p90': latencies.quantile(0.9),
                        f'{col}_p99': latencies.quantile(0.99)
                    })
        
        # Estadísticas por intento
        attempt_stats = self.df.groupby('attempt_no').agg({
            'accepted': ['count', 'sum', 'mean'],
            'quality_score': 'mean'
        }).round(4)
        
        stats['attempts_breakdown'] = attempt_stats.to_dict()
        
        return stats
    
    def generate_throughput_analysis(self):
        """Analiza throughput del sistema"""
        if self.df is None or self.df.empty or 't_quality_end' not in self.df.columns:
            logger.warning("No hay datos suficientes para análisis de throughput")
            return
        
        # Throughput por minuto
        df_completed = self.df.dropna(subset=['t_quality_end'])
        if df_completed.empty:
            return
        
        df_completed['minute'] = df_completed['t_quality_end'].dt.floor('min')
        throughput_per_min = df_completed.groupby('minute').size()
        
        # Gráfico de throughput
        plt.figure(figsize=(12, 6))
        throughput_per_min.plot(kind='line', marker='o')
        plt.title('Throughput del Sistema (Respuestas Completadas por Minuto)')
        plt.xlabel('Tiempo')
        plt.ylabel('Respuestas/Minuto')
        plt.xticks(rotation=45)
        plt.tight_layout()
        plt.savefig(os.path.join(self.output_dir, 'throughput_analysis.png'), dpi=300, bbox_inches='tight')
        plt.close()
        
        # Guardar datos de throughput
        throughput_per_min.to_csv(os.path.join(self.output_dir, 'throughput_per_minute.csv'))
        
        logger.info("✓ Análisis de throughput generado")
    
    def generate_quality_analysis(self):
        """Analiza distribución de scores de calidad"""
        if self.df is None or self.df.empty or 'quality_score' not in self.df.columns:
            logger.warning("No hay datos de calidad para analizar")
            return
        
        quality_scores = self.df['quality_score'].dropna()
        if quality_scores.empty:
            return
        
        # Configurar subplots
        fig, axes = plt.subplots(2, 2, figsize=(15, 12))
        
        # Histograma de scores
        axes[0, 0].hist(quality_scores, bins=30, alpha=0.7, edgecolor='black')
        axes[0, 0].axvline(quality_scores.mean(), color='red', linestyle='--', label=f'Media: {quality_scores.mean():.3f}')
        axes[0, 0].axvline(float(os.getenv('QUALITY_SCORE_THRESHOLD', '0.6')), color='green', linestyle='--', label='Umbral')
        axes[0, 0].set_title('Distribución de Scores de Calidad')
        axes[0, 0].set_xlabel('Score de Calidad')
        axes[0, 0].set_ylabel('Frecuencia')
        axes[0, 0].legend()
        
        # Box plot por intento
        attempt_scores = []
        attempt_labels = []
        for attempt in sorted(self.df['attempt_no'].unique()):
            scores = self.df[self.df['attempt_no'] == attempt]['quality_score'].dropna()
            if not scores.empty:
                attempt_scores.append(scores)
                attempt_labels.append(f'Intento {attempt}')
        
        if attempt_scores:
            axes[0, 1].boxplot(attempt_scores, labels=attempt_labels)
            axes[0, 1].set_title('Distribución de Scores por Intento')
            axes[0, 1].set_ylabel('Score de Calidad')
        
        # Evolución temporal de scores
        if 't_quality_end' in self.df.columns:
            df_temporal = self.df.dropna(subset=['quality_score', 't_quality_end']).copy()
            df_temporal['hour'] = df_temporal['t_quality_end'].dt.floor('H')
            hourly_scores = df_temporal.groupby('hour')['quality_score'].mean()
            
            axes[1, 0].plot(hourly_scores.index, hourly_scores.values, marker='o')
            axes[1, 0].set_title('Evolución Temporal de Scores (Promedio por Hora)')
            axes[1, 0].set_xlabel('Tiempo')
            axes[1, 0].set_ylabel('Score Promedio')
            axes[1, 0].tick_params(axis='x', rotation=45)
        
        # Comparación aceptados vs rechazados
        accepted_scores = self.df[self.df['accepted'] == 1]['quality_score'].dropna()
        rejected_scores = self.df[self.df['accepted'] == 0]['quality_score'].dropna()
        
        if not accepted_scores.empty and not rejected_scores.empty:
            axes[1, 1].hist(accepted_scores, bins=20, alpha=0.7, label='Aceptados', color='green')
            axes[1, 1].hist(rejected_scores, bins=20, alpha=0.7, label='Rechazados', color='red')
            axes[1, 1].set_title('Scores: Aceptados vs Rechazados')
            axes[1, 1].set_xlabel('Score de Calidad')
            axes[1, 1].set_ylabel('Frecuencia')
            axes[1, 1].legend()
        
        plt.tight_layout()
        plt.savefig(os.path.join(self.output_dir, 'quality_analysis.png'), dpi=300, bbox_inches='tight')
        plt.close()
        
        logger.info("✓ Análisis de calidad generado")
    
    def generate_retry_analysis(self):
        """Analiza patrones de reintentos"""
        if self.df is None or self.df.empty:
            return
        
        # Análisis por tipo de error previo
        error_analysis = self.df.groupby(['previous_error', 'attempt_no']).size().unstack(fill_value=0)
        
        if not error_analysis.empty:
            plt.figure(figsize=(12, 8))
            error_analysis.plot(kind='bar', stacked=True)
            plt.title('Distribución de Reintentos por Tipo de Error')
            plt.xlabel('Tipo de Error Previo')
            plt.ylabel('Número de Intentos')
            plt.xticks(rotation=45)
            plt.legend(title='Número de Intento')
            plt.tight_layout()
            plt.savefig(os.path.join(self.output_dir, 'retry_analysis.png'), dpi=300, bbox_inches='tight')
            plt.close()
        
        # Tasa de éxito por intento
        success_by_attempt = self.df.groupby('attempt_no')['accepted'].agg(['count', 'sum', 'mean'])
        success_by_attempt.columns = ['total', 'successful', 'success_rate']
        success_by_attempt.to_csv(os.path.join(self.output_dir, 'success_by_attempt.csv'))
        
        logger.info("✓ Análisis de reintentos generado")
    
    def generate_latency_analysis(self):
        """Analiza latencias del sistema"""
        if self.df is None or self.df.empty:
            return
        
        latency_cols = ['lat_llm_ms', 'lat_quality_ms', 'lat_e2e_ms']
        available_cols = [col for col in latency_cols if col in self.df.columns]
        
        if not available_cols:
            logger.warning("No hay datos de latencia para analizar")
            return
        
        fig, axes = plt.subplots(len(available_cols), 1, figsize=(12, 4 * len(available_cols)))
        if len(available_cols) == 1:
            axes = [axes]
        
        for i, col in enumerate(available_cols):
            latencies = self.df[col].dropna()
            if not latencies.empty:
                axes[i].hist(latencies, bins=30, alpha=0.7, edgecolor='black')
                axes[i].axvline(latencies.mean(), color='red', linestyle='--', label=f'Media: {latencies.mean():.1f}ms')
                axes[i].axvline(latencies.quantile(0.95), color='orange', linestyle='--', label=f'P95: {latencies.quantile(0.95):.1f}ms')
                axes[i].set_title(f'Distribución de {col.replace("_", " ").title()}')
                axes[i].set_xlabel('Latencia (ms)')
                axes[i].set_ylabel('Frecuencia')
                axes[i].legend()
        
        plt.tight_layout()
        plt.savefig(os.path.join(self.output_dir, 'latency_analysis.png'), dpi=300, bbox_inches='tight')
        plt.close()
        
        logger.info("✓ Análisis de latencias generado")
    
    def generate_comprehensive_report(self):
        """Genera reporte completo del análisis"""
        logger.info("=== Generando Reporte Completo ===")
        
        # Cargar datos
        self.load_data()
        
        if self.df is None or self.df.empty:
            logger.error("No hay datos para analizar")
            return
        
        # Generar estadísticas de resumen
        stats = self.generate_summary_stats()
        
        # Guardar estadísticas en JSON
        with open(os.path.join(self.output_dir, 'summary_stats.json'), 'w') as f:
            json.dump(stats, f, indent=2, default=str)
        
        # Generar análisis específicos
        self.generate_throughput_analysis()
        self.generate_quality_analysis()
        self.generate_retry_analysis()
        self.generate_latency_analysis()
        
        # Generar reporte en texto
        self._generate_text_report(stats)
        
        logger.info(f"✅ Reporte completo generado en: {self.output_dir}")
    
    def _generate_text_report(self, stats: dict):
        """Genera reporte en formato texto"""
        report_path = os.path.join(self.output_dir, 'analysis_report.txt')
        
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("=" * 60 + "\n")
            f.write("REPORTE DE ANÁLISIS - SISTEMA DISTRIBUIDO KAFKA + FLINK\n")
            f.write("=" * 60 + "\n\n")
            
            f.write(f"Fecha de análisis: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Base de datos: {self.db_path}\n\n")
            
            f.write("RESUMEN EJECUTIVO\n")
            f.write("-" * 20 + "\n")
            f.write(f"Total de preguntas únicas: {stats.get('total_questions', 'N/A')}\n")
            f.write(f"Total de intentos: {stats.get('total_attempts', 'N/A')}\n")
            f.write(f"Respuestas aceptadas: {stats.get('accepted_responses', 'N/A')}\n")
            f.write(f"Tasa de aceptación: {stats.get('acceptance_rate', 0):.2%}\n")
            f.write(f"Tasa de regeneración: {stats.get('regeneration_rate', 0):.2%}\n\n")
            
            if 'avg_quality_score' in stats:
                f.write("MÉTRICAS DE CALIDAD\n")
                f.write("-" * 20 + "\n")
                f.write(f"Score promedio: {stats['avg_quality_score']:.4f}\n")
                f.write(f"Score mediano: {stats['median_quality_score']:.4f}\n")
                f.write(f"Score mínimo: {stats['min_quality_score']:.4f}\n")
                f.write(f"Score máximo: {stats['max_quality_score']:.4f}\n")
                f.write(f"Desviación estándar: {stats['std_quality_score']:.4f}\n\n")
            
            # Métricas de latencia
            latency_metrics = [k for k in stats.keys() if '_mean' in k and 'lat_' in k]
            if latency_metrics:
                f.write("MÉTRICAS DE LATENCIA\n")
                f.write("-" * 20 + "\n")
                for metric in latency_metrics:
                    base_name = metric.replace('_mean', '')
                    f.write(f"{base_name}:\n")
                    f.write(f"  Media: {stats.get(f'{base_name}_mean', 0):.1f} ms\n")
                    f.write(f"  Mediana: {stats.get(f'{base_name}_median', 0):.1f} ms\n")
                    f.write(f"  P90: {stats.get(f'{base_name}_p90', 0):.1f} ms\n")
                    f.write(f"  P99: {stats.get(f'{base_name}_p99', 0):.1f} ms\n\n")
        
        logger.info("✓ Reporte de texto generado")

def main():
    """Función principal"""
    analyzer = ResultsAnalyzer()
    analyzer.generate_comprehensive_report()

if __name__ == "__main__":
    main()