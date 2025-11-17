# Trading Bot Dashboard - EUR/USD

Bot de trading automatizado con interfaz web que utiliza IA (Claude) para tomar decisiones de trading en tiempo real.

## Características

### Dashboard Completo
- **Gráficos de Velas (Candlestick)**: Visualización profesional del precio EUR/USD en tiempo real
- **Predicciones IA**: Modelo LSTM entrenado continuamente con datos históricos
- **Decisiones de Claude**: Motor de trading que combina:
  - Predicciones del modelo LSTM
  - Indicadores técnicos (RSI, MACD, Bandas de Bollinger)
  - Análisis de tendencias y volatilidad
  - Cálculo de riesgo/beneficio

### Modos de Trading
1. **Manual**: Control total sobre cada operación
   - Seleccionar monto
   - Elegir duración (1-5 minutos)
   - Botones COMPRAR/VENDER

2. **Automático**: Trading bot completamente autónomo
   - Ejecuta trades basados en señales de Claude
   - Configurable: monto por trade y confianza mínima
   - Monitoreo automático de resultados

### Análisis Técnico
El motor de trading analiza:
- **RSI (Relative Strength Index)**: Detecta sobrecompra/sobreventa
- **MACD**: Convergencia/divergencia de medias móviles
- **Bandas de Bollinger**: Volatilidad y puntos de entrada
- **Momentum**: Fuerza de la tendencia
- **Volatilidad**: Ajuste de confianza según riesgo de mercado

## Arquitectura del Sistema

```
┌─────────────────────────────────────────────────┐
│           Trading Dashboard (Web UI)            │
│  - Candlestick Charts (Lightweight Charts)      │
│  - Claude AI Signals Display                    │
│  - Manual/Auto Trading Controls                 │
└──────────────┬──────────────────────────────────┘
               │
               ├─────────────────┬────────────────┐
               │                 │                │
┌──────────────▼────────┐ ┌──────▼─────────┐ ┌───▼──────────────┐
│  IQ Option Server     │ │ Prediction Srv │ │  Trading Engine  │
│  (Port 5000)          │ │ (Port 5001)    │ │                  │
│                       │ │                │ │                  │
│ - Real-time data      │ │ - LSTM Model   │ │ - Technical      │
│ - Trade execution     │ │ - Predictions  │ │   Indicators     │
│ - Balance tracking    │ │ - Metrics      │ │ - Signal Gen     │
└───────────┬───────────┘ └────────┬───────┘ └──────────────────┘
            │                      │
            │                      │
┌───────────▼──────────────────────▼───────────────┐
│              PostgreSQL Database                 │
│         - Price history (forex_prices)           │
│         - Training data for ML model             │
└──────────────────────────────────────────────────┘
```

## Instalación

### Requisitos
- Python 3.8+
- PostgreSQL 12+
- Cuenta de IQ Option

### 1. Instalar dependencias

```bash
pip install -r requirements.txt
```

Dependencias principales:
- Flask, Flask-CORS
- TensorFlow 2.x
- scikit-learn, pandas, numpy
- psycopg2-binary
- iqoptionapi

### 2. Configurar base de datos

```bash
# Crear base de datos PostgreSQL
createdb forex_data

# Editar db_config.py con tus credenciales
DB_CONFIG = {
    'dbname': 'forex_data',
    'user': 'postgres',
    'password': 'TU_PASSWORD',
    'host': 'localhost',
    'port': '5432'
}

# Inicializar tablas
python db_config.py
```

### 3. Configurar IQ Option

Editar `iqoption_server.py` línea 26-27 con tus credenciales:

```python
api = IQ_Option("tu_email@example.com", "tu_password")
```

**IMPORTANTE**: Por seguridad, usa cuenta PRACTICE para pruebas.

## Uso

### 1. Iniciar servidor de datos (Terminal 1)

```bash
python iqoption_server.py
```

Este servidor:
- Se conecta a IQ Option
- Recolecta precios en tiempo real
- Guarda datos en PostgreSQL
- Expone API para trades

### 2. Iniciar servidor de predicciones (Terminal 2)

```bash
python prediction_server.py
```

Este servidor:
- Entrena el modelo LSTM con datos históricos
- Genera predicciones continuas
- Ejecuta el motor de trading de Claude
- Expone señales de trading

### 3. Abrir Dashboard

Abrir en navegador:
```
http://localhost:5000/trading_dashboard.html
```

O servir con cualquier servidor web:
```bash
python -m http.server 8080
# Luego abrir: http://localhost:8080/trading_dashboard.html
```

## API Endpoints

### IQ Option Server (Port 5000)

| Endpoint | Método | Descripción |
|----------|--------|-------------|
| `/data` | GET | Precio actual en tiempo real |
| `/stats` | GET | Estadísticas (max, min, avg) |
| `/execute_trade` | POST | Ejecutar operación de trading |
| `/trade_history` | GET | Historial de trades |
| `/balance` | GET | Balance actual de cuenta |

### Prediction Server (Port 5001)

| Endpoint | Método | Descripción |
|----------|--------|-------------|
| `/predictions` | GET | Predicciones de precio futuro |
| `/trading_signal` | GET | Señal de trading de Claude AI |
| `/status` | GET | Estado del modelo y métricas |
| `/retrain` | POST | Forzar reentrenamiento |

