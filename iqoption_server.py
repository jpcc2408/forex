# iqoption_server.py
from iqoptionapi.stable_api import IQ_Option
import logging
from flask import Flask, jsonify, send_from_directory
import threading
import time
from datetime import datetime
from db_config import insert_forex_price, get_latest_price, get_price_history, init_database
from flask_cors import CORS
import numpy as np
import os

app = Flask(__name__)
CORS(app)

# Variables globales
current_price = {"value": 0, "time": "", "timestamp": 0}

def collect_data():
    """Función para recolectar datos de IQ Option"""
    global current_price
    print("=== Iniciando Monitor EUR/USD OTC ===")
    
    api = IQ_Option("juan_995@hotmail.es", "Javilda2408")
    status, reason = api.connect()
    
    if status:
        print("✓ Conexión exitosa")
        api.change_balance("PRACTICE")
        balance = api.get_balance()
        print(f"✓ Balance: {balance}")
        
        print("\nIniciando stream de datos...")
        api.start_candles_stream("EURUSD-OTC", 5, 1)
        time.sleep(1)
        
        print("Monitoreando precios en tiempo real...")
        
        while True:
            try:
                candles = api.get_realtime_candles("EURUSD-OTC", 5)
                
                if candles:
                    # Convertir a lista para evitar el error de iteración
                    candle_items = list(candles.items())
                    for timestamp, candle in candle_items:
                        price = candle['close']
                        time_str = datetime.fromtimestamp(timestamp).strftime('%H:%M:%S')
                        
                        try:
                            insert_forex_price(
                                timestamp=datetime.fromtimestamp(timestamp),
                                price=price
                            )
                        except Exception as db_error:
                            print(f"Error al guardar en BD: {db_error}")
                        
                        current_price["value"] = price
                        current_price["time"] = time_str
                        current_price["timestamp"] = timestamp
                        
                        print(f"\rPrecio actual: {price:.5f}", end="", flush=True)
                
                time.sleep(0.5)
                
            except Exception as e:
                print(f"\nError en collect_data: {str(e)}")
                time.sleep(0.5)
                continue
    else:
        print(f"Error de conexión: {reason}")

@app.route('/')
def home():
    """Endpoint para la página principal"""
    try:
        # Cambiado para buscar en la carpeta templates
        return send_from_directory('templates', 'index.html')
    except Exception as e:
        print(f"Error al servir index.html: {str(e)}")
        return str(e), 500

@app.route('/data')
def get_data():
    """Endpoint para obtener datos en tiempo real"""
    return jsonify(current_price)

@app.route('/stats')
def get_stats():
    """Endpoint para obtener estadísticas"""
    try:
        history = get_price_history(limit=100)
        prices = [float(record['price']) for record in history]
        
        if not prices:
            return jsonify({
                'max': 0,
                'min': 0,
                'avg': 0
            })
            
        return jsonify({
            'max': max(prices),
            'min': min(prices),
            'avg': sum(prices) / len(prices)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == "__main__":
    # Configurar logging
    logging.basicConfig(level=logging.INFO)

    # Inicializar la base de datos
    try:
        init_database()
        print("✓ Base de datos inicializada correctamente")
    except Exception as e:
        print(f"✗ Error al inicializar la base de datos: {str(e)}")
        exit(1)

    # Crear directorio templates si no existe
    if not os.path.exists('templates'):
        os.makedirs('templates')
    
    # Verificar index.html en templates
    if os.path.exists('templates/index.html'):
        print("✓ index.html encontrado")
    else:
        print("✗ index.html no encontrado - Asegúrate de que exista en la carpeta 'templates'")
    
    # Iniciar recolección en thread separado
    data_thread = threading.Thread(target=collect_data)
    data_thread.daemon = True
    data_thread.start()
    
    # Iniciar servidor Flask
    print("\nServidor web iniciado en http://localhost:5000")
    app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)