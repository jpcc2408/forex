# prediction_server.py
from flask import Flask, jsonify, render_template
from flask_cors import CORS
import threading
import time
from datetime import datetime
import logging
import sys
from pathlib import Path
import numpy as np
import tensorflow as tf
from flask import send_from_directory
import os

# Habilitar eager execution
tf.config.run_functions_eagerly(True)

# Importar módulos locales
sys.path.insert(0, os.path.dirname(__file__))
from predictor import ForexPredictor
from db_config import get_db_connection
from trading_engine import TradingEngine

app = Flask(__name__, template_folder='../templates')
CORS(app)

# Variables globales
predictor = None
trading_engine = None
model_ready = False
last_training = None
training_lock = threading.Lock()
current_signal = None

def setup_logging():
    """Configura el sistema de logging"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('prediction_server.log', encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger(__name__)

logger = setup_logging()

def init_predictor():
    """Inicializa y entrena el predictor"""
    global predictor, trading_engine, model_ready, last_training
    try:
        logger.info("Iniciando predictor...")
        predictor = ForexPredictor()

        logger.info("Iniciando trading engine...")
        trading_engine = TradingEngine()

        logger.info("Entrenando modelo inicial...")
        if predictor.train(force_full_training=True):
            last_training = datetime.now()
            model_ready = True
            logger.info("[OK] Modelo entrenado exitosamente")
            return True
        else:
            logger.error("[ERROR] Error en entrenamiento inicial")
            model_ready = False
            return False
    except Exception as e:
        logger.error(f"[ERROR] Error en inicialización: {str(e)}")
        model_ready = False
        return False

def continuous_training():
    """Función para reentrenamiento continuo"""
    global model_ready, last_training
    
    while True:
        try:
            with training_lock:
                if not model_ready:
                    if init_predictor():
                        logger.info("[OK] Modelo inicializado correctamente")
                    else:
                        logger.warning("Esperando datos suficientes...")
                        time.sleep(60)
                        continue
                        
                # Actualización incremental cada segundo
                predictor.train(force_full_training=False)
                last_training = datetime.now()
                
        except Exception as e:
            logger.error(f"[ERROR] Error en actualización: {str(e)}")
            
        time.sleep(1)  # Esperar 1 segundo antes de la siguiente actualización

@app.route('/')
def home():
    """Renderiza la página principal del dashboard"""
    return send_from_directory('../templates', 'index.html')

@app.route('/predictions')
def get_predictions():
    """Endpoint para obtener predicciones"""
    if not model_ready:
        return jsonify({
            'error': 'El modelo está en entrenamiento',
            'status': 'training'
        }), 503
    
    try:
        with training_lock:
            # Obtener predicciones en cascada
            predictions_df = predictor.predict_cascade()
            if predictions_df is None:
                return jsonify({'error': 'Error en predicción'}), 500
            
            # Obtener métricas del modelo
            metrics = predictor.get_model_metrics()
            
            # Calcular tendencia
            first_price = float(predictions_df['predicted_price'].iloc[0])
            last_price = float(predictions_df['predicted_price'].iloc[-1])
            trend = 'up' if last_price > first_price else 'down'
            trend_strength = abs(last_price - first_price) / first_price
            
            # Crear respuesta
            result = {
                'predictions': predictions_df['predicted_price'].tolist(),
                'timestamps': predictions_df['timestamp'].dt.strftime('%H:%M:%S').tolist(),
                'confidence': predictions_df['confidence'].tolist(),
                'trend': trend,
                'trend_strength': float(trend_strength),
                'metrics': metrics,
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            
            return jsonify(result)
            
    except Exception as e:
        logger.error(f"[ERROR] Error en predicciones: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/trading_signal')
def get_trading_signal():
    """Endpoint para obtener señal de trading de Claude AI"""
    global current_signal

    if not model_ready:
        return jsonify({
            'error': 'El modelo está en entrenamiento',
            'status': 'training'
        }), 503

    try:
        with training_lock:
            # Obtener predicciones
            predictions_df = predictor.predict_cascade()
            if predictions_df is None:
                return jsonify({'error': 'Error en predicción'}), 500

            # Preparar datos de predicción para el motor de trading
            predictions_data = {
                'predictions': predictions_df['predicted_price'].tolist(),
                'timestamps': predictions_df['timestamp'].dt.strftime('%H:%M:%S').tolist(),
                'confidence': predictions_df['confidence'].tolist()
            }

            # Obtener análisis completo del motor de trading
            analysis = trading_engine.get_full_analysis(predictions_data)

            # Guardar señal actual
            current_signal = analysis

            return jsonify(analysis)

    except Exception as e:
        logger.error(f"[ERROR] Error en señal de trading: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/status')
def get_status():
    """Endpoint para verificar estado del modelo"""
    try:
        status = {
            'model_ready': model_ready,
            'last_training': str(last_training) if last_training else None,
            'uptime': 'OK',
            'error': None
        }

        # Verificar conexión a BD
        try:
            with get_db_connection() as conn:
                status['database_connected'] = True
        except Exception as e:
            status['database_connected'] = False
            status['error'] = str(e)

        # Añadir métricas si el modelo está listo
        if model_ready:
            metrics = predictor.get_model_metrics()
            if metrics:
                status['metrics'] = metrics

        return jsonify(status)

    except Exception as e:
        return jsonify({
            'model_ready': model_ready,
            'error': str(e)
        })

@app.route('/retrain', methods=['POST'])
def force_retrain():
    """Endpoint para forzar reentrenamiento completo"""
    try:
        with training_lock:
            if predictor.train(force_full_training=True):
                return jsonify({'message': 'Reentrenamiento completado exitosamente'})
            else:
                return jsonify({'error': 'Error en reentrenamiento'}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == "__main__":
    # Verificar conexión a BD
    try:
        with get_db_connection() as conn:
            logger.info("[OK] Conexión a base de datos establecida")
    except Exception as e:
        logger.error(f"[ERROR] Error conectando a base de datos: {str(e)}")
        sys.exit(1)
    
    # Iniciar el predictor
    if not init_predictor():
        logger.warning("Iniciando servidor sin modelo entrenado...")
    
    # Iniciar thread de reentrenamiento
    training_thread = threading.Thread(target=continuous_training)
    training_thread.daemon = True
    training_thread.start()
    
    # Iniciar servidor Flask
    logger.info("\nServidor de predicciones iniciado en http://localhost:5001")
    app.run(
        host='0.0.0.0',
        port=5001,
        debug=False,
        use_reloader=False
    )