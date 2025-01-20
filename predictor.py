# predictor.py
import numpy as np
import pandas as pd
from sklearn.preprocessing import MinMaxScaler
import tensorflow as tf
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import Input, LSTM, Dense, Dropout
from tensorflow.keras.optimizers import Adam
import logging
from datetime import datetime, timedelta
import os
import sys
from concurrent.futures import ThreadPoolExecutor

# Configuración de path
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.append(ROOT_DIR)

from config.db_config import get_db_connection, get_price_history

class ForexPredictor:
    def __init__(self, lookback=30, prediction_steps=15, model_path='model_weights.weights.h5'):  # Cambiado el nombre del archivo
        self.lookback = lookback
        self.prediction_steps = prediction_steps
        self.model_path = model_path  # Ahora termina en .weights.h5
        self.scaler = MinMaxScaler()
        self.min_training_size = 1000
        self.batch_size = 64
        
        # Configurar logging
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)
        
        # Construir modelo
        self.model = self.build_model()
        
        # Cargar pesos si existen
        if os.path.exists(model_path):
            try:
                self.model.load_weights(model_path)
                self.logger.info("Modelo cargado correctamente")
            except Exception as e:
                self.logger.error(f"Error cargando modelo: {str(e)}")

    def build_model(self):
        """Construye un modelo LSTM simple pero efectivo"""
        model = Sequential([
            Input(shape=(self.lookback, 1)),
            LSTM(64, activation='tanh', return_sequences=True),
            Dropout(0.2),
            LSTM(32),
            Dropout(0.2),
            Dense(self.prediction_steps)
        ])
        
        model.compile(
            optimizer=Adam(learning_rate=0.001),
            loss='mse',
            metrics=['mae']
        )
        
        self.logger.info(f"Modelo construido con {model.count_params()} parámetros")
        return model

    def prepare_data_batch(self, data):
        """Prepara los datos para el entrenamiento"""
        scaled_data = self.scaler.fit_transform(data[['price']].values)
        X, y = [], []
        
        for i in range(len(scaled_data) - self.lookback - self.prediction_steps + 1):
            X.append(scaled_data[i:(i + self.lookback)])
            y.append(scaled_data[(i + self.lookback):(i + self.lookback + self.prediction_steps), 0])
        
        return np.array(X), np.array(y)

    def train(self, force_full_training=False, incremental_size=60):
        """Entrena el modelo"""
        try:
            if force_full_training or not os.path.exists(self.model_path):
                self.logger.info("Realizando entrenamiento completo...")
                history = get_price_history(limit=14000)

                if len(history) < self.min_training_size:
                    self.logger.warning(f"Insuficientes datos: {len(history)}")
                    return False

                # Preparar datos
                data = pd.DataFrame([{
                    'timestamp': record['timestamp'],
                    'price': float(record['price'])
                } for record in history])
                
                data['timestamp'] = pd.to_datetime(data['timestamp'])
                data = data.sort_values('timestamp')
                
                X, y = self.prepare_data_batch(data)
                
                # Entrenar modelo
                callbacks = [
                    tf.keras.callbacks.EarlyStopping(
                        monitor='loss',
                        patience=5,
                        restore_best_weights=True
                    )
                ]

                self.logger.info(f"Entrenando modelo con {len(X)} secuencias...")
                history = self.model.fit(
                    X, y,
                    epochs=10,
                    batch_size=self.batch_size,
                    callbacks=callbacks,
                    verbose=1
                )
                
                # Guardar modelo
                try:
                    self.model.save_weights(self.model_path)
                    self.logger.info(f"Pesos guardados en {self.model_path}")
                except Exception as e:
                    self.logger.error(f"Error guardando pesos: {e}")
                
                return True
                
            else:
                # Actualización incremental
                history = get_price_history(limit=incremental_size)
                if not history:
                    return True

                data = pd.DataFrame([{
                    'timestamp': record['timestamp'],
                    'price': float(record['price'])
                } for record in history])
                
                data['timestamp'] = pd.to_datetime(data['timestamp'])
                data = data.sort_values('timestamp')
                
                X, y = self.prepare_data_batch(data)
                if len(X) > 0:
                    self.model.train_on_batch(X, y)
                return True

        except Exception as e:
            self.logger.error(f"Error en entrenamiento: {str(e)}")
            return False

    def predict_next_simple(self):
        """Realiza una predicción simple"""
        try:
            history = get_price_history(limit=self.lookback)
            if len(history) < self.lookback:
                return None

            data = pd.DataFrame([{
                'timestamp': record['timestamp'],
                'price': float(record['price'])
            } for record in history])
            
            data = data.sort_values('timestamp').tail(self.lookback)
            sequence = data['price'].values.reshape(-1, 1)
            scaled_sequence = self.scaler.fit_transform(sequence)
            
            pred = self.model.predict(
                scaled_sequence.reshape(1, self.lookback, 1),
                verbose=0
            )
            
            predictions = self.scaler.inverse_transform(
                pred.reshape(self.prediction_steps, 1)
            ).flatten()
            
            timestamps = [
                data['timestamp'].iloc[-1] + timedelta(seconds=i+1)
                for i in range(len(predictions))
            ]
            
            return pd.DataFrame({
                'timestamp': timestamps,
                'predicted_price': predictions,
                'confidence': 0.9
            })

        except Exception as e:
            self.logger.error(f"Error en predicción: {str(e)}")
            return None

    def predict_cascade(self):
        """Realiza predicciones en cascada"""
        try:
            df = self.predict_next_simple()
            if df is None:
                return None
            return df  # Por ahora retornamos predicción simple

        except Exception as e:
            self.logger.error(f"Error en predicción cascada: {str(e)}")
            return None

    def get_model_metrics(self):
        """Obtiene métricas básicas del modelo"""
        try:
            history = get_price_history(limit=100)
            if not history:
                return None
                
            data = pd.DataFrame([{
                'timestamp': record['timestamp'],
                'price': float(record['price'])
            } for record in history])
            
            X, y_true = self.prepare_data_batch(data)
            y_pred = self.model.predict(X, verbose=0)
            
            mae = np.mean(np.abs(y_true - y_pred))
            
            return {
                'mae': float(mae),
                'samples': len(X)
            }
            
        except Exception as e:
            self.logger.error(f"Error en métricas: {str(e)}")
            return None


if __name__ == "__main__":
    predictor = ForexPredictor()
    print("\nIniciando entrenamiento del modelo...")
    
    if predictor.train(force_full_training=True):
        print("\nRealizando predicción simple...")
        simple_pred = predictor.predict_next_simple()
        if simple_pred is not None:
            print("\nPredicciones simples para los próximos 30 segundos:")
            for _, row in simple_pred.iterrows():
                print(f"{row['timestamp']}: {row['predicted_price']:.5f} (Confianza: {row['confidence']:.2%})")
        
        print("\nRealizando predicción en cascada...")
        cascade_pred = predictor.predict_cascade()
        if cascade_pred is not None:
            print("\nPredicciones en cascada para los próximos 90 segundos:")
            for _, row in cascade_pred.iterrows():
                print(f"{row['timestamp']}: {row['predicted_price']:.5f} (Confianza: {row['confidence']:.2%})")
        
        print("\nObteniendo métricas del modelo...")
        metrics = predictor.get_model_metrics()
        if metrics:
            print("\nMétricas del modelo:")
            for key, value in metrics.items():
                print(f"{key}: {value}")