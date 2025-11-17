# iqoption_server.py
from iqoptionapi.stable_api import IQ_Option
import logging
from flask import Flask, jsonify, send_from_directory, request
import threading
import time
from datetime import datetime
from db_config import insert_forex_price, get_latest_price, get_price_history
from flask_cors import CORS
import numpy as np
import os

app = Flask(__name__)
CORS(app)

# Variables globales
current_price = {"value": 0, "time": "", "timestamp": 0}
api_instance = None
trade_history = []

def collect_data():
    """Función para recolectar datos de IQ Option"""
    global current_price, api_instance
    print("=== Iniciando Monitor EUR/USD OTC ===")

    api = IQ_Option("juan_995@hotmail.es", "Javilda2408")
    api_instance = api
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
        # Servir el nuevo trading dashboard
        return send_from_directory('.', 'trading_dashboard.html')
    except Exception as e:
        print(f"Error al servir trading_dashboard.html: {str(e)}")
        # Fallback al dashboard anterior
        try:
            return send_from_directory('templates', 'index.html')
        except:
            return str(e), 500

@app.route('/trading_dashboard.html')
def trading_dashboard():
    """Endpoint para el dashboard de trading"""
    try:
        return send_from_directory('.', 'trading_dashboard.html')
    except Exception as e:
        print(f"Error al servir trading_dashboard.html: {str(e)}")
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

@app.route('/execute_trade', methods=['POST'])
def execute_trade():
    """Endpoint para ejecutar una operación de trading"""
    global api_instance, trade_history

    try:
        data = request.json
        direction = data.get('direction')  # 'call' or 'put'
        amount = float(data.get('amount', 10))
        duration = int(data.get('duration', 60))

        if not api_instance:
            return jsonify({
                'success': False,
                'error': 'API no conectada'
            }), 503

        # Validar parámetros
        if direction not in ['call', 'put']:
            return jsonify({
                'success': False,
                'error': 'Dirección inválida. Use "call" o "put"'
            }), 400

        # Ejecutar trade en IQ Option
        print(f"Ejecutando {direction.upper()} - ${amount} - {duration}s")

        check, trade_id = api_instance.buy(
            amount,
            "EURUSD-OTC",
            direction,
            duration
        )

        if check:
            trade_record = {
                'id': trade_id,
                'direction': direction,
                'amount': amount,
                'duration': duration,
                'timestamp': datetime.now().isoformat(),
                'status': 'pending',
                'profit': None
            }
            trade_history.append(trade_record)

            # Monitorear resultado del trade en un thread separado
            threading.Thread(
                target=monitor_trade_result,
                args=(trade_id,),
                daemon=True
            ).start()

            return jsonify({
                'success': True,
                'trade_id': trade_id,
                'message': f'{direction.upper()} ejecutado exitosamente'
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Error al ejecutar trade en IQ Option'
            }), 500

    except Exception as e:
        print(f"Error ejecutando trade: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/trade_history')
def get_trade_history():
    """Endpoint para obtener historial de trades"""
    return jsonify({
        'trades': trade_history[-50:],  # Últimos 50 trades
        'total': len(trade_history)
    })

@app.route('/balance')
def get_balance():
    """Endpoint para obtener balance actual"""
    global api_instance

    try:
        if not api_instance:
            return jsonify({'error': 'API no conectada'}), 503

        balance = api_instance.get_balance()
        return jsonify({
            'balance': balance,
            'currency': 'USD'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def monitor_trade_result(trade_id):
    """Monitorea el resultado de un trade"""
    global api_instance, trade_history

    try:
        # Esperar a que el trade se complete
        time.sleep(2)

        # Obtener resultado
        result = api_instance.check_win_v4(trade_id)

        # Actualizar historial
        for trade in trade_history:
            if trade['id'] == trade_id:
                if result > 0:
                    trade['status'] = 'won'
                    trade['profit'] = result
                    print(f"✓ Trade {trade_id} ganado: ${result:.2f}")
                elif result < 0:
                    trade['status'] = 'lost'
                    trade['profit'] = result
                    print(f"✗ Trade {trade_id} perdido: ${result:.2f}")
                else:
                    trade['status'] = 'draw'
                    trade['profit'] = 0
                    print(f"= Trade {trade_id} empate")
                break

    except Exception as e:
        print(f"Error monitoreando trade {trade_id}: {str(e)}")

if __name__ == "__main__":
    # Configurar logging
    logging.basicConfig(level=logging.INFO)
    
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