## Cómo Funciona Claude AI

### 1. Recolección de Datos
- Precios en tiempo real desde IQ Option cada segundo
- Almacenamiento en PostgreSQL para entrenamiento

### 2. Predicción con LSTM
- Modelo entrenado con últimos 14,000 registros
- Predice próximos 15 segundos de precio
- Actualización incremental continua

### 3. Análisis Técnico
El motor de trading (`trading_engine.py`) analiza:

```python
# Indicadores calculados
- RSI (14 periodos): Sobrecompra/sobreventa
- MACD (12, 26, 9): Momentum y tendencia
- Bandas de Bollinger (20, 2σ): Volatilidad
- Momentum (20 periodos): Fuerza direccional
```

### 4. Generación de Señal

Puntuación combinada:
- Predicción del modelo (+3 puntos alcista/bajista)
- RSI extremo (+2 puntos)
- MACD crossover (+1 punto)
- Precio vs Bollinger Bands (+2 puntos)
- Momentum (+1 punto)

**Decisión Final:**
- Score alcista > bajista + predicción positiva → **COMPRAR**
- Score bajista > alcista + predicción negativa → **VENDER**
- Señales mixtas o baja confianza → **MANTENER**

### 5. Gestión de Riesgo

Para cada señal se calcula:
- **Stop Loss**: 0.05% del precio actual
- **Take Profit**: 0.15% del precio actual
- **Risk/Reward Ratio**: Mínimo 1:3

La confianza se ajusta por:
- Volatilidad del mercado
- Consenso entre indicadores
- Confianza del modelo LSTM

## Configuración del Bot Automático

### En el Dashboard:

1. **Cambiar a Modo Automático**
   - Clic en botón "Automático"

2. **Configurar Parámetros**
   - **Monto por Trade**: $10 - $10,000
   - **Confianza Mínima**: 50% - 95% (recomendado: 70%)

3. **Iniciar Bot**
   - Clic en "INICIAR BOT"
   - El bot ejecutará trades cuando:
     - La señal de Claude sea COMPRAR o VENDER
     - La confianza supere el umbral configurado

4. **Monitorear**
   - Ver trades en tiempo real en "Historial de Operaciones"
   - Ver rendimiento en "Rendimiento"

## Métricas de Rendimiento

El dashboard muestra:
- **Trades Ganadas**: Número de operaciones exitosas
- **Trades Perdidas**: Número de operaciones fallidas
- **Tasa de Éxito**: % de trades ganadas
- **P&L Total**: Ganancia/Pérdida acumulada

## Advertencias de Seguridad

⚠️ **IMPORTANTE**:

1. **Usa cuenta PRACTICE primero**: Nunca uses cuenta real sin pruebas extensivas
2. **Gestión de riesgo**: No arriesgues más del 1-2% de tu capital por trade
3. **Monitorea constantemente**: El bot no es infalible
4. **Credenciales**: Nunca compartas tus credenciales de IQ Option
5. **No es asesoría financiera**: Este es un proyecto educativo

## Solución de Problemas

### Error: "API no conectada"
- Verificar credenciales de IQ Option
- Revisar conexión a internet
- Reiniciar `iqoption_server.py`

### Error: "El modelo está en entrenamiento"
- Esperar a que se complete entrenamiento inicial
- Requiere mínimo 1,000 registros en BD
- Revisar logs en `prediction_server.log`

### Sin datos en gráficos
- Verificar que ambos servidores estén corriendo
- Revisar conexión a PostgreSQL
- Abrir consola del navegador (F12) para errores

### Trades no se ejecutan en modo auto
- Verificar que "INICIAR BOT" esté activo
- Revisar confianza mínima configurada
- Ver señales de Claude (puede estar en "MANTENER")

## Archivos del Proyecto

```
forex/
├── trading_dashboard.html      # Dashboard principal
├── iqoption_server.py          # Servidor de datos/trading
├── prediction_server.py        # Servidor de predicciones
├── predictor.py                # Modelo LSTM
├── trading_engine.py           # Motor de decisiones Claude
├── db_config.py                # Configuración PostgreSQL
├── model_weights.weights.h5    # Pesos del modelo entrenado
└── README.md                   # Esta documentación
```

## Próximas Mejoras

- [ ] Backtesting con datos históricos
- [ ] Múltiples pares de divisas
- [ ] Estrategias configurables
- [ ] Alertas por email/Telegram
- [ ] Dashboard mobile responsive
- [ ] Multi-timeframe analysis
- [ ] Machine learning para optimización de parámetros

## Contribuciones

Este es un proyecto de código abierto. Contribuciones son bienvenidas:
1. Fork el repositorio
2. Crea una rama para tu feature
3. Commit tus cambios
4. Push a la rama
5. Abre un Pull Request

## Licencia

MIT License - Usa bajo tu propio riesgo.

## Soporte

Para problemas o preguntas:
- Abre un issue en GitHub
- Revisa los logs: `prediction_server.log`, `iqoption.log`
- Verifica la documentación de IQ Option API

---

**Disclaimer**: Este software es solo para fines educativos. El trading de forex conlleva riesgos significativos. Nunca inviertas dinero que no puedas permitirte perder.